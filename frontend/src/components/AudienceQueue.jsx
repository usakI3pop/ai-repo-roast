import React from "react";
import { ArrowBigUp, Flame, Users } from "lucide-react";

export default function AudienceQueue({
  queue,
  isBattling,
  onUpvote,
  onBattleQueueItem,
}) {
  return (
    <section className="card">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <h3 style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <Users size={18} color="#f7b731" />
          Audience Repo Queue
        </h3>
        <span className="muted" style={{ fontSize: "0.78rem" }}>
          Upvote to battle next
        </span>
      </div>

      {queue.length === 0 ? (
        <p className="muted" style={{ marginTop: 12 }}>
          No repos queued yet. Submit one above!
        </p>
      ) : (
        queue.map((item) => (
          <div key={item.id} className="queue-item">
            <div className="queue-top">
              <div>
                <div className="queue-repo">{item.repo_full_name}</div>
                <div className="muted" style={{ fontSize: "0.74rem" }}>
                  Submitted by {item.submitted_by}
                </div>
              </div>
              <span className={`status-pill status-${item.status}`}>{item.status}</span>
            </div>

            {item.pitch && <div className="queue-pitch">“{item.pitch}”</div>}

            <div className="queue-actions">
              <button
                type="button"
                className="mini-btn"
                onClick={() => onUpvote(item.id)}
              >
                <ArrowBigUp size={15} color="#f7b731" />
                {item.upvotes} Votes
              </button>

              <button
                type="button"
                className="mini-btn hot"
                disabled={isBattling}
                onClick={() => onBattleQueueItem(item)}
              >
                <Flame size={14} />
                {item.status === "roasted" ? "Re-Roast" : "Roast Now"}
              </button>
            </div>
          </div>
        ))
      )}
    </section>
  );
}
