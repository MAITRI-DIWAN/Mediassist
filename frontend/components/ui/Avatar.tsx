"use client";

import MuiAvatar from "@mui/material/Avatar";

function initials(name: string): string {
  return name
    .replace(/^Dr\.?\s*/i, "")
    .split(" ")
    .map((w) => w[0])
    .slice(0, 2)
    .join("");
}

export function Avatar({ name, size = "md" }: { name: string; size?: "md" | "lg" }) {
  const px = size === "lg" ? 96 : 64;
  return (
    <MuiAvatar
      aria-hidden="true"
      sx={{
        flex: "none",
        width: px,
        height: px,
        fontSize: size === "lg" ? 30 : 20,
        fontWeight: 700,
        color: "primary.contrastText",
        background: (t) => `linear-gradient(135deg, ${t.palette.primary.main}, ${t.palette.secondary.main})`,
      }}
    >
      {initials(name)}
    </MuiAvatar>
  );
}
