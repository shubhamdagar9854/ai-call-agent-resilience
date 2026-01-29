import time
import random
from typing import Callable, Any
from .exceptions import TransientError

class RetryPolicy:
    def __init__(self, initial_delay: float = 5.0, max_delay: float = 60.0, max_attempts: int = 3):
        self.initial_delay = initial_delay
        self.max_delay = max_delay
        self.max_attempts = max_attempts

    def execute(self, func: Callable, *args, **kwargs) -> Any:
        """Execute function with exponential backoff retry"""
        last_exception = None
        
        for attempt in range(self.max_attempts):
            try:
                return func(*args, **kwargs)
            except TransientError as e:
                last_exception = e
                if attempt == self.max_attempts - 1:
                    raise
                
                # Exponential backoff with jitter
                delay = min(
                    self.initial_delay * (2 ** attempt), 
                    self.max_delay
                )
                jitter = random.uniform(0, 1)  # Full jitter
                sleep_time = delay * jitter
                
                print(f"Retry {attempt + 1}/{self.max_attempts} in {sleep_time:.1f}s: {e}")
                time.sleep(sleep_time)
        
        raise last_exception
