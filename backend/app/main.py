import asyncio
import json
import uuid
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse

from app import database as db
from app.config import get_settings
from app.models import (
    BattleDetail,
    LeaderboardResponse,
    QueueItem,
    QueueSubmitRequest,
    StartBattleRequest,
    TTSRequest,
    TurnVoteRequest,
    WinnerVoteRequest,
)
from app.services.github_analyzer import analyze_github_repo, parse_github_repo
from app.services.roast_engine import run_autogen_roast_battle
from app.services.tts_service import synthesize_speech


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    yield


settings = get_settings()
app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Multi-agent AutoGen Code Roast Battle with GitHub ingestion, TTS, and audience voting.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _sse(event_name: str, payload: dict) -> str:
    return f"event: {event_name}\ndata: {json.dumps(payload)}\n\n"


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "app": settings.app_name,
        "llm_configured": bool(settings.openai_api_key),
        "llm_model": settings.llm_model if settings.openai_api_key else "Built-In AST Roast Engine",
    }


@app.post("/api/battles/stream")
async def start_battle_stream(req: StartBattleRequest):
    """Stream repo analysis, AutoGen multi-agent roast turns, and final real fixes via SSE."""

    async def event_generator() -> AsyncGenerator[str, None]:
        battle_id = uuid.uuid4().hex[:12]
        if req.queue_item_id is not None:
            db.update_queue_status(req.queue_item_id, "battling", battle_id=battle_id)

        try:
            yield _sse("status", {"stage": "analyzing", "message": f"Cloning & scanning {req.repo_url}..."})
            repo_data = await analyze_github_repo(req.repo_url)
        except Exception as exc:
            if req.queue_item_id is not None:
                db.update_queue_status(req.queue_item_id, "queued")
            yield _sse("error", {"message": str(exc)})
            return

        repo_profile = {k: v for k, v in repo_data.items() if k != "files_content"}
        engine_mode = "AutoGen"

        db.create_battle(
            battle_id=battle_id,
            repo_url=repo_data["html_url"],
            repo_full_name=repo_data["full_name"],
            submitted_by=req.submitted_by.strip() or "Anonymous Dev",
            engine_mode=engine_mode,
            repo_profile=repo_profile,
        )

        yield _sse(
            "battle_started",
            {
                "battle_id": battle_id,
                "repo_profile": repo_profile,
                "submitted_by": req.submitted_by,
            },
        )

        try:
            async for item in run_autogen_roast_battle(
                repo_data,
                api_key=req.llm_api_key,
                base_url=req.llm_base_url,
                model_name=req.llm_model,
            ):
                if item["event"] == "engine":
                    engine_mode = item["engine_mode"]
                    with db.get_conn() as conn:
                        conn.execute(
                            "UPDATE battles SET engine_mode = ? WHERE id = ?",
                            (engine_mode, battle_id),
                        )
                    yield _sse("engine", {"battle_id": battle_id, "engine_mode": engine_mode})

                elif item["event"] == "turn":
                    t = item["turn"]
                    saved_turn = db.add_battle_turn(
                        battle_id=battle_id,
                        turn_index=t["turn_index"],
                        agent=t["agent"],
                        agent_name=t["agent_name"],
                        agent_title=t["agent_title"],
                        phase=t["phase"],
                        content=t["content"],
                        cited_files=t["cited_files"],
                    )
                    yield _sse("turn", saved_turn)
                    # Slight pacing delay so audience sees the live debate unfold smoothly
                    await asyncio.sleep(0.35)

                elif item["event"] == "complete":
                    fixes = item["fixes"]
                    db.complete_battle(battle_id, fixes, status="completed")
                    if req.queue_item_id is not None:
                        db.update_queue_status(req.queue_item_id, "roasted", battle_id=battle_id)
                    battle = db.get_battle(battle_id)
                    yield _sse("complete", {"battle": battle})

        except Exception as exc:
            db.complete_battle(battle_id, [], status="failed")
            if req.queue_item_id is not None:
                db.update_queue_status(req.queue_item_id, "queued")
            yield _sse("error", {"message": f"Roast engine error: {exc}"})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/battles", response_model=BattleDetail)
async def create_battle_sync(req: StartBattleRequest):
    """Non-streaming endpoint to run a full AutoGen Code Roast Battle and return the result."""
    battle_id = uuid.uuid4().hex[:12]
    try:
        repo_data = await analyze_github_repo(req.repo_url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Failed to fetch repository: {exc}") from exc

    repo_profile = {k: v for k, v in repo_data.items() if k != "files_content"}
    db.create_battle(
        battle_id=battle_id,
        repo_url=repo_data["html_url"],
        repo_full_name=repo_data["full_name"],
        submitted_by=req.submitted_by.strip() or "Anonymous Dev",
        engine_mode="AutoGen",
        repo_profile=repo_profile,
    )

    if req.queue_item_id is not None:
        db.update_queue_status(req.queue_item_id, "battling", battle_id=battle_id)

    async for item in run_autogen_roast_battle(
        repo_data,
        api_key=req.llm_api_key,
        base_url=req.llm_base_url,
        model_name=req.llm_model,
    ):
        if item["event"] == "engine":
            with db.get_conn() as conn:
                conn.execute("UPDATE battles SET engine_mode = ? WHERE id = ?", (item["engine_mode"], battle_id))
        elif item["event"] == "turn":
            t = item["turn"]
            db.add_battle_turn(
                battle_id=battle_id,
                turn_index=t["turn_index"],
                agent=t["agent"],
                agent_name=t["agent_name"],
                agent_title=t["agent_title"],
                phase=t["phase"],
                content=t["content"],
                cited_files=t["cited_files"],
            )
        elif item["event"] == "complete":
            db.complete_battle(battle_id, item["fixes"], status="completed")
            if req.queue_item_id is not None:
                db.update_queue_status(req.queue_item_id, "roasted", battle_id=battle_id)

    battle = db.get_battle(battle_id)
    if not battle:
        raise HTTPException(status_code=500, detail="Battle not persisted.")
    return battle


@app.get("/api/battles/{battle_id}", response_model=BattleDetail)
def get_battle(battle_id: str):
    battle = db.get_battle(battle_id)
    if not battle:
        raise HTTPException(status_code=404, detail="Battle not found")
    return battle


@app.post("/api/battles/{battle_id}/vote", response_model=BattleDetail)
def vote_battle(battle_id: str, req: WinnerVoteRequest):
    updated = db.vote_battle_winner(battle_id, req.agent)
    if not updated:
        raise HTTPException(status_code=404, detail="Battle not found")
    return updated


@app.post("/api/battles/{battle_id}/turns/{turn_id}/vote")
def vote_turn(battle_id: str, turn_id: int, _req: TurnVoteRequest):
    updated = db.vote_battle_turn(battle_id, turn_id)
    if not updated:
        raise HTTPException(status_code=404, detail="Turn not found")
    return updated


@app.get("/api/queue", response_model=list[QueueItem])
def get_queue():
    return db.list_queue()


@app.post("/api/queue", response_model=QueueItem)
def submit_to_queue(req: QueueSubmitRequest):
    try:
        owner, repo, canonical_url = parse_github_repo(req.repo_url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return db.add_queue_item(
        repo_url=canonical_url,
        repo_full_name=f"{owner}/{repo}",
        submitted_by=req.submitted_by.strip() or "Audience Member",
        pitch=req.pitch.strip(),
    )


@app.post("/api/queue/{item_id}/upvote", response_model=QueueItem)
def upvote_queue(item_id: int):
    updated = db.upvote_queue_item(item_id)
    if not updated:
        raise HTTPException(status_code=404, detail="Queue item not found")
    return updated


@app.get("/api/leaderboard", response_model=LeaderboardResponse)
def leaderboard():
    return db.get_leaderboard()


@app.post("/api/tts")
async def generate_tts(req: TTSRequest):
    try:
        audio_path, media_type = await run_in_threadpool(synthesize_speech, req.text, req.agent)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return FileResponse(path=str(audio_path), media_type=media_type, filename=audio_path.name)
