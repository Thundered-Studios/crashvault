import click
from ..core import load_issues
from ..rich_utils import (
    get_console,
    create_issues_table,
    format_status,
    format_severity,
)

console = get_console()


@click.command(name="list")
@click.option("--status", type=click.Choice(["open", "resolved", "ignored"], case_sensitive=False), help="Filter by status")
@click.option("--severity", type=click.Choice(["low", "medium", "high", "critical"], case_sensitive=False), help="Filter by severity")
@click.option("--sort", type=click.Choice(["id", "title", "status", "created_at", "severity"], case_sensitive=False), default="id", show_default=True)
@click.option("--desc/--asc", default=False, show_default=True)
@click.option("--limit", type=int, default=None, help="Limit number of issues shown")
def list_cmd(status, severity, sort, desc, limit):
    """List all issues with optional filtering and sorting."""
    issues = load_issues()

    # Apply filters
    if status:
        issues = [i for i in issues if i.get("status", "").lower() == status.lower()]
    if severity:
        issues = [i for i in issues if i.get("severity", "").lower() == severity.lower()]

    # Sort issues
    def sort_key(issue):
        val = issue.get(sort, "")
        if sort == "id":
            return int(val) if val else 0
        return str(val).lower() if val else ""

    issues.sort(key=sort_key, reverse=bool(desc))

    # Apply limit
    if limit:
        issues = issues[:limit]

    if not issues:
        console.print("[muted]No issues found[/muted]")
        return

    # Create and populate table
    table = create_issues_table(f"Issues ({len(issues)})")

    for issue in issues:
        issue_id = str(issue.get("id", "?"))
        issue_status = issue.get("status", "open")
        issue_severity = issue.get("severity", "")
        title = issue.get("title", "Untitled")
        created = issue.get("created_at", "")[:10] if issue.get("created_at") else ""

        table.add_row(
            f"#{issue_id}",
            format_status(issue_status),
            format_severity(issue_severity) if issue_severity else "",
            title,
            created,
        )

    console.print(table)
