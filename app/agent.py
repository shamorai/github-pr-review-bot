import os
from typing import Literal, TypedDict

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langgraph.graph import END, StateGraph
from pydantic import BaseModel, Field

load_dotenv()


class ReviewComment(BaseModel):
    file_path: str = Field(description="Path of the file in the PR")
    line: int = Field(description="Line number where the issue occurs")
    severity: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = Field(
        description="Severity of the bug or security issue"
    )
    title: str = Field(description="Short 4-7 word summary of the issue")
    body: str = Field(description="Clear explanation and suggested fix")


class ReviewReport(BaseModel):
    comments: list[ReviewComment] = Field(default_factory=list)


class AgentState(TypedDict):
    pr_diff: str
    static_findings: list[dict]
    raw_comments: list[dict]
    final_comments: list[dict]


def _get_llm() -> ChatGroq:
    return ChatGroq(
        model="openai/gpt-oss-20b",
        temperature=0,
        api_key=os.getenv("GROQ_API_KEY", ""),
    )


def review_node(state: AgentState) -> dict:
    """Analyze PR diff + static analyzer findings using Groq in JSON mode."""
    llm = _get_llm().with_structured_output(ReviewReport, method="json_mode")

    prompt = f"""You are a senior software security engineer reviewing a GitHub Pull Request.
Analyze the unified diff and the deterministic static analyzer (Ruff/Bandit) findings below.

Severity rubric (follow strictly):
- CRITICAL: Remote code execution (eval, exec, pickle.loads, os.system/subprocess shell=True), SQL injection, hardcoded secrets/API keys/passwords, disabled JWT signature verification.
- HIGH: Path traversal, insecure YAML load, SSL verify=False, weak hashing (MD5) for passwords, division by zero crashes, auth assert bypass, empty except pass hiding failures.
- MEDIUM: Mutable default args, debug mode enabled, bind all interfaces (0.0.0.0), insecure temp files.
- LOW: Style, naming, formatting, minor nitpicks.

Keep each `body` concise (1-3 plain-text sentences without nested triple-backtick code blocks) so JSON stays clean.

### Static Analyzer Findings:
{state['static_findings']}

### Pull Request Diff:
{state['pr_diff']}

Respond ONLY with valid JSON matching this exact schema:
{{
  "comments": [
    {{
      "file_path": "string",
      "line": 1,
      "severity": "LOW" | "MEDIUM" | "HIGH" | "CRITICAL",
      "title": "short 4-7 word summary",
      "body": "concise plain-text explanation and fix"
    }}
  ]
}}"""

    report: ReviewReport = llm.invoke(prompt)
    return {"raw_comments": [c.model_dump() for c in report.comments]}


def reflection_filter_node(state: AgentState) -> dict:
    """Drop nitpicks and low-severity issues; keep only HIGH and CRITICAL bugs."""
    filtered = [
        c for c in state.get("raw_comments", [])
        if c.get("severity") in {"HIGH", "CRITICAL"}
    ]
    return {"final_comments": filtered}


def build_review_graph():
    graph = StateGraph(AgentState)
    graph.add_node("review", review_node)
    graph.add_node("reflection_filter", reflection_filter_node)

    graph.set_entry_point("review")
    graph.add_edge("review", "reflection_filter")
    graph.add_edge("reflection_filter", END)

    return graph.compile()


review_agent = build_review_graph()