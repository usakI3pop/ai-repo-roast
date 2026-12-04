import React, { useState } from "react";
import {
  Code2,
  Flame,
  GitFork,
  MessageSquare,
  Star,
  Volume2,
  Wrench,
  AlertTriangle,
} from "lucide-react";
import FixesPanel from "./FixesPanel";

const PHASE_LABELS = {
  opening_roast: "Round 1 • Opening Roast",
  crossfire: "Round 2 • Agent Cross-Fire",
  real_fixes: "Round 3 • Real Fixes",
};

function renderTurnContent(content) {
  const parts = content.split(/(```[\s\S]*?```)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("```") && part.endsWith("```")) {
      const code = part.replace(/^```[a-zA-Z0-9_-]*\n?/, "").replace(/```$/, "");
      return (
        <pre key={idx} className="turn-code">
          <code>{code.trim()}</code>
        </pre>
      );
    }
    return <span key={idx}>{part}</span>;
  });
}

export default function BattleStage({
  battle,
  statusMessage,
  isBattling,
  speakingTurnId,
  onSpeakTurn,
  onVoteTurn,
}) {
  const [activeTab, setActiveTab] = useState("debate"); // "debate" | "fixes"

  if (!battle && !statusMessage) {
    return (
      <section className="card" style={{ textAlign: "center", padding: "48px 24px" }}>
        <Flame size={36} color="#ff543d" style={{ marginBottom: 10 }} />
        <h2>The Roast Stage Is Ready</h2>
        <p className="muted" style={{ maxWidth: 520, margin: "8px auto 0" }}>
          Paste any public GitHub repo above—or pick one from the Audience Queue on the right—to watch Rex &amp; Nova roast it live, debate each other, and drop real code fixes.
        </p>
      </section>
    );
  }

  const profile = battle?.repo_profile;
  const turns = battle?.turns || [];
  const fixes = battle?.fixes || [];

  return (
    <section className="card">
      <div className="stage-tabs">
        <button
          type="button"
          className={`tab-btn ${activeTab === "debate" ? "active" : ""}`}
          onClick={() => setActiveTab("debate")}
        >
          <MessageSquare size={15} />
          Live Roast Debate ({turns.length})
        </button>
        <button
          type="button"
          className={`tab-btn ${activeTab === "fixes" ? "active" : ""}`}
          onClick={() => setActiveTab("fixes")}
        >
          <Wrench size={15} color="#22c55e" />
          Real Fixes &amp; Patches ({fixes.length})
        </button>
      </div>

      {statusMessage && isBattling && (
        <div
          style={{
            padding: "10px 14px",
            borderRadius: 12,
            background: "rgba(0, 224, 255, 0.1)",
            border: "1px solid rgba(0, 224, 255, 0.25)",
            marginBottom: 14,
            fontSize: "0.86rem",
            color: "#bae6fd",
          }}
        >
          {statusMessage}
        </div>
      )}

      {profile && (
        <div className="xray-box">
          <div className="xray-top">
            <div className="xray-title">
              <Code2 size={18} color="#00e0ff" />
              <a
                href={profile.html_url}
                target="_blank"
                rel="noreferrer"
                style={{ color: "inherit", textDecoration: "none" }}
              >
                {profile.full_name}
              </a>
              <span className="file-chip">{profile.language}</span>
              <span className="file-chip">
                {profile.source_mode === "demo_fallback" ? "Built-In Demo Repo" : "Live GitHub Scan"}
              </span>
            </div>
            <div className="muted" style={{ display: "flex", gap: 12, fontSize: "0.8rem" }}>
              <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                <Star size={13} color="#f7b731" /> {profile.stars}
              </span>
              <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                <GitFork size={13} /> {profile.forks}
              </span>
              <span>{profile.total_lines_scanned} lines scanned</span>
            </div>
          </div>

          <div className="muted" style={{ fontSize: "0.83rem" }}>
            {profile.description}
          </div>

          {profile.findings?.length > 0 && (
            <div className="findings-strip">
              <span
                className="muted"
                style={{ fontSize: "0.75rem", display: "inline-flex", alignItems: "center", gap: 4 }}
              >
                <AlertTriangle size={13} color="#f7b731" /> Auto-detected sins:
              </span>
              {profile.findings.slice(0, 6).map((f, i) => (
                <span key={i} className={`finding-pill sev-${f.severity}`}>
                  {f.category} ({f.file_path}:{f.line})
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      {activeTab === "debate" ? (
        <div className="turns-stack">
          {turns.map((turn) => {
            const isSpeaking = speakingTurnId === turn.id;
            const initials = turn.agent === "rex" ? "RX" : "NV";
            return (
              <article
                key={turn.id}
                className={`turn-card ${turn.agent} ${isSpeaking ? "speaking" : ""}`}
              >
                <div className="turn-header">
                  <div className="agent-identity">
                    <div className={`avatar ${turn.agent}`}>{initials}</div>
                    <div>
                      <div style={{ fontWeight: 700, fontSize: "0.95rem" }}>
                        {turn.agent_name}
                      </div>
                      <div className="muted" style={{ fontSize: "0.74rem" }}>
                        {turn.agent_title}
                      </div>
                    </div>
                  </div>

                  <span className={`phase-badge ${turn.phase}`}>
                    {PHASE_LABELS[turn.phase] || turn.phase}
                  </span>
                </div>

                <div className="turn-body">{renderTurnContent(turn.content)}</div>

                <div className="turn-footer">
                  <div className="cited-files">
                    {(turn.cited_files || []).map((f) => (
                      <span key={f} className="file-chip">
                        {f}
                      </span>
                    ))}
                  </div>

                  <div className="turn-actions">
                    <button
                      type="button"
                      className="mini-btn"
                      onClick={() => onSpeakTurn(turn)}
                      title="Play Text-to-Speech for this roast turn"
                    >
                      {isSpeaking ? (
                        <span className="eq-bars">
                          <span />
                          <span />
                          <span />
                        </span>
                      ) : (
                        <Volume2 size={14} color="#00e0ff" />
                      )}
                      {isSpeaking ? "Speaking..." : "Speak"}
                    </button>

                    <button
                      type="button"
                      className="mini-btn hot"
                      onClick={() => onVoteTurn(turn.id)}
                      title="Vote this line as Best Roast!"
                    >
                      <Flame size={14} />
                      Best Roast ({turn.roast_votes})
                    </button>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      ) : (
        <FixesPanel fixes={fixes} isBattling={isBattling} />
      )}
    </section>
  );
}
