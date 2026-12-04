import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.config import get_settings


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def get_conn():
    settings = get_settings()
    conn = sqlite3.connect(settings.database_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS battles (
                id TEXT PRIMARY KEY,
                repo_url TEXT NOT NULL,
                repo_full_name TEXT NOT NULL,
                submitted_by TEXT NOT NULL,
                status TEXT NOT NULL,
                engine_mode TEXT NOT NULL,
                repo_profile_json TEXT NOT NULL,
                fixes_json TEXT NOT NULL DEFAULT '[]',
                votes_rex INTEGER NOT NULL DEFAULT 0,
                votes_nova INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                completed_at TEXT
            );

            CREATE TABLE IF NOT EXISTS battle_turns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                battle_id TEXT NOT NULL,
                turn_index INTEGER NOT NULL,
                agent TEXT NOT NULL,
                agent_name TEXT NOT NULL,
                agent_title TEXT NOT NULL,
                phase TEXT NOT NULL,
                content TEXT NOT NULL,
                cited_files_json TEXT NOT NULL DEFAULT '[]',
                roast_votes INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (battle_id) REFERENCES battles(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS audience_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                repo_url TEXT NOT NULL,
                repo_full_name TEXT NOT NULL,
                submitted_by TEXT NOT NULL,
                pitch TEXT NOT NULL DEFAULT '',
                upvotes INTEGER NOT NULL DEFAULT 1,
                status TEXT NOT NULL DEFAULT 'queued',
                battle_id TEXT,
                created_at TEXT NOT NULL
            );
            """
        )

        # Seed audience queue if completely empty so the stage feels alive on first visit
        row = conn.execute("SELECT COUNT(*) AS cnt FROM audience_queue").fetchone()
        if row["cnt"] == 0:
            now = utc_now()
            seed_items = [
                (
                    "https://github.com/demo/spaghetti-flask-api",
                    "demo/spaghetti-flask-api",
                    "Maya (Backend Lead)",
                    "Our intern's Flask auth service — please roast the SQL queries and bare excepts!",
                    14,
                    "queued",
                    None,
                    now,
                ),
                (
                    "https://github.com/demo/legacy-react-todo",
                    "demo/legacy-react-todo",
                    "DevOps Dan",
                    "500-line React component with prop drilling and eval() in search. Have mercy.",
                    9,
                    "queued",
                    None,
                    now,
                ),
                (
                    "https://github.com/pallets/flask",
                    "pallets/flask",
                    "OpenSourceFan",
                    "Can Rex & Nova even find anything to roast in Flask itself?",
                    6,
                    "queued",
                    None,
                    now,
                ),
            ]
            conn.executemany(
                """
                INSERT INTO audience_queue
                (repo_url, repo_full_name, submitted_by, pitch, upvotes, status, battle_id, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                seed_items,
            )


def create_battle(
    battle_id: str,
    repo_url: str,
    repo_full_name: str,
    submitted_by: str,
    engine_mode: str,
    repo_profile: Dict[str, Any],
) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO battles
            (id, repo_url, repo_full_name, submitted_by, status, engine_mode, repo_profile_json, fixes_json, created_at)
            VALUES (?, ?, ?, ?, 'running', ?, ?, '[]', ?)
            """,
            (
                battle_id,
                repo_url,
                repo_full_name,
                submitted_by,
                engine_mode,
                json.dumps(repo_profile),
                utc_now(),
            ),
        )


def add_battle_turn(
    battle_id: str,
    turn_index: int,
    agent: str,
    agent_name: str,
    agent_title: str,
    phase: str,
    content: str,
    cited_files: List[str],
) -> Dict[str, Any]:
    created_at = utc_now()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO battle_turns
            (battle_id, turn_index, agent, agent_name, agent_title, phase, content, cited_files_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                battle_id,
                turn_index,
                agent,
                agent_name,
                agent_title,
                phase,
                content,
                json.dumps(cited_files),
                created_at,
            ),
        )
        turn_id = cur.lastrowid
    return {
        "id": turn_id,
        "battle_id": battle_id,
        "turn_index": turn_index,
        "agent": agent,
        "agent_name": agent_name,
        "agent_title": agent_title,
        "phase": phase,
        "content": content,
        "cited_files": cited_files,
        "roast_votes": 0,
        "created_at": created_at,
    }


def complete_battle(battle_id: str, fixes: List[Dict[str, Any]], status: str = "completed") -> None:
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE battles
            SET status = ?, fixes_json = ?, completed_at = ?
            WHERE id = ?
            """,
            (status, json.dumps(fixes), utc_now(), battle_id),
        )


def get_battle(battle_id: str) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM battles WHERE id = ?", (battle_id,)).fetchone()
        if not row:
            return None
        turns = conn.execute(
            "SELECT * FROM battle_turns WHERE battle_id = ? ORDER BY turn_index ASC",
            (battle_id,),
        ).fetchall()

        turn_list = [
            {
                "id": t["id"],
                "battle_id": t["battle_id"],
                "turn_index": t["turn_index"],
                "agent": t["agent"],
                "agent_name": t["agent_name"],
                "agent_title": t["agent_title"],
                "phase": t["phase"],
                "content": t["content"],
                "cited_files": json.loads(t["cited_files_json"]),
                "roast_votes": t["roast_votes"],
                "created_at": t["created_at"],
            }
            for t in turns
        ]
        total_line_votes = sum(t["roast_votes"] for t in turn_list)

        return {
            "id": row["id"],
            "repo_url": row["repo_url"],
            "repo_full_name": row["repo_full_name"],
            "submitted_by": row["submitted_by"],
            "status": row["status"],
            "engine_mode": row["engine_mode"],
            "repo_profile": json.loads(row["repo_profile_json"]),
            "turns": turn_list,
            "fixes": json.loads(row["fixes_json"]),
            "votes_rex": row["votes_rex"],
            "votes_nova": row["votes_nova"],
            "total_line_votes": total_line_votes,
            "created_at": row["created_at"],
            "completed_at": row["completed_at"],
        }


def vote_battle_winner(battle_id: str, agent: str) -> Optional[Dict[str, Any]]:
    col = "votes_rex" if agent == "rex" else "votes_nova"
    with get_conn() as conn:
        res = conn.execute(f"UPDATE battles SET {col} = {col} + 1 WHERE id = ?", (battle_id,))
        if res.rowcount == 0:
            return None
    return get_battle(battle_id)


def vote_battle_turn(battle_id: str, turn_id: int) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        res = conn.execute(
            "UPDATE battle_turns SET roast_votes = roast_votes + 1 WHERE id = ? AND battle_id = ?",
            (turn_id, battle_id),
        )
        if res.rowcount == 0:
            return None
        row = conn.execute("SELECT * FROM battle_turns WHERE id = ?", (turn_id,)).fetchone()
        return {
            "id": row["id"],
            "battle_id": row["battle_id"],
            "roast_votes": row["roast_votes"],
        }


def list_queue() -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT * FROM audience_queue
            ORDER BY
                CASE status WHEN 'battling' THEN 0 WHEN 'queued' THEN 1 ELSE 2 END,
                upvotes DESC,
                id DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def add_queue_item(repo_url: str, repo_full_name: str, submitted_by: str, pitch: str) -> Dict[str, Any]:
    now = utc_now()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO audience_queue
            (repo_url, repo_full_name, submitted_by, pitch, upvotes, status, created_at)
            VALUES (?, ?, ?, ?, 1, 'queued', ?)
            """,
            (repo_url, repo_full_name, submitted_by, pitch, now),
        )
        item_id = cur.lastrowid
        row = conn.execute("SELECT * FROM audience_queue WHERE id = ?", (item_id,)).fetchone()
        return dict(row)


def upvote_queue_item(item_id: int) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        res = conn.execute("UPDATE audience_queue SET upvotes = upvotes + 1 WHERE id = ?", (item_id,))
        if res.rowcount == 0:
            return None
        row = conn.execute("SELECT * FROM audience_queue WHERE id = ?", (item_id,)).fetchone()
        return dict(row)


def update_queue_status(item_id: int, status: str, battle_id: Optional[str] = None) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE audience_queue SET status = ?, battle_id = COALESCE(?, battle_id) WHERE id = ?",
            (status, battle_id, item_id),
        )


def get_leaderboard() -> Dict[str, Any]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM battles ORDER BY created_at DESC LIMIT 30"
        ).fetchall()
        rex_wins = 0
        nova_wins = 0
        ties = 0
        total_votes = 0
        summaries = []

        for r in rows:
            profile = json.loads(r["repo_profile_json"])
            vx = r["votes_rex"]
            vn = r["votes_nova"]
            total_votes += vx + vn
            if r["status"] == "completed":
                if vx > vn:
                    rex_wins += 1
                elif vn > vx:
                    nova_wins += 1
                elif vx + vn > 0:
                    ties += 1

            turn_stats = conn.execute(
                """
                SELECT COALESCE(SUM(roast_votes), 0) AS sum_votes
                FROM battle_turns WHERE battle_id = ?
                """,
                (r["id"],),
            ).fetchone()
            top_turn = conn.execute(
                """
                SELECT content FROM battle_turns
                WHERE battle_id = ?
                ORDER BY roast_votes DESC, turn_index ASC LIMIT 1
                """,
                (r["id"],),
            ).fetchone()
            excerpt = ""
            if top_turn and top_turn["content"]:
                excerpt = top_turn["content"][:160].replace("\n", " ").strip()
                if len(top_turn["content"]) > 160:
                    excerpt += "..."

            summaries.append(
                {
                    "id": r["id"],
                    "repo_full_name": r["repo_full_name"],
                    "repo_url": r["repo_url"],
                    "submitted_by": r["submitted_by"],
                    "language": profile.get("language", "Mixed"),
                    "stars": profile.get("stars", 0),
                    "status": r["status"],
                    "engine_mode": r["engine_mode"],
                    "votes_rex": vx,
                    "votes_nova": vn,
                    "total_line_votes": turn_stats["sum_votes"],
                    "top_roast_excerpt": excerpt,
                    "created_at": r["created_at"],
                }
            )

        top_turns_rows = conn.execute(
            """
            SELECT t.id, t.battle_id, t.agent, t.agent_name, t.phase, t.content, t.roast_votes, b.repo_full_name
            FROM battle_turns t
            JOIN battles b ON b.id = t.battle_id
            WHERE t.phase != 'real_fixes'
            ORDER BY t.roast_votes DESC, t.id DESC
            LIMIT 6
            """
        ).fetchall()

        return {
            "rex_wins": rex_wins,
            "nova_wins": nova_wins,
            "ties": ties,
            "total_battles": len(rows),
            "total_votes": total_votes,
            "battles": summaries,
            "top_turns": [dict(t) for t in top_turns_rows],
        }
