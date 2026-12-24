"use client";

import Chip from "@mui/material/Chip";
import MuiLink from "@mui/material/Link";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import { alpha } from "@mui/material/styles";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui";
import { useLogout } from "@/hooks/queries";
import { useAuth } from "@/hooks/useAuth";

/** Who is signed in, with sign-out; or sign-in / create-account links. `bar` = thin top strip, `drawer` = mobile menu. */
export function UserMenu({ variant = "bar", onNavigate }: { variant?: "bar" | "drawer"; onNavigate?: () => void }) {
  const { user, loading } = useAuth();
  const logout = useLogout();
  const router = useRouter();

  if (loading) return null;

  async function signOut() {
    onNavigate?.();
    await logout.mutateAsync().catch(() => undefined); // signs out locally even if the request failed
    router.push("/");
  }

  if (variant === "drawer") {
    return user ? (
      <Stack spacing={1}>
        <Typography variant="body2" color="text.secondary">
          Signed in as <b>{user.name}</b> ({user.role})
        </Typography>
        <Button href="/account" variant="ghost" onClick={onNavigate}>
          My account
        </Button>
        <Button variant="ghost" onClick={signOut}>
          Sign out
        </Button>
      </Stack>
    ) : (
      <Stack spacing={1}>
        <Button href="/login" onClick={onNavigate}>
          Sign in
        </Button>
        <Button href="/register" variant="ghost" onClick={onNavigate}>
          Create account
        </Button>
      </Stack>
    );
  }

  if (!user) {
    return (
      <Stack direction="row" spacing={2}>
        <MuiLink component={Link} href="/login" underline="hover" sx={{ color: "common.white", fontWeight: 600 }}>
          Sign in
        </MuiLink>
        <MuiLink component={Link} href="/register" underline="hover" sx={{ color: "common.white" }}>
          Create account
        </MuiLink>
      </Stack>
    );
  }
  return (
    <Stack direction="row" spacing={1.5} sx={{ alignItems: "center" }}>
      <Typography variant="body2" component="span" color="inherit">
        {user.name}
      </Typography>
      <Chip
        size="small"
        label={user.role}
        sx={{ height: 20, color: "inherit", textTransform: "capitalize", bgcolor: (t) => alpha(t.palette.common.white, 0.16) }}
      />
      <MuiLink component={Link} href="/account" underline="hover" sx={{ color: "common.white", fontWeight: 600 }}>
        Account
      </MuiLink>
      <MuiLink component="button" type="button" onClick={signOut} underline="hover" sx={{ color: "common.white", fontWeight: 600, fontSize: "inherit" }}>
        Sign out
      </MuiLink>
    </Stack>
  );
}
