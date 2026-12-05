"use client";

import {
  type FormEvent,
  memo,
  useEffect,
  useId,
  useRef,
  useState,
} from "react";

import {
  AUCTION_REACTION_EMOJIS,
  type ChatMessage,
} from "@/lib/api/types";
import { Button } from "@/shared/ui/Button";
import { Input } from "@/shared/ui/Input";

function SmileIcon({ className = "" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      className={className}
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden
    >
      <circle cx="12" cy="12" r="9" />
      <path d="M8.5 10.25h.01M15.5 10.25h.01" />
      <path d="M8.2 14.2c1.1 1.35 2.55 2.05 3.8 2.05s2.7-.7 3.8-2.05" />
    </svg>
  );
}

function formatChatTime(at: number): string {
  const date = new Date(at * 1000);
  return date.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
}

export const AuctionChatPanel = memo(function AuctionChatPanel({
  connected,
  messages,
  senderName,
  onSend,
}: {
  connected: boolean;
  messages: ChatMessage[];
  senderName: string;
  onSend: (text: string, name?: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const [emojiOpen, setEmojiOpen] = useState(false);
  const listRef = useRef<HTMLDivElement>(null);
  const rootRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const panelId = useId();
  const emojiPanelId = useId();

  useEffect(() => {
    if (!open) return;
    const el = listRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages, open]);

  useEffect(() => {
    if (!emojiOpen) return;
    function onPointerDown(event: MouseEvent | TouchEvent) {
      const root = rootRef.current;
      if (!root) return;
      const target = event.target as Node | null;
      if (target && !root.contains(target)) setEmojiOpen(false);
    }
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") setEmojiOpen(false);
    }
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("touchstart", onPointerDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("touchstart", onPointerDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [emojiOpen]);

  function submit(event?: FormEvent) {
    event?.preventDefault();
    const text = draft.trim();
    if (!text || !connected) return;
    onSend(text, senderName);
    setDraft("");
    setEmojiOpen(false);
  }

  function insertEmoji(emoji: string) {
    setDraft((current) => `${current}${emoji}`.slice(0, 280));
    setEmojiOpen(false);
    inputRef.current?.focus();
  }

  return (
    <div ref={rootRef} className="chat-dock fixed bottom-4 right-4 z-40 flex flex-col items-end gap-2">
      {open && (
        <div
          id={panelId}
          className="flex h-[min(28rem,70vh)] w-[min(100vw-2rem,22rem)] flex-col overflow-hidden rounded-2xl border border-[var(--line)] bg-[var(--panel-deep)] shadow-[0_12px_40px_rgba(0,0,0,0.45)]"
          role="dialog"
          aria-label="Room chat"
        >
          <div className="flex items-center justify-between border-b border-[var(--line)] px-3 py-2">
            <div>
              <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[var(--muted)]">
                Room chat
              </p>
              <p className="text-[11px] text-[var(--muted)]">
                {connected ? "Everyone in this auction can see this" : "Offline"}
              </p>
            </div>
            <button
              type="button"
              className="rounded-md px-2 py-1 text-xs text-[var(--muted)] hover:text-[var(--cream)]"
              onClick={() => setOpen(false)}
            >
              Close
            </button>
          </div>

          <div
            ref={listRef}
            className="flex-1 space-y-2.5 overflow-y-auto px-3 py-3"
          >
            {messages.length === 0 ? (
              <p className="pt-8 text-center text-sm text-[var(--muted)]">
                No messages yet — say hi to the room.
              </p>
            ) : (
              messages.map((message) => (
                <div key={message.id} className="text-sm">
                  <div className="flex items-baseline gap-2">
                    <span className="font-semibold text-[var(--accent)]">
                      {message.name}
                    </span>
                    <span className="text-xs text-[var(--muted)]">
                      {formatChatTime(message.at)}
                    </span>
                  </div>
                  <p className="mt-0.5 break-words text-[var(--cream)]">
                    {message.text}
                  </p>
                </div>
              ))
            )}
          </div>

          <form
            onSubmit={submit}
            className="relative border-t border-[var(--line)] p-2"
          >
            {emojiOpen && (
              <div
                id={emojiPanelId}
                role="dialog"
                aria-label="Emoji"
                className="absolute bottom-full left-2 mb-2 w-[17.5rem] overflow-hidden rounded-2xl border border-black/10 bg-[#f8f9fa] text-[#202124] shadow-[0_8px_28px_rgba(0,0,0,0.28)]"
              >
                <div className="flex items-center gap-1 border-b border-black/8 bg-[#eef0f2] px-2 py-1.5">
                  <span className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-white text-[#1a73e8] shadow-sm">
                    <SmileIcon className="h-4 w-4" />
                  </span>
                  <span className="text-xs font-medium text-[#5f6368]">Emoji</span>
                </div>
                <div className="grid grid-cols-4 gap-0.5 p-2">
                  {AUCTION_REACTION_EMOJIS.map((emoji) => (
                    <button
                      key={emoji}
                      type="button"
                      className="flex h-12 items-center justify-center rounded-lg text-[1.65rem] leading-none transition hover:bg-black/5 active:bg-black/10"
                      onClick={() => insertEmoji(emoji)}
                      aria-label={`Insert ${emoji}`}
                    >
                      {emoji}
                    </button>
                  ))}
                </div>
              </div>
            )}

            <div className="flex items-center gap-1.5">
              <button
                type="button"
                disabled={!connected}
                className={`inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full border transition disabled:opacity-40 ${
                  emojiOpen
                    ? "border-[var(--accent)] text-[var(--accent)]"
                    : "border-[var(--line)] text-[var(--muted)] hover:border-[var(--accent)] hover:text-[var(--cream)]"
                }`}
                aria-label="Add emoji"
                aria-expanded={emojiOpen}
                aria-controls={emojiPanelId}
                onClick={() => setEmojiOpen((value) => !value)}
              >
                <SmileIcon className="h-4 w-4" />
              </button>
              <Input
                ref={inputRef}
                value={draft}
                disabled={!connected}
                maxLength={280}
                placeholder={connected ? "Message the room…" : "Connect to chat"}
                className="min-w-0 flex-1 !py-2 text-sm"
                onChange={(event) => setDraft(event.target.value)}
              />
              <Button
                type="submit"
                disabled={!connected || !draft.trim()}
                className="!px-3 !py-2 text-xs"
              >
                Send
              </Button>
            </div>
          </form>
        </div>
      )}

      <button
        type="button"
        className={`rounded-full border px-3 py-2 text-xs font-semibold shadow-lg transition ${
          open
            ? "border-[var(--accent)] bg-[var(--accent)] text-[var(--ink)]"
            : "border-[var(--line)] bg-[var(--panel)] text-[var(--cream)] hover:border-[var(--accent)]"
        }`}
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((value) => !value)}
      >
        Chat
        {messages.length > 0 && !open ? (
          <span className="ml-1.5 text-[var(--muted)]">{messages.length}</span>
        ) : null}
      </button>
    </div>
  );
});
