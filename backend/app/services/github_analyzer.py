import base64
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.config import get_settings


DEMO_REPOS: Dict[str, Dict[str, Any]] = {
    "demo/spaghetti-flask-api": {
        "owner": "demo",
        "repo": "spaghetti-flask-api",
        "full_name": "demo/spaghetti-flask-api",
        "html_url": "https://github.com/demo/spaghetti-flask-api",
        "description": "A chaotic Flask + SQLite microservice held together by string concatenation and bare excepts.",
        "language": "Python",
        "stars": 42,
        "forks": 11,
        "open_issues": 19,
        "files": {
            "app.py": '''from flask import Flask, request, jsonify
import sqlite3
import os

app = Flask(__name__)
SECRET_KEY = "super-secret-prod-password-1234"

def get_db():
    return sqlite3.connect("users.db")

@app.route("/login", methods=["POST"])
def login():
    data = request.json
    username = data["username"]
    password = data["password"]
    conn = get_db()
    # TODO: hash passwords someday
    query = f"SELECT id, role FROM users WHERE username = '{username}' AND password = '{password}'"
    try:
        user = conn.execute(query).fetchone()
        if user:
            return jsonify({"ok": True, "id": user[0], "role": user[1]})
    except:
        pass
    return jsonify({"ok": False}), 401

@app.route("/eval-discount", methods=["POST"])
def calc_discount():
    expr = request.json.get("formula", "0")
    result = eval(expr)
    return jsonify({"discount": result})
''',
            "utils/sync_jobs.py": '''import time
import requests

def sync_all_customers(ids=[]):
    results = []
    for cid in ids:
        try:
            r = requests.get("http://billing.internal/api/customer/" + str(cid))
            results.append(r.json())
        except:
            print("something failed idk")
        time.sleep(1.5)
    return results
''',
            "requirements.txt": "flask==2.0.1\nrequests\n",
        },
    },
    "demo/legacy-react-todo": {
        "owner": "demo",
        "repo": "legacy-react-todo",
        "full_name": "demo/legacy-react-todo",
        "html_url": "https://github.com/demo/legacy-react-todo",
        "description": "Over-engineered React Todo app mixing eval search, innerHTML, and 12 nested useEffects.",
        "language": "JavaScript",
        "stars": 87,
        "forks": 24,
        "open_issues": 31,
        "files": {
            "src/TodoMegaComponent.jsx": '''import React, { useState, useEffect } from "react";

export default function TodoMegaComponent({ user, theme, apiBase, onLog }) {
  const [todos, setTodos] = useState([]);
  const [query, setQuery] = useState("");
  const [filtered, setFiltered] = useState([]);

  useEffect(() => {
    fetch(apiBase + "/todos?user=" + user.id)
      .then((r) => r.json())
      .then((data) => setTodos(data));
  });

  useEffect(() => {
    console.log("Rendering todos again...", todos.length);
    try {
      const matcher = eval("(item) => item.title.includes('" + query + "')");
      setFiltered(todos.filter(matcher));
    } catch (e) {
      setFiltered(todos);
    }
  }, [todos, query]);

  return (
    <div>
      <input value={query} onChange={(e) => setQuery(e.target.value)} />
      {filtered.map((t) => (
        <div
          dangerouslySetInnerHTML={{ __html: t.title }}
          onClick={() => onLog(t)}
        />
      ))}
    </div>
  );
}
''',
            "package.json": '''{
  "name": "legacy-react-todo",
  "version": "0.1.0",
  "dependencies": {
    "react": "^18.2.0",
    "moment": "^2.29.4",
    "lodash": "^4.17.21"
  }
}
''',
        },
    },
    "demo/node-crypto-mess": {
        "owner": "demo",
        "repo": "node-crypto-mess",
        "full_name": "demo/node-crypto-mess",
        "html_url": "https://github.com/demo/node-crypto-mess",
        "description": "Express payment webhook handler using MD5 tokens, sync fs writes, and unbounded retries.",
        "language": "TypeScript",
        "stars": 19,
        "forks": 5,
        "open_issues": 14,
        "files": {
            "src/server.ts": '''import express from "express";
import crypto from "crypto";
import fs from "fs";

const app = express();
app.use(express.json());

const STRIPE_SECRET: any = "sk_live_hardcoded_oops_9911";

app.post("/webhook", (req: any, res: any) => {
  const sig = crypto.createHash("md5").update(JSON.stringify(req.body)).digest("hex");
  // FIXME: verify actual signature later
  fs.writeFileSync("/tmp/last_webhook.json", JSON.stringify(req.body));
  console.log("Accepted webhook with md5", sig);
  res.json({ received: true });
});

app.listen(3000, () => console.log("Listening on 3000"));
''',
            "package.json": '''{
  "name": "node-crypto-mess",
  "dependencies": {
    "express": "^4.18.2"
  }
}
''',
        },
    },
}


PRIORITY_EXTENSIONS = (
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".go",
    ".rs",
    ".java",
    ".rb",
    ".php",
    ".cs",
)

CONFIG_FILES = {"package.json", "requirements.txt", "pyproject.toml", "Dockerfile", "Cargo.toml"}

IGNORE_DIRS = (
    "node_modules/",
    "dist/",
    "build/",
    ".git/",
    "venv/",
    ".venv/",
    "__pycache__/",
    "vendor/",
    "coverage/",
)


def parse_github_repo(raw_url: str) -> Tuple[str, str, str]:
    """Normalize GitHub URL or owner/repo string into (owner, repo, canonical_url)."""
    cleaned = raw_url.strip().rstrip("/")
    cleaned = re.sub(r"\.git$", "", cleaned)

    match = re.search(r"github\.com[:/]([^/\s]+)/([^/\s]+)", cleaned, re.IGNORECASE)
    if match:
        owner, repo = match.group(1), match.group(2)
        return owner, repo, f"https://github.com/{owner}/{repo}"

    slug_match = re.fullmatch(r"([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)", cleaned)
    if slug_match:
        owner, repo = slug_match.group(1), slug_match.group(2)
        return owner, repo, f"https://github.com/{owner}/{repo}"

    raise ValueError(
        "Please provide a valid GitHub repo URL (e.g. https://github.com/owner/repo) or owner/repo slug."
    )


def scan_code_findings(files: Dict[str, str]) -> List[Dict[str, Any]]:
    """Scan retrieved repository files for concrete roastable bugs, smells, and security risks."""
    findings: List[Dict[str, Any]] = []

    rules = [
        (
            r"\beval\s*\(|\bexec\s*\(",
            "Remote Code Execution / eval()",
            "critical",
            "Dynamic eval()/exec() executes arbitrary untrusted code strings.",
        ),
        (
            r"dangerouslySetInnerHTML|innerHTML\s*=",
            "XSS / Raw HTML Injection",
            "critical",
            "Injecting unescaped HTML directly into the DOM opens cross-site scripting vectors.",
        ),
        (
            r"(SELECT|INSERT|UPDATE|DELETE)\b.*(\{.*\}|\+\s*[a-zA-Z_]|%s)",
            "SQL String Interpolation",
            "critical",
            "Building SQL statements via string formatting/concatenation invites SQL injection.",
        ),
        (
            r"(SECRET|API_KEY|PASSWORD|TOKEN)\s*[:=]\s*['\"][^'\"]{6,}['\"]",
            "Hardcoded Secret",
            "critical",
            "Credentials or secret keys are committed directly in source code.",
        ),
        (
            r"^\s*except\s*:\s*$",
            "Bare except: Swallowing Errors",
            "high",
            "A bare `except:` catches SystemExit/KeyboardInterrupt and hides real failures.",
        ),
        (
            r"createHash\(['\"]md5['\"]\)|hashlib\.md5\(",
            "Weak Cryptography (MD5)",
            "high",
            "MD5 is cryptographically broken and unsafe for signatures, tokens, or passwords.",
        ),
        (
            r"def\s+\w+\([^)]*=\s*(\[\]|\{\})",
            "Mutable Default Argument",
            "high",
            "Mutable default parameters (`=[]` or `={}`) share state across function calls in Python.",
        ),
        (
            r"requests\.(get|post|put|delete)\([^)]*\)(?!.*timeout)",
            "HTTP Request Missing Timeout",
            "high",
            "Synchronous HTTP call without a timeout can hang worker threads indefinitely.",
        ),
        (
            r"writeFileSync|readFileSync",
            "Blocking Sync I/O in Event Loop",
            "medium",
            "Synchronous filesystem I/O blocks the Node.js event loop under concurrent traffic.",
        ),
        (
            r":\s*any\b",
            "TypeScript `any` Escape Hatch",
            "medium",
            "Using `: any` disables static type safety where runtime bugs hide.",
        ),
        (
            r"console\.log\(|print\(",
            "Debug Print / Console Spam",
            "info",
            "Unstructured stdout logging instead of a proper logger/observability hook.",
        ),
        (
            r"\b(TODO|FIXME|HACK|XXX)\b",
            "Technical Debt Marker",
            "info",
            "Unresolved TODO/FIXME confession left directly in the codebase.",
        ),
    ]

    for path, content in files.items():
        lines = content.splitlines()
        # Check missing dependency array in React useEffect
        if path.endswith((".jsx", ".tsx", ".js", ".ts")):
            if "useEffect(" in content and re.search(r"useEffect\(\s*\(\)\s*=>\s*\{[\s\S]{0,400}\}\s*\)", content):
                findings.append(
                    {
                        "file_path": path,
                        "line": 1,
                        "category": "Missing useEffect Dependency Array",
                        "severity": "high",
                        "snippet": "useEffect(() => { ... }) // no dependency array!",
                        "detail": "Running useEffect without a dependency array triggers on every single render.",
                    }
                )

        for idx, line_text in enumerate(lines, start=1):
            stripped = line_text.strip()
            if not stripped:
                continue
            for pattern, category, severity, detail in rules:
                if re.search(pattern, line_text, re.IGNORECASE):
                    findings.append(
                        {
                            "file_path": path,
                            "line": idx,
                            "category": category,
                            "severity": severity,
                            "snippet": stripped[:140],
                            "detail": detail,
                        }
                    )
                    break

        if len(lines) > 220:
            findings.append(
                {
                    "file_path": path,
                    "line": 1,
                    "category": "God File / High Line Count",
                    "severity": "medium",
                    "snippet": f"{len(lines)} lines in {path}",
                    "detail": "Large monolithic file mixes responsibilities and resists unit testing.",
                }
            )

    severity_rank = {"critical": 0, "high": 1, "medium": 2, "info": 3}
    findings.sort(key=lambda f: (severity_rank.get(f["severity"], 9), f["file_path"], f["line"]))
    return findings[:16]


def _pick_interesting_paths(tree: List[Dict[str, Any]], max_files: int = 7) -> List[str]:
    candidates = []
    for node in tree:
        if node.get("type") != "blob":
            continue
        path = node.get("path", "")
        size = node.get("size", 0)
        if not path or size <= 0 or size > 45_000:
            continue
        if any(seg in path for seg in IGNORE_DIRS):
            continue
        basename = path.rsplit("/", 1)[-1]
        is_code = path.endswith(PRIORITY_EXTENSIONS)
        is_cfg = basename in CONFIG_FILES
        if not (is_code or is_cfg):
            continue

        # Score files so entrypoints, routes, components, and configs surface first
        score = 0
        lower = path.lower()
        if any(k in lower for k in ("main.", "app.", "server.", "index.", "routes", "api", "auth", "db")):
            score += 40
        if is_code:
            score += 20
        if "test" in lower:
            score -= 10
        score -= path.count("/") * 3
        candidates.append((score, path))

    candidates.sort(key=lambda item: (-item[0], len(item[1])))
    return [p for _, p in candidates[:max_files]]


async def analyze_github_repo(repo_url: str) -> Dict[str, Any]:
    """Fetch repository metadata and representative source files, or serve demo repo if demo/* or offline."""
    owner, repo, canonical_url = parse_github_repo(repo_url)
    full_name = f"{owner}/{repo}"
    key = full_name.lower()

    if key in DEMO_REPOS:
        demo = DEMO_REPOS[key]
        files: Dict[str, str] = demo["files"]
        findings = scan_code_findings(files)
        total_lines = sum(len(c.splitlines()) for c in files.values())
        return {
            "owner": demo["owner"],
            "repo": demo["repo"],
            "full_name": demo["full_name"],
            "html_url": demo["html_url"],
            "description": demo["description"],
            "language": demo["language"],
            "stars": demo["stars"],
            "forks": demo["forks"],
            "open_issues": demo["open_issues"],
            "analyzed_files": list(files.keys()),
            "total_lines_scanned": total_lines,
            "source_mode": "demo_fallback",
            "findings": findings,
            "files_content": files,
        }

    settings = get_settings()
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "CodeRoastBattle/1.0",
    }
    if settings.github_token:
        headers["Authorization"] = f"Bearer {settings.github_token}"

    async with httpx.AsyncClient(timeout=18.0, headers=headers, follow_redirects=True) as client:
        repo_resp = await client.get(f"https://api.github.com/repos/{owner}/{repo}")
        if repo_resp.status_code == 404:
            raise ValueError(f"GitHub repository '{full_name}' was not found or is private.")
        if repo_resp.status_code == 403:
            raise ValueError(
                "GitHub API rate limit reached. Add GITHUB_TOKEN in backend/.env or try a demo/* repo."
            )
        repo_resp.raise_for_status()
        meta = repo_resp.json()

        default_branch = meta.get("default_branch", "main")
        tree_resp = await client.get(
            f"https://api.github.com/repos/{owner}/{repo}/git/trees/{default_branch}?recursive=1"
        )
        selected_paths: List[str] = []
        if tree_resp.status_code == 200:
            tree_data = tree_resp.json().get("tree", [])
            selected_paths = _pick_interesting_paths(tree_data, max_files=7)

        files: Dict[str, str] = {}
        for path in selected_paths:
            f_resp = await client.get(
                f"https://api.github.com/repos/{owner}/{repo}/contents/{path}",
                params={"ref": default_branch},
            )
            if f_resp.status_code != 200:
                continue
            payload = f_resp.json()
            encoded = payload.get("content")
            if encoded and payload.get("encoding") == "base64":
                try:
                    decoded = base64.b64decode(encoded).decode("utf-8", errors="replace")
                    # Keep prompt budget tight per file
                    files[path] = "\n".join(decoded.splitlines()[:160])
                except Exception:
                    continue

        if not files:
            # Fallback to README if no source files were matched
            readme_resp = await client.get(f"https://api.github.com/repos/{owner}/{repo}/readme")
            if readme_resp.status_code == 200:
                encoded = readme_resp.json().get("content", "")
                if encoded:
                    files["README.md"] = base64.b64decode(encoded).decode("utf-8", errors="replace")[:4000]

        findings = scan_code_findings(files)
        total_lines = sum(len(c.splitlines()) for c in files.values())

        return {
            "owner": owner,
            "repo": repo,
            "full_name": meta.get("full_name", full_name),
            "html_url": meta.get("html_url", canonical_url),
            "description": meta.get("description") or "No description provided (red flag already).",
            "language": meta.get("language") or "Mixed",
            "stars": meta.get("stargazers_count", 0),
            "forks": meta.get("forks_count", 0),
            "open_issues": meta.get("open_issues_count", 0),
            "analyzed_files": list(files.keys()),
            "total_lines_scanned": total_lines,
            "source_mode": "github_api",
            "findings": findings,
            "files_content": files,
        }
