import type { ChatReply } from "@/types/api";
import { request } from "./client";

export const sendChat = (args: { message: string; sessionId: string | null }) =>
  request<ChatReply>("/chat", {
    method: "POST",
    body: { message: args.message, session_id: args.sessionId },
    timeoutMs: 190_000, // the AI assistant waits on a language model and may take well over 30s
  });
