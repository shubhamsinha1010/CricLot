"use client";

import dynamic from "next/dynamic";

import type { VoiceWireMessage } from "@/features/auction/hooks/useVoiceMesh";

type VoiceChatDockProps = {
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
};

/** Defer WebRTC mesh until the dock mounts / user engages Mic. */
export const VoiceChatDockLazy = dynamic(
  () =>
    import("@/features/auction/components/VoiceChatDock").then(
      (mod) => mod.VoiceChatDock,
    ),
  {
    ssr: false,
    loading: () => (
      <span className="inline-flex rounded-full border border-[var(--line)] px-2.5 py-1 text-xs text-[var(--muted)]">
        Mic
      </span>
    ),
  },
);

export type { VoiceChatDockProps };
