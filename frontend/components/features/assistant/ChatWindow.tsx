"use client";

import Send from "@mui/icons-material/Send";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Chip from "@mui/material/Chip";
import IconButton from "@mui/material/IconButton";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { useEffect, useRef, useState } from "react";
import { ChatMessage } from "@/components/features/assistant/ChatMessage";
import { SignInPrompt } from "@/components/features/auth/SignInPrompt";
import { usePathname } from "next/navigation";
import type { ChatMsg } from "@/types/chat";

const SUGGESTIONS = [
  "I have a mild sore throat for two days",
  "What cardiology slots are open?",
  "What appointments do I have?",
];

type ChatWindowProps = {
  messages: ChatMsg[];
  awaiting: boolean;
  handoff: boolean;
  busy: boolean;
  /** "ready" = a patient is signed in. Anyone else sees a prompt instead of the conversation. */
  access: "ready" | "signed-out" | "wrong-role";
  onSend: (text: string) => void;
};

/** Presentational chat body: messages, suggestion chips and the input form. */
export function ChatWindow({ messages, awaiting, handoff, busy, access, onSend }: ChatWindowProps) {
  const [input, setInput] = useState("");
  const path = usePathname();
  const ready = access === "ready";
  const logRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    logRef.current?.scrollTo({ top: logRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, busy]);

  if (!ready) {
    return (
      <Box sx={{ flex: 1, display: "grid", placeItems: "center", p: 2.5, bgcolor: "background.default" }}>
        {access === "signed-out" ? (
          <SignInPrompt next={path} message="Sign in to chat with the assistant." />
        ) : (
          <Typography color="text.secondary" align="center">
            The AI assistant is available to patient accounts.
          </Typography>
        )}
      </Box>
    );
  }

  return (
    <>
      {handoff && (
        <Alert severity="error" icon={false} sx={{ borderRadius: 0, py: 0.5, fontWeight: 600 }}>
          A human care team member has been alerted. In an emergency, call your local emergency number now.
        </Alert>
      )}

      <Stack ref={logRef} aria-live="polite" spacing={1.25} sx={{ flex: 1, overflowY: "auto", p: 1.75, bgcolor: "background.default" }}>
        {messages.map((m, i) => (
          <ChatMessage key={m.id} message={m} confirm={i === messages.length - 1 && awaiting && !busy} onConfirm={onSend} />
        ))}
        {busy && (
          <Box sx={{ alignSelf: "flex-start", px: 1.75, py: 1.1, borderRadius: 1.5, bgcolor: "background.paper", border: 1, borderColor: "divider", color: "text.secondary" }}>
            <Typography variant="body2">Thinking…</Typography>
          </Box>
        )}
      </Stack>

      <Stack direction="row" spacing={0.75} sx={{ px: 1.5, pt: 1, overflowX: "auto", flex: "none" }}>
        {SUGGESTIONS.map((s) => (
          <Chip key={s} label={s} size="small" variant="outlined" clickable disabled={busy || !ready} onClick={() => onSend(s)} sx={{ flex: "none" }} />
        ))}
      </Stack>

      <Box
        component="form"
        onSubmit={(e) => {
          e.preventDefault();
          const t = input;
          setInput("");
          onSend(t);
        }}
        sx={{ display: "flex", gap: 1, alignItems: "center", p: 1.5, flex: "none" }}
      >
        <TextField
          fullWidth
          size="small"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Describe symptoms or ask about appointments…"
          slotProps={{ htmlInput: { maxLength: 2000, autoComplete: "off", "aria-label": "Message" } }}
        />
        <IconButton type="submit" color="primary" aria-label="Send message" disabled={busy || !input.trim() || !ready}>
          <Send />
        </IconButton>
      </Box>
      <Typography variant="caption" color="text.secondary" align="center" sx={{ px: 1.5, pb: 1.25, flex: "none" }}>
        Not medical advice. In an emergency, call your local emergency number.
      </Typography>
    </>
  );
}
