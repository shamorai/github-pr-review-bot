import hashlib
import hmac
import json
import os
import re

from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Request

from app.agent import review_agent
from app.mcp_server import fetch_pr_diff, post_inline_comment
from app.static_analyzer import analyze_python_code

load_dotenv()

app = FastAPI(title="Autonomous GitHub PR Review Bot (+ MCP)")

GITHUB_WEBHOOK_SECRET = os.getenv("GITHUB_WEBHOOK_SECRET", "")


def verify_github_signature(payload: bytes, signature_header: str | None) -> bool:
    """Verify HMAC-SHA256 signature sent by GitHub in X-Hub-Signature-256."""
    if not GITHUB_WEBHOOK_SECRET or not signature_header:
        return False

    expected_signature = "sha256=" + hmac.new(
        GITHUB_WEBHOOK_SECRET.encode("utf-8"),
        payload,
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(expected_signature, signature_header)


def extract_added_python_snippets(pr_diff: str) -> list[tuple[str, str]]:
    """Extract added lines from .py files inside the unified diff for static analysis."""
    snippets: list[tuple[str, str]] = []
    sections = re.split(r"### File:\s+", pr_diff)

    for section in sections[1:]:
        lines = section.splitlines()
        header = lines[0]
        filename = header.split(" (")[0].strip()

        if not filename.endswith(".py"):
            continue

        added_lines = [
            line[1:]
            for line in lines[1:]
            if line.startswith("+") and not line.startswith("+++")
        ]
        if added_lines:
            snippets.append((filename, "\n".join(added_lines)))

    return snippets


async def process_pull_request(repo_full_name: str, pr_number: int, head_sha: str):
    """End-to-end PR review pipeline: MCP diff -> Ruff/Bandit -> LangGraph -> Inline comments."""
    print(f"[PR REVIEW STARTED] {repo_full_name} PR #{pr_number} (SHA: {head_sha[:7]})")

    try:
        # 1. Fetch PR diff via MCP tool
        pr_diff = await fetch_pr_diff(repo_full_name=repo_full_name, pr_number=pr_number)
        if pr_diff == "No text diffs found in this PR.":
            print(f"[PR REVIEW SKIPPED] No text diffs in PR #{pr_number}")
            return

        # 2. Run deterministic static analysis (Ruff + Bandit) on added Python code
        static_findings: list[dict] = []
        for filename, code in extract_added_python_snippets(pr_diff):
            result = analyze_python_code(code, filename=filename)
            for finding in result["findings"]:
                finding["file_path"] = filename
                static_findings.append(finding)

        # 3. Run LangGraph agent + Reflection filter (keeps only HIGH/CRITICAL)
        agent_result = review_agent.invoke(
            {
                "pr_diff": pr_diff,
                "static_findings": static_findings,
                "raw_comments": [],
                "final_comments": [],
            }
        )
        final_comments = agent_result.get("final_comments", [])
        print(
            f"[PR REVIEW DONE] {len(static_findings)} static findings | "
            f"{len(final_comments)} HIGH/CRITICAL comments to post."
        )

        # 4. Post inline comments on GitHub via MCP tool
        for comment in final_comments:
            body = f"**[{comment['severity']}] {comment['title']}**\n\n{comment['body']}"
            res = await post_inline_comment(
                repo_full_name=repo_full_name,
                pr_number=pr_number,
                commit_id=head_sha,
                file_path=comment["file_path"],
                line=comment["line"],
                body=body,
            )
            print(f"  -> {res}")

    except Exception as exc:
        print(f"[PR REVIEW ERROR] {repo_full_name} PR #{pr_number}: {exc}")


@app.get("/")
async def health_check():
    return {"status": "ok", "service": "github-pr-review-bot"}


@app.post("/webhook/github")
async def github_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_github_event: str | None = Header(default=None),
    x_hub_signature_256: str | None = Header(default=None),
):
    raw_body = await request.body()

    if not verify_github_signature(raw_body, x_hub_signature_256):
        raise HTTPException(status_code=401, detail="Invalid HMAC signature")

    if x_github_event == "ping":
        return {"status": "pong"}
    if x_github_event != "pull_request":
        return {"status": "ignored", "reason": f"event={x_github_event}"}

    payload = json.loads(raw_body)
    action = payload.get("action")

    if action not in {"opened", "synchronize", "reopened"}:
        return {"status": "ignored", "reason": f"action={action}"}

    repo_full_name = payload["repository"]["full_name"]
    pr_number = payload["pull_request"]["number"]
    head_sha = payload["pull_request"]["head"]["sha"]

    background_tasks.add_task(process_pull_request, repo_full_name, pr_number, head_sha)

    return {
        "status": "accepted",
        "repo": repo_full_name,
        "pr_number": pr_number,
        "action": action,
    }