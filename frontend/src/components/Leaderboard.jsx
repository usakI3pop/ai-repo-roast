import React from "react";
import { Flame, Trophy } from "lucide-react";

export default function Leaderboard({ leaderboard, activeBattleId, onSelectBattle }) {
  if (!leaderboard) return null;

  return (
    <section className="card">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <h3 style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <Trophy size={18} color="#f7b731" />
          Hall of Shame
        </h3>
        <span className="muted" style={{ fontSize: "0.78rem" }}>
          {leaderboard.total_battles} battles • {leaderboard.total_votes} votes
        </span>
      </div>

      {leaderboard.top_turns?.length > 0 && (
        <div style={{ marginTop: 12 }}>
          <div className="muted" style={{ fontSize: "0.76rem", fontWeight: 600, marginBottom: 6 }}>
            TOP AUDIENCE-VOTED ROASTS
          </div>
          {leaderboard.top_turns.slice(0, 3).map((t) => (
            <div
              key={t.id}
              className="queue-item"
              style={{ cursor: "pointer" }}
              onClick={() => onSelectBattle(t.battle_id)}
            >
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.76rem" }}>
                <strong style={{ color: t.agent === "rex" ? "#ff543d" : "#00e0ff" }}>
                  {t.agent_name} on {t.repo_full_name}
                </strong>
                <span style={{ display: "inline-flex", alignItems: "center", gap: 3, color: "#f7b731" }}>
                  <Flame size={12} /> {t.roast_votes}
                </span>
              </div>
              <div className="muted" style={{ fontSize: "0.78rem", marginTop: 4 }}>
                {t.content.slice(0, 125)}...
              </div>
            </div>
          ))}
        </div>
      )}

      {leaderboard.battles?.length > 0 && (
        <div style={{ marginTop: 14 }}>
          <div className="muted" style={{ fontSize: "0.76rem", fontWeight: 600, marginBottom: 6 }}>
            RECENT BATTLES
          </div>
          {leaderboard.battles.slice(0, 6).map((b) => (
            <div
              key={b.id}
              className="queue-item"
              style={{
                cursor: "pointer",
                borderColor: activeBattleId === b.id ? "rgba(0, 224, 255, 0.5)" : undefined,
              }}
              onClick={() => onSelectBattle(b.id)}
            >
              <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                <span className="queue-repo">{b.repo_full_name}</span>
                <span className="muted" style={{ fontSize: "0.74rem" }}>
                  Rex {b.votes_rex} : {b.votes_nova} Nova
                </span>
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
