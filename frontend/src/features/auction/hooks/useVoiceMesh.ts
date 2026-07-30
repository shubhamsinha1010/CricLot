"use client";

import { useCallback, useEffect, useRef, useState } from "react";

const ICE_SERVERS: RTCIceServer[] = [
  { urls: "stun:stun.l.google.com:19302" },
  { urls: "stun:stun1.l.google.com:19302" },
];

export type VoiceWireMessage =
  | { event: "voice"; type: "join"; peer_id: string; name?: string | null }
  | { event: "voice"; type: "leave"; peer_id: string }
  | {
      event: "voice";
      type: "signal";
      peer_id: string;
      to: string;
      data: {
        sdp?: RTCSessionDescriptionInit;
        candidate?: RTCIceCandidateInit | null;
      };
    };

type VoiceOutbound =
  | { type: "join"; peer_id: string; name?: string | null }
  | { type: "leave"; peer_id: string }
  | {
      type: "signal";
      peer_id: string;
      to: string;
      data: {
        sdp?: RTCSessionDescriptionInit;
        candidate?: RTCIceCandidateInit | null;
      };
    };

type SendVoice = (message: VoiceOutbound) => void;

function newPeerId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `p-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

/**
 * Mesh voice over auction WS signaling + Google STUN (no paid TURN).
 * # ponytail: STUN-only; strict NATs may fail — friends can try phone hotspot.
 */
export function useVoiceMesh({
  sendVoice,
  attachVoiceHandler,
  displayName,
}: {
  sendVoice: SendVoice;
  attachVoiceHandler: (handler: ((msg: VoiceWireMessage) => void) | null) => void;
  displayName?: string;
}) {
  const [status, setStatus] = useState<"idle" | "live" | "error">("idle");
  const [muted, setMuted] = useState(true);
  const [peerCount, setPeerCount] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const peerIdRef = useRef(newPeerId());
  const localStreamRef = useRef<MediaStream | null>(null);
  const pcsRef = useRef(new Map<string, RTCPeerConnection>());
  const remoteAudioRef = useRef(new Map<string, HTMLAudioElement>());
  const aliveRef = useRef(false);

  const bumpPeers = useCallback(() => {
    setPeerCount(pcsRef.current.size);
  }, []);

  const cleanupPeer = useCallback((remoteId: string) => {
    const pc = pcsRef.current.get(remoteId);
    if (pc) {
      pc.onicecandidate = null;
      pc.ontrack = null;
      pc.close();
      pcsRef.current.delete(remoteId);
    }
    const audio = remoteAudioRef.current.get(remoteId);
    if (audio) {
      audio.srcObject = null;
      audio.remove();
      remoteAudioRef.current.delete(remoteId);
    }
    bumpPeers();
  }, [bumpPeers]);

  const leave = useCallback(() => {
    aliveRef.current = false;
    sendVoice({ type: "leave", peer_id: peerIdRef.current });
    for (const id of [...pcsRef.current.keys()]) {
      cleanupPeer(id);
    }
    localStreamRef.current?.getTracks().forEach((t) => t.stop());
    localStreamRef.current = null;
    setStatus("idle");
    setMuted(true);
    setPeerCount(0);
  }, [cleanupPeer, sendVoice]);

  const ensurePc = useCallback(
    (remoteId: string) => {
      let pc = pcsRef.current.get(remoteId);
      if (pc) return pc;

      pc = new RTCPeerConnection({ iceServers: ICE_SERVERS });
      pcsRef.current.set(remoteId, pc);
      bumpPeers();

      const stream = localStreamRef.current;
      if (stream) {
        for (const track of stream.getTracks()) {
          pc.addTrack(track, stream);
        }
      }

      pc.onicecandidate = (event) => {
        sendVoice({
          type: "signal",
          peer_id: peerIdRef.current,
          to: remoteId,
          data: { candidate: event.candidate ? event.candidate.toJSON() : null },
        });
      };

      pc.ontrack = (event) => {
        let audio = remoteAudioRef.current.get(remoteId);
        if (!audio) {
          audio = new Audio();
          audio.autoplay = true;
          audio.setAttribute("playsinline", "true");
          remoteAudioRef.current.set(remoteId, audio);
        }
        audio.srcObject = event.streams[0] ?? new MediaStream([event.track]);
        void audio.play().catch(() => undefined);
      };

      pc.onconnectionstatechange = () => {
        if (
          pc.connectionState === "failed" ||
          pc.connectionState === "closed" ||
          pc.connectionState === "disconnected"
        ) {
          // Keep disconnected briefly; failed → drop
          if (pc.connectionState === "failed" || pc.connectionState === "closed") {
            cleanupPeer(remoteId);
          }
        }
      };

      return pc;
    },
    [bumpPeers, cleanupPeer, sendVoice],
  );

  const makeOffer = useCallback(
    async (remoteId: string) => {
      const pc = ensurePc(remoteId);
      const offer = await pc.createOffer({ offerToReceiveAudio: true });
      await pc.setLocalDescription(offer);
      sendVoice({
        type: "signal",
        peer_id: peerIdRef.current,
        to: remoteId,
        data: { sdp: pc.localDescription ?? offer },
      });
    },
    [ensurePc, sendVoice],
  );

  useEffect(() => {
    const onVoice = (msg: VoiceWireMessage) => {
      if (!aliveRef.current) return;
      if (msg.peer_id === peerIdRef.current) return;

      if (msg.type === "join") {
        void makeOffer(msg.peer_id);
        return;
      }
      if (msg.type === "leave") {
        cleanupPeer(msg.peer_id);
        return;
      }
      if (msg.type === "signal" && msg.to === peerIdRef.current) {
        void (async () => {
          const pc = ensurePc(msg.peer_id);
          const { sdp, candidate } = msg.data;
          if (sdp?.type === "offer") {
            await pc.setRemoteDescription(sdp);
            const answer = await pc.createAnswer();
            await pc.setLocalDescription(answer);
            sendVoice({
              type: "signal",
              peer_id: peerIdRef.current,
              to: msg.peer_id,
              data: { sdp: pc.localDescription ?? answer },
            });
          } else if (sdp?.type === "answer") {
            if (!pc.currentRemoteDescription) {
              await pc.setRemoteDescription(sdp);
            }
          } else if (candidate) {
            try {
              await pc.addIceCandidate(candidate);
            } catch {
              /* ignore late candidates */
            }
          }
        })();
      }
    };

    attachVoiceHandler(onVoice);
    return () => attachVoiceHandler(null);
  }, [attachVoiceHandler, cleanupPeer, ensurePc, makeOffer, sendVoice]);

  useEffect(() => {
    return () => {
      if (aliveRef.current) {
        leave();
      }
    };
  }, [leave]);

  const join = useCallback(async () => {
    if (aliveRef.current) return;
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: true,
        video: false,
      });
      for (const track of stream.getAudioTracks()) {
        track.enabled = false; // start muted
      }
      localStreamRef.current = stream;
      aliveRef.current = true;
      setMuted(true);
      setStatus("live");
      sendVoice({
        type: "join",
        peer_id: peerIdRef.current,
        name: displayName?.trim() || null,
      });
    } catch {
      setStatus("error");
      setError("Mic permission denied or unavailable");
      aliveRef.current = false;
    }
  }, [displayName, sendVoice]);

  const toggleMute = useCallback(() => {
    const stream = localStreamRef.current;
    if (!stream || !aliveRef.current) return;
    const next = !muted;
    for (const track of stream.getAudioTracks()) {
      track.enabled = !next; // muted => disabled
    }
    setMuted(next);
  }, [muted]);

  return {
    status,
    muted,
    peerCount,
    error,
    join,
    leave,
    toggleMute,
  };
}
