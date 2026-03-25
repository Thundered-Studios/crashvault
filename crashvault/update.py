"""Auto-update functionality for CrashVault."""

import json
import subprocess
import sys
import os
import tempfile
import shutil
from pathlib import Path
from typing import Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
import requests
from packaging import version

from .core import logger
from .rich_utils import get_console

console = get_console()


class AutoUpdater:
    """Handle automatic updates for CrashVault."""
    
    def __init__(self, check_interval_hours: int = 24):
        self.check_interval = check_interval_hours
        self.state_file = Path.home() / ".crashvault" / "update_state.json"
        self.state_file.parent.mkdir(exist_ok=True)
        
        # GitHub repository info
        self.repo_owner = "Thundered-Studios"
        self.repo_name = "crashvault"
        self.github_api = f"https://api.github.com/repos/{self.repo_owner}/{self.repo_name}"
        
    def load_state(self) -> Dict[str, Any]:
        """Load update state from file."""
        default_state = {
            "last_check": None,
            "last_version": None,
            "update_available": False,
            "update_url": None,
            "changelog": None,
            "dismissed_until": None
        }
        
        try:
            if self.state_file.exists():
                with open(self.state_file, 'r') as f:
                    state = json.load(f)
                    # Merge with defaults to ensure all keys exist
                    for key, value in default_state.items():
                        if key not in state:
                            state[key] = value
                    return state
        except Exception as e:
            logger.error(f"Error loading update state: {e}")
        
        return default_state
    
    def save_state(self, state: Dict[str, Any]):
        """Save update state to file."""
        try:
            with open(self.state_file, 'w') as f:
                json.dump(state, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving update state: {e}")
    
    def get_current_version(self) -> str:
        """Get current CrashVault version."""
        try:
            # Try to get version from package
            from . import __version__
            return __version__
        except (ImportError, AttributeError):
            # Fall back to setup.py or hardcoded version
            try:
                setup_path = Path(__file__).parent.parent / "setup.py"
                if setup_path.exists():
                    with open(setup_path, 'r') as f:
                        content = f.read()
                        # Look for version in setup.py
                        import re
                        match = re.search(r'version\s*=\s*["\']([^"\']+)["\']', content)
                        if match:
                            return match.group(1)
            except:
                pass
            
            return "0.0.0"  # Fallback
    
    def check_for_updates(self, force: bool = False) -> Tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
        """Check if updates are available.
        
        Returns:
            Tuple of (update_available, latest_version, release_info)
        """
        state = self.load_state()
        
        # Check if we should skip based on interval
        if not force and state.get("last_check"):
            try:
                last_check = datetime.fromisoformat(state["last_check"].replace("Z", "+00:00"))
                if datetime.now(timezone.utc) - last_check < timedelta(hours=self.check_interval):
                    return False, None, None
            except:
                pass
        
        try:
            # Get latest release from GitHub
            response = requests.get(
                f"{self.github_api}/releases/latest",
                headers={"Accept": "application/vnd.github.v3+json"},
                timeout=10
            )
            
            if response.status_code == 200:
                release = response.json()
                latest_version = release["tag_name"].lstrip("v")
                current_version = self.get_current_version()
                
                # Compare versions
                update_available = version.parse(latest_version) > version.parse(current_version)
                
                # Update state
                state["last_check"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
                state["last_version"] = latest_version
                state["update_available"] = update_available
                
                if update_available:
                    state["update_url"] = release["html_url"]
                    state["changelog"] = release.get("body", "")
                
                self.save_state(state)
                
                if update_available:
                    return True, latest_version, release
                
        except requests.RequestException as e:
            logger.error(f"Error checking for updates: {e}")
        except Exception as e:
            logger.error(f"Unexpected error checking updates: {e}")
        
        # Save check time even on error
        state["last_check"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        self.save(state)
        
        return False, None, None
    
    def perform_update(self, method: str = "pip") -> bool:
        """Perform the update.
        
        Args:
            method: Update method - "pip" or "manual"
            
        Returns:
            True if update was successful
        """
        state = self.load_state()
        
        if not state.get("update_available"):
            console.print("[warning]No update available[/warning]")
            return False
        
        console.print("[info]Starting update...[/info]")
        
        try:
            if method == "pip":
                # Update via pip
                console.print("[info]Updating via pip...[/info]")
                
                # Check if we're in a virtual environment
                in_venv = hasattr(sys, 'real_prefix') or (hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix)
                
                if in_venv:
                    pip_cmd = [sys.executable, "-m", "pip", "install", "--upgrade", "crashvault"]
                else:
                    pip_cmd = [sys.executable, "-m", "pip", "install", "--user", "--upgrade", "crashvault"]
                
                result = subprocess.run(
                    pip_cmd,
                    capture_output=True,
                    text=True,
                    timeout=300  # 5 minute timeout
                )
                
                if result.returncode == 0:
                    console.print("[success]✅ Update successful![/success]")
                    if result.stdout:
                        console.print(f"[info]{result.stdout}[/info]")
                    
                    # Clear update state
                    state["update_available"] = False
                    state["dismissed_until"] = None
                    self.save_state(state)
                    
                    return True
                else:
                    console.print("[error]❌ Update failed[/error]")
                    if result.stderr:
                        console.print(f"[error]{result.stderr}[/error]")
                    return False
            
            elif method == "manual":
                # Provide manual update instructions
                update_url = state.get("update_url")
                if update_url:
                    console.print("[info]Manual update required[/info]")
                    console.print(f"[info]Download from: {update_url}[/info]")
                    console.print("")
                    console.print("To update manually:")
                    console.print("1. Download the latest release")
                    console.print("2. Install with: pip install --upgrade crashvault-*.tar.gz")
                    console.print("3. Or extract and run: python setup.py install")
                    
                    # Mark as dismissed for 7 days
                    state["dismissed_until"] = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat().replace("+00:00", "Z")
                    self.save_state(state)
                    
                    return True
                else:
                    console.print("[error]No update URL available[/error]")
                    return False
            
            else:
                console.print(f"[error]Unknown update method: {method}[/error]")
                return False
                
        except subprocess.TimeoutExpired:
            console.print("[error]Update timed out after 5 minutes[/error]")
            return False
        except Exception as e:
            console.print(f"[error]Update error: {e}[/error]")
            return False
    
    def show_update_notification(self, force: bool = False) -> bool:
        """Show update notification if available.
        
        Returns:
            True if update is available and not dismissed
        """
        state = self.load_state()
        
        # Check if dismissed
        if state.get("dismissed_until"):
            try:
                dismissed_until = datetime.fromisoformat(state["dismissed_until"].replace("Z", "+00:00"))
                if datetime.now(timezone.utc) < dismissed_until:
                    return False
            except:
                pass
        
        # Check for updates
        update_available, latest_version, release_info = self.check_for_updates(force)
        
        if update_available and release_info:
            current_version = self.get_current_version()
            
            console.print("")
            console.print("="*60)
            console.print("[warning]⚠️  UPDATE AVAILABLE[/warning]")
            console.print("="*60)
            console.print(f"[info]Current version: {current_version}[/info]")
            console.print(f"[success]Latest version: {latest_version}[/success]")
            console.print("")
            
            # Show changelog preview
            changelog = release_info.get("body", "")
            if changelog:
                # Take first 5 lines of changelog
                lines = changelog.split('\n')[:5]
                console.print("[info]What's new:[/info]")
                for line in lines:
                    if line.strip():
                        console.print(f"  {line}")
                if len(changelog.split('\n')) > 5:
                    console.print("  ...")
            
            console.print("")
            console.print("[info]To update, run:[/info]")
            console.print("  crashvault update --perform")
            console.print("")
            console.print("Or visit:")
            console.print(f"  {release_info['html_url']}")
            console.print("="*60)
            console.print("")
            
            return True
        
        return False
    
    def dismiss_update(self, days: int = 7):
        """Dismiss update notification for specified days."""
        state = self.load_state()
        state["dismissed_until"] = (datetime.now(timezone.utc) + timedelta(days=days)).isoformat().replace("+00:00", "Z")
        self.save_state(state)
        console.print(f"[info]Update notifications dismissed for {days} days[/info]")
    
    def save(self, state: Dict[str, Any]):
        """Alias for save_state for backward compatibility."""
        self.save_state(state)