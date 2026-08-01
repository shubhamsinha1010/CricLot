"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { getAuctionState } from "@/features/tournament/api";
import { getWsBaseUrl } from "@/lib/config";
import type {
  AuctionReaction,
  AuctionReactionEmoji,
  AuctionState,
  BidPlacedPatch,
  ChatMessage,
  VoiceWsMessage,
  WsMessage,
} from "@/lib/api/types";
import { AUCTION_REACTION_EMOJIS } from "@/lib/api/types";
import type { VoiceWireMessage } from "@/features/auction/hooks/useVoiceMesh";

const RECONNECT_BASE_MS = 1000;
const RECONNECT_MAX_MS = 12_000;
const MAX_VISIBLE_REACTIONS = 28;
const REACTION_TTL_MS = 2800;
const MAX_CHAT_MESSAGES = 80;

export type AuctionConnection = "connecting" | "connected" | "reconnecting";

type FloatingReaction = AuctionReaction & { lane: number };

/**
 * Subscribes to auction WebSocket; falls back to REST snapshot on connect.
 * Server is source of truth — local state is replaced on every event.
 */
export function useAuctionRoom(auctionId: number) {
  const [state, setState] = useState<AuctionState | null>(null);
  const [connection, setConnection] =
    useState<AuctionConnection>("connecting");
  const [error, setError] = useState<string | null>(null);
  const [reconnectedAt, setReconnectedAt] = useState<number | null>(null);
  const [reactions, setReactions] = useState<FloatingReaction[]>([]);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const wsRef = useRef<WebSocket | null>(null);
  const closedRef = useRef(false);
  const everConnectedRef = useRef(false);
  const skipAutoReconnectRef = useRef(false);
  const reconnectTimerRef = useRef<ReturnType<typeof setTimeout> | undefined>(
    undefined,
  );
  const reconnectAttemptRef = useRef(0);
  const connectRef = useRef<() => void>(() => undefined);
  const voiceHandlerRef = useRef<((msg: VoiceWireMessage) => void) | null>(
    null,
  );

  const applyState = useCallback((next: AuctionState) => {
    setState(next);
    setError(null);
  }, []);

  const applyBidPatch = useCallback((patch: BidPlacedPatch) => {
    setState((prev) => {
      if (!prev) return prev;
      const caps = new Map(patch.teams.map((team) => [team.id, team]));
      return {
        ...prev,
        server_time: patch.server_time,
        current_lot: patch.current_lot,
        teams: prev.teams.map((team) => {
          const cap = caps.get(team.id);
          if (!cap) return team;
          return {
            ...team,
            max_bid: cap.max_bid,
            can_bid: cap.can_bid,
          };
        }),
      };
    });
    setError(null);
  }, []);

  const pushReaction = useCallback((reaction: AuctionReaction) => {
    const lane = Math.random();
    setReactions((current) => {
      const next = [...current, { ...reaction, lane }];
      return next.slice(-MAX_VISIBLE_REACTIONS);
    });
    window.setTimeout(() => {
      setReactions((current) =>
        current.filter((item) => item.id !== reaction.id),
      );
    }, REACTION_TTL_MS);
  }, []);

  const sendReaction = useCallback((emoji: AuctionReactionEmoji) => {
    if (!AUCTION_REACTION_EMOJIS.includes(emoji)) return;
    const ws = wsRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    ws.send(JSON.stringify({ event: "reaction", emoji }));
  }, []);

  const sendChat = useCallback((text: string, name?: string) => {
    const trimmed = text.trim();
    if (!trimmed) return;
    const ws = wsRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    ws.send(
      JSON.stringify({
        event: "chat",
        text: trimmed.slice(0, 280),
        name: name?.trim().slice(0, 40) || undefined,
      }),
    );
  }, []);

  const sendVoice = useCallback((message: Record<string, unknown>) => {
    const ws = wsRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    ws.send(JSON.stringify({ event: "voice", ...message }));
  }, []);

  const attachVoiceHandler = useCallback(
    (handler: ((msg: VoiceWireMessage) => void) | null) => {
      voiceHandlerRef.current = handler;
    },
    [],
  );

  const refresh = useCallback(async () => {
    try {
      const snapshot = await getAuctionState(auctionId);
      if (!closedRef.current) {
        applyState(snapshot);
      }
      return snapshot;
    } catch (err) {
      if (!closedRef.current) {
        setError(err instanceof Error ? err.message : "Failed to load auction");
      }
      return null;
    }
  }, [auctionId, applyState]);

  const reconnectNow = useCallback(() => {
    if (closedRef.current) return;
    if (reconnectTimerRef.current) {
      clearTimeout(reconnectTimerRef.current);
      reconnectTimerRef.current = undefined;
    }
    setConnection(everConnectedRef.current ? "reconnecting" : "connecting");
    reconnectAttemptRef.current = 0;
    const hadSocket = wsRef.current != null;
    skipAutoReconnectRef.current = hadSocket;
    try {
      wsRef.current?.close();
    } catch {
      /* ignore */
    }
    wsRef.current = null;
    if (!hadSocket) {
      skipAutoReconnectRef.current = false;
    }
    void refresh();
    connectRef.current();
  }, [refresh]);

  useEffect(() => {
    closedRef.current = false;
    everConnectedRef.current = false;
    setConnection("connecting");
    setMessages([]);

    function connect() {
      if (closedRef.current) return;
      if (
        wsRef.current &&
        (wsRef.current.readyState === WebSocket.OPEN ||
          wsRef.current.readyState === WebSocket.CONNECTING)
      ) {
        return;
      }

      const ws = new WebSocket(
        `${getWsBaseUrl()}/api/v1/ws/auctions/${auctionId}`,
      );
      wsRef.current = ws;

      ws.onopen = () => {
        if (closedRef.current) return;
        reconnectAttemptRef.current = 0;
        const wasReconnect = everConnectedRef.current;
        everConnectedRef.current = true;
        setConnection("connected");
        if (wasReconnect) {
          setReconnectedAt(Date.now());
          void refresh();
        }
      };

      ws.onmessage = (event) => {
        try {
          const message = JSON.parse(event.data as string) as WsMessage;
          if (message.event === "reaction" && "emoji" in message) {
            pushReaction({
              id: message.id,
              emoji: message.emoji,
              at: message.at ?? Date.now() / 1000,
            });
            return;
          }
          if (message.event === "chat_history" && "messages" in message) {
            setMessages(message.messages.slice(-MAX_CHAT_MESSAGES));
            return;
          }
          if (message.event === "chat" && "text" in message) {
            setMessages((current) =>
              [
                ...current,
                {
                  id: message.id,
                  text: message.text,
                  name: message.name,
                  at: message.at ?? Date.now() / 1000,
                },
              ].slice(-MAX_CHAT_MESSAGES),
            );
            return;
          }
          if (message.event === "voice") {
            voiceHandlerRef.current?.(message as VoiceWsMessage);
            return;
          }
          if (message.event === "bid_placed" && "patch" in message && message.patch) {
            applyBidPatch(message.patch);
            return;
          }
          if ("state" in message && message.state) {
            applyState(message.state);
          }
        } catch {
          setError("Live update failed — try Retry");
        }
      };

      ws.onerror = () => {
        if (!closedRef.current) {
          setConnection(
            everConnectedRef.current ? "reconnecting" : "connecting",
          );
        }
      };

      ws.onclose = () => {
        if (wsRef.current === ws) {
          wsRef.current = null;
        }
        if (closedRef.current) return;
        if (skipAutoReconnectRef.current) {
          skipAutoReconnectRef.current = false;
          return;
        }
        setConnection(
          everConnectedRef.current ? "reconnecting" : "connecting",
        );
        const attempt = reconnectAttemptRef.current;
        reconnectAttemptRef.current = attempt + 1;
        const delay = Math.min(
          RECONNECT_MAX_MS,
          RECONNECT_BASE_MS * 2 ** Math.min(attempt, 4),
        );
        const jitter = Math.floor(Math.random() * 400);
        reconnectTimerRef.current = setTimeout(connect, delay + jitter);
      };
    }

    connectRef.current = connect;
    void refresh();
    connect();

    return () => {
      closedRef.current = true;
      if (reconnectTimerRef.current) {
        clearTimeout(reconnectTimerRef.current);
      }
      wsRef.current?.close();
      wsRef.current = null;
    };
  }, [auctionId, applyBidPatch, applyState, pushReaction, refresh]);

  // When hold/pause/reveal timers hit zero, poll until server advances state.
  useEffect(() => {
    const watchAt =
      state?.status === "paused"
        ? state.pause_ends_at
        : state?.reveal_ends_at
          ? state.reveal_ends_at
          : state?.current_lot?.status === "open"
            ? state.current_lot.ends_at
            : null;
    if (!watchAt) {
      return;
    }

    const endsMs = parseServerTime(watchAt);
    const delay = Math.max(0, endsMs - Date.now()) + 250;
    let cancelled = false;
    let attempts = 0;

    const timer = window.setTimeout(async () => {
      while (!cancelled && attempts < 8) {
        attempts += 1;
        const next = await refresh();
        const stillSame =
          next?.status === state?.status &&
          next?.pause_ends_at === state?.pause_ends_at &&
          next?.reveal_ends_at === state?.reveal_ends_at &&
          next?.current_lot?.ends_at === state?.current_lot?.ends_at &&
          next?.current_lot?.id === state?.current_lot?.id &&
          next?.current_lot?.status === state?.current_lot?.status;
        if (!stillSame) {
          break;
        }
        await new Promise((resolve) => window.setTimeout(resolve, 500));
      }
    }, delay);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [
    state?.status,
    state?.pause_ends_at,
    state?.reveal_ends_at,
    state?.current_lot?.ends_at,
    state?.current_lot?.id,
    state?.current_lot?.status,
    refresh,
  ]);

  const connected = connection === "connected";

  return {
    state,
    connected,
    connection,
    reconnectedAt,
    reactions,
    messages,
    sendReaction,
    sendChat,
    sendVoice,
    attachVoiceHandler,
    error,
    refresh,
    reconnectNow,
    setState: applyState,
  };
}

/** Parse server datetimes; treat missing timezone as UTC (SQLite-safe). */
export function parseServerTime(value: string): number {
  const hasZone = /(?:Z|[+-]\d{2}:\d{2})$/i.test(value);
  return new Date(hasZone ? value : `${value}Z`).getTime();
}

/** Client-side countdown derived from server ends_at (re-synced on every state push). */
export function useLotCountdown(
  endsAt: string | null | undefined,
  serverTime: string | undefined,
) {
  const [remainingMs, setRemainingMs] = useState(0);
  const skewRef = useRef(0);

  useEffect(() => {
    if (!serverTime) {
      return;
    }
    skewRef.current = Date.now() - parseServerTime(serverTime);
  }, [serverTime]);

  useEffect(() => {
    if (!endsAt) {
      setRemainingMs(0);
      return;
    }

    const tick = () => {
      const ends = parseServerTime(endsAt);
      const now = Date.now() - skewRef.current;
      const next = Math.max(0, ends - now);
      setRemainingMs((prev) => {
        // Avoid re-rendering parents ~5×/sec — only when the shown second
        // or the ≤5s urgency band changes.
        const prevSec = Math.ceil(prev / 1000);
        const nextSec = Math.ceil(next / 1000);
        const prevUrgent = prev > 0 && prev <= 5000;
        const nextUrgent = next > 0 && next <= 5000;
        if (
          prevSec === nextSec &&
          prevUrgent === nextUrgent &&
          (prev === 0) === (next === 0)
        ) {
          return prev;
        }
        return next;
      });
    };

    tick();
    const id = window.setInterval(tick, 200);
    return () => window.clearInterval(id);
  }, [endsAt]);

  return remainingMs;
}
