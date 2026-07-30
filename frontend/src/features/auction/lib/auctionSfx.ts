const MUTE_KEY = "criclot:sfx-muted";
const MUTE_EVENT = "criclot:sfx-mute-change";

let audioCtx: AudioContext | null = null;
let unlocked = false;

function getAudioContext(): AudioContext | null {
  if (typeof window === "undefined") return null;
  const Ctx =
    window.AudioContext ||
    (window as unknown as { webkitAudioContext?: typeof AudioContext })
      .webkitAudioContext;
  if (!Ctx) return null;
  if (!audioCtx) audioCtx = new Ctx();
  return audioCtx;
}

export function isAuctionSfxMuted(): boolean {
  if (typeof window === "undefined") return false;
  return window.localStorage.getItem(MUTE_KEY) === "1";
}

export function setAuctionSfxMuted(muted: boolean): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(MUTE_KEY, muted ? "1" : "0");
  window.dispatchEvent(
    new CustomEvent(MUTE_EVENT, { detail: { muted } }),
  );
}

export function subscribeAuctionSfxMute(
  listener: (muted: boolean) => void,
): () => void {
  const handler = () => listener(isAuctionSfxMuted());
  window.addEventListener(MUTE_EVENT, handler);
  window.addEventListener("storage", handler);
  return () => {
    window.removeEventListener(MUTE_EVENT, handler);
    window.removeEventListener("storage", handler);
  };
}

/** Call after a user gesture so later sold cues can play on display TVs. */
export async function unlockAuctionAudio(): Promise<void> {
  const ctx = getAudioContext();
  if (!ctx) return;
  if (ctx.state === "suspended") {
    try {
      await ctx.resume();
    } catch {
      return;
    }
  }
  unlocked = ctx.state === "running";
}

function tone(
  ctx: AudioContext,
  {
    frequency,
    start,
    duration,
    gain = 0.12,
    type = "sine",
  }: {
    frequency: number;
    start: number;
    duration: number;
    gain?: number;
    type?: OscillatorType;
  },
): void {
  const osc = ctx.createOscillator();
  const amp = ctx.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(frequency, start);
  amp.gain.setValueAtTime(0.0001, start);
  amp.gain.exponentialRampToValueAtTime(gain, start + 0.015);
  amp.gain.exponentialRampToValueAtTime(0.0001, start + duration);
  osc.connect(amp);
  amp.connect(ctx.destination);
  osc.start(start);
  osc.stop(start + duration + 0.02);
}

export type RevealCueKind = "sold" | "unsold";

const recentCueAt = new Map<string, number>();

function playRevealCueNow(ctx: AudioContext, kind: RevealCueKind): void {
  unlocked = true;
  const t0 = ctx.currentTime;

  if (kind === "sold") {
    tone(ctx, {
      frequency: 980,
      start: t0,
      duration: 0.09,
      gain: 0.16,
      type: "triangle",
    });
    tone(ctx, {
      frequency: 220,
      start: t0 + 0.07,
      duration: 0.28,
      gain: 0.22,
      type: "sine",
    });
    tone(ctx, {
      frequency: 110,
      start: t0 + 0.1,
      duration: 0.35,
      gain: 0.14,
      type: "sine",
    });
    if (typeof navigator !== "undefined" && "vibrate" in navigator) {
      try {
        navigator.vibrate([40, 30, 80]);
      } catch {
        /* ignore */
      }
    }
    return;
  }

  tone(ctx, {
    frequency: 360,
    start: t0,
    duration: 0.16,
    gain: 0.08,
    type: "sine",
  });
  tone(ctx, {
    frequency: 240,
    start: t0 + 0.14,
    duration: 0.22,
    gain: 0.06,
    type: "sine",
  });
}

export function playRevealCue(
  kind: RevealCueKind,
  dedupeKey?: string,
): void {
  if (typeof window === "undefined" || isAuctionSfxMuted()) return;
  if (dedupeKey) {
    const now = Date.now();
    const last = recentCueAt.get(dedupeKey) ?? 0;
    if (now - last < 2500) return;
    recentCueAt.set(dedupeKey, now);
  }
  const ctx = getAudioContext();
  if (!ctx) return;
  if (ctx.state !== "running") {
    void ctx.resume().then(() => {
      if (ctx.state === "running" && !isAuctionSfxMuted()) {
        playRevealCueNow(ctx, kind);
      }
    });
    return;
  }
  playRevealCueNow(ctx, kind);
}

export function isAuctionAudioUnlocked(): boolean {
  return unlocked && audioCtx?.state === "running";
}
