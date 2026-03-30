"""Code review command for CrashVault."""

import click
import subprocess
import os
import tempfile
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone

from ..core import load_issues, save_issues
from ..rich_utils import get_console

console = get_console()


def get_git_diff(file_path: str, base_ref: str = "HEAD") -> Optional[str]:
    """Get git diff for a file."""
    try:
        result = subprocess.run(
            ["git", "diff", base_ref, "--", file_path],
            capture_output=True,
            text=True,
            cwd=os.path.dirname(file_path) if os.path.isfile(file_path) else file_path
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout
    except (subprocess.SubprocessError, FileNotFoundError):
        pass
    return None


def analyze_code_complexity(file_path: str) -> Dict[str, Any]:
    """Analyze code complexity metrics."""
    # This is a simplified implementation
    # In a real implementation, you might use tools like radon, lizard, or pylint
    try:
        with open(file_path, 'r') as f:
            content = f.read()
        
        lines = content.split('\n')
        total_lines = len(lines)
        code_lines = len([l for l in lines if l.strip() and not l.strip().startswith('#')])
        comment_lines = len([l for l in lines if l.strip().startswith('#')])
        
        # Simple complexity heuristics
        complexity_indicators = 0
        for line in lines:
            if any(keyword in line for keyword in ['if ', 'for ', 'while ', 'def ', 'class ', 'try:', 'except ', 'with ']):
                complexity_indicators += 1
        
        return {
            "total_lines": total_lines,
            "code_lines": code_lines,
            "comment_lines": comment_lines,
            "comment_ratio": comment_lines / code_lines if code_lines > 0 else 0,
            "complexity_indicators": complexity_indicators,
            "avg_complexity": complexity_indicators / code_lines if code_lines > 0 else 0
        }
    except Exception:
        return {}


def check_security_issues(file_path: str) -> List[str]:
    """Check for common security issues."""
    security_warnings = []
    
    try:
        with open(file_path, 'r') as f:
            content = f.read().lower()
        
        # Simple security checks (would be more comprehensive in real implementation)
        security_patterns = {
            "eval(": "Use of eval() can lead to code injection",
            "exec(": "Use of exec() can lead to code injection",
            "pickle.loads": "Unpickling untrusted data can lead to arbitrary code execution",
            "subprocess.call": "Shell injection risk - use subprocess.run with list args",
            "os.system": "Shell injection risk",
            "input()": "Untrusted input - validate and sanitize",
            "sql": "Potential SQL injection - use parameterized queries",
        }
        
        for pattern, warning in security_patterns.items():
            if pattern in content:
                security_warnings.append(warning)
        
        # Check for hardcoded secrets
        if any(secret in content for secret in ["password", "secret", "token", "key", "api_key"]):
            security_warnings.append("Potential hardcoded secret detected")
            
    except Exception:
        pass
    
    return security_warnings


def generate_review_summary(issue: Dict[str, Any], diff: Optional[str], 
                           complexity: Dict[str, Any], security_warnings: List[str]) -> str:
    """Generate a code review summary."""
    summary_parts = []
    
    # Basic info
    summary_parts.append(f"## Code Review for Issue #{issue.get('id', 'N/A')}")
    summary_parts.append(f"**File:** {issue.get('file', 'Unknown')}")
    summary_parts.append(f"**Line:** {issue.get('line', 'Unknown')}")
    summary_parts.append(f"**Error:** {issue.get('error', {}).get('message', 'Unknown')}")
    summary_parts.append("")
    
    # Complexity analysis
    if complexity:
        summary_parts.append("### Complexity Analysis")
        summary_parts.append(f"- Total lines: {complexity.get('total_lines', 0)}")
        summary_parts.append(f"- Code lines: {complexity.get('code_lines', 0)}")
        summary_parts.append(f"- Comment lines: {complexity.get('comment_lines', 0)}")
        summary_parts.append(f"- Comment ratio: {complexity.get('comment_ratio', 0):.2%}")
        summary_parts.append(f"- Complexity indicators: {complexity.get('complexity_indicators', 0)}")
        summary_parts.append(f"- Average complexity: {complexity.get('avg_complexity', 0):.2f}")
        summary_parts.append("")
    
    # Security issues
    if security_warnings:
        summary_parts.append("### Security Issues")
        for warning in security_warnings:
            summary_parts.append(f"- ⚠️ {warning}")
        summary_parts.append("")
    
    # Git diff
    if diff:
        summary_parts.append("### Recent Changes")
        summary_parts.append("```diff")
        # Show first 20 lines of diff
        diff_lines = diff.split('\n')
        summary_parts.append('\n'.join(diff_lines[:20]))
        if len(diff_lines) > 20:
            summary_parts.append("... (truncated)")
        summary_parts.append("```")
        summary_parts.append("")
    
    # Recommendations
    summary_parts.append("### Recommendations")
    
    # Based on complexity
    if complexity.get('avg_complexity', 0) > 0.3:
        summary_parts.append("- Consider refactoring to reduce complexity")
    
    if complexity.get('comment_ratio', 0) < 0.1:
        summary_parts.append("- Add more comments for maintainability")
    
    # Based on security
    if security_warnings:
        summary_parts.append("- Address security issues before deployment")
    
    # General recommendations
    summary_parts.append("- Write unit tests for this code path")
    summary_parts.append("- Consider adding error handling for edge cases")
    
    return '\n'.join(summary_parts)


@click.command(name="review")
@click.option("--output", "-o", type=click.Path(), help="Output file for review report")
@click.option("--diff-base", default="HEAD", help="Git base reference for diff (default: HEAD)")
@click.option("--no-security", is_flag=True, help="Skip security analysis")
@click.option("--no-complexity", is_flag=True, help="Skip complexity analysis")
@click.argument("issue_id", type=int)
def review_cmd(output, diff_base, no_security, no_complexity, issue_id):
    """Perform code review for a specific issue.
    
    Analyzes the code related to an issue, including:
    - Recent changes (git diff)
    - Code complexity metrics
    - Security issues
    - Recommendations for improvement
    
    Examples:
        crashvault review 42
        crashvault review --output review.md 42
        crashvault review --diff-base main 42
    """
    # Load issues
    issues = load_issues()
    issue = next((i for i in issues if i["id"] == issue_id), None)
    
    if not issue:
        console.print(f"[error]Issue #{issue_id} not found[/error]")
        raise click.Abort()
    
    # Get file path from issue
    file_path = issue.get("file")
    if not file_path or not os.path.exists(file_path):
        console.print(f"[error]File not found: {file_path}[/error]")
        raise click.Abort()
    
    console.print(f"[info]Reviewing Issue #{issue_id}: {file_path}[/info]")
    
    # Get git diff
    diff = get_git_diff(file_path, diff_base)
    if diff:
        console.print("[success]✓[/success] Retrieved git diff")
    else:
        console.print("[warning]No git diff available[/warning]")
    
    # Analyze complexity
    complexity = {}
    if not no_complexity:
        complexity = analyze_code_complexity(file_path)
        if complexity:
            console.print("[success]✓[/success] Complexity analysis complete")
    
    # Check security
    security_warnings = []
    if not no_security:
        security_warnings = check_security_issues(file_path)
        if security_warnings:
            console.print(f"[warning]Found {len(security_warnings)} security issue(s)[/warning]")
        else:
            console.print("[success]✓[/success] No security issues found")
    
    # Generate review
    review = generate_review_summary(issue, diff, complexity, security_warnings)
    
    # Output results
    if output:
        with open(output, 'w') as f:
            f.write(review)
        console.print(f"[success]Review saved to: {output}[/success]")
    else:
        console.print("\n" + "="*60)
        console.print(review)
        console.print("="*60)
    
    # Update issue with review metadata
    if "metadata" not in issue:
        issue["metadata"] = {}
    
    issue["metadata"]["last_reviewed"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    issue["metadata"]["review_complexity"] = complexity
    issue["metadata"]["review_security_issues"] = len(security_warnings)
    
    save_issues(issues)
    console.print(f"[success]Issue #{issue_id} marked as reviewed[/success]")