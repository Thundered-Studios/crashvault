"""Server command for CrashVault."""

import click
import asyncio
from pathlib import Path
from typing import Optional

from ..server import run_server, CrashVaultServer, SimpleCrashVaultClient
from ..rich_utils import get_console

console = get_console()


@click.command(name="server")
@click.option("--host", "-h", default="127.0.0.1", help="Host to bind to")
@click.option("--port", "-p", default=8765, type=int, help="Port to listen on")
@click.option("--vault", "-v", type=click.Path(), help="Vault file path")
@click.option("--log", "-l", type=click.Path(), help="Server log file")
@click.option("--daemon", "-d", is_flag=True, help="Run as daemon (background)")
@click.option("--status", "-s", is_flag=True, help="Check server status")
@click.option("--stop", is_flag=True, help="Stop running server")
@click.option("--send-test", "-t", is_flag=True, help="Send test error to server")
def server_cmd(host, port, vault, log, daemon, status, stop, send_test):
    """Run CrashVault as a 24/7 server.
    
    Starts a server that continuously listens for errors and logs them.
    Other applications can connect to send errors.
    
    Examples:
        crashvault server                    # Start server
        crashvault server --daemon           # Run in background
        crashvault server --status           # Check if server is running
        crashvault server --stop             # Stop server
        crashvault server --send-test        # Send test error
    """
    if status:
        # Check server status
        client = SimpleCrashVaultClient(host, port)
        
        # Try to send a test ping
        import socket
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(2)
            result = sock.connect_ex((host, port))
            sock.close()
            
            if result == 0:
                console.print(f"[success]✅ Server is running on {host}:{port}[/success]")
                
                # Try to get stats
                try:
                    # This would require implementing a stats command
                    console.print("[info]Server is accepting connections[/info]")
                except:
                    pass
            else:
                console.print(f"[error]❌ Server is not running on {host}:{port}[/error]")
                
        except Exception as e:
            console.print(f"[error]Error checking server status: {e}[/error]")
        
        return
    
    if stop:
        # Stop server (would need PID file or similar in real implementation)
        console.print("[info]Stopping server...[/info]")
        
        # For now, just check if it's running and suggest kill command
        import socket
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(2)
            result = sock.connect_ex((host, port))
            sock.close()
            
            if result == 0:
                console.print(f"[warning]Server is running on {host}:{port}[/warning]")
                console.print("[info]To stop it, find the process and kill it:[/info]")
                console.print(f"  lsof -ti:{port} | xargs kill -9")
                console.print("")
                console.print("[info]Or use your system's service manager if running as service[/info]")
            else:
                console.print("[info]Server is not running[/info]")
                
        except Exception as e:
            console.print(f"[error]Error: {e}[/error]")
        
        return
    
    if send_test:
        # Send test error
        console.print(f"[info]Sending test error to {host}:{port}[/info]")
        
        client = SimpleCrashVaultClient(host, port)
        
        success = client.log_error(
            message="Test error from CrashVault CLI",
            error_type="TestException",
            traceback="Traceback (most recent call last):\n  File \"test.py\", line 1, in <module>\n    raise TestException('Test')\nTestException: Test",
            file="test.py",
            line=1,
            app="crashvault-test",
            severity="low",
            metadata={"test": True, "source": "cli"}
        )
        
        if success:
            console.print("[success]✅ Test error sent successfully[/success]")
        else:
            console.print("[error]❌ Failed to send test error[/error]")
            console.print("[info]Make sure server is running: crashvault server[/info]")
        
        return
    
    # Start server
    console.print(f"[info]Starting CrashVault server on {host}:{port}[/info]")
    
    if vault:
        vault_path = Path(vault).absolute()
        console.print(f"[info]Using vault: {vault_path}[/info]")
    else:
        vault_path = None
    
    if log:
        log_path = Path(log).absolute()
        console.print(f"[info]Logging to: {log_path}[/info]")
    
    if daemon:
        console.print("[info]Running as daemon (background)[/info]")
        console.print("[info]Use --status to check if running[/info]")
        console.print("[info]Use --stop to stop server[/info]")
        
        # In a real implementation, you would daemonize here
        # For now, just run in foreground with info
        console.print("[info]Running in foreground (daemon mode not fully implemented)[/info]")
    
    console.print("")
    console.print("[info]Server ready to accept connections[/info]")
    console.print("[info]Clients can connect to send errors[/info]")
    console.print("[info]Press Ctrl+C to stop[/info]")
    console.print("")
    
    # Run server
    try:
        run_server(host, port, str(vault_path) if vault_path else None, log)
    except KeyboardInterrupt:
        console.print("\n[info]Server stopped by user[/info]")
    except Exception as e:
        console.print(f"[error]Server error: {e}[/error]")