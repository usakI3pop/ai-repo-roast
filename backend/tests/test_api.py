from pathlib import Path
import sys

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.main import app
from app.services.tts_service import clean_text_for_speech


def test_clean_text_for_speech():
    raw = "Look at `app.py`:\n```python\nprint('oops')\n```\n**Fix it!**"
    cleaned = clean_text_for_speech(raw)
    assert "```" not in cleaned
    assert "Check the patch on screen." in cleaned
    assert "Fix it!" in cleaned


def test_full_roast_battle_queue_and_voting(tmp_path, monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test_roast.db"))
    monkeypatch.setenv("TTS_CACHE_DIR", str(tmp_path / "tts_cache"))
    get_settings.cache_clear()

    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        # Audience queue submission + upvote
        q_resp = client.post(
            "/api/queue",
            json={
                "repo_url": "demo/node-crypto-mess",
                "submitted_by": "QA Audience",
                "pitch": "MD5 signatures in 2026!",
            },
        )
        assert q_resp.status_code == 200
        q_item = q_resp.json()
        assert q_item["repo_full_name"] == "demo/node-crypto-mess"

        up_resp = client.post(f"/api/queue/{q_item['id']}/upvote")
        assert up_resp.status_code == 200
        assert up_resp.json()["upvotes"] == 2

        # Run AutoGen Roast Battle on demo repo
        battle_resp = client.post(
            "/api/battles",
            json={
                "repo_url": "https://github.com/demo/spaghetti-flask-api",
                "submitted_by": "Test Runner",
                "queue_item_id": q_item["id"],
            },
        )
        assert battle_resp.status_code == 200
        battle = battle_resp.json()
        assert battle["status"] == "completed"
        assert len(battle["turns"]) == 6
        assert [t["phase"] for t in battle["turns"]] == [
            "opening_roast",
            "opening_roast",
            "crossfire",
            "crossfire",
            "real_fixes",
            "real_fixes",
        ]
        assert len(battle["fixes"]) == 2

        # Vote for winner & best roast line
        vote_resp = client.post(f"/api/battles/{battle['id']}/vote", json={"agent": "rex"})
        assert vote_resp.status_code == 200
        assert vote_resp.json()["votes_rex"] == 1

        turn_id = battle["turns"][0]["id"]
        line_resp = client.post(
            f"/api/battles/{battle['id']}/turns/{turn_id}/vote",
            json={"reaction": "fire"},
        )
        assert line_resp.status_code == 200
        assert line_resp.json()["roast_votes"] == 1

        # Leaderboard reflects battle & votes
        lb = client.get("/api/leaderboard")
        assert lb.status_code == 200
        lb_data = lb.json()
        assert lb_data["total_battles"] >= 1
        assert lb_data["rex_wins"] >= 1

        # SSE stream endpoint also emits battle_started, 6 turns, and complete
        with client.stream(
            "POST",
            "/api/battles/stream",
            json={"repo_url": "demo/legacy-react-todo", "submitted_by": "SSE Tester"},
        ) as stream_resp:
            assert stream_resp.status_code == 200
            body = "".join(stream_resp.iter_text())
            assert "event: battle_started" in body
            assert "event: turn" in body
            assert "event: complete" in body

        # TTS endpoint produces audio file or reports structured 503 when offline/headless
        tts_resp = client.post(
            "/api/tts",
            json={"text": "Bare except in app.py? Bold strategy.", "agent": "rex"},
        )
        assert tts_resp.status_code in (200, 503)
        if tts_resp.status_code == 200:
            assert tts_resp.headers["content-type"].startswith("audio/")
        else:
            assert "detail" in tts_resp.json()
