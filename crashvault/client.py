"""Client library for applications to send errors to CrashVault server."""

import json
import socket
import select
import time
from datetime import datetime, timezone
from typing import Optional, Dict, Any
import threading
import queue
import atexit


class CrashVaultClient:
    """Thread-safe client for sending errors to CrashVault server."""
    
    def __init__(self, host: str = "127.0.0.1", port: int = 8765, 
                 app_name: str = "unknown", max_retries: int = 3):
        self.host = host
        self.port = port
        self.app_name = app_name
        self.max_retries = max_retries
        
        # Threading
        self.send_queue = queue.Queue()
        self.worker_thread = None
        self.running = False
        
        # Statistics
        self.stats = {
            "errors_sent": 0,
            "errors_failed": 0,
            "queue_size": 0
        }
    
    def start(self):
        """Start the background worker thread."""
        if self.worker_thread is None or not self.worker_thread.is_alive():
            self.running = True
            self.worker_thread = threading.Thread(target=self._worker, daemon=True)
            self.worker_thread.start()
            
            # Register cleanup
            atexit.register(self.stop)
    
    def stop(self):
        """Stop the background worker thread."""
        self.running = False
        if self.worker_thread and self.worker_thread.is_alive():
            # Add sentinel to queue
            self.send_queue.put(None)
            self.worker_thread.join(timeout=5)
    
    def log_error(self, message: str, error_type: str = "Exception", 
                  traceback: Optional[str] = None, file: Optional[str] = None,
                  line: Optional[int] = None, severity: str = "medium", 
                  metadata: Optional[Dict] = None) -> bool:
        """Log an error (synchronous, will retry)."""
        error_data = {
            "message": message,
            "error_type": error_type,
            "traceback": traceback,
            "file": file,
            "line": line,
            "app": self.app_name,
            "severity": severity,
            "metadata": metadata or {},
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        }
        
        for attempt in range(self.max_retries):
            if self._send_error_sync(error_data):
                self.stats["errors_sent"] += 1
                return True
            
            if attempt < self.max_retries - 1:
                time.sleep(0.5 * (attempt + 1))  # Exponential backoff
        
        self.stats["errors_failed"] += 1
        return False
    
    def log_error_async(self, message: str, error_type: str = "Exception", 
                       traceback: Optional[str] = None, file: Optional[str] = None,
                       line: Optional[int] = None, severity: str = "medium", 
                       metadata: Optional[Dict] = None):
        """Queue an error for asynchronous sending."""
        error_data = {
            "message": message,
            "error_type": error_type,
            "traceback": traceback,
            "file": file,
            "line": line,
            "app": self.app_name,
            "severity": severity,
            "metadata": metadata or {},
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        }
        
        self.send_queue.put(error_data)
        self.stats["queue_size"] = self.send_queue.qsize()
    
    def _send_error_sync(self, error_data: Dict[str, Any]) -> bool:
        """Send error synchronously."""
        try:
            # Create socket
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            
            # Connect
            sock.connect((self.host, self.port))
            
            # Prepare message
            message = {
                "type": "error",
                "id": int(time.time() * 1000),
                **error_data
            }
            
            message_bytes = json.dumps(message).encode('utf-8')
            
            # Send message length and data
            sock.sendall(len(message_bytes).to_bytes(4, 'big'))
            sock.sendall(message_bytes)
            
            # Wait for response
            ready = select.select([sock], [], [], 5)
            if ready[0]:
                # Read response length
                length_bytes = sock.recv(4)
                if len(length_bytes) == 4:
                    response_length = int.from_bytes(length_bytes, 'big')
                    
                    # Read response
                    response_bytes = sock.recv(response_length)
                    response = json.loads(response_bytes.decode('utf-8'))
                    
                    sock.close()
                    return response.get("status") == "ok"
            
            sock.close()
            return False
            
        except Exception:
            return False
    
    def _worker(self):
        """Background worker that processes the queue."""
        while self.running:
            try:
                # Get item from queue with timeout
                try:
                    error_data = self.send_queue.get(timeout=1)
                except queue.Empty:
                    continue
                
                # Check for sentinel
                if error_data is None:
                    break
                
                # Send error
                if self._send_error_sync(error_data):
                    self.stats["errors_sent"] += 1
                else:
                    self.stats["errors_failed"] += 1
                
                self.stats["queue_size"] = self.send_queue.qsize()
                
            except Exception:
                # Continue on any error
                pass
    
    def get_stats(self) -> Dict[str, Any]:
        """Get client statistics."""
        return self.stats.copy()


# Global client instance for easy use
_global_client = None


def setup(host: str = "127.0.0.1", port: int = 8765, app_name: str = "unknown"):
    """Setup global CrashVault client."""
    global _global_client
    _global_client = CrashVaultClient(host, port, app_name)
    _global_client.start()
    return _global_client


def log_error(message: str, **kwargs):
    """Log error using global client."""
    global _global_client
    if _global_client is None:
        # Auto-setup with defaults
        setup()
    
    return _global_client.log_error_async(message, **kwargs)


def get_client() -> Optional[CrashVaultClient]:
    """Get the global client instance."""
    return _global_client


# Example decorator for automatic error logging
def catch_and_log(app_name: str = "unknown"):
    """Decorator to catch exceptions and log them to CrashVault."""
    def decorator(func):
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                # Log the error
                import traceback
                log_error(
                    message=str(e),
                    error_type=type(e).__name__,
                    traceback=traceback.format_exc(),
                    app=app_name,
                    severity="high"
                )
                raise  # Re-raise the exception
        return wrapper
    return decorator


# Context manager for code blocks
class CrashVaultMonitor:
    """Context manager for monitoring code blocks."""
    
    def __init__(self, app_name: str = "unknown", block_name: str = "unnamed"):
        self.app_name = app_name
        self.block_name = block_name
        self.start_time = None
    
    def __enter__(self):
        self.start_time = time.time()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_val is not None:
            # An exception occurred
            import traceback
            log_error(
                message=f"Error in {self.block_name}: {exc_val}",
                error_type=exc_type.__name__ if exc_type else "Exception",
                traceback=traceback.format_exc(),
                app=self.app_name,
                severity="medium",
                metadata={
                    "block_name": self.block_name,
                    "duration": time.time() - self.start_time
                }
            )
        
        # Don't suppress the exception
        return False