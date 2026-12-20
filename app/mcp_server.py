import base64
import os

import httpx
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv()

mcp = FastMCP("github-pr-review-mcp")

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GITHUB_API_BASE = "https://api.github.com"


def _github_headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    return headers


@mcp.tool()
async def fetch_pr_diff(repo_full_name: str, pr_number: int) -> str:
    """Fetch changed files and their unified diff patches for a GitHub Pull Request."""
    url = f"{GITHUB_API_BASE}/repos/{repo_full_name}/pulls/{pr_number}/files"
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(url, headers=_github_headers())
        response.raise_for_status()
        files = response.json()

    diffs: list[str] = []
    for file_info in files:
        filename = file_info.get("filename", "")
        status = file_info.get("status", "")
        patch = file_info.get("patch", "")
        if patch:
            diffs.append(f"### File: {filename} ({status})\n```diff\n{patch}\n```")

    return "\n\n".join(diffs) if diffs else "No text diffs found in this PR."


@mcp.tool()
async def get_file_content(repo_full_name: str, file_path: str, ref: str = "main") -> str:
    """Fetch the full text content of a specific file from a GitHub repo at a given branch/commit SHA."""
    url = f"{GITHUB_API_BASE}/repos/{repo_full_name}/contents/{file_path}"
    params = {"ref": ref}
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(url, headers=_github_headers(), params=params)
        if response.status_code == 404:
            return f"File not found: {file_path} at ref {ref}"
        response.raise_for_status()
        data = response.json()

    if data.get("encoding") == "base64" and "content" in data:
        return base64.b64decode(data["content"]).decode("utf-8", errors="replace")

    return f"Unable to decode content for {file_path}."


@mcp.tool()
async def post_inline_comment(
    repo_full_name: str,
    pr_number: int,
    commit_id: str,
    file_path: str,
    line: int,
    body: str,
) -> str:
    """Post an inline review comment on a specific line of a Pull Request."""
    url = f"{GITHUB_API_BASE}/repos/{repo_full_name}/pulls/{pr_number}/comments"
    payload = {
        "body": body,
        "commit_id": commit_id,
        "path": file_path,
        "line": line,
        "side": "RIGHT",
    }
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(url, headers=_github_headers(), json=payload)
        if response.status_code >= 400:
            return f"Failed to post comment ({response.status_code}): {response.text}"
        data = response.json()

    return f"Comment posted successfully: {data.get('html_url', '')}"


if __name__ == "__main__":
    mcp.run()