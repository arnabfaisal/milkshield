import type { AdvisoryTier } from "@/types/api";

declare global {
  interface Window {
    webkitAudioContext?: typeof AudioContext;
  }
}

/**
 * Plays a deterministic pre-recorded Bangla .ogg audio clip via HTMLAudioElement.
 * Falls back to a deterministic Web Audio API semantic chime if audio playback
 * is blocked or unavailable in headless/constrained environments.
 */
export async function playBanglaAlert(
  audioPath: string,
  tier: AdvisoryTier,
  onEnd?: () => void
): Promise<{ mode: "ogg" | "chime" }> {
  if (typeof window === "undefined") {
    onEnd?.();
    return { mode: "chime" };
  }

  try {
    const audio = new Audio(audioPath);
    audio.preload = "auto";
    await new Promise<void>((resolve, reject) => {
      audio.onended = () => {
        onEnd?.();
        resolve();
      };
      audio.onerror = () => reject(new Error("Audio load failed"));
      const playPromise = audio.play();
      if (playPromise) {
        playPromise.catch(reject);
      }
    });
    onEnd?.();
    return { mode: "ogg" };
  } catch {
    await playSemanticChime(tier);
    onEnd?.();
    return { mode: "chime" };
  }
}

async function playSemanticChime(tier: AdvisoryTier): Promise<void> {
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtx) {
    throw new Error("Bangla audio and Web Audio fallback are unavailable");
  }
  const ctx = new AudioCtx();
  const now = ctx.currentTime;
  const freqs =
    tier === "RED"
      ? [520, 390, 520]
      : tier === "AMBER"
        ? [440, 494]
        : tier === "ABSTAIN"
          ? [370, 370]
          : [523, 659];

  freqs.forEach((freq, idx) => {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(freq, now + idx * 0.16);
    gain.gain.setValueAtTime(0.08, now + idx * 0.16);
    gain.gain.exponentialRampToValueAtTime(0.001, now + idx * 0.16 + 0.14);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(now + idx * 0.16);
    osc.stop(now + idx * 0.16 + 0.15);
  });
  await new Promise<void>((resolve) => {
    window.setTimeout(resolve, 900);
  });
  await ctx.close();
}
