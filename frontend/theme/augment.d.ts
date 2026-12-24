import "@mui/material/styles";

/** Extra theme slots used by the app. Declared here so `theme.palette.navy` etc. are fully typed. */
declare module "@mui/material/styles" {
  interface Palette {
    /** Dark surface (top bar, footer). main = surface, dark = deeper surface, contrastText = body text on it, light = muted text on it. */
    navy: PaletteColor;
  }
  interface PaletteOptions {
    navy?: PaletteColorOptions;
  }
  interface TypeBackground {
    /** Soft brand tint for icon tiles, highlighted rows and selected states. */
    soft: string;
    /** Gradient used by the hero and page headers. */
    hero: string;
  }
}
