import click
import json
from rich.text import Text
from ..core import EVENTS_DIR
from ..rich_utils import (
    get_console,
    create_events_table,
    format_level,
    get_level_style,
)

console = get_console()


@click.command()
@click.option("--level", type=click.Choice(["debug", "info", "warning", "error", "critical"], case_sensitive=False), help="Filter by level")
@click.option("--tag", "tags", multiple=True, help="Filter by tag(s)")
@click.option("--text", default="", help="Search text in message")
@click.option("--issue", type=int, help="Filter by issue ID")
@click.option("--limit", type=int, default=50, show_default=True, help="Maximum results to show")
@click.option("--table/--compact", default=False, help="Use table or compact output")
def search(level, tags, text, issue, limit, table):
    """Search events with optional filters."""
    level = level.lower() if level else None
    results = []

    for f in EVENTS_DIR.glob("**/*.json"):
        try:
            ev = json.loads(f.read_text())
        except (json.JSONDecodeError, IOError):
            continue

        # Apply filters
        if level and ev.get("level") != level:
            continue
        if tags:
            etags = set(ev.get("tags", []))
            if not set(tags).issubset(etags):
                continue
        if text and text.lower() not in ev.get("message", "").lower():
            continue
        if issue is not None and ev.get("issue_id") != issue:
            continue

        results.append(ev)

    # Sort by timestamp (newest first)
    results.sort(key=lambda e: e.get("timestamp", ""), reverse=True)

    # Apply limit
    total_count = len(results)
    results = results[:limit]

    if not results:
        console.print("[muted]No events matched your search[/muted]")
        console.print(f"[muted]-- 0 event(s) matched --[/muted]")
        return

    if table:
        # Table output
        tbl = create_events_table(f"Search Results ({total_count} matches)")

        for ev in results:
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
        for ev in results:
            ev_level = ev.get("level", "").upper()
            line = Text()
            line.append(f"{ev.get('timestamp', '')[:19]} ", style="timestamp")
            line.append_text(format_level(ev.get("level", "info")))
            line.append(f" #{ev.get('issue_id', '?')} ", style="id")
            line.append(ev.get("message", ""), style="secondary")
            console.print(line)

    console.print(f"[muted]-- {total_count} event(s) matched --[/muted]")
