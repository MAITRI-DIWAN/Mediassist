"use client";

import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import { Button, Card } from "@/components/ui";
import { loginHref, registerHref } from "@/lib/safeRedirect";

/** "You need an account for this" with the two ways forward. Remembers where to come back to. */
export function SignInPrompt({ next, message = "Please sign in to continue." }: { next?: string; message?: string }) {
  return (
    <Card sx={{ textAlign: "center", p: 4 }}>
      <Typography variant="h5" component="h2" sx={{ mb: 1 }}>
        {message}
      </Typography>
      <Typography color="text.secondary" sx={{ mb: 2.5 }}>
        Create a free account in a minute, or sign in if you already have one.
      </Typography>
      <Stack direction="row" spacing={1.5} sx={{ justifyContent: "center", flexWrap: "wrap", gap: 1 }}>
        <Button href={loginHref(next)}>Sign in</Button>
        <Button href={registerHref(next)} variant="ghost">
          Create account
        </Button>
      </Stack>
    </Card>
  );
}
