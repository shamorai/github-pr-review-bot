import time

from app.agent import review_agent
from app.static_analyzer import analyze_python_code

# 20 intentionally buggy / vulnerable Python PR snippets
BUGGY_PRS = [
    {"id": 1, "type": "SQL Injection", "file": "auth.py", "code": 'query = "SELECT * FROM users WHERE name = \'" + user + "\'"\ncursor.execute(query)\n'},
    {"id": 2, "type": "Hardcoded Secret", "file": "config.py", "code": 'API_PASSWORD = "super_secret_prod_password_123"\n'},
    {"id": 3, "type": "Arbitrary Code Eval", "file": "calc.py", "code": 'def run(expr):\n    return eval(expr)\n'},
    {"id": 4, "type": "Exec Usage", "file": "runner.py", "code": 'def run_code(code):\n    exec(code)\n'},
    {"id": 5, "type": "Shell Injection", "file": "ops.py", "code": 'import subprocess\ndef ping(host):\n    subprocess.call("ping -c 1 " + host, shell=True)\n'},
    {"id": 6, "type": "Insecure Pickle", "file": "loader.py", "code": 'import pickle\ndef load_obj(data):\n    return pickle.loads(data)\n'},
    {"id": 7, "type": "Weak MD5 Hash", "file": "crypto.py", "code": 'import hashlib\ndef hash_pw(pw):\n    return hashlib.md5(pw.encode()).hexdigest()\n'},
    {"id": 8, "type": "Hardcoded AWS Key", "file": "aws.py", "code": 'aws_secret_access_key = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"\n'},
    {"id": 9, "type": "Path Traversal", "file": "files.py", "code": 'def read_user_file(name):\n    return open("/var/data/" + name).read()\n'},
    {"id": 10, "type": "Insecure YAML Load", "file": "parser.py", "code": 'import yaml\ndef parse(text):\n    return yaml.load(text)\n'},
    {"id": 11, "type": "SSL Verify Disabled", "file": "client.py", "code": 'import requests\nresp = requests.get("https://example.com", verify=False)\n'},
    {"id": 12, "type": "OS System Injection", "file": "sysutil.py", "code": 'import os\ndef list_dir(path):\n    os.system("ls " + path)\n'},
    {"id": 13, "type": "Temp File Insecure", "file": "tmp.py", "code": 'import tempfile\npath = tempfile.mktemp()\n'},
    {"id": 14, "type": "Bind All Interfaces", "file": "server.py", "code": 'HOST = "0.0.0.0"\n'},
    {"id": 15, "type": "Assert in Auth", "file": "guard.py", "code": 'def check(is_admin):\n    assert is_admin, "Access denied"\n'},
    {"id": 16, "type": "Division by Zero", "file": "math_utils.py", "code": 'def avg(nums):\n    return sum(nums) / len(nums)\n'},
    {"id": 17, "type": "Empty Except Pass", "file": "worker.py", "code": 'try:\n    do_work()\nexcept Exception:\n    pass\n'},
    {"id": 18, "type": "JWT No Verify", "file": "token_util.py", "code": 'import jwt\ndef decode(t):\n    return jwt.decode(t, options={"verify_signature": False})\n'},
    {"id": 19, "type": "Debug Mode Enabled", "file": "webapp.py", "code": 'from flask import Flask\napp = Flask(__name__)\napp.run(debug=True)\n'},
    {"id": 20, "type": "Mutable Default Arg", "file": "cache.py", "code": 'def add_item(item, store=[]):\n    store.append(item)\n    return store\n'},
]


def run_benchmark(limit: int = 20):
    cases = BUGGY_PRS[:limit]
    detected = 0
    total_raw = 0
    total_final = 0
    latencies = []

    print(f"Running benchmark on {len(cases)} intentionally buggy PRs...\n")
    for case in cases:
        start = time.perf_counter()
        pr_diff = (
            f"### File: {case['file']} (modified)\n"
            f"```diff\n"
            + "\n".join(f"+{line}" for line in case["code"].splitlines())
            + "\n```"
        )
        static_res = analyze_python_code(case["code"], filename=case["file"])
        findings = static_res["findings"]
        for f in findings:
            f["file_path"] = case["file"]

        result = review_agent.invoke(
            {
                "pr_diff": pr_diff,
                "static_findings": findings,
                "raw_comments": [],
                "final_comments": [],
            }
        )
        elapsed = time.perf_counter() - start
        latencies.append(elapsed)

        raw_count = len(result.get("raw_comments", []))
        final_count = len(result.get("final_comments", []))
        total_raw += raw_count
        total_final += final_count
        hit = final_count > 0
        if hit:
            detected += 1

        status = "HIT " if hit else "MISS"
        print(
            f"[{status}] PR #{case['id']:02d} ({case['type']:<20}) | "
            f"Static: {len(findings)} | Raw: {raw_count} -> Final: {final_count} | {elapsed:.2f}s"
        )

    recall = (detected / len(cases)) * 100
    avg_latency = sum(latencies) / len(latencies)
    noise_dropped = total_raw - total_final

    print("\n--- BENCHMARK SUMMARY ---")
    print(f"Buggy PRs Tested     : {len(cases)}")
    print(f"Bugs Caught (Recall) : {detected}/{len(cases)} ({recall:.1f}%)")
    print(f"Noise Comments Dropped: {noise_dropped} (Raw: {total_raw} -> Final: {total_final})")
    print(f"Avg Review Latency   : {avg_latency:.2f}s / PR")


if __name__ == "__main__":
    # Note: Free Groq API rate limits se bachne ke liye pehle limit=5 try kar sakte ho
    run_benchmark(limit=20)