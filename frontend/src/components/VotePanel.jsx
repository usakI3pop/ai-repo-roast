import React from "react";
import { Award, Flame } from "lucide-react";

export default function VotePanel({ battle, onVoteWinner }) {
  if (!battle) return null;

  const rexVotes = battle.votes_rex || 0;
  const novaVotes = battle.votes_nova || 0;
  const total = rexVotes + novaVotes;
  const rexPct = total === 0 ? 50 : Math.round((rexVotes / total) * 100);
  const novaPct = 100 - rexPct;

  return (
    <section className="card">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <h3 style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <Award size={18} color="#f7b731" />
          Vote: Best Roaster
        </h3>
        <span className="muted" style={{ fontSize: "0.78rem" }}>
          {total} audience {total === 1 ? "vote" : "votes"}
        </span>
      </div>

      <p className="muted" style={{ margin: "6px 0 10px", fontSize: "0.82rem" }}>
        Who burned <strong style={{ color: "#f4f6fb" }}>{battle.repo_full_name}</strong> harder?
      </p>

      <div className="vote-grid">
        <button
          type="button"
          className="vote-btn rex"
          onClick={() => onVoteWinner("rex")}
        >
          <div style={{ fontWeight: 700, color: "#ff543d", display: "flex", justifyContent: "space-between" }}>
            <span>Rex Sterling</span>
            <span>{rexVotes}</span>
          </div>
          <div className="muted" style={{ fontSize: "0.74rem", marginTop: 2 }}>
            Security &amp; Architecture
          </div>
        </button>

        <button
          type="button"
          className="vote-btn nova"
          onClick={() => onVoteWinner("nova")}
        >
          <div style={{ fontWeight: 700, color: "#00e0ff", display: "flex", justifyContent: "space-between" }}>
            <span>Nova Vance</span>
            <span>{novaVotes}</span>
          </div>
          <div className="muted" style={{ fontSize: "0.74rem", marginTop: 2 }}>
            DX &amp; Modern Refactor
          </div>
        </button>
      </div>

      <div className="tug-bar" aria-label="Vote split bar">
        <div className="tug-rex" style={{ width: `${rexPct}%` }} />
        <div className="tug-nova" style={{ width: `${novaPct}%` }} />
      </div>

      <div
        className="muted"
        style={{
          display: "flex",
          justifyContent: "space-between",
          marginTop: 6,
          fontSize: "0.75rem",
        }}
      >
        <span>Rex {rexPct}%</span>
        <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
          <Flame size={12} color="#ff543d" /> {battle.total_line_votes || 0} line upvotes
        </span>
        <span>Nova {novaPct}%</span>
      </div>
    </section>
  );
}
