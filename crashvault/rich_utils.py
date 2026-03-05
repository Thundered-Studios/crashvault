"""Rich terminal styling utilities for CrashVault."""

from rich.console import Console
from rich.theme import Theme
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich.syntax import Syntax
from rich.tree import Tree
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich.box import ROUNDED, SIMPLE, MINIMAL, HEAVY
from rich.style import Style
from typing import Optional, List, Dict, Any

# Extended theme with comprehensive styling
_theme = Theme({
    # Status styles
    "success": "bold green",
    "warning": "bold yellow",
    "error": "bold red",
    "info": "bold blue",
    "debug": "dim cyan",

    # Semantic styles
    "highlight": "bold cyan",
    "muted": "dim",
    "primary": "bold white",
    "secondary": "dim white",

    # Severity levels
    "critical": "bold white on red",
    "high": "bold red",
    "medium": "bold yellow",
    "low": "green",

    # Log levels
    "level.debug": "dim cyan",
    "level.info": "blue",
    "level.warning": "yellow",
    "level.error": "red",
    "level.critical": "bold white on red",

    # Issue status
    "status.open": "bold yellow",
    "status.resolved": "bold green",
    "status.ignored": "dim",

    # UI elements
    "header": "bold magenta",
    "subheader": "bold cyan",
    "label": "bold",
    "value": "white",
    "timestamp": "cyan",
    "tag": "italic magenta",
    "id": "bold cyan",
    "count": "bold white",
    "bar.complete": "green",
    "bar.finished": "bright_green",
})

_console = Console(theme=_theme)


def get_console() -> Console:
    """Get the shared console instance."""
    return _console


# =============================================================================
# Level & Status Styling
# =============================================================================

LEVEL_STYLES = {
    "debug": ("level.debug", "bug"),
    "info": ("level.info", "info"),
    "warning": ("level.warning", "warning"),
    "error": ("level.error", "x"),
    "critical": ("level.critical", "fire"),
}

LEVEL_ICONS = {
    "debug": "[DBG]",
    "info": "[INF]",
    "warning": "[WRN]",
    "error": "[ERR]",
    "critical": "[CRT]",
}

STATUS_STYLES = {
    "open": "status.open",
    "resolved": "status.resolved",
    "ignored": "status.ignored",
}

STATUS_ICONS = {
    "open": "[ ]",
    "resolved": "[x]",
    "ignored": "[-]",
}

SEVERITY_STYLES = {
    "critical": "critical",
    "high": "high",
    "medium": "medium",
    "low": "low",
}

SEVERITY_ICONS = {
    "critical": "[!!]",
    "high": "[! ]",
    "medium": "[* ]",
    "low": "[  ]",
}


def get_level_style(level: str) -> str:
    """Get Rich style name for a log level."""
    return LEVEL_STYLES.get(level.lower(), ("level.info", ""))[0]


def get_level_icon(level: str) -> str:
    """Get icon for a log level."""
    return LEVEL_ICONS.get(level.lower(), "[???]")


def get_status_style(status: str) -> str:
    """Get Rich style name for an issue status."""
    return STATUS_STYLES.get(status.lower(), "primary")


def get_status_icon(status: str) -> str:
    """Get icon for an issue status."""
    return STATUS_ICONS.get(status.lower(), "[?]")


def get_severity_style(severity: str) -> str:
    """Get Rich style name for a severity level."""
    return SEVERITY_STYLES.get(severity.lower(), "secondary")


def get_severity_icon(severity: str) -> str:
    """Get icon for a severity level."""
    return SEVERITY_ICONS.get(severity.lower(), "[?]")


def format_level(level: str, with_icon: bool = True) -> Text:
    """Format a log level with style and optional icon."""
    style = get_level_style(level)
    icon = get_level_icon(level) + " " if with_icon else ""
    return Text(f"{icon}{level.upper()}", style=style)


def format_status(status: str, with_icon: bool = True) -> Text:
    """Format an issue status with style and optional icon."""
    style = get_status_style(status)
    icon = get_status_icon(status) + " " if with_icon else ""
    return Text(f"{icon}{status}", style=style)


def format_severity(severity: str, with_icon: bool = True) -> Text:
    """Format a severity level with style and optional icon."""
    if not severity:
        return Text("")
    style = get_severity_style(severity)
    icon = get_severity_icon(severity) + " " if with_icon else ""
    return Text(f"{icon}{severity}", style=style)


# =============================================================================
# Table Helpers
# =============================================================================

def create_issues_table(title: Optional[str] = None) -> Table:
    """Create a styled table for displaying issues."""
    table = Table(
        title=title,
        box=ROUNDED,
        show_header=True,
        header_style="header",
        border_style="dim",
        title_style="header",
        expand=False,
        padding=(0, 1),
    )
    table.add_column("ID", style="id", justify="right", width=6)
    table.add_column("Status", justify="center", width=12)
    table.add_column("Severity", justify="center", width=10)
    table.add_column("Title", style="primary", no_wrap=False)
    table.add_column("Created", style="timestamp", width=12)
    return table


def create_events_table(title: Optional[str] = None) -> Table:
    """Create a styled table for displaying events."""
    table = Table(
        title=title,
        box=ROUNDED,
        show_header=True,
        header_style="header",
        border_style="dim",
        title_style="header",
        expand=True,
        padding=(0, 1),
    )
    table.add_column("Timestamp", style="timestamp", width=20)
    table.add_column("Level", justify="center", width=10)
    table.add_column("Issue", style="id", justify="right", width=6)
    table.add_column("Message", style="primary", no_wrap=False, ratio=2)
    table.add_column("Tags", style="tag", width=15)
    return table


def create_stats_table(title: str) -> Table:
    """Create a styled table for statistics."""
    table = Table(
        title=title,
        box=ROUNDED,
        show_header=True,
        header_style="header",
        border_style="dim",
        title_style="subheader",
        expand=False,
        padding=(0, 1),
    )
    return table


def create_simple_table() -> Table:
    """Create a minimal table without borders."""
    return Table(box=None, show_header=False, padding=(0, 2))


# =============================================================================
# Panel Helpers
# =============================================================================

def create_issue_panel(issue: Dict[str, Any], events: List[Dict[str, Any]] = None) -> Panel:
    """Create a styled panel for displaying an issue with its events."""
    status = issue.get("status", "open")
    severity = issue.get("severity", "")

    # Build header
    header = Text()
    header.append(f"Issue #{issue['id']}", style="id")
    header.append(" | ")
    header.append_text(format_status(status))
    if severity:
        header.append(" | ")
        header.append_text(format_severity(severity))

    # Build content
    content = Text()
    content.append(issue.get("title", "Untitled"), style="bold white")
    content.append("\n")

    if issue.get("fingerprint"):
        content.append(f"\nFingerprint: ", style="label")
        content.append(issue["fingerprint"], style="muted")

    if issue.get("created_at"):
        content.append(f"\nCreated: ", style="label")
        content.append(issue["created_at"], style="timestamp")

    if issue.get("resolved_at"):
        content.append(f"\nResolved: ", style="label")
        content.append(issue["resolved_at"], style="timestamp")

    # Add events if provided
    if events:
        content.append(f"\n\nEvents ({len(events)}):", style="subheader")
        for ev in events[:5]:  # Show first 5 events
            level = ev.get("level", "info")
            content.append("\n  ")
            content.append(f"[{level.upper()}]", style=get_level_style(level))
            content.append(f" {ev.get('message', '')[:60]}", style="secondary")
        if len(events) > 5:
            content.append(f"\n  ... and {len(events) - 5} more", style="muted")

    return Panel(
        content,
        title=header,
        border_style="cyan",
        box=ROUNDED,
        padding=(1, 2),
    )


def create_event_panel(event: Dict[str, Any]) -> Panel:
    """Create a styled panel for displaying a single event."""
    level = event.get("level", "info")

    # Build header
    header = Text()
    header.append_text(format_level(level))
    header.append(f" | Issue #{event.get('issue_id', '?')}", style="id")

    # Build content
    content = Text()
    content.append(event.get("message", ""), style="bold white")

    if event.get("timestamp"):
        content.append(f"\n\nTimestamp: ", style="label")
        content.append(event["timestamp"], style="timestamp")

    if event.get("host"):
        content.append(f"\nHost: ", style="label")
        content.append(event["host"], style="secondary")

    if event.get("tags"):
        content.append(f"\nTags: ", style="label")
        content.append(", ".join(event["tags"]), style="tag")

    if event.get("context"):
        content.append(f"\nContext: ", style="label")
        for k, v in event["context"].items():
            content.append(f"\n  {k}: ", style="muted")
            content.append(str(v), style="secondary")

    return Panel(
        content,
        title=header,
        border_style=get_level_style(level),
        box=ROUNDED,
        padding=(1, 2),
    )


# =============================================================================
# Syntax Highlighting
# =============================================================================

def format_stacktrace(stacktrace: str, language: str = "python") -> Syntax:
    """Format a stacktrace with syntax highlighting."""
    return Syntax(
        stacktrace,
        language,
        theme="monokai",
        line_numbers=False,
        word_wrap=True,
        background_color="default",
    )


def create_stacktrace_panel(stacktrace: str, title: str = "Stacktrace") -> Panel:
    """Create a panel containing a syntax-highlighted stacktrace."""
    syntax = format_stacktrace(stacktrace)
    return Panel(
        syntax,
        title=title,
        title_align="left",
        border_style="red",
        box=ROUNDED,
        padding=(0, 1),
    )


# =============================================================================
# Progress Helpers
# =============================================================================

def create_progress() -> Progress:
    """Create a styled progress bar."""
    return Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(bar_width=40),
        TaskProgressColumn(),
        console=_console,
    )


def create_spinner_progress(description: str = "Processing...") -> Progress:
    """Create a simple spinner progress indicator."""
    return Progress(
        SpinnerColumn(),
        TextColumn(f"[progress.description]{description}"),
        console=_console,
        transient=True,
    )


# =============================================================================
# Tree Helpers
# =============================================================================

def create_issue_tree(issues: List[Dict[str, Any]], events_by_issue: Dict[int, List[Dict[str, Any]]] = None) -> Tree:
    """Create a tree view of issues and their events."""
    tree = Tree("[header]CrashVault Issues[/header]")

    for issue in issues:
        status = issue.get("status", "open")
        severity = issue.get("severity", "")

        # Build issue label
        label = Text()
        label.append(get_status_icon(status) + " ")
        label.append(f"#{issue['id']} ", style="id")
        label.append(issue.get("title", "Untitled")[:50], style="primary")
        if severity:
            label.append(f" [{severity}]", style=get_severity_style(severity))

        issue_branch = tree.add(label)

        # Add events if provided
        if events_by_issue and issue["id"] in events_by_issue:
            events = events_by_issue[issue["id"]]
            for ev in events[:3]:
                level = ev.get("level", "info")
                ev_label = Text()
                ev_label.append(get_level_icon(level) + " ")
                ev_label.append(ev.get("message", "")[:40], style="secondary")
                issue_branch.add(ev_label)
            if len(events) > 3:
                issue_branch.add(Text(f"... +{len(events) - 3} more", style="muted"))

    return tree


# =============================================================================
# Bar Chart Helpers
# =============================================================================

def create_bar(value: int, max_value: int, width: int = 20, style: str = "bar.complete") -> Text:
    """Create a simple text-based bar chart."""
    if max_value == 0:
        filled = 0
    else:
        filled = int((value / max_value) * width)

    bar = Text()
    bar.append("#" * filled, style=style)
    bar.append("." * (width - filled), style="dim")
    bar.append(f" {value}", style="count")
    return bar


def print_bar_chart(data: Dict[str, int], title: str = "", style_func=None) -> None:
    """Print a horizontal bar chart."""
    if not data:
        return

    max_value = max(data.values()) if data.values() else 1
    max_label_len = max(len(k) for k in data.keys()) if data else 0

    if title:
        _console.print(f"\n[subheader]{title}[/subheader]")

    for label, value in data.items():
        style = style_func(label) if style_func else "bar.complete"
        bar = create_bar(value, max_value, width=25, style=style)
        _console.print(f"  {label:<{max_label_len}} ", end="")
        _console.print(bar)


# =============================================================================
# Message Helpers
# =============================================================================

def print_success(message: str) -> None:
    """Print a success message."""
    _console.print(f"[success][OK] {message}[/success]")


def print_error(message: str) -> None:
    """Print an error message."""
    _console.print(f"[error][ERR] {message}[/error]")


def print_warning(message: str) -> None:
    """Print a warning message."""
    _console.print(f"[warning][WRN] {message}[/warning]")


def print_info(message: str) -> None:
    """Print an info message."""
    _console.print(f"[info][INF] {message}[/info]")


def print_header(message: str) -> None:
    """Print a header message."""
    _console.print(f"\n[header]{message}[/header]")
    _console.print("[dim]" + "-" * len(message) + "[/dim]")
