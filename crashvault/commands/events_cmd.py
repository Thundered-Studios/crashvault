import click
from rich.text import Text
from ..core import load_events
from ..rich_utils import (
    get_console,
    create_events_table,
    format_level,
)

console = get_console()


@click.command(name="events")
@click.option("--issue", type=int, help="Only events for issue id")
@click.option("--level", type=click.Choice(["debug", "info", "warning", "error", "critical"], case_sensitive=False), help="Filter by level")
@click.option("--limit", type=int, default=50, show_default=True)
@click.option("--offset", type=int, default=0, show_default=True)
@click.option("--table/--compact", default=True, help="Use table or compact output")
def events_cmd(issue, level, limit, offset, table):
    """List events with optional pagination."""
    all_events = load_events()

    # Apply filters
    if issue is not None:
        all_events = [e for e in all_events if e.get("issue_id") == issue]
    if level:
        all_events = [e for e in all_events if e.get("level", "").lower() == level.lower()]

    # Sort by timestamp (newest first)
    all_events.sort(key=lambda e: e.get("timestamp", ""), reverse=True)

    # Paginate
    total = len(all_events)
    page = all_events[offset: offset + limit]

    if not page:
        console.print("[muted]No events found[/muted]")
        return

    if table:
        # Table output
        title = f"Events ({offset + 1}-{offset + len(page)} of {total})"
        tbl = create_events_table(title)

        for ev in page:
            ev_level = ev.get("level", "info")
            tags_str = ", ".join(ev.get("tags", [])[:3])
            if len(ev.get("tags", [])) > 3:
                tags_str += "..."

            tbl.add_row(
                ev.get("timestamp", "")[:19],
                format_level(ev_level),
                f"#{ev.get('issue_id', '?')}",
                ev.get("message", "")[:60],
                tags_str,
            )

        console.print(tbl)
    else:
        # Compact output
        for ev in page:
            line = Text()
            line.append(f"{ev.get('timestamp', '')[:19]} ", style="timestamp")
            line.append_text(format_level(ev.get("level", "info")))
            line.append(f" #{ev.get('issue_id', '?')} ", style="id")
            line.append(ev.get("message", ""), style="secondary")
            console.print(line)

        console.print(f"[muted]-- showing {len(page)} of {total} --[/muted]")

    # Show pagination hints
    if offset + limit < total:
        next_offset = offset + limit
        console.print(f"[muted]Next page: --offset {next_offset}[/muted]")
