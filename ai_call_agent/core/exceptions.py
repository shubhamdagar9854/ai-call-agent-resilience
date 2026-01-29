class CallAgentError(Exception):
    """Base exception for call agent errors"""
    pass

class TransientError(CallAgentError):
    """Retryable errors (503, timeout, network)"""
    pass

class PermanentError(CallAgentError):
    """Non-retryable errors (401, 400, quota exceeded)"""
    pass

class ServiceUnavailableError(TransientError):
    """Service temporarily unavailable (503)"""
    pass

class RateLimitError(PermanentError):
    """Quota exceeded (429)"""
    pass

class AuthenticationError(PermanentError):
    """Authentication failed (401, 403)"""
    pass

class CircuitBreakerOpenError(CallAgentError):
    """Circuit breaker is open - fail fast"""
    pass

class ValidationError(CallAgentError):
    """Input validation failed"""
    pass

class RetryExhaustedError(CallAgentError):
    """All retry attempts exhausted"""
    pass
