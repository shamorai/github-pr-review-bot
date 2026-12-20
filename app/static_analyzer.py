import json
import subprocess
import tempfile
from pathlib import Path


def run_ruff(file_path: Path) -> list[dict]:
    """Run Ruff linter on a Python file and return structured findings."""
    result = subprocess.run(
        ["ruff", "check", "--output-format", "json", str(file_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    if not result.stdout.strip():
        return []
    try:
        raw_findings = json.loads(result.stdout)
        return [
            {
                "tool": "ruff",
                "code": item.get("code", ""),
                "message": item.get("message", ""),
                "line": item.get("location", {}).get("row", 0),
                "severity": "MEDIUM",
            }
            for item in raw_findings
        ]
    except json.JSONDecodeError:
        return []


def run_bandit(file_path: Path) -> list[dict]:
    """Run Bandit security scanner on a Python file and return structured findings."""
    result = subprocess.run(
        ["bandit", "-f", "json", "-q", str(file_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    if not result.stdout.strip():
        return []
    try:
        data = json.loads(result.stdout)
        return [
            {
                "tool": "bandit",
                "code": item.get("test_id", ""),
                "message": item.get("issue_text", ""),
                "line": item.get("line_number", 0),
                "severity": item.get("issue_severity", "MEDIUM").upper(),
            }
            for item in data.get("results", [])
        ]
    except json.JSONDecodeError:
        return []


def analyze_python_code(code: str, filename: str = "temp_pr_file.py") -> dict:
    """Write code snippet to a temp file and run both Ruff and Bandit."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_file = Path(tmpdir) / Path(filename).name
        tmp_file.write_text(code, encoding="utf-8")

        ruff_issues = run_ruff(tmp_file)
        bandit_issues = run_bandit(tmp_file)

    return {
        "filename": filename,
        "ruff_count": len(ruff_issues),
        "bandit_count": len(bandit_issues),
        "findings": ruff_issues + bandit_issues,
    }