/**
 * The single source of design truth. Colours, typography, radii, shadows and component defaults live HERE.
 * Components never contain raw colours: they use theme keys (`color="primary"`, `sx={{ bgcolor: "background.soft" }}`).
 * To retheme the site, edit this file.
 */
import { createTheme, type Shadows } from "@mui/material/styles";

const FONT = '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif';

// Quieter, flatter shadows than the Material defaults.
const shadows = [...createTheme().shadows] as Shadows;
shadows[1] = "0 1px 2px rgba(15, 23, 42, .06)";
shadows[2] = "0 1px 2px rgba(15, 23, 42, .06), 0 4px 14px rgba(15, 23, 42, .06)";
shadows[3] = "0 2px 4px rgba(15, 23, 42, .08), 0 8px 22px rgba(15, 23, 42, .08)";
shadows[8] = "0 24px 60px rgba(15, 23, 42, .28)";

export const theme = createTheme({
  palette: {
    mode: "light",
    primary: { main: "#2b6a94", dark: "#1b4a6b", contrastText: "#ffffff" },
    secondary: { main: "#2a9d8f", contrastText: "#ffffff" },
    error: { main: "#b42318", light: "#fef3f2" },
    success: { main: "#067647", light: "#e7f6ee" },
    text: { primary: "#14212e", secondary: "#5a6978" },
    divider: "#e1e8ee",
    background: {
      default: "#f7f9fb",
      paper: "#ffffff",
      soft: "#e9f1f6",
      hero: "radial-gradient(900px 360px at 88% -20%, #dbe8f1 0%, transparent 60%), linear-gradient(180deg, #f1f6f9 0%, #f7f9fb 100%)",
    },
    navy: { main: "#16344d", dark: "#0f2538", light: "#9db3c5", contrastText: "#cfdce7" },
  },
  shape: { borderRadius: 12 },
  shadows,
  typography: {
    fontFamily: FONT,
    h1: { fontSize: "clamp(2rem, 5vw, 3.125rem)", fontWeight: 800, letterSpacing: "-0.02em", lineHeight: 1.15 },
    h2: { fontSize: "1.75rem", fontWeight: 700, letterSpacing: "-0.01em", lineHeight: 1.2 },
    h3: { fontSize: "1.5rem", fontWeight: 700, lineHeight: 1.25 },
    h4: { fontSize: "1.375rem", fontWeight: 700, lineHeight: 1.25 },
    h5: { fontSize: "1.25rem", fontWeight: 700, lineHeight: 1.3 },
    h6: { fontSize: "1.0625rem", fontWeight: 700, lineHeight: 1.3 },
    subtitle1: { fontWeight: 600 },
    subtitle2: { fontWeight: 600 },
    button: { textTransform: "none", fontWeight: 600 },
  },
  components: {
    MuiCssBaseline: { styleOverrides: { html: { scrollBehavior: "smooth" } } },
    MuiButton: {
      defaultProps: { disableElevation: true },
      styleOverrides: { root: { borderRadius: 10, textTransform: "none", fontWeight: 600 } },
    },
    MuiIconButton: { styleOverrides: { root: { borderRadius: 10 } } },
    MuiPaper: { styleOverrides: { root: { backgroundImage: "none" } } },
    MuiCard: {
      defaultProps: { variant: "outlined" },
      styleOverrides: { root: ({ theme }) => ({ boxShadow: theme.shadows[2], borderRadius: Number(theme.shape.borderRadius) * 1.15 }) },
    },
    MuiChip: { styleOverrides: { root: { fontWeight: 600 } } },
    MuiDialog: { styleOverrides: { paper: { borderRadius: 16 } } },
    MuiDialogTitle: { styleOverrides: { root: { fontWeight: 700 } } },
    MuiOutlinedInput: {
      styleOverrides: { root: ({ theme }) => ({ borderRadius: 10, backgroundColor: theme.palette.background.paper }) },
    },
    MuiToggleButton: {
      styleOverrides: {
        root: ({ theme }) => ({
          textTransform: "none",
          fontWeight: 600,
          borderRadius: 10,
          color: theme.palette.primary.dark,
          borderColor: theme.palette.divider,
          "&.Mui-selected, &.Mui-selected:hover": {
            backgroundColor: theme.palette.primary.main,
            color: theme.palette.primary.contrastText,
          },
        }),
      },
    },
    MuiAppBar: { defaultProps: { elevation: 0, color: "inherit" } },
  },
});
