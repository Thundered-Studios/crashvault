import click
import json
from rich.console import Group
from rich.text import Text
from ..core import load_issues, EVENTS_DIR
from ..rich_utils import (
    get_console,
    create_issue_panel,
    create_event_panel,
    create_stacktrace_panel,
    format_level,
    format_status,
    format_severity,
    get_level_style,
    print_error,
)

console = get_console()


@click.command()
@click.argument("issue_id", type=int)
@click.option("--events/--no-events", default=True, help="Show related events")
@click.option("--full", is_flag=True, help="Show full event details including stacktraces")
def show(issue_id, events, full):
    """Show detailed information about an issue."""
    issues = load_issues()
    issue = next((i for i in issues if i["id"] == issue_id), None)

    if not issue:
        print_error("Issue not found")
        return

    # Load events for this issue
    issue_events = []
    for f in EVENTS_DIR.glob("**/*.json"):
        try:
            ev = json.loads(f.read_text())
            if ev.get("issue_id") == issue_id:
                issue_events.append(ev)
        except (json.JSONDecodeError, KeyError):
            continue

    # Sort events by timestamp (newest first)
    issue_events.sort(key=lambda e: e.get("timestamp", ""), reverse=True)

    # Display issue panel
    panel = create_issue_panel(issue, issue_events if not full else None)
    console.print(panel)

    # Display events if requested
    if events and issue_events:
        console.print()

        if full:
            # Full event details with panels
            for ev in issue_events:
                console.print(create_event_panel(ev))

                # Show stacktrace in separate panel if available
                if ev.get("stacktrace"):
                    console.print(create_stacktrace_panel(ev["stacktrace"]))
                console.print()
        else:
            # Compact event list
            console.print(f"[subheader]Events ({len(issue_events)})[/subheader]")
            console.print()

            for ev in issue_events[:10]:  # Show first 10
                level = ev.get("level", "info")
                timestamp = ev.get("timestamp", "")[:19]  # Trim to datetime
                message = ev.get("message", "")[:80]
                tags = ev.get("tags", [])

                line = Text()
                line.append(f"  {timestamp} ", style="timestamp")
                line.append_text(format_level(level))
                line.append(f" {message}", style="secondary")
                if tags:
                    line.append(f" [{', '.join(tags[:3])}]", style="tag")

                console.print(line)

                # Show truncated stacktrace hint
                if ev.get("stacktrace"):
                    first_line = ev["stacktrace"].split("\n")[0][:60]
                    console.print(f"    [muted]{first_line}...[/muted]")

            if len(issue_events) > 10:
                console.print(f"\n  [muted]... and {len(issue_events) - 10} more events[/muted]")

    elif not issue_events:
        console.print("\n[muted]No events recorded for this issue[/muted]")
