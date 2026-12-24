"use client";

import Chip from "@mui/material/Chip";
import Stack from "@mui/material/Stack";

export function Tag({ children }: { children: string }) {
  return <Chip component="li" size="small" label={children} sx={{ bgcolor: "background.soft", color: "primary.dark" }} />;
}

export function TagList({ items }: { items: string[] }) {
  return (
    <Stack component="ul" direction="row" sx={{ flexWrap: "wrap", gap: 0.75, listStyle: "none", p: 0, m: 0, mt: 1.5 }}>
      {items.map((t) => (
        <Tag key={t}>{t}</Tag>
      ))}
    </Stack>
  );
}
