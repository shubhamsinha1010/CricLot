"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition, type FormEvent } from "react";

import { useAuthUser } from "@/features/auth/components/AuthPanel";
import { joinRoom } from "@/features/rooms/api";
import { ApiError } from "@/lib/api/client";
import { Button } from "@/shared/ui/Button";
import { Field } from "@/shared/ui/Field";
import { Input } from "@/shared/ui/Input";

export function JoinRoomForm() {
  const router = useRouter();
  const { user } = useAuthUser();
  const [roomCode, setRoomCode] = useState("");
  const [teamName, setTeamName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!user) {
      router.push(`/login?next=/join`);
      return;
    }
    startTransition(async () => {
      try {
        const room = await joinRoom(roomCode.trim().toUpperCase(), teamName);
        router.push(`/rooms/${room.room_code}`);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Join failed");
      }
    });
  }

  return (
    <form onSubmit={onSubmit} className="space-y-3">
      <Field label="Room code">
        <Input
          required
          value={roomCode}
          onChange={(e) => setRoomCode(e.target.value.toUpperCase())}
          placeholder="ABC123"
          maxLength={8}
        />
      </Field>
      <Field label="Your team name">
        <Input
          required
          minLength={2}
          value={teamName}
          onChange={(e) => setTeamName(e.target.value)}
          placeholder="Night Owls"
        />
      </Field>
      <Button type="submit" disabled={pending}>
        {pending ? "Joining…" : "Join room"}
      </Button>
      {error && <p className="text-sm text-[var(--danger)]">{error}</p>}
    </form>
  );
}
