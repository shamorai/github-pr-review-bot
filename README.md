# Autonomous GitHub PR Review Bot

An end-to-end, event-driven **Agentic AI Code Review Bot** that listens to GitHub Pull Request webhooks, analyzes changed code diffs in real time using **FastAPI** and the **Groq API**, and posts actionable inline **HIGH / CRITICAL** review comments directly on the PR diff.

---

## Overview

The **Autonomous GitHub PR Review Bot** automates first-pass security and bug reviews on Pull Requests without human intervention.

Whenever a PR is opened or updated on GitHub, a webhook triggers the FastAPI backend via a secure tunnel (`ngrok`). The service acknowledges the webhook immediately (`200 OK`), fetches the PR diff via the GitHub REST API, analyzes the changes for critical vulnerabilities (such as SQL injection and unsafe `eval()` usage) using the **Groq API**, and posts targeted inline comments directly on the affected lines (`201 Created`).

---

## Key Features

### Automated PR Review & LLM Analysis
- **Real-Time Webhook Integration:** Listens for `pull_request` events (`opened`, `reopened`, `synchronize`) from GitHub with instant `200 OK` acknowledgment.
- **Groq-Powered Code Intelligence:** Sends PR diffs to the Groq API (`/openai/v1/chat/completions`) to catch security flaws and high-severity bugs.
- **Inline GitHub Comments:** Automatically maps findings to the exact diff line and posts `[CRITICAL]` / `[HIGH]` inline review comments via the GitHub REST API.

### Fast & Secure Architecture
- **Async FastAPI Backend:** High-throughput webhook listener powered by FastAPI and Uvicorn.
- **End-to-End Execution in ~4 Seconds:** Completes webhook receipt, diff retrieval, LLM inference, and comment posting in seconds.
- **Secret Hygiene:** Manages API keys and webhook secrets via `.env`, safely excluded from version control using `.gitignore`.

---

## Architecture & Execution Flow

1. **Developer Opens / Updates PR** on GitHub.
2. **ngrok Secure HTTPS Tunnel** forwards `POST /webhook/github` to the local server.
3. **FastAPI Webhook Server (Uvicorn)** verifies the webhook, returns `200 OK`, and triggers the background review task.
4. **PR Diff & LLM Pipeline** fetches changed files (`GET /pulls/{id}/files`), analyzes diffs via Groq (`POST /openai/v1/chat/completions`), and filters `HIGH / CRITICAL` findings.
5. **Inline Comment Posted on GitHub PR** (`HTTP 201 Created`), e.g., `[CRITICAL] Remove eval and use parameterized query`.

---

## Project Structure

- `app/main.py` — FastAPI webhook server & PR review pipeline
- `demo_bug.py` — Sample buggy file (SQL injection & `eval()`) used for live PR testing
- `pr_review_demo.png` — Screenshot of the live bot inline PR review comment
- `requirements.txt` — Project dependencies
- `.env` — Local environment secrets (ignored by Git)
- `.gitignore` — Excludes `.env`, `.venv/`, and `__pycache__/`
- `README.md` — Project documentation

---

## API Endpoints

### 1. GitHub Webhook Listener
- **Endpoint:** `POST /webhook/github`
- **Content-Type:** `application/json`
- **Headers:** `X-GitHub-Event: pull_request`, `X-Hub-Signature-256`

Sample execution log:

    INFO:     "POST /webhook/github HTTP/1.1" 200 OK
    [PR REVIEW STARTED] shamorai/github-pr-review-bot PR #1 (SHA: fe2c5d6)
    INFO     HTTP Request: GET  https://api.github.com/repos/shamorai/github-pr-review-bot/pulls/1/files "HTTP/1.1 200 OK"
    INFO     HTTP Request: POST https://api.groq.com/openai/v1/chat/completions "HTTP/1.1 200 OK"
    [PR REVIEW DONE] 0 static findings | 1 HIGH/CRITICAL comments to post.
    INFO     HTTP Request: POST https://api.github.com/repos/shamorai/github-pr-review-bot/pulls/1/comments "HTTP/1.1 201 Created"

---

## Quick Start & Local Setup

### 1. Prerequisites
- Python 3.12+
- `uv` or standard `pip`
- GitHub Personal Access Token (`GITHUB_TOKEN`)
- Groq API Key (`GROQ_API_KEY`)
- `ngrok` CLI (for exposing your local server to GitHub Webhooks)

### 2. Environment Configuration
Create a `.env` file in the project root:

    GITHUB_TOKEN=your_github_personal_access_token
    GITHUB_WEBHOOK_SECRET=your_webhook_secret
    GROQ_API_KEY=your_groq_api_key

### 3. Local Installation (`uv` / `pip`)

    git clone https://github.com/shamorai/github-pr-review-bot.git
    cd github-pr-review-bot
    uv venv
    .venv\Scripts\activate
    uv pip install -r requirements.txt

### 4. Running the Application
Start the FastAPI server (Terminal 1):

    uvicorn app.main:app --host 0.0.0.0 --port 8000

Expose the local server with ngrok (Terminal 2):

    ngrok http 8000

### 5. Configure GitHub Webhook
Go to **Settings -> Webhooks -> Add webhook**:
- **Payload URL:** `https://<your-ngrok-domain>/webhook/github`
- **Content type:** `application/json`
- **Secret:** Same value as `GITHUB_WEBHOOK_SECRET` in `.env`
- **SSL verification:** Enabled
- **Which events?:** Select **Let me select individual events** -> check **Pull requests**

---

## Technology Stack

| Component | Technology | Description |
| :--- | :--- | :--- |
| **Language** | Python 3.12 | Primary execution runtime |
| **Backend API** | FastAPI / Uvicorn | Async webhook server & background task runner |
| **LLM Inference** | Groq API | Fast code vulnerability & diff analysis |
| **VCS Integration** | GitHub Webhooks & REST API | Automated PR diff fetching & inline commenting |
| **Tunneling** | ngrok | Public HTTPS endpoint for local webhook testing |

---

## Contributing

1. Fork the Project Repository
2. Create your Feature Branch (`git checkout -b feature/AwesomeFeature`)
3. Commit your Changes (`git commit -m 'feat: Add AwesomeFeature'`)
4. Push to the Branch (`git push origin feature/AwesomeFeature`)
5. Open a Pull Request

---

## License

Distributed under the MIT License. See `LICENSE` for more information.

---

## Author & Contact

**Dev Upadhyay**
AI Engineer & Data Scientist
- GitHub: [@shamorai](https://github.com/shamorai)
- LinkedIn: Dev Upadhyay

---

## Live PR Review Demo

Tested end-to-end on [PR #1](https://github.com/shamorai/github-pr-review-bot/pull/1#discussion_r4994384367) using intentional SQL injection and `eval()` vulnerabilities in `demo_bug.py`. The bot automatically detected the issue and posted an inline **`[CRITICAL] Remove eval and use parameterized query`** comment directly on the diff.

<img width="1895" height="975" alt="image" src="https://github.com/user-attachments/assets/29d0157b-5fc8-4d74-8cf1-bb70d8124ffe" />
