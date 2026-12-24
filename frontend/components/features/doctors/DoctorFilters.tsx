"use client";

import Search from "@mui/icons-material/Search";
import Box from "@mui/material/Box";
import InputAdornment from "@mui/material/InputAdornment";
import MenuItem from "@mui/material/MenuItem";
import TextField from "@mui/material/TextField";
import { Button } from "@/components/ui";
import type { Specialty } from "@/types/api";

type DoctorFiltersProps = {
  text: string;
  onTextChange: (v: string) => void;
  specialty: string;
  specialities: Specialty[];
  onSpecialtyChange: (key: string) => void;
  onSubmit: () => void;
};

/** Presentational search + speciality filter. State lives in the parent. */
export function DoctorFilters({ text, onTextChange, specialty, specialities, onSpecialtyChange, onSubmit }: DoctorFiltersProps) {
  return (
    <Box
      component="form"
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit();
      }}
      sx={{ display: "flex", flexDirection: { xs: "column", sm: "row" }, gap: 1.25, mb: 3 }}
    >
      <TextField
        value={text}
        onChange={(e) => onTextChange(e.target.value)}
        placeholder="Search doctor, speciality or condition"
        sx={{ flex: 1 }}
        slotProps={{
          htmlInput: { "aria-label": "Search" },
          input: {
            startAdornment: (
              <InputAdornment position="start">
                <Search color="action" />
              </InputAdornment>
            ),
          },
        }}
      />
      <TextField
        select
        value={specialty}
        onChange={(e) => onSpecialtyChange(e.target.value)}
        sx={{ minWidth: 220 }}
        slotProps={{ select: { displayEmpty: true }, htmlInput: { "aria-label": "Speciality" } }}
      >
        <MenuItem value="">All specialities</MenuItem>
        {specialities.map((s) => (
          <MenuItem key={s.key} value={s.key}>
            {s.name}
          </MenuItem>
        ))}
      </TextField>
      <Button type="submit">Search</Button>
    </Box>
  );
}
