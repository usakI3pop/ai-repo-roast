import React, { useEffect, useRef, useState } from "react";
import {
  fetchBattle,
  fetchHealth,
  fetchLeaderboard,
  fetchQueue,
  streamRoastBattle,
  submitToQueue,
  upvoteQueueItem,
  voteTurnLine,
  voteWinner,
} from "./api";
import { speakRoastTurn, stopSpeaking } from "./utils/speech";
import HeaderBar from "./components/HeaderBar";
import RepoLauncher from "./components/RepoLauncher";
import BattleStage from "./components/BattleStage";
import VotePanel from "./components/VotePanel";
import AudienceQueue from "./components/AudienceQueue";
import Leaderboard from "./components/Leaderboard";

export default function App() {
  const [health, setHealth] = useState(null);
  const [queue, setQueue] = useState([]);
  const [leaderboard, setLeaderboard] = useState(null);
  const [battle, setBattle] = useState(null);
  const [isBattling, setIsBattling] = useState(false);
  const [statusMessage, setStatusMessage] = useState("");
  const [errorMsg, setErrorMsg] = useState("");
  const [autoTTS, setAutoTTS] = useState(true);
  const [speakingTurnId, setSpeakingTurnId] = useState(null);

  const speechQueueRef = useRef([]);
  const speakingActiveRef = useRef(false);
  const autoTTSRef = useRef(autoTTS);

  useEffect(() => {
    autoTTSRef.current = autoTTS;
  }, [autoTTS]);

  const refreshSidebarData = async () => {
    try {
      const [q, lb] = await Promise.all([fetchQueue(), fetchLeaderboard()]);
      setQueue(q);
      setLeaderboard(lb);
    } catch {
      // ignore transient refresh failure
    }
  };

  useEffect(() => {
    fetchHealth().then(setHealth).catch(() => {});
    refreshSidebarData();
    return () => stopSpeaking();
  }, []);

  const drainSpeechQueue = async () => {
    if (speakingActiveRef.current) return;
    speakingActiveRef.current = true;
    while (speechQueueRef.current.length > 0 && autoTTSRef.current) {
      const nextTurn = speechQueueRef.current.shift();
      await speakRoastTurn(
        nextTurn.content,
        nextTurn.agent,
        () => setSpeakingTurnId(nextTurn.id),
        () => setSpeakingTurnId(null)
      );
    }
    speakingActiveRef.current = false;
  };

  const enqueueSpeech = (turn) => {
    if (!autoTTSRef.current) return;
    speechQueueRef.current.push(turn);
    drainSpeechQueue();
  };

  const handleStopAudio = () => {
    speechQueueRef.current = [];
    speakingActiveRef.current = false;
    stopSpeaking();
    setSpeakingTurnId(null);
  };

  const handleSpeakTurn = async (turn) => {
    speechQueueRef.current = [];
    await speakRoastTurn(
      turn.content,
      turn.agent,
      () => setSpeakingTurnId(turn.id),
      () => setSpeakingTurnId(null)
    );
  };

  const handleStartBattle = async (payload) => {
    handleStopAudio();
    setErrorMsg("");
    setIsBattling(true);
    setStatusMessage("Connecting to AutoGen Roast Arena...");
    setBattle(null);

    try {
      await streamRoastBattle(payload, {
        onStatus: (data) => setStatusMessage(data.message),
        onBattleStarted: (data) => {
          setBattle({
            id: data.battle_id,
            repo_url: data.repo_profile.html_url,
            repo_full_name: data.repo_profile.full_name,
            submitted_by: data.submitted_by,
            status: "running",
            engine_mode: "AutoGen",
            repo_profile: data.repo_profile,
            turns: [],
            fixes: [],
            votes_rex: 0,
            votes_nova: 0,
            total_line_votes: 0,
          });
          setStatusMessage("Rex & Nova are reading your code...");
        },
        onEngine: (data) => {
          setBattle((prev) => (prev ? { ...prev, engine_mode: data.engine_mode } : prev));
        },
        onTurn: (turn) => {
          setBattle((prev) =>
            prev ? { ...prev, turns: [...prev.turns, turn] } : prev
          );
          if (turn.phase !== "real_fixes") {
            enqueueSpeech(turn);
          }
        },
        onComplete: (data) => {
          setBattle(data.battle);
          setStatusMessage("");
          setIsBattling(false);
          refreshSidebarData();
        },
        onError: (data) => {
          setErrorMsg(data.message || "Battle stream encountered an error.");
          setIsBattling(false);
          setStatusMessage("");
        },
      });
    } catch (err) {
      setErrorMsg(err.message);
      setIsBattling(false);
      setStatusMessage("");
    }
  };

  const handleSubmitQueue = async (payload) => {
    setErrorMsg("");
    try {
      await submitToQueue(payload);
      await refreshSidebarData();
    } catch (err) {
      setErrorMsg(err.message);
    }
  };

  const handleUpvoteQueue = async (itemId) => {
    try {
      const updated = await upvoteQueueItem(itemId);
      setQueue((prev) =>
        prev
          .map((q) => (q.id === itemId ? updated : q))
          .sort((a, b) => b.upvotes - a.upvotes)
      );
    } catch (err) {
      setErrorMsg(err.message);
    }
  };

  const handleBattleQueueItem = (item) => {
    handleStartBattle({
      repo_url: item.repo_url,
      submitted_by: item.submitted_by,
      queue_item_id: item.id,
    });
  };

  const handleVoteWinner = async (agent) => {
    if (!battle) return;
    try {
      const updated = await voteWinner(battle.id, agent);
      setBattle(updated);
      refreshSidebarData();
    } catch (err) {
      setErrorMsg(err.message);
    }
  };

  const handleVoteTurn = async (turnId) => {
    if (!battle) return;
    try {
      const updated = await voteTurnLine(battle.id, turnId, "fire");
      setBattle((prev) => {
        if (!prev) return prev;
        const nextTurns = prev.turns.map((t) =>
          t.id === turnId ? { ...t, roast_votes: updated.roast_votes } : t
        );
        return {
          ...prev,
          turns: nextTurns,
          total_line_votes: nextTurns.reduce((acc, t) => acc + t.roast_votes, 0),
        };
      });
      refreshSidebarData();
    } catch (err) {
      setErrorMsg(err.message);
    }
  };

  const handleSelectBattle = async (battleId) => {
    handleStopAudio();
    setErrorMsg("");
    try {
      const loaded = await fetchBattle(battleId);
      setBattle(loaded);
    } catch (err) {
      setErrorMsg(err.message);
    }
  };

  return (
    <div className="app-shell">
      <HeaderBar
        health={health}
        autoTTS={autoTTS}
        onToggleAutoTTS={() => {
          const next = !autoTTS;
          setAutoTTS(next);
          if (!next) handleStopAudio();
        }}
        isSpeaking={speakingTurnId !== null}
        onStopAudio={handleStopAudio}
        leaderboard={leaderboard}
      />

      {errorMsg && <div className="error-banner">{errorMsg}</div>}

      <div className="arena-grid">
        <div>
          <RepoLauncher
            isBattling={isBattling}
            onStartBattle={handleStartBattle}
            onSubmitQueue={handleSubmitQueue}
          />
          <div style={{ marginTop: 18 }}>
            <BattleStage
              battle={battle}
              statusMessage={statusMessage}
              isBattling={isBattling}
              speakingTurnId={speakingTurnId}
              onSpeakTurn={handleSpeakTurn}
              onVoteTurn={handleVoteTurn}
            />
          </div>
        </div>

        <aside>
          <VotePanel battle={battle} onVoteWinner={handleVoteWinner} />
          <AudienceQueue
            queue={queue}
            isBattling={isBattling}
            onUpvote={handleUpvoteQueue}
            onBattleQueueItem={handleBattleQueueItem}
          />
          <Leaderboard
            leaderboard={leaderboard}
            activeBattleId={battle?.id}
            onSelectBattle={handleSelectBattle}
          />
        </aside>
      </div>
    </div>
  );
}
