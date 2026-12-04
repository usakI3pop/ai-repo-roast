import { requestBackendTTS } from "../api";

let activeAudio = null;
let activeUrl = null;

function cleanSpeechText(raw) {
  return raw
    .replace(/```[\s\S]*?```/g, " Check the patch on screen. ")
    .replace(/`/g, "")
    .replace(/[*_#>~]+/g, "")
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, 1200);
}

export function stopSpeaking() {
  if (activeAudio) {
    activeAudio.pause();
    activeAudio.currentTime = 0;
    activeAudio = null;
  }
  if (activeUrl) {
    URL.revokeObjectURL(activeUrl);
    activeUrl = null;
  }
  if (typeof window !== "undefined" && "speechSynthesis" in window) {
    window.speechSynthesis.cancel();
  }
}

function speakWithWebSpeech(text, agent) {
  return new Promise((resolve) => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) {
      resolve("unsupported");
      return;
    }

    const synth = window.speechSynthesis;
    synth.cancel();

    const utterance = new SpeechSynthesisUtterance(cleanSpeechText(text));
    const voices = synth.getVoices();

    if (agent === "rex") {
      utterance.pitch = 0.78;
      utterance.rate = 0.98;
      const male = voices.find((v) =>
        /david|daniel|alex|george|guy|mark|james|male/i.test(v.name)
      );
      if (male) utterance.voice = male;
    } else {
      utterance.pitch = 1.18;
      utterance.rate = 1.08;
      const female = voices.find((v) =>
        /zira|samantha|victoria|karen|aria|jenny|female/i.test(v.name)
      );
      if (female) utterance.voice = female;
    }

    utterance.onend = () => resolve("browser");
    utterance.onerror = () => resolve("browser");
    synth.speak(utterance);
  });
}

/**
 * Hybrid Text-to-Speech player:
 * 1. Tries FastAPI /api/tts neural/SAPI audio synthesis.
 * 2. Falls back cleanly to browser Web Speech API with distinct Rex/Nova voice profiles.
 */
export async function speakRoastTurn(text, agent, onStart, onEnd) {
  stopSpeaking();
  if (onStart) onStart();

  try {
    const blob = await requestBackendTTS(text, agent);
    const url = URL.createObjectURL(blob);
    activeUrl = url;
    const audio = new Audio(url);
    activeAudio = audio;

    await new Promise((resolve) => {
      audio.onended = resolve;
      audio.onerror = resolve;
      audio.play().catch(resolve);
    });
    stopSpeaking();
    if (onEnd) onEnd("server");
    return "server";
  } catch {
    const mode = await speakWithWebSpeech(text, agent);
    if (onEnd) onEnd(mode);
    return mode;
  }
}
