"""Java analyzer for CrashVault."""

import re
import os
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime

from ..core import logger


class JavaAnalyzer:
    """Analyze Java stack traces and errors."""
    
    def __init__(self):
        self.java_patterns = {
            "exception": r"^(?P<exception>\w+(?:\.\w+)*):\s*(?P<message>.*)$",
            "stack_trace": r"^\s+at\s+(?P<class>\S+)\.(?P<method>\S+)\((?P<file>[^:]+)(?::(?P<line>\d+))?\)$",
            "caused_by": r"^Caused by:\s+(?P<exception>\w+(?:\.\w+)*):\s*(?P<message>.*)$",
            "more": r"^\s*\.\.\.\s+\d+\s+more$",
        }
        
    def parse_stack_trace(self, traceback: str) -> Dict[str, Any]:
        """Parse a Java stack trace."""
        lines = traceback.strip().split('\n')
        if not lines:
            return {}
        
        result = {
            "exception": None,
            "message": None,
            "stack": [],
            "causes": []
        }
        
        current_cause = None
        
        for line in lines:
            line = line.rstrip()
            
            # Match exception line
            match = re.match(self.java_patterns["exception"], line)
            if match:
                if current_cause:
                    result["causes"].append(current_cause)
                current_cause = {
                    "exception": match.group("exception"),
                    "message": match.group("message"),
                    "stack": []
                }
                if not result["exception"]:
                    result["exception"] = current_cause["exception"]
                    result["message"] = current_cause["message"]
                continue
            
            # Match "Caused by:" line
            match = re.match(self.java_patterns["caused_by"], line)
            if match:
                if current_cause:
                    result["causes"].append(current_cause)
                current_cause = {
                    "exception": match.group("exception"),
                    "message": match.group("message"),
                    "stack": []
                }
                continue
            
            # Match stack trace line
            match = re.match(self.java_patterns["stack_trace"], line)
            if match and current_cause:
                stack_entry = {
                    "class": match.group("class"),
                    "method": match.group("method"),
                    "file": match.group("file"),
                    "line": int(match.group("line")) if match.group("line") else None
                }
                current_cause["stack"].append(stack_entry)
                continue
            
            # Match "more" line
            if re.match(self.java_patterns["more"], line):
                continue
        
        # Add the last cause
        if current_cause:
            result["causes"].append(current_cause)
        
        # Copy stack from first cause to root
        if result["causes"]:
            result["stack"] = result["causes"][0]["stack"]
        
        return result
    
    def analyze_java_file(self, file_path: str) -> Dict[str, Any]:
        """Analyze a Java source file for potential issues."""
        try:
            with open(file_path, 'r') as f:
                content = f.read()
            
            lines = content.split('\n')
            
            # Check for common Java issues
            issues = []
            
            # Check for null pointer risks
            for i, line in enumerate(lines, 1):
                if 'null' in line and not any(term in line for term in ['!= null', '== null', 'NullPointerException']):
                    # Check if it's a variable declaration or assignment
                    if re.search(r'\w+\s*=\s*null\s*;', line):
                        var_match = re.search(r'(\w+)\s*=\s*null', line)
                        if var_match:
                            var_name = var_match.group(1)
                            # Check if variable is used without null check
                            for j, other_line in enumerate(lines[i:], i+1):
                                if var_name in other_line and 'null' not in other_line:
                                    if not any(check in other_line for check in [f'{var_name} != null', f'{var_name} == null', f'Objects.requireNonNull({var_name})']):
                                        issues.append({
                                            "line": i,
                                            "type": "null_pointer_risk",
                                            "message": f"Variable '{var_name}' set to null but used without null check",
                                            "severity": "medium"
                                        })
                                    break
            
            # Check for resource leaks (try-without-close)
            in_try = False
            try_start = 0
            for i, line in enumerate(lines, 1):
                if 'try' in line and '{' in line and not line.strip().startswith('//'):
                    in_try = True
                    try_start = i
                elif in_try and '}' in line:
                    # Check if there's a finally block or close call
                    has_finally = False
                    for j in range(i, min(i+10, len(lines))):
                        if 'finally' in lines[j-1]:
                            has_finally = True
                            break
                    
                    if not has_finally:
                        # Check if resources are being created in try
                        for j in range(try_start, i):
                            if any(resource in lines[j-1] for resource in ['new FileInputStream', 'new BufferedReader', 'new Connection', 'new Statement']):
                                issues.append({
                                    "line": try_start,
                                    "type": "resource_leak",
                                    "message": "Resource created in try block without finally or try-with-resources",
                                    "severity": "high"
                                })
                                break
                    
                    in_try = False
            
            # Check for empty catch blocks
            for i, line in enumerate(lines, 1):
                if 'catch' in line and '(' in line and ')' in line:
                    # Find the matching brace
                    brace_count = 0
                    empty_catch = True
                    for j in range(i, len(lines)):
                        if '{' in lines[j-1]:
                            brace_count += 1
                        elif '}' in lines[j-1]:
                            brace_count -= 1
                            if brace_count == 0:
                                break
                        elif brace_count == 1 and lines[j-1].strip() and not lines[j-1].strip().startswith('//'):
                            empty_catch = False
                    
                    if empty_catch:
                        issues.append({
                            "line": i,
                            "type": "empty_catch",
                            "message": "Empty catch block - exceptions should be logged or handled",
                            "severity": "medium"
                        })
            
            # Calculate metrics
            total_lines = len(lines)
            code_lines = len([l for l in lines if l.strip() and not l.strip().startswith('//') and not l.strip().startswith('*') and not l.strip().startswith('/*')])
            comment_lines = len([l for l in lines if l.strip().startswith('//') or l.strip().startswith('*') or l.strip().startswith('/*')])
            
            # Count methods and classes
            method_count = len([l for l in lines if re.search(r'(public|private|protected|static|\s) +[\w<>\[\]]+\s+\w+\s*\([^)]*\)\s*(throws\s+[\w\s,]+)?\s*\{', l)])
            class_count = len([l for l in lines if re.search(r'class\s+\w+', l)])
            
            return {
                "file": file_path,
                "metrics": {
                    "total_lines": total_lines,
                    "code_lines": code_lines,
                    "comment_lines": comment_lines,
                    "comment_ratio": comment_lines / code_lines if code_lines > 0 else 0,
                    "method_count": method_count,
                    "class_count": class_count,
                    "methods_per_class": method_count / class_count if class_count > 0 else 0
                },
                "issues": issues,
                "issue_count": len(issues)
            }
            
        except Exception as e:
            logger.error(f"Error analyzing Java file {file_path}: {e}")
            return {
                "file": file_path,
                "error": str(e),
                "metrics": {},
                "issues": [],
                "issue_count": 0
            }
    
    def check_compilation(self, file_path: str, classpath: Optional[str] = None) -> Dict[str, Any]:
        """Check if a Java file compiles."""
        try:
            # Create temp directory for compilation
            import tempfile
            temp_dir = tempfile.mkdtemp()
            
            # Copy file to temp dir
            import shutil
            temp_file = os.path.join(temp_dir, os.path.basename(file_path))
            shutil.copy2(file_path, temp_file)
            
            # Try to compile
            cmd = ["javac", temp_file]
            if classpath:
                cmd.extend(["-cp", classpath])
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30
            )
            
            # Clean up
            shutil.rmtree(temp_dir, ignore_errors=True)
            
            return {
                "compiles": result.returncode == 0,
                "output": result.stdout,
                "errors": result.stderr,
                "returncode": result.returncode
            }
            
        except subprocess.TimeoutExpired:
            return {
                "compiles": False,
                "error": "Compilation timed out",
                "returncode": -1
            }
        except Exception as e:
            return {
                "compiles": False,
                "error": str(e),
                "returncode": -1
            }
    
    def suggest_fixes(self, issue: Dict[str, Any]) -> List[str]:
        """Suggest fixes for Java issues."""
        suggestions = []
        
        issue_type = issue.get("type")
        
        if issue_type == "null_pointer_risk":
            suggestions.append(f"Add null check before using variable")
            suggestions.append(f"Consider using Optional<Type> instead of null")
            suggestions.append(f"Use Objects.requireNonNull() for parameter validation")
        
        elif issue_type == "resource_leak":
            suggestions.append(f"Use try-with-resources: try (Resource r = new Resource()) {{ ... }}")
            suggestions.append(f"Add finally block to close resources")
            suggestions.append(f"Consider using AutoCloseable resources")
        
        elif issue_type == "empty_catch":
            suggestions.append(f"Add logging: logger.error(e.getMessage(), e)")
            suggestions.append(f"Rethrow as runtime exception if appropriate")
            suggestions.append(f"Handle the exception meaningfully")
        
        return suggestions
    
    def generate_java_report(self, analysis_results: Dict[str, Any]) -> str:
        """Generate a report from Java analysis."""
        report = []
        
        report.append("# Java Analysis Report")
        report.append(f"**File:** {analysis_results.get('file', 'Unknown')}")
        report.append(f"**Analyzed:** {datetime.now().isoformat()}")
        report.append("")
        
        # Metrics
        metrics = analysis_results.get("metrics", {})
        if metrics:
            report.append("## Metrics")
            report.append(f"- Total lines: {metrics.get('total_lines', 0)}")
            report.append(f"- Code lines: {metrics.get('code_lines', 0)}")
            report.append(f"- Comment lines: {metrics.get('comment_lines', 0)}")
            report.append(f"- Comment ratio: {metrics.get('comment_ratio', 0):.2%}")
            report.append(f"- Methods: {metrics.get('method_count', 0)}")
            report.append(f"- Classes: {metrics.get('class_count', 0)}")
            report.append(f"- Methods per class: {metrics.get('methods_per_class', 0):.2f}")
            report.append("")
        
        # Issues
        issues = analysis_results.get("issues", [])
        if issues:
            report.append("## Issues Found")
            for issue in issues:
                report.append(f"### Line {issue['line']}: {issue['type'].replace('_', ' ').title()}")
                report.append(f"**Severity:** {issue['severity']}")
                report.append(f"**Message:** {issue['message']}")
                
                # Suggested fixes
                fixes = self.suggest_fixes(issue)
                if fixes:
                    report.append("**Suggested fixes:**")
                    for fix in fixes:
                        report.append(f"- {fix}")
                
                report.append("")
        else:
            report.append("## Issues Found")
            report.append("No issues found! ✅")
            report.append("")
        
        # Compilation check (if performed)
        compilation = analysis_results.get("compilation", {})
        if compilation:
            report.append("## Compilation Check")
            if compilation.get("compiles"):
                report.append("✅ Compiles successfully")
            else:
                report.append("❌ Compilation failed")
                if compilation.get("errors"):
                    report.append("**Errors:**")
                    report.append("```")
                    report.append(compilation["errors"][:500])  # Truncate long errors
                    if len(compilation["errors"]) > 500:
                        report.append("... (truncated)")
                    report.append("```")
            report.append("")
        
        return '\n'.join(report)