"use client";

import AutoAwesome from "@mui/icons-material/AutoAwesome";
import Close from "@mui/icons-material/Close";
import Refresh from "@mui/icons-material/Refresh";
import Box from "@mui/material/Box";
import Fab from "@mui/material/Fab";
import IconButton from "@mui/material/IconButton";
import Paper from "@mui/material/Paper";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import { useEffect, useState } from "react";
import { ChatWindow } from "@/components/features/assistant/ChatWindow";
import { useChat } from "@/hooks/useChat";
import { OPEN_ASSISTANT } from "@/lib/events";

/** Floating launcher + panel shell. Conversation logic is in `useChat`, the body in `ChatWindow`. */
export function AssistantWidget() {
  const [open, setOpen] = useState(false);
  const [queued, setQueued] = useState<string | null>(null);
  const chat = useChat();
  const { ready, busy, send } = chat;

  // "Try it" buttons elsewhere on the site open the panel with a prepared message.
  useEffect(() => {
    const onOpen = (e: Event) => {
      setOpen(true);
      const message = (e as CustomEvent<{ message?: string }>).detail?.message;
      if (message) setQueued(message);
    };
    window.addEventListener(OPEN_ASSISTANT, onOpen);
    return () => window.removeEventListener(OPEN_ASSISTANT, onOpen);
  }, []);

  useEffect(() => {
    if (queued && ready && !busy) {
      setQueued(null);
      void send(queued);
    }
  }, [queued, ready, busy, send]);

  if (!open) {
    return (
      <Fab
        variant="extended"
        color="primary"
        aria-label="Open AI assistant"
        onClick={() => setOpen(true)}
        sx={{
          position: "fixed",
          right: 20,
          bottom: 20,
          zIndex: "fab",
          px: 2.5,
          fontWeight: 700,
          textTransform: "none",
          background: (t) => `linear-gradient(135deg, ${t.palette.primary.main}, ${t.palette.secondary.main})`,
        }}
      >
        <AutoAwesome sx={{ mr: 1 }} />
        Ask MediAssist AI
      </Fab>
    );
  }

  return (
    <Paper
      component="section"
      aria-label="MediAssist AI assistant"
      elevation={8}
      sx={{
        position: "fixed",
        zIndex: "drawer",
        right: { xs: 8, sm: 20 },
        bottom: { xs: 8, sm: 20 },
        width: { xs: "calc(100vw - 16px)", sm: 400 },
        height: { xs: "calc(100dvh - 16px)", sm: "min(640px, calc(100vh - 40px))" },
        display: "flex",
        flexDirection: "column",
        overflow: "hidden",
        borderRadius: 1.5,
        border: 1,
        borderColor: "divider",
      }}
    >
      <Stack
        component="header"
        direction="row"
        sx={{
          justifyContent: "space-between",
          alignItems: "center",
          px: 2,
          py: 1.5,
          color: "primary.contrastText",
          background: (t) => `linear-gradient(135deg, ${t.palette.primary.dark}, ${t.palette.primary.main})`,
        }}
      >
        <Box>
          <Typography sx={{ fontWeight: 700 }}>MediAssist AI</Typography>
          <Typography variant="caption" sx={{ display: "block", color: "navy.contrastText" }}>
            {chat.userName ? `Helping ${chat.userName}` : "Sign in to use the assistant"}
          </Typography>
        </Box>
        <Stack direction="row" spacing={0.5}>
          <IconButton size="small" color="inherit" onClick={chat.reset} aria-label="New chat">
            <Refresh fontSize="small" />
          </IconButton>
          <IconButton size="small" color="inherit" onClick={() => setOpen(false)} aria-label="Close assistant">
            <Close fontSize="small" />
          </IconButton>
        </Stack>
      </Stack>
      <ChatWindow
        messages={chat.messages}
        awaiting={chat.awaiting}
        handoff={chat.handoff}
        busy={chat.busy}
        access={chat.access}
        onSend={(t) => void chat.send(t)}
      />
    </Paper>
  );
}
