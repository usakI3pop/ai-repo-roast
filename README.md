<<<<<<< HEAD
# Code Roast Battle

Paste any GitHub repository and watch two **AutoGen** AI agents with clashing personalities roast your code, argue with each other in real time, speak their roasts aloud via Text-to-Speech, and propose concrete before/after fixes—while the audience submits repos to the queue and votes for the best roast.

## Project Structure

```text
.
├── backend/                # FastAPI + AutoGen + SQLite + TTS API
│   ├── app/
│   │   ├── main.py         # REST & SSE streaming endpoints
│   │   ├── config.py       # Settings & optional LLM/GitHub keys
│   │   ├── database.py     # SQLite persistence (battles, turns, votes, audience queue)
│   │   ├── models.py       # Pydantic schemas
│   │   └── services/
│   │       ├── github_analyzer.py  # GitHub API fetcher, static code-smell scanner & demo repos
│   │       ├── roast_engine.py     # AutoGen RoundRobinGroupChat (Rex vs Nova)
│   │       └── tts_service.py      # Server-side TTS (pyttsx3/gTTS) with audio cache
│   ├── tests/
│   │   └── test_api.py
│   ├── .env.example
│   └── requirements.txt
└── frontend/               # ReactJS (Vite) UI
    ├── src/
    │   ├── App.jsx
    │   ├── api.js
    │   ├── utils/speech.js # Hybrid TTS (FastAPI /api/tts + browser Web Speech fallback)
    │   └── components/     # BattleStage, RepoLauncher, AudienceQueue, FixesPanel, VotePanel, Leaderboard
    └── package.json
```

## Meet the Agents

- **Rex Sterling** (`rex`) — *Zero-Tolerance Principal Architect*: Obsessed with security holes (`eval()`, SQL injection, hardcoded secrets), bare `except:` blocks, and failure isolation.
- **Nova Vance** (`nova`) — *Hyper-Modern DX Evangelist*: Merciless about bloated monoliths, missing types, `useEffect` bugs, sync blocking I/O, and painful developer ergonomics.

## Quick Start

### 1. Backend (FastAPI + AutoGen)

```bash
cd backend
# Optional: copy .env.example to .env and add OPENAI_API_KEY (or Gemini OpenAI-compatible key)
# Without an API key, AutoGen runs with the built-in AST & static-analysis roast engine.
python -m uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (ReactJS + Vite)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api/*` requests directly to `http://127.0.0.1:8000`.
=======
# ai-repo-roast
>>>>>>> 0d9705027695f982f353974c7715beba01d39b9f
