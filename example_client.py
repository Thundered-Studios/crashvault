#!/usr/bin/env python3
"""Example of using CrashVault client library."""

import sys
import traceback
from crashvault.client import setup, log_error, catch_and_log, CrashVaultMonitor


# Setup global client
client = setup(app_name="example-app")


@catch_and_log(app_name="example-app")
def risky_function(x, y):
    """Function that might fail."""
    if y == 0:
        raise ValueError("Division by zero")
    return x / y


def main():
    """Example usage."""
    print("CrashVault Client Example")
    print("=" * 50)
    
    # Example 1: Manual error logging
    print("\n1. Manual error logging:")
    try:
        result = 10 / 0
    except Exception as e:
        log_error(
            message="Division by zero error",
            error_type=type(e).__name__,
            traceback=traceback.format_exc(),
            file=__file__,
            line=23,
            severity="high",
            metadata={"operation": "division", "numbers": [10, 0]}
        )
        print("  ✓ Error logged to CrashVault")
    
    # Example 2: Using decorator
    print("\n2. Using @catch_and_log decorator:")
    try:
        risky_function(10, 0)
    except ValueError:
        print("  ✓ Exception caught and logged by decorator")
    
    # Example 3: Using context manager
    print("\n3. Using CrashVaultMonitor context manager:")
    with CrashVaultMonitor(app_name="example-app", block_name="data_processing"):
        # This will be monitored for errors
        data = [1, 2, 3]
        print(f"  Processing data: {data}")
        # Uncomment to trigger error:
        # result = data[10]  # IndexError
    
    # Example 4: Direct client usage
    print("\n4. Direct client usage:")
    if client.log_error(
        message="Test informational message",
        error_type="Info",
        severity="low",
        metadata={"test": True, "example": 4}
    ):
        print("  ✓ Message sent successfully")
    else:
        print("  ✗ Failed to send message (server might not be running)")
    
    # Show stats
    print("\n" + "=" * 50)
    stats = client.get_stats()
    print(f"Statistics:")
    print(f"  Errors sent: {stats['errors_sent']}")
    print(f"  Errors failed: {stats['errors_failed']}")
    print(f"  Queue size: {stats['queue_size']}")
    
    print("\nTo see these errors:")
    print("1. Start CrashVault server: crashvault server")
    print("2. Run this example: python example_client.py")
    print("3. Check vault: crashvault list")


if __name__ == "__main__":
    main()