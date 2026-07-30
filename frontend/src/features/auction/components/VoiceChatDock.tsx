"use client";

import { useVoiceMesh, type VoiceWireMessage } from "@/features/auction/hooks/useVoiceMesh";

export function VoiceChatDock({
  sendVoice,
  attachVoiceHandler,
  displayName,
  className = "",
}: {
  sendVoice: (message: {
    type: string;
    peer_id: string;
    name?: string | null;
    to?: string;
    data?: {
      sdp?: RTCSessionDescriptionInit;
      candidate?: RTCIceCandidateInit | null;
    };
  }) => void;
  attachVoiceHandler: (
    handler: ((msg: VoiceWireMessage) => void) | null,
  ) => void;
  displayName?: string;
  className?: string;
}) {
  const { status, muted, peerCount, error, join, leave, toggleMute } =
    useVoiceMesh({ sendVoice, attachVoiceHandler, displayName });

  const label =
    status === "idle" || status === "error"
      ? "Mic"
      : muted
        ? "Mic off"
        : "Mic on";

  const title =
    error ??
    (status === "idle"
      ? "Join room voice"
      : muted
        ? "Unmute microphone"
        : "Mute microphone");

  return (
    <span className={`inline-flex flex-wrap items-center gap-1 ${className}`}>
      <button
        type="button"
        className={`rounded-full border px-2.5 py-1 text-xs transition ${
          status === "live" && !muted
            ? "border-[var(--success)]/50 text-[var(--success)]"
            : "border-[var(--line)] text-[var(--muted)] hover:border-[var(--accent)] hover:text-[var(--cream)]"
        }`}
        aria-pressed={status === "live" && !muted}
        aria-label={title}
        title={title}
        onClick={() => {
          if (status !== "live") {
            void join();
            return;
          }
          toggleMute();
        }}
      >
        {label}
      </button>
      {status === "live" && (
        <>
          <button
            type="button"
            className="rounded-full border border-[var(--line)] px-2 py-1 text-xs text-[var(--muted)] transition hover:border-[var(--danger)] hover:text-[var(--danger)]"
            aria-label="Leave voice"
            title="Leave voice"
            onClick={leave}
          >
            Leave
          </button>
          {peerCount > 0 && (
            <span className="text-[10px] text-[var(--muted)]">
              {peerCount} linked
            </span>
          )}
        </>
      )}
      {error && (
        <span className="text-[10px] text-[var(--danger)]">{error}</span>
      )}
    </span>
  );
}
