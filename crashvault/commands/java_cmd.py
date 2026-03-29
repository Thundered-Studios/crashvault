"""Java analysis command for CrashVault."""

import click
import os
from pathlib import Path
from typing import List, Optional

from ..analyzers.java_analyzer import JavaAnalyzer
from ..rich_utils import get_console

console = get_console()


@click.command(name="java")
@click.option("--analyze", "-a", type=click.Path(exists=True), help="Analyze Java file or directory")
@click.option("--parse-trace", "-t", type=click.Path(exists=True), help="Parse Java stack trace from file")
@click.option("--check-compile", "-c", type=click.Path(exists=True), help="Check if Java file compiles")
@click.option("--classpath", "-cp", help="Classpath for compilation check")
@click.option("--output", "-o", type=click.Path(), help="Output file for report")
@click.option("--recursive", "-r", is_flag=True, help="Recursively analyze directories")
def java_cmd(analyze, parse_trace, check_compile, classpath, output, recursive):
    """Java analysis tools for CrashVault.
    
    Provides tools for analyzing Java code, parsing stack traces,
    and checking compilation.
    
    Examples:
        crashvault java --analyze Main.java
        crashvault java --parse-trace stacktrace.txt
        crashvault java --check-compile Main.java --classpath lib/*.jar
        crashvault java --analyze src/ --recursive
    """
    analyzer = JavaAnalyzer()
    
    if analyze:
        # Analyze Java file or directory
        analyze_path = Path(analyze)
        
        if analyze_path.is_file() and analyze_path.suffix == '.java':
            console.print(f"[info]Analyzing Java file: {analyze_path}[/info]")
            result = analyzer.analyze_java_file(str(analyze_path))
            
            if output:
                report = analyzer.generate_java_report(result)
                with open(output, 'w') as f:
                    f.write(report)
                console.print(f"[success]Report saved to: {output}[/success]")
            else:
                console.print(analyzer.generate_java_report(result))
                
        elif analyze_path.is_dir():
            console.print(f"[info]Analyzing Java files in: {analyze_path}[/info]")
            
            # Find Java files
            java_files = []
            if recursive:
                for root, dirs, files in os.walk(analyze_path):
                    for file in files:
                        if file.endswith('.java'):
                            java_files.append(os.path.join(root, file))
            else:
                for file in os.listdir(analyze_path):
                    if file.endswith('.java'):
                        java_files.append(os.path.join(analyze_path, file))
            
            if not java_files:
                console.print("[warning]No Java files found[/warning]")
                return
            
            console.print(f"[info]Found {len(java_files)} Java file(s)[/info]")
            
            # Analyze each file
            all_results = []
            total_issues = 0
            
            for java_file in java_files:
                console.print(f"[info]  Analyzing: {java_file}[/info]")
                result = analyzer.analyze_java_file(java_file)
                all_results.append(result)
                total_issues += result.get("issue_count", 0)
            
            # Generate summary report
            summary = []
            summary.append("# Java Analysis Summary")
            summary.append(f"**Directory:** {analyze_path}")
            summary.append(f"**Files analyzed:** {len(java_files)}")
            summary.append(f"**Total issues found:** {total_issues}")
            summary.append("")
            
            # File-by-file summary
            summary.append("## File Summary")
            for result in all_results:
                file_name = os.path.basename(result["file"])
                issue_count = result.get("issue_count", 0)
                metrics = result.get("metrics", {})
                
                summary.append(f"### {file_name}")
                summary.append(f"- Issues: {issue_count}")
                if metrics:
                    summary.append(f"- Lines: {metrics.get('code_lines', 0)} code, {metrics.get('comment_lines', 0)} comments")
                    summary.append(f"- Methods: {metrics.get('method_count', 0)}, Classes: {metrics.get('class_count', 0)}")
                summary.append("")
            
            if output:
                with open(output, 'w') as f:
                    f.write('\n'.join(summary))
                console.print(f"[success]Summary saved to: {output}[/success]")
            else:
                console.print('\n'.join(summary))
                
        else:
            console.print(f"[error]Path is not a Java file or directory: {analyze}[/error]")
    
    elif parse_trace:
        # Parse Java stack trace
        console.print(f"[info]Parsing Java stack trace from: {parse_trace}[/info]")
        
        try:
            with open(parse_trace, 'r') as f:
                traceback = f.read()
            
            parsed = analyzer.parse_stack_trace(traceback)
            
            if not parsed:
                console.print("[warning]No stack trace found in file[/warning]")
                return
            
            # Display parsed trace
            console.print("[success]✓ Stack trace parsed successfully[/success]")
            console.print("")
            
            if parsed.get("exception"):
                console.print(f"[error]Exception: {parsed['exception']}[/error]")
            
            if parsed.get("message"):
                console.print(f"[error]Message: {parsed['message']}[/error]")
            
            if parsed.get("stack"):
                console.print("[info]Stack trace:[/info]")
                for i, frame in enumerate(parsed["stack"][:10], 1):  # Show first 10 frames
                    line_info = f":{frame['line']}" if frame.get('line') else ""
                    console.print(f"  {i}. {frame['class']}.{frame['method']}({frame['file']}{line_info})")
                
                if len(parsed["stack"]) > 10:
                    console.print(f"  ... and {len(parsed['stack']) - 10} more frames")
            
            if parsed.get("causes"):
                console.print("")
                console.print("[info]Causes:[/info]")
                for i, cause in enumerate(parsed["causes"][1:], 1):  # Skip first (root) cause
                    console.print(f"  {i}. {cause['exception']}: {cause['message']}")
            
        except Exception as e:
            console.print(f"[error]Error parsing stack trace: {e}[/error]")
    
    elif check_compile:
        # Check compilation
        console.print(f"[info]Checking compilation: {check_compile}[/info]")
        
        if not check_compile.endswith('.java'):
            console.print("[error]File must be a .java file[/error]")
            return
        
        result = analyzer.check_compilation(check_compile, classpath)
        
        if result.get("compiles"):
            console.print("[success]✅ Compilation successful[/success]")
        else:
            console.print("[error]❌ Compilation failed[/error]")
            if result.get("errors"):
                console.print("[error]Errors:[/error]")
                console.print(result["errors"])
    
    else:
        # Show help if no options provided
        console.print("[info]Java analysis tools for CrashVault[/info]")
        console.print("")
        console.print("Available options:")
        console.print("  --analyze, -a      Analyze Java file or directory")
        console.print("  --parse-trace, -t  Parse Java stack trace from file")
        console.print("  --check-compile, -c Check if Java file compiles")
        console.print("  --classpath, -cp   Classpath for compilation check")
        console.print("  --output, -o       Output file for report")
        console.print("  --recursive, -r    Recursively analyze directories")