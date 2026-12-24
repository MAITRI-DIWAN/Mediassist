import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useRef, useState } from "react";
import { invalidateBookingData } from "@/hooks/queries";
import { useAuth } from "@/hooks/useAuth";
import { sendChat } from "@/lib/api";
import type { ChatMsg } from "@/types/chat";

const WELCOME = "Hi, I'm the MediAssist AI. I can check symptoms and help you book, cancel or reschedule appointments.";
const WRITE_STATUSES = ["booked", "cancelled", "rescheduled"];

let nextId = 1;
const msg = (m: Omit<ChatMsg, "id">): ChatMsg => ({ id: nextId++, ...m });

/** All state and logic of the AI assistant conversation. UI components stay presentational. */
export function useChat() {
  const { user } = useAuth();
  const ready = user?.role === "patient";
  const [messages, setMessages] = useState<ChatMsg[]>([]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [awaiting, setAwaiting] = useState(false);
  const [handoff, setHandoff] = useState(false);
  const queryClient = useQueryClient();
  const chat = useMutation({
    mutationFn: sendChat,
    // The assistant may have booked/cancelled/rescheduled: refresh every screen that shows appointments or slots.
    onSuccess: (d) => {
      if (WRITE_STATUSES.includes(String(d.data.status))) void invalidateBookingData(queryClient);
    },
  });
  const busy = chat.isPending;
  const userRef = useRef<string | null>(null);

  const reset = useCallback(() => {
    setSessionId(null);
    setAwaiting(false);
    setHandoff(false);
    setMessages([msg({ role: "bot", agent: "orchestrator", text: WELCOME })]);
  }, []);

  // A conversation belongs to one person: start fresh when someone else signs in, and clear it when they sign out.
  useEffect(() => {
    const id = user?.id ?? null;
    if (userRef.current === id) return;
    userRef.current = id;
    if (ready) reset();
    else {
      setMessages([]);
      setSessionId(null);
      setAwaiting(false);
      setHandoff(false);
    }
  }, [user, ready, reset]);

  const send = useCallback(
    async (raw: string) => {
      const text = raw.trim();
      if (!text || busy || !ready) return;
      setAwaiting(false);
      setMessages((m) => [...m, msg({ role: "user", text })]);
      try {
        const d = await chat.mutateAsync({ message: text, sessionId });
        setSessionId(d.session_id);
        setHandoff(d.handoff_to_human);
        setAwaiting(d.awaiting_confirmation);
        setMessages((m) => [...m, msg({ role: "bot", text: d.reply, agent: d.agent, handoff: d.handoff_to_human })]);
      } catch (e) {
        setMessages((m) => [...m, msg({ role: "bot", agent: "system", text: `Error: ${(e as Error).message}` })]);
      }
    },
    [busy, ready, sessionId, chat],
  );

  return {
    messages,
    awaiting,
    handoff,
    busy,
    ready,
    access: (!user ? "signed-out" : ready ? "ready" : "wrong-role") as "signed-out" | "wrong-role" | "ready",
    userName: user?.name ?? null,
    send,
    reset,
  };
}
