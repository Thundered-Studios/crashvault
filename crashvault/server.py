"""CrashVault server for 24/7 logging and monitoring."""

import asyncio
import json
import logging
import socket
import sys
import time
from pathlib import Path
from typing import Dict, Any, Optional, List, Callable
from datetime import datetime, timezone
import threading
import queue
import select
import os

from .core import load_issues, save_issues, logger as core_logger
from .rich_utils import get_console

console = get_console()


class CrashVaultServer:
    """Server for continuous crash/error logging."""
    
    def __init__(self, host: str = "127.0.0.1", port: int = 8765, 
                 vault_path: Optional[str] = None, log_file: Optional[str] = None):
        self.host = host
        self.port = port
        self.vault_path = vault_path or (Path.home() / ".crashvault" / "vault.json")
        self.vault_path.parent.mkdir(exist_ok=True)
        
        # Setup logging
        self.setup_logging(log_file)
        
        # Server state
        self.running = False
        self.server: Optional[asyncio.Server] = None
        self.clients: List[asyncio.StreamWriter] = []
        
        # Message queue for processing
        self.message_queue = queue.Queue()
        
        # Statistics
        self.stats = {
            "start_time": None,
            "messages_received": 0,
            "errors_logged": 0,
            "clients_connected": 0,
            "bytes_received": 0
        }
    
    def setup_logging(self, log_file: Optional[str] = None):
        """Setup server logging."""
        self.logger = logging.getLogger("crashvault.server")
        self.logger.setLevel(logging.INFO)
        
        # Console handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)
        console_formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        console_handler.setFormatter(console_formatter)
        self.logger.addHandler(console_handler)
        
        # File handler
        if log_file:
            file_handler = logging.FileHandler(log_file)
            file_handler.setLevel(logging.DEBUG)
            file_formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
            file_handler.setFormatter(file_formatter)
            self.logger.addHandler(file_handler)
    
    async def handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        """Handle incoming client connection."""
        client_addr = writer.get_extra_info('peername')
        self.logger.info(f"New client connected: {client_addr}")
        self.clients.append(writer)
        self.stats["clients_connected"] += 1
        
        try:
            while self.running:
                # Read message length (4 bytes)
                try:
                    length_bytes = await reader.readexactly(4)
                    if not length_bytes:
                        break
                    
                    message_length = int.from_bytes(length_bytes, 'big')
                    
                    # Read message
                    message_bytes = await reader.readexactly(message_length)
                    self.stats["bytes_received"] += message_length
                    
                    # Parse and process message
                    try:
                        message = json.loads(message_bytes.decode('utf-8'))
                        self.stats["messages_received"] += 1
                        
                        # Process message
                        await self.process_message(message, client_addr)
                        
                        # Send acknowledgment
                        ack = json.dumps({"status": "ok", "message_id": message.get("id")}).encode('utf-8')
                        writer.write(len(ack).to_bytes(4, 'big'))
                        writer.write(ack)
                        await writer.drain()
                        
                    except json.JSONDecodeError as e:
                        self.logger.error(f"Invalid JSON from {client_addr}: {e}")
                        error_msg = json.dumps({"status": "error", "error": "Invalid JSON"}).encode('utf-8')
                        writer.write(len(error_msg).to_bytes(4, 'big'))
                        writer.write(error_msg)
                        await writer.drain()
                    
                except asyncio.IncompleteReadError:
                    break
                except ConnectionResetError:
                    break
                
        except Exception as e:
            self.logger.error(f"Error handling client {client_addr}: {e}")
        finally:
            self.logger.info(f"Client disconnected: {client_addr}")
            if writer in self.clients:
                self.clients.remove(writer)
            writer.close()
            await writer.wait_closed()
    
    async def process_message(self, message: Dict[str, Any], client_addr: tuple):
        """Process incoming message."""
        message_type = message.get("type", "error")
        
        if message_type == "error":
            await self.log_error(message, client_addr)
        elif message_type == "heartbeat":
            await self.handle_heartbeat(message, client_addr)
        elif message_type == "command":
            await self.handle_command(message, client_addr)
        else:
            self.logger.warning(f"Unknown message type from {client_addr}: {message_type}")
    
    async def log_error(self, error_data: Dict[str, Any], client_addr: tuple):
        """Log an error to the vault."""
        try:
            # Load existing issues
            issues = load_issues(str(self.vault_path))
            
            # Create issue ID
            issue_id = max([issue.get("id", 0) for issue in issues], default=0) + 1
            
            # Create issue
            issue = {
                "id": issue_id,
                "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                "type": "error",
                "source": {
                    "client": client_addr[0],
                    "port": client_addr[1],
                    "app": error_data.get("app", "unknown"),
                    "pid": error_data.get("pid")
                },
                "error": {
                    "message": error_data.get("message", "Unknown error"),
                    "type": error_data.get("error_type", "Exception"),
                    "traceback": error_data.get("traceback"),
                    "file": error_data.get("file"),
                    "line": error_data.get("line")
                },
                "metadata": error_data.get("metadata", {}),
                "severity": error_data.get("severity", "medium")
            }
            
            # Add to issues
            issues.append(issue)
            
            # Save
            save_issues(issues, str(self.vault_path))
            
            self.stats["errors_logged"] += 1
            self.logger.info(f"Logged error #{issue_id} from {client_addr}: {issue['error']['message'][:50]}...")
            
            # Trigger webhooks if configured
            await self.trigger_webhooks(issue)
            
        except Exception as e:
            self.logger.error(f"Error logging error from {client_addr}: {e}")
    
    async def handle_heartbeat(self, heartbeat: Dict[str, Any], client_addr: tuple):
        """Handle client heartbeat."""
        app = heartbeat.get("app", "unknown")
        status = heartbeat.get("status", "alive")
        
        self.logger.debug(f"Heartbeat from {app}@{client_addr}: {status}")
        
        # Update client status in memory
        # (In a real implementation, you might track client states)
    
    async def handle_command(self, command: Dict[str, Any], client_addr: tuple):
        """Handle client command."""
        cmd = command.get("command")
        
        if cmd == "get_stats":
            # Send server statistics
            response = {
                "type": "response",
                "command": "get_stats",
                "stats": self.stats
            }
            # This would be sent back to the client
            self.logger.debug(f"Sent stats to {client_addr}")
        
        elif cmd == "list_issues":
            # Send list of recent issues
            issues = load_issues(str(self.vault_path))
            recent_issues = issues[-10:]  # Last 10 issues
            
            response = {
                "type": "response",
                "command": "list_issues",
                "issues": recent_issues
            }
            self.logger.debug(f"Sent {len(recent_issues)} issues to {client_addr}")
        
        else:
            self.logger.warning(f"Unknown command from {client_addr}: {cmd}")
    
    async def trigger_webhooks(self, issue: Dict[str, Any]):
        """Trigger webhooks for new issue."""
        # This would integrate with the webhook system
        # For now, just log
        self.logger.debug(f"Would trigger webhooks for issue #{issue['id']}")
    
    async def start(self):
        """Start the server."""
        self.running = True
        self.stats["start_time"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        
        try:
            self.server = await asyncio.start_server(
                self.handle_client,
                self.host,
                self.port
            )
            
            addr = self.server.sockets[0].getsockname()
            self.logger.info(f"CrashVault server listening on {addr[0]}:{addr[1]}")
            self.logger.info(f"Vault file: {self.vault_path}")
            
            # Start statistics logging
            asyncio.create_task(self.log_statistics())
            
            async with self.server:
                await self.server.serve_forever()
                
        except Exception as e:
            self.logger.error(f"Server error: {e}")
            raise
        finally:
            self.running = False
    
    async def stop(self):
        """Stop the server."""
        self.logger.info("Stopping server...")
        self.running = False
        
        if self.server:
            self.server.close()
            await self.server.wait_closed()
        
        # Close all client connections
        for writer in self.clients:
            writer.close()
            await writer.wait_closed()
        
        self.logger.info("Server stopped")
    
    async def log_statistics(self):
        """Periodically log server statistics."""
        while self.running:
            await asyncio.sleep(300)  # Every 5 minutes
            
            if self.stats["messages_received"] > 0:
                uptime = datetime.now(timezone.utc) - datetime.fromisoformat(
                    self.stats["start_time"].replace("Z", "+00:00")
                )
                
                self.logger.info(
                    f"Stats: {self.stats['messages_received']} messages, "
                    f"{self.stats['errors_logged']} errors, "
                    f"{self.stats['clients_connected']} clients, "
                    f"{uptime.total_seconds():.0f}s uptime"
                )


class CrashVaultClient:
    """Client for sending errors to CrashVault server."""
    
    def __init__(self, host: str = "127.0.0.1", port: int = 8765):
        self.host = host
        self.port = port
        self.reader: Optional[asyncio.StreamReader] = None
        self.writer: Optional[asyncio.StreamWriter] = None
        self.connected = False
    
    async def connect(self):
        """Connect to the server."""
        try:
            self.reader, self.writer = await asyncio.open_connection(self.host, self.port)
            self.connected = True
            return True
        except (ConnectionRefusedError, OSError) as e:
            print(f"Failed to connect to CrashVault server at {self.host}:{self.port}: {e}")
            return False
    
    async def send_error(self, error_data: Dict[str, Any]) -> bool:
        """Send an error to the server."""
        if not self.connected:
            if not await self.connect():
                return False
        
        try:
            # Add message type and ID
            message = {
                "type": "error",
                "id": int(time.time() * 1000),  # Millisecond timestamp as ID
                **error_data
            }
            
            # Send message
            message_bytes = json.dumps(message).encode('utf-8')
            self.writer.write(len(message_bytes).to_bytes(4, 'big'))
            self.writer.write(message_bytes)
            await self.writer.drain()
            
            # Wait for acknowledgment
            length_bytes = await self.reader.readexactly(4)
            response_length = int.from_bytes(length_bytes, 'big')
            response_bytes = await self.reader.readexactly(response_length)
            response = json.loads(response_bytes.decode('utf-8'))
            
            return response.get("status") == "ok"
            
        except Exception as e:
            print(f"Error sending to CrashVault server: {e}")
            self.connected = False
            return False
    
    async def send_heartbeat(self, app: str = "unknown", status: str = "alive") -> bool:
        """Send heartbeat to server."""
        if not self.connected:
            if not await self.connect():
                return False
        
        try:
            message = {
                "type": "heartbeat",
                "app": app,
                "status": status,
                "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            }
            
            message_bytes = json.dumps(message).encode('utf-8')
            self.writer.write(len(message_bytes).to_bytes(4, 'big'))
            self.writer.write(message_bytes)
            await self.writer.drain()
            
            return True
            
        except Exception:
            self.connected = False
            return False
    
    async def close(self):
        """Close the connection."""
        if self.writer:
            self.writer.close()
            await self.writer.wait_closed()
        self.connected = False


def run_server(host: str = "127.0.0.1", port: int = 8765, 
               vault_path: Optional[str] = None, log_file: Optional[str] = None):
    """Run the server (blocking)."""
    server = CrashVaultServer(host, port, vault_path, log_file)
    
    try:
        # Run async server
        asyncio.run(server.start())
    except KeyboardInterrupt:
        console.print("\n[info]Shutting down server...[/info]")
        asyncio.run(server.stop())
    except Exception as e:
        console.print(f"[error]Server error: {e}[/error]")
        sys.exit(1)


# Simple synchronous client for easy integration
class SimpleCrashVaultClient:
    """Simple synchronous client for CrashVault server."""
    
    def __init__(self, host: str = "127.0.0.1", port: int = 8765):
        self.host = host
        self.port = port
    
    def log_error(self, message: str, error_type: str = "Exception", 
                  traceback: Optional[str] = None, file: Optional[str] = None,
                  line: Optional[int] = None, app: str = "unknown",
                  severity: str = "medium", metadata: Optional[Dict] = None) -> bool:
        """Log an error synchronously."""
        try:
            # Create socket
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            
            # Connect
            sock.connect((self.host, self.port))
            
            # Prepare message
            message_data = {
                "type": "error",
                "id": int(time.time() * 1000),
                "message": message,
                "error_type": error_type,
                "traceback": traceback,
                "file": file,
                "line": line,
                "app": app,
                "severity": severity,
                "metadata": metadata or {},
                "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            }
            
            message_bytes = json.dumps(message_data).encode('utf-8')
            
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
            
        except Exception as e:
            print(f"Error sending to CrashVault: {e}")
            return False