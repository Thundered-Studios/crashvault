import click
import json
from collections import Counter
from datetime import datetime, timedelta, timezone
from rich.table import Table
from rich.panel import Panel
from rich.columns import Columns
from rich.text import Text
from ..core import load_issues, load_events, EVENTS_DIR
from ..rich_utils import (
    get_console,
    create_stats_table,
    create_bar,
    print_bar_chart,
    print_header,
    get_status_style,
    get_level_style,
    get_severity_style,
    STATUS_ICONS,
    LEVEL_ICONS,
    SEVERITY_ICONS,
)

console = get_console()


@click.command()
def stats():
    """Show comprehensive statistics about issues and events."""
    issues = load_issues()
    events = load_events()

    # Calculate issue stats
    status_counts = Counter(i.get("status", "open") for i in issues)
    severity_counts = Counter(i.get("severity", "") for i in issues if i.get("severity"))

    # Calculate event stats
    level_counts = Counter(e.get("level", "unknown") for e in events)

    # Calculate time-based stats
    now = datetime.now(timezone.utc)
    today = now.date()
    week_ago = today - timedelta(days=7)

    events_today = sum(1 for e in events if e.get("timestamp", "")[:10] == str(today))
    events_week = sum(1 for e in events if e.get("timestamp", "")[:10] >= str(week_ago))

    # Top tags
    all_tags = []
    for e in events:
        all_tags.extend(e.get("tags", []))
    top_tags = Counter(all_tags).most_common(5)

    # Build summary panel
    summary = Text()
    summary.append(f"Total Issues: ", style="label")
    summary.append(f"{len(issues)}\n", style="count")
    summary.append(f"Total Events: ", style="label")
    summary.append(f"{len(events)}\n", style="count")
    summary.append(f"Events Today: ", style="label")
    summary.append(f"{events_today}\n", style="count")
    summary.append(f"Events This Week: ", style="label")
    summary.append(f"{events_week}", style="count")

    summary_panel = Panel(
        summary,
        title="[header]CrashVault Statistics[/header]",
        border_style="cyan",
        padding=(1, 2),
    )
    console.print(summary_panel)
    console.print()

    # Issues by Status
    print_header("Issues by status:")
    if status_counts:
        print_bar_chart(
            dict(status_counts.most_common()),
            style_func=get_status_style
        )
    else:
        console.print("  [muted]No issues[/muted]")

    # Issues by Severity
    if severity_counts:
        print_header("Issues by severity:")
        # Order by severity level
        ordered_severity = {}
        for sev in ["critical", "high", "medium", "low"]:
            if sev in severity_counts:
                ordered_severity[sev] = severity_counts[sev]
        print_bar_chart(ordered_severity, style_func=get_severity_style)

    # Events by Level
    print_header("Events by level:")
    if level_counts:
        # Order by severity
        ordered_levels = {}
        for lvl in ["critical", "error", "warning", "info", "debug"]:
            if lvl in level_counts:
                ordered_levels[lvl] = level_counts[lvl]
        # Add any remaining
        for lvl, count in level_counts.items():
            if lvl not in ordered_levels:
                ordered_levels[lvl] = count
        print_bar_chart(ordered_levels, style_func=get_level_style)
    else:
        console.print("  [muted]No events[/muted]")

    # Top Tags
    if top_tags:
        print_header("Top tags:")
        tag_data = {tag: count for tag, count in top_tags}
        print_bar_chart(tag_data, style_func=lambda _: "tag")

    # Recent activity table
    recent_events = sorted(events, key=lambda e: e.get("timestamp", ""), reverse=True)[:5]
    if recent_events:
        console.print()
        table = Table(
            title="Recent Events",
            box=None,
            show_header=True,
            header_style="subheader",
            padding=(0, 1),
        )
        table.add_column("Time", style="timestamp", width=20)
        table.add_column("Level", width=10)
        table.add_column("Message", style="secondary")

        for ev in recent_events:
            level = ev.get("level", "info")
            level_text = Text()
            level_text.append(LEVEL_ICONS.get(level, "[???]") + " ")
            level_text.append(level.upper(), style=get_level_style(level))

            table.add_row(
                ev.get("timestamp", "")[:19],
                level_text,
                ev.get("message", "")[:50],
            )

        console.print(table)

    console.print()
