"use client";

import Box from "@mui/material/Box";
import Chip from "@mui/material/Chip";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import { alpha } from "@mui/material/styles";
import { Button } from "@/components/ui";
import type { ChatMsg } from "@/types/chat";

type ChatMessageProps = {
  message: ChatMsg;
  /** Show Yes/No buttons under this message (the agent is waiting for a confirmation). */
  confirm?: boolean;
  onConfirm?: (answer: "yes" | "no") => void;
};

export function ChatMessage({ message: m, confirm = false, onConfirm }: ChatMessageProps) {
  const user = m.role === "user";
  return (
    <Box
      sx={[
        { maxWidth: "88%", px: 1.75, py: 1.1, borderRadius: 1.5, alignSelf: user ? "flex-end" : "flex-start" },
        user && { bgcolor: "primary.main", color: "primary.contrastText", borderBottomRightRadius: 4 },
        !user && { bgcolor: "background.paper", border: 1, borderColor: "divider", borderBottomLeftRadius: 4 },
        !!m.handoff && { bgcolor: "error.light", borderColor: (t) => alpha(t.palette.error.main, 0.3) },
      ]}
    >
      {m.agent && (
        <Chip
          size="small"
          label={m.handoff ? `${m.agent} · human handoff` : m.agent}
          sx={{
            height: 18,
            mb: 0.5,
            fontSize: 10.5,
            letterSpacing: "0.05em",
            textTransform: "uppercase",
            fontWeight: 700,
            bgcolor: m.handoff ? "error.light" : "background.soft",
            color: m.handoff ? "error.main" : "primary.dark",
          }}
        />
      )}
      <Typography variant="body2" sx={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere", fontSize: 14.5 }}>
        {m.text /* rendered as text: model output is never treated as HTML */}
      </Typography>
      {confirm && onConfirm && (
        <Stack direction="row" spacing={1} sx={{ mt: 1 }}>
          <Button size="sm" onClick={() => onConfirm("yes")}>
            Yes
          </Button>
          <Button size="sm" variant="ghost" onClick={() => onConfirm("no")}>
            No
          </Button>
        </Stack>
      )}
    </Box>
  );
}
