"use client";

import AutoAwesome from "@mui/icons-material/AutoAwesome";
import Emergency from "@mui/icons-material/Emergency";
import MenuIcon from "@mui/icons-material/Menu";
import AppBar from "@mui/material/AppBar";
import Box from "@mui/material/Box";
import Drawer from "@mui/material/Drawer";
import IconButton from "@mui/material/IconButton";
import MuiLink from "@mui/material/Link";
import List from "@mui/material/List";
import ListItemButton from "@mui/material/ListItemButton";
import ListItemText from "@mui/material/ListItemText";
import Stack from "@mui/material/Stack";
import Toolbar from "@mui/material/Toolbar";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Logo } from "@/components/layout/Logo";
import { UserMenu } from "@/components/layout/UserMenu";
import { useAuth } from "@/hooks/useAuth";
import type { Role } from "@/types/api";
import { Button, Container } from "@/components/ui";
import { EMERGENCY_NUMBER } from "@/lib/content";
import { openAssistant } from "@/lib/events";

const PUBLIC_NAV = [
  { href: "/specialities", label: "Specialities" },
  { href: "/doctors", label: "Find a Doctor" },
  { href: "/packages", label: "Health Packages" },
  { href: "/locations", label: "Locations" },
];

/** The extra links each role gets. Only a convenience: the gateway enforces access on every request. */
const ROLE_NAV: Record<Role, { href: string; label: string }[]> = {
  patient: [
    { href: "/appointments", label: "My Appointments" },
    { href: "/records", label: "Records" },
    { href: "/billing", label: "Billing" },
  ],
  doctor: [{ href: "/doctor/schedule", label: "My Schedule" }],
  staff: [
    { href: "/staff/handoffs", label: "Handoffs" },
    { href: "/staff/appointments", label: "Bookings" },
    { href: "/staff/billing", label: "Invoices" },
  ],
  admin: [
    { href: "/staff/handoffs", label: "Handoffs" },
    { href: "/staff/appointments", label: "Bookings" },
    { href: "/staff/billing", label: "Invoices" },
    { href: "/admin/users", label: "Accounts" },
  ],
};

export function Header() {
  const path = usePathname();
  const { user } = useAuth();
  // Signed out: show the patient link too, so the sign-in prompt is one click away (as before).
  const NAV = [...PUBLIC_NAV, ...ROLE_NAV[user?.role ?? "patient"]];
  const [open, setOpen] = useState(false);
  const close = () => setOpen(false);
  const isActive = (href: string) => path === href || path.startsWith(href + "/");

  return (
    <AppBar position="sticky" sx={{ bgcolor: "background.paper", color: "text.primary", borderBottom: 1, borderColor: "divider" }}>
      <Box sx={{ bgcolor: "navy.main", color: "navy.contrastText", fontSize: 13 }}>
        <Container>
          <Stack direction="row" sx={{ justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 1, py: 0.75 }}>
            <Stack direction="row" spacing={0.75} sx={{ alignItems: "center" }}>
              <Emergency fontSize="inherit" />
              <span>
                Emergency:{" "}
                <MuiLink href={`tel:${EMERGENCY_NUMBER}`} underline="hover" sx={{ color: "common.white", fontWeight: 700 }}>
                  {EMERGENCY_NUMBER}
                </MuiLink>{" "}
                (24x7)
              </span>
            </Stack>
            <UserMenu />
          </Stack>
        </Container>
      </Box>

      <Container>
        <Toolbar disableGutters sx={{ gap: 2, py: 0.75 }}>
          <Logo />
          <Box sx={{ flexGrow: 1 }} />

          <Stack component="nav" aria-label="Main" direction="row" spacing={0.5} sx={{ alignItems: "center", display: { xs: "none", md: "flex" } }}>
            {NAV.map((n) => (
              <Button
                key={n.href}
                href={n.href}
                variant="text"
                sx={{
                  fontWeight: 500,
                  color: isActive(n.href) ? "primary.dark" : "text.primary",
                  bgcolor: isActive(n.href) ? "background.soft" : "transparent",
                  "&:hover": { bgcolor: "background.soft" },
                }}
              >
                {n.label}
              </Button>
            ))}
            <Button variant="ghost" size="sm" startIcon={<AutoAwesome />} onClick={() => openAssistant()} sx={{ ml: 0.75 }}>
              Ask AI
            </Button>
            <Button href="/book" size="sm">
              Book Appointment
            </Button>
          </Stack>

          <IconButton aria-label="Open menu" aria-expanded={open} onClick={() => setOpen(true)} sx={{ display: { md: "none" } }}>
            <MenuIcon />
          </IconButton>
        </Toolbar>
      </Container>

      <Drawer anchor="right" open={open} onClose={close} slotProps={{ paper: { sx: { width: 280, p: 1.5 } } }}>
        <List component="nav" aria-label="Main">
          {NAV.map((n) => (
            <ListItemButton key={n.href} component={Link} href={n.href} selected={isActive(n.href)} onClick={close} sx={{ borderRadius: 1 }}>
              <ListItemText primary={n.label} />
            </ListItemButton>
          ))}
        </List>
        <Stack spacing={1} sx={{ p: 1 }}>
          <Button
            variant="ghost"
            startIcon={<AutoAwesome />}
            onClick={() => {
              close();
              openAssistant();
            }}
          >
            Ask AI
          </Button>
          <Button href="/book" onClick={close}>
            Book Appointment
          </Button>
          <UserMenu variant="drawer" onNavigate={close} />
        </Stack>
      </Drawer>
    </AppBar>
  );
}
