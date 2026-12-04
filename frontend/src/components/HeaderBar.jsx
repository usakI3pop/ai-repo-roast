import React from "react";
import { Flame, Volume2, VolumeX, Cpu, Trophy } from "lucide-react";

export default function HeaderBar({
  health,
  autoTTS,
  onToggleAutoTTS,
  isSpeaking,
  onStopAudio,
  leaderboard,
}) {
  return (
    <header className="header-bar">
      <div className="brand-group">
        <div className="brand-badge">
          <Flame size={22} />
        </div>
        <div>
          <div className="brand-title">Code Roast Battle</div>
          <div className="brand-sub">
            AutoGen Multi-Agent Debate Arena • FastAPI + React + TTS
          </div>
        </div>
      </div>

      <div className="header-controls">
        <span className="pill-stat" title="Active AutoGen backend engine">
          <Cpu size={14} color="#00e0ff" />
          {health?.llm_model || "AutoGen Ready"}
        </span>

        {leaderboard && (
          <span className="pill-stat">
            <Trophy size={14} color="#f7b731" />
            Rex {leaderboard.rex_wins} — {leaderboard.nova_wins} Nova
          </span>
        )}

        <button
          type="button"
          className={`tts-toggle ${autoTTS ? "active" : ""}`}
          onClick={onToggleAutoTTS}
          title="Automatically narrate each roast turn aloud"
        >
          {autoTTS ? <Volume2 size={15} /> : <VolumeX size={15} />}
          {autoTTS ? "Auto-Voice ON" : "Auto-Voice OFF"}
        </button>

        {isSpeaking && (
          <button type="button" className="mini-btn hot" onClick={onStopAudio}>
            Stop Audio
          </button>
        )}
      </div>
    </header>
  );
}
