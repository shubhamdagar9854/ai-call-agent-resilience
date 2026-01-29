import yaml
import time
import logging
from ai_call_agent.services.elevenlabs import ElevenLabsService
from ai_call_agent.services.llm import LLMService
from ai_call_agent.services.crm import CRMService
from ai_call_agent.core.circuit_breaker import CircuitBreaker
from ai_call_agent.core.exceptions import ServiceUnavailableError, CircuitBreakerOpenError
from ai_call_agent.alerts.email import EmailAlert

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Load config
with open("config.yaml", "r") as f:
    config = yaml.safe_load(f)

# Initialize services with circuit breakers
elevenlabs_circuit = CircuitBreaker(
    failure_threshold=config["circuit_breaker"]["failure_threshold"],
    recovery_timeout=config["circuit_breaker"]["recovery_timeout"]
)

elevenlabs = ElevenLabsService(
    api_key=config["services"]["elevenlabs"]["api_key"],
    voice_id=config["services"]["elevenlabs"].get("voice_id")
)

llm_service = LLMService(
    provider="openai",
    api_key=config["services"]["llm"]["api_key"]
)

crm_service = CRMService(
    provider="hubspot",
    api_key=config["services"]["crm"]["api_key"]
)

# Initialize alerts
email_alert = EmailAlert(**config["alerts"]["email"])

# Initialize Google Sheets logger (optional)
sheets_logger = None
try:
    from ai_call_agent.core.google_sheets_logger import GoogleSheetsLogger
    sheets_logger = GoogleSheetsLogger(
        credentials_file=config["alerts"]["google_sheets"]["credentials_file"],
        spreadsheet_id=config["alerts"]["google_sheets"]["sheet_id"]
    )
except Exception as e:
    logger.warning(f"Google Sheets logger not available: {e}")

# Simple health check function
def elevenlabs_health_check():
    try:
        response = elevenlabs.get_voices()
        logger.info("ElevenLabs health check: OK")
        return True
    except Exception as e:
        logger.error(f"ElevenLabs health check failed: {e}")
        return False

# Enhanced call processing with error recovery
def process_call(contact_id: int, contact_data: dict):
    retry_count = 0
    max_retries = config["retry"]["max_attempts"]
    initial_delay = config["retry"]["initial_delay"]
    
    while retry_count <= max_retries:
        try:
            # Check circuit breaker first
            if elevenlabs_circuit.state.value == "open":
                raise CircuitBreakerOpenError("ElevenLabs circuit breaker is OPEN")
            
            logger.info(f"Processing call for contact {contact_id} (attempt {retry_count + 1})")
            
            # Generate speech using ElevenLabs
            speech = elevenlabs.synthesize_speech(
                text=f"Hello {contact_data.get('name', 'customer')}!",
                voice_id=config["services"]["elevenlabs"].get("voice_id")
            )
            
            # Log success
            logger.info(f"✅ Call completed successfully for contact {contact_id}")
            
            # Log to Google Sheets if available
            if sheets_logger:
                try:
                    sheets_logger.log_event(
                        event_type="call_success",
                        service_name="elevenlabs",
                        message=f"Call completed for contact {contact_id}",
                        retry_count=retry_count,
                        circuit_breaker_state=elevenlabs_circuit.state.value
                    )
                except Exception as e:
                    logger.warning(f"Failed to log to Google Sheets: {e}")
            
            return True
            
        except ServiceUnavailableError as e:
            retry_count += 1
            error_category = "transient" if "503" in str(e) or "timeout" in str(e).lower() else "permanent"
            
            logger.error(f"❌ Call {contact_id} failed: {e}")
            
            # Log error to Google Sheets
            if sheets_logger:
                try:
                    sheets_logger.log_error(
                        service_name="elevenlabs",
                        error_category=error_category,
                        error_message=str(e),
                        retry_count=retry_count,
                        circuit_breaker_state=elevenlabs_circuit.state.value,
                        severity="high"
                    )
                except Exception as log_e:
                    logger.warning(f"Failed to log error to Google Sheets: {log_e}")
            
            # Send alert if this is the final retry
            if retry_count > max_retries:
                email_alert.send(
                    f"🚨 AI Call Agent Alert - ElevenLabs Failure",
                    f"Call {contact_id} failed after {max_retries} attempts.\nError: {e}\nError Category: {error_category}"
                )
                
                # Trigger circuit breaker if this was a transient error
                if error_category == "transient":
                    elevenlabs_circuit._on_failure()
                    logger.warning(f"ElevenLabs circuit breaker state: {elevenlabs_circuit.state.value}")
                
                return False
            
            # Exponential backoff for transient errors
            if error_category == "transient":
                delay = initial_delay * (2 ** (retry_count - 1))
                logger.info(f"Retrying in {delay} seconds...")
                time.sleep(delay)
            else:
                # Don't retry permanent errors
                break
                
        except CircuitBreakerOpenError as e:
            logger.error(f"❌ Call {contact_id} skipped: {e}")
            
            # Log circuit breaker open
            if sheets_logger:
                try:
                    sheets_logger.log_error(
                        service_name="elevenlabs",
                        error_category="circuit_breaker_open",
                        error_message=str(e),
                        retry_count=retry_count,
                        circuit_breaker_state=elevenlabs_circuit.state.value,
                        severity="critical"
                    )
                except Exception as log_e:
                    logger.warning(f"Failed to log circuit breaker to Google Sheets: {log_e}")
            
            return False
            
        except Exception as e:
            logger.error(f"❌ Unexpected error for call {contact_id}: {e}")
            retry_count += 1
            
            if retry_count > max_retries:
                email_alert.send(
                    f"🚨 AI Call Agent Alert - Unexpected Error",
                    f"Call {contact_id} failed with unexpected error: {e}"
                )
                return False
    
    return False

# Simulate contact queue
contacts = [
    {"id": 1, "name": "John Doe", "phone": "+1234567890"},
    {"id": 2, "name": "Jane Smith", "phone": "+0987654321"},
    {"id": 3, "name": "Bob Johnson", "phone": "+1122334455"},
    {"id": 4, "name": "Alice Brown", "phone": "+5544332211"},
    {"id": 5, "name": "Charlie Wilson", "phone": "+9988776655"}
]

# Main processing loop
def main():
    logger.info("Starting AI Call Agent...")
    
    successful_calls = 0
    failed_calls = 0
    
    for contact in contacts:
        success = process_call(contact["id"], contact)
        
        if success:
            successful_calls += 1
        else:
            failed_calls += 1
            logger.info(f"⏭️ Skipping to next contact (graceful degradation)")
        
        # Small delay between calls
        time.sleep(1)
    
    # Summary
    logger.info(f"Call processing complete. Success: {successful_calls}, Failed: {failed_calls}")
    
    # Run final health check
    logger.info("Running final health check...")
    health_status = elevenlabs_health_check()
    logger.info(f"Final system health: {'OK' if health_status else 'DEGRADED'}")

if __name__ == "__main__":
    main()
