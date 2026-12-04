import React, { useState } from "react";
import { Flame, Send, Settings2, Sparkles } from "lucide-react";

const QUICK_PICKS = [
  { label: "demo/spaghetti-flask-api", url: "https://github.com/demo/spaghetti-flask-api" },
  { label: "demo/legacy-react-todo", url: "https://github.com/demo/legacy-react-todo" },
  { label: "demo/node-crypto-mess", url: "https://github.com/demo/node-crypto-mess" },
  { label: "pallets/flask", url: "https://github.com/pallets/flask" },
];

export default function RepoLauncher({
  isBattling,
  onStartBattle,
  onSubmitQueue,
}) {
  const [repoUrl, setRepoUrl] = useState("https://github.com/demo/spaghetti-flask-api");
  const [submittedBy, setSubmittedBy] = useState("");
  const [pitch, setPitch] = useState("");
  const [mode, setMode] = useState("battle"); // "battle" | "queue"
  const [showLlmConfig, setShowLlmConfig] = useState(false);
  const [llmApiKey, setLlmApiKey] = useState("");
  const [llmBaseUrl, setLlmBaseUrl] = useState("");
  const [llmModel, setLlmModel] = useState("gpt-4o-mini");

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!repoUrl.trim()) return;

    if (mode === "battle") {
      onStartBattle({
        repo_url: repoUrl.trim(),
        submitted_by: submittedBy.trim() || "Stage Host",
        llm_api_key: llmApiKey.trim() || null,
        llm_base_url: llmBaseUrl.trim() || null,
        llm_model: llmModel.trim() || null,
      });
    } else {
      onSubmitQueue({
        repo_url: repoUrl.trim(),
        submitted_by: submittedBy.trim() || "Audience Member",
        pitch: pitch.trim() || "Please let Rex and Nova destroy this repo!",
      });
      setPitch("");
    }
  };

  return (
    <section className="card launcher-hero">
      <div className="launcher-head">
        <div>
          <h1>Throw a GitHub Repo Into the Pit</h1>
          <div className="muted">
            Two AutoGen personalities tear apart real files, argue over tradeoffs, then ship real patches.
          </div>
        </div>
        <div className="agent-duel-pills">
          <span className="tag-rex">REX: Security &amp; Systems</span>
          <span className="muted">vs</span>
          <span className="tag-nova">NOVA: DX &amp; Modernity</span>
        </div>
      </div>

      <form className="launcher-form" onSubmit={handleSubmit}>
        <div className="input-row">
          <input
            type="text"
            className="text-input"
            placeholder="https://github.com/owner/repo or owner/repo"
            value={repoUrl}
            onChange={(e) => setRepoUrl(e.target.value)}
            required
          />
          <input
            type="text"
            className="text-input compact"
            style={{ maxWidth: 200 }}
            placeholder="Your handle (optional)"
            value={submittedBy}
            onChange={(e) => setSubmittedBy(e.target.value)}
          />
        </div>

        {mode === "queue" && (
          <input
            type="text"
            className="text-input compact"
            placeholder="Audience pitch: why does this repo deserve to be roasted?"
            value={pitch}
            onChange={(e) => setPitch(e.target.value)}
          />
        )}

        <div className="input-row" style={{ alignItems: "center", justifyContent: "space-between" }}>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button
              type="button"
              className={`tab-btn ${mode === "battle" ? "active" : ""}`}
              onClick={() => setMode("battle")}
            >
              <Flame size={15} color="#ff543d" />
              Roast Immediately
            </button>
            <button
              type="button"
              className={`tab-btn ${mode === "queue" ? "active" : ""}`}
              onClick={() => setMode("queue")}
            >
              <Sparkles size={15} color="#f7b731" />
              Submit to Audience Queue
            </button>
            <button
              type="button"
              className="tab-btn"
              onClick={() => setShowLlmConfig((s) => !s)}
            >
              <Settings2 size={15} />
              LLM Key (Optional)
            </button>
          </div>

          <button type="submit" className="btn-primary" disabled={isBattling}>
            {mode === "battle" ? (
              <>
                <Flame size={16} />
                {isBattling ? "Roast in Progress..." : "Start Roast Battle"}
              </>
            ) : (
              <>
                <Send size={15} />
                Submit to Audience Pit
              </>
            )}
          </button>
        </div>

        {showLlmConfig && (
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))",
              gap: 8,
              padding: 12,
              borderRadius: 12,
              background: "rgba(0,0,0,0.28)",
              border: "1px solid var(--border-subtle)",
            }}
          >
            <input
              type="password"
              className="text-input compact"
              placeholder="OpenAI / Gemini API Key (optional)"
              value={llmApiKey}
              onChange={(e) => setLlmApiKey(e.target.value)}
            />
            <input
              type="text"
              className="text-input compact"
              placeholder="Base URL (blank=OpenAI, or Gemini endpoint)"
              value={llmBaseUrl}
              onChange={(e) => setLlmBaseUrl(e.target.value)}
            />
            <input
              type="text"
              className="text-input compact"
              placeholder="Model (e.g. gpt-4o-mini, gemini-2.5-flash)"
              value={llmModel}
              onChange={(e) => setLlmModel(e.target.value)}
            />
          </div>
        )}

        <div className="quick-picks">
          <span className="muted" style={{ fontSize: "0.78rem" }}>Quick picks:</span>
          {QUICK_PICKS.map((item) => (
            <button
              key={item.label}
              type="button"
              className="chip-btn"
              onClick={() => setRepoUrl(item.url)}
            >
              {item.label}
            </button>
          ))}
        </div>
      </form>
    </section>
  );
}
