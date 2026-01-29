"""
Test cases for AI Call Agent error recovery system.
"""

import unittest
import time
from unittest.mock import Mock, patch, MagicMock
import sys
import os

# Add the parent directory to the path to import our modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ai_call_agent.core.exceptions import ServiceUnavailableError, CircuitBreakerOpenError
from ai_call_agent.core.retry import exponential_backoff_retry
from ai_call_agent.core.circuit_breaker import CircuitBreaker, CircuitState
from ai_call_agent.core.health_checker import HealthChecker, HealthStatus, HealthCheckResult
from ai_call_agent.services.elevenlabs import ElevenLabsService
from ai_call_agent.alerts.email import EmailAlert


class TestErrorRecovery(unittest.TestCase):
    """Test the complete error recovery system."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = {
            "retry": {
                "max_attempts": 3,
                "initial_delay": 0.1,  # Short delay for tests
                "max_delay": 1.0
            },
            "circuit_breaker": {
                "failure_threshold": 2,
                "recovery_timeout": 0.5
            }
        }
    
    def test_transient_error_retry(self):
        """Test retry mechanism for transient errors."""
        call_count = 0
        
        @exponential_backoff_retry(
            max_attempts=3,
            base_delay=0.1,
            max_delay=0.5,
            exceptions=(ServiceUnavailableError,)
        )
        def failing_function():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ServiceUnavailableError("503 Service Unavailable")
            return "success"
        
        result = failing_function()
        self.assertEqual(result, "success")
        self.assertEqual(call_count, 3)
    
    def test_permanent_error_no_retry(self):
        """Test that permanent errors are not retried."""
        call_count = 0
        
        @exponential_backoff_retry(
            max_attempts=3,
            base_delay=0.1,
            max_delay=0.5,
            exceptions=(ServiceUnavailableError,)
        )
        def permanent_error_function():
            nonlocal call_count
            call_count += 1
            raise ValueError("400 Bad Request - Permanent error")
        
        with self.assertRaises(ValueError):
            permanent_error_function()
        
        # Should only be called once since ValueError is not in retry exceptions
        self.assertEqual(call_count, 1)
    
    def test_circuit_breaker_states(self):
        """Test circuit breaker state transitions."""
        circuit_breaker = CircuitBreaker(
            failure_threshold=2,
            recovery_timeout=0.5
        )
        
        # Initially closed
        self.assertEqual(circuit_breaker.state, CircuitState.CLOSED)
        
        # First failure - still closed
        circuit_breaker._on_failure()
        self.assertEqual(circuit_breaker.state, CircuitState.CLOSED)
        
        # Second failure - should open
        circuit_breaker._on_failure()
        self.assertEqual(circuit_breaker.state, CircuitState.OPEN)
        
        # Should raise error when open
        with self.assertRaises(CircuitBreakerOpenError):
            circuit_breaker.call(lambda: "test")
        
        # Wait for recovery timeout
        time.sleep(0.6)
        
        # Should transition to half-open on next call
        with self.assertRaises(Exception):
            circuit_breaker.call(lambda: (_ for _ in ()).throw(Exception("Test")))
        
        # Should still be half-open after failure
        self.assertEqual(circuit_breaker.state, CircuitState.HALF_OPEN)
        
        # Success should close the circuit
        result = circuit_breaker.call(lambda: "success")
        self.assertEqual(result, "success")
        self.assertEqual(circuit_breaker.state, CircuitState.CLOSED)
    
    def test_health_checker(self):
        """Test health checker functionality."""
        health_checker = HealthChecker()
        
        # Register a healthy check
        def healthy_check():
            return HealthCheckResult(
                component="test_service",
                status=HealthStatus.HEALTHY,
                message="Service is healthy",
                timestamp=time.time()
            )
        
        health_checker.register_check("test_service", healthy_check)
        
        # Run health check
        result = health_checker.run_check("test_service")
        self.assertEqual(result.status, HealthStatus.HEALTHY)
        
        # Run all checks
        results = health_checker.run_all_checks()
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].status, HealthStatus.HEALTHY)
        
        # Get overall status
        overall = health_checker.get_overall_status(results)
        self.assertEqual(overall, HealthStatus.HEALTHY)
    
    @patch('smtplib.SMTP')
    def test_email_alert(self, mock_smtp):
        """Test email alert functionality."""
        mock_server = Mock()
        mock_smtp.return_value.__enter__.return_value = mock_server
        
        email_alert = EmailAlert(
            smtp_server="smtp.test.com",
            smtp_port=587,
            sender="test@test.com",
            password="test_password",
            recipients=["admin@test.com"]
        )
        
        # Test sending alert
        email_alert.send("Test Subject", "Test Message")
        
        # Verify SMTP was called
        mock_smtp.assert_called_once_with("smtp.test.com", 587)
        mock_server.starttls.assert_called_once()
        mock_server.login.assert_called_once_with("test@test.com", "test_password")
        mock_server.send_message.assert_called_once()
    
    @patch('requests.Session.post')
    def test_elevenlabs_service_retry(self, mock_post):
        """Test ElevenLabs service with retry logic."""
        # Configure mock to fail twice, then succeed
        mock_response = Mock()
        mock_response.raise_for_status.side_effect = [
            Exception("503 Service Unavailable"),
            Exception("503 Service Unavailable"),
            None  # Success on third try
        ]
        mock_post.return_value = mock_response
        
        service = ElevenLabsService(api_key="test_key")
        
        # This should succeed after retries
        result = service.synthesize_speech("Hello world", "test_voice")
        
        # Should have been called 3 times (2 failures + 1 success)
        self.assertEqual(mock_post.call_count, 3)
    
    def test_elevenlabs_503_scenario(self):
        """Test the specific ElevenLabs 503 scenario from the assignment."""
        circuit_breaker = CircuitBreaker(
            failure_threshold=3,
            recovery_timeout=60.0
        )
        
        call_attempts = 0
        alerts_sent = []
        
        def mock_elevenlabs_call():
            nonlocal call_attempts
            call_attempts += 1
            if call_attempts <= 3:
                raise ServiceUnavailableError("503 Service Unavailable")
            return b"audio_data"
        
        def send_alert(subject, message):
            alerts_sent.append((subject, message))
        
        # Simulate the scenario
        contact_id = 1
        success = False
        
        for attempt in range(3):
            try:
                # Check circuit breaker
                if circuit_breaker.state == CircuitState.OPEN:
                    raise CircuitBreakerOpenError("Circuit breaker is OPEN")
                
                # Try the call
                result = mock_elevenlabs_call()
                success = True
                circuit_breaker._on_success()
                break
                
            except ServiceUnavailableError as e:
                if "503" in str(e):
                    # Transient error - retry with exponential backoff
                    delay = 5.0 * (2 ** attempt)
                    print(f"Retrying in {delay} seconds...")
                    # time.sleep(delay)  # Commented out for test speed
                    
                    if attempt == 2:  # Final retry failed
                        circuit_breaker._on_failure()
                        send_alert(
                            "🚨 AI Call Agent Alert - ElevenLabs Failure",
                            f"Call {contact_id} failed after 3 attempts. Error: {e}"
                        )
                else:
                    # Permanent error - don't retry
                    break
                    
            except CircuitBreakerOpenError:
                print("⏭️ Skipping to next contact (graceful degradation)")
                break
        
        # Verify scenario requirements
        self.assertFalse(success)  # Call should have failed
        self.assertEqual(call_attempts, 3)  # Should have tried 3 times
        self.assertEqual(circuit_breaker.state, CircuitState.OPEN)  # Circuit should be open
        self.assertEqual(len(alerts_sent), 1)  # Should have sent 1 alert
        self.assertIn("ElevenLabs Failure", alerts_sent[0][0])  # Alert should mention ElevenLabs


class TestIntegration(unittest.TestCase):
    """Integration tests for the complete system."""
    
    @patch('requests.Session.post')
    @patch('smtplib.SMTP')
    def test_end_to_end_error_recovery(self, mock_smtp, mock_post):
        """Test end-to-end error recovery flow."""
        # Mock ElevenLabs to fail with 503
        mock_response = Mock()
        mock_response.raise_for_status.side_effect = Exception("503 Service Unavailable")
        mock_post.return_value = mock_response
        
        # Mock email
        mock_server = Mock()
        mock_smtp.return_value.__enter__.return_value = mock_server
        
        # Import and run main logic (simplified for testing)
        from ai_call_agent.core.circuit_breaker import CircuitBreaker
        from ai_call_agent.services.elevenlabs import ElevenLabsService
        from ai_call_agent.alerts.email import EmailAlert
        
        # Initialize components
        circuit_breaker = CircuitBreaker(failure_threshold=2, recovery_timeout=1.0)
        elevenlabs = ElevenLabsService(api_key="test_key")
        email_alert = EmailAlert(
            smtp_server="smtp.test.com",
            smtp_port=587,
            sender="test@test.com",
            password="test_password",
            recipients=["admin@test.com"]
        )
        
        # Process a call (should fail and trigger alerts)
        contact_data = {"id": 1, "name": "Test User"}
        
        try:
            if circuit_breaker.state == CircuitState.OPEN:
                raise CircuitBreakerOpenError("Circuit breaker is OPEN")
            
            elevenlabs.synthesize_speech("Hello Test User!", "test_voice")
            
        except Exception as e:
            if "503" in str(e):
                circuit_breaker._on_failure()
                email_alert.send(
                    "🚨 AI Call Agent Alert - ElevenLabs Failure",
                    f"Call {contact_data['id']} failed. Error: {e}"
                )
        
        # Verify the error recovery flow
        self.assertEqual(circuit_breaker.state.value, "open")
        mock_smtp.assert_called_once()


if __name__ == '__main__':
    # Run the tests
    unittest.main(verbosity=2)
