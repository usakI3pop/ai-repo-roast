import React, { useState } from "react";
import { Check, Copy, Wrench } from "lucide-react";

export default function FixesPanel({ fixes, isBattling }) {
  const [copiedId, setCopiedId] = useState(null);

  if (!fixes || fixes.length === 0) {
    return (
      <div className="muted" style={{ padding: "24px 8px", textAlign: "center" }}>
        {isBattling
          ? "Agents are still arguing! Real before/after patches arrive in Round 3..."
          : "No fixes generated yet."}
      </div>
    );
  }

  const handleCopy = async (fix) => {
    try {
      await navigator.clipboard.writeText(fix.after_code);
      setCopiedId(fix.id);
      setTimeout(() => setCopiedId(null), 1600);
    } catch {
      // ignore clipboard errors
    }
  };

  return (
    <div>
      {fixes.map((fix) => (
        <div key={fix.id} className="fix-card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 10 }}>
            <div>
              <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                <Wrench size={15} color="#22c55e" />
                <strong>{fix.title}</strong>
                <span className={`finding-pill sev-${fix.severity}`}>{fix.severity}</span>
                <span className="file-chip">{fix.file_path}</span>
              </div>
              <p className="muted" style={{ margin: "6px 0 0", fontSize: "0.84rem" }}>
                Proposed by{" "}
                <strong style={{ color: fix.agent === "rex" ? "#ff543d" : "#00e0ff" }}>
                  {fix.agent === "rex" ? "Rex Sterling" : "Nova Vance"}
                </strong>{" "}
                — {fix.explanation}
              </p>
            </div>

            <button type="button" className="mini-btn" onClick={() => handleCopy(fix)}>
              {copiedId === fix.id ? <Check size={14} color="#22c55e" /> : <Copy size={14} />}
              {copiedId === fix.id ? "Copied" : "Copy Fix"}
            </button>
          </div>

          <div className="diff-grid">
            <div className="diff-box before">
              <span className="diff-label" style={{ color: "#ff543d" }}>
                Before (Roasted)
              </span>
              <pre style={{ margin: 0, fontSize: "0.78rem", color: "#fecaca" }}>
                <code>{fix.before_code}</code>
              </pre>
            </div>
            <div className="diff-box after">
              <span className="diff-label" style={{ color: "#22c55e" }}>
                After (Production Patch)
              </span>
              <pre style={{ margin: 0, fontSize: "0.78rem", color: "#bbf7d0" }}>
                <code>{fix.after_code}</code>
              </pre>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
