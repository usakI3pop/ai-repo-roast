const API_BASE = import.meta.env.VITE_API_BASE || "";

async function handleJson(res) {
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      detail = data.detail || data.message || detail;
    } catch {
      // ignore json parse failure
    }
    throw new Error(detail);
  }
  return res.json();
}

export async function fetchHealth() {
  const res = await fetch(`${API_BASE}/api/health`);
  return handleJson(res);
}

export async function fetchQueue() {
  const res = await fetch(`${API_BASE}/api/queue`);
  return handleJson(res);
}

export async function submitToQueue(payload) {
  const res = await fetch(`${API_BASE}/api/queue`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleJson(res);
}

export async function upvoteQueueItem(itemId) {
  const res = await fetch(`${API_BASE}/api/queue/${itemId}/upvote`, {
    method: "POST",
  });
  return handleJson(res);
}

export async function fetchLeaderboard() {
  const res = await fetch(`${API_BASE}/api/leaderboard`);
  return handleJson(res);
}

export async function fetchBattle(battleId) {
  const res = await fetch(`${API_BASE}/api/battles/${battleId}`);
  return handleJson(res);
}

export async function voteWinner(battleId, agent) {
  const res = await fetch(`${API_BASE}/api/battles/${battleId}/vote`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ agent }),
  });
  return handleJson(res);
}

export async function voteTurnLine(battleId, turnId, reaction = "fire") {
  const res = await fetch(`${API_BASE}/api/battles/${battleId}/turns/${turnId}/vote`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ reaction }),
  });
  return handleJson(res);
}

export async function streamRoastBattle(payload, handlers) {
  const res = await fetch(`${API_BASE}/api/battles/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!res.ok || !res.body) {
    throw new Error(`Failed to start battle stream (${res.status})`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const chunks = buffer.split("\n\n");
    buffer = chunks.pop() || "";

    for (const chunk of chunks) {
      const lines = chunk.split("\n");
      let eventName = "message";
      let dataStr = "";
      for (const line of lines) {
        if (line.startsWith("event:")) {
          eventName = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          dataStr += line.slice(5).trim();
        }
      }
      if (!dataStr) continue;
      let parsed;
      try {
        parsed = JSON.parse(dataStr);
      } catch {
        continue;
      }

      if (eventName === "status" && handlers.onStatus) handlers.onStatus(parsed);
      if (eventName === "battle_started" && handlers.onBattleStarted) handlers.onBattleStarted(parsed);
      if (eventName === "engine" && handlers.onEngine) handlers.onEngine(parsed);
      if (eventName === "turn" && handlers.onTurn) handlers.onTurn(parsed);
      if (eventName === "complete" && handlers.onComplete) handlers.onComplete(parsed);
      if (eventName === "error" && handlers.onError) handlers.onError(parsed);
    }
  }
}

export async function requestBackendTTS(text, agent) {
  const res = await fetch(`${API_BASE}/api/tts`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, agent }),
  });
  if (!res.ok) {
    throw new Error(`TTS HTTP ${res.status}`);
  }
  return res.blob();
}
