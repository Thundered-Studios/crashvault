"""Update command for CrashVault."""

import click
from typing import Optional

from ..update import AutoUpdater
from ..rich_utils import get_console

console = get_console()


@click.command(name="update")
@click.option("--check", "-c", is_flag=True, help="Check for updates")
@click.option("--perform", "-p", is_flag=True, help="Perform update")
@click.option("--force", "-f", is_flag=True, help="Force check (ignore interval)")
@click.option("--method", "-m", type=click.Choice(["pip", "manual"]), default="pip", help="Update method")
@click.option("--dismiss", "-d", type=int, help="Dismiss notifications for N days")
@click.option("--status", "-s", is_flag=True, help="Show update status")
def update_cmd(check, perform, force, method, dismiss, status):
    """Manage CrashVault updates.
    
    Check for and perform updates to CrashVault.
    
    Examples:
        crashvault update --check
        crashvault update --perform
        crashvault update --status
        crashvault update --dismiss 7
    """
    updater = AutoUpdater()
    
    if status:
        # Show current status
        state = updater.load_state()
        current_version = updater.get_current_version()
        
        console.print("[info]Update Status[/info]")
        console.print(f"  Current version: {current_version}")
        
        if state.get("last_version"):
            console.print(f"  Latest version: {state['last_version']}")
        
        if state.get("last_check"):
            console.print(f"  Last checked: {state['last_check']}")
        
        if state.get("update_available"):
            console.print("  [warning]⚠️  Update available![/warning]")
            if state.get("update_url"):
                console.print(f"  URL: {state['update_url']}")
        else:
            console.print("  [success]✅ Up to date[/success]")
        
        if state.get("dismissed_until"):
            console.print(f"  Notifications dismissed until: {state['dismissed_until']}")
        
        return
    
    if dismiss is not None:
        # Dismiss notifications
        updater.dismiss_update(dismiss)
        return
    
    if check or (not perform and not dismiss):
        # Check for updates
        update_available = updater.show_update_notification(force)
        
        if not update_available and not perform:
            if force:
                console.print("[success]✅ You have the latest version[/success]")
            else:
                console.print("[info]Run with --force to check immediately[/info]")
    
    if perform:
        # Perform update
        success = updater.perform_update(method)
        if success:
            # Show new version if update was successful
            new_version = updater.get_current_version()
            console.print(f"[success]CrashVault updated to version {new_version}[/success]")
            console.print("[info]Restart any running CrashVault instances[/info]")