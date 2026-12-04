/**
 * Design tokens, shared in spirit with the marketing website (paper, ink and
 * sage; drafting-sheet restraint). Values are copied, not imported, because
 * the website's tokens live in CSS.
 */
import { Platform } from "react-native";

export const colors = {
  paper: "#f4f1ea",
  paperDeep: "#ebe6da",
  paperRaised: "#faf8f3",
  ink: "#1a1917",
  inkSoft: "#3d3a34",
  graphite: "#5f5b52",
  rule: "#d5cfc1",
  ruleStrong: "#b9b1a0",
  accent: "#b0412a",
  accentDeep: "#8c3220",
  accentWash: "#f1ddd3",
  sage: "#4f5e44",
  sageWash: "#e1e6d6",
  danger: "#a3261b",
  dangerWash: "#f6dcd7",
  white: "#ffffff",
} as const;

export const space = { xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 32, xxxl: 48 } as const;

export const fonts = {
  sans: Platform.select({ web: "'IBM Plex Sans', ui-sans-serif, system-ui, sans-serif", ios: "System", default: "sans-serif" }),
  mono: Platform.select({ web: "'IBM Plex Mono', ui-monospace, monospace", ios: "Menlo", default: "monospace" }),
  display: Platform.select({ web: "'Instrument Serif', ui-serif, Georgia, serif", ios: "Georgia", default: "serif" }),
} as const;

export const type = {
  display: { fontFamily: fonts.display, fontSize: 34, lineHeight: 40, color: colors.ink },
  title: { fontFamily: fonts.display, fontSize: 26, lineHeight: 32, color: colors.ink },
  heading: { fontFamily: fonts.sans, fontSize: 17, lineHeight: 24, fontWeight: "600", color: colors.ink },
  body: { fontFamily: fonts.sans, fontSize: 15, lineHeight: 22, color: colors.inkSoft },
  small: { fontFamily: fonts.sans, fontSize: 13, lineHeight: 18, color: colors.graphite },
  label: { fontFamily: fonts.mono, fontSize: 11, lineHeight: 14, letterSpacing: 1.4, textTransform: "uppercase", color: colors.graphite },
} as const;

/** Content never grows wider than this; layouts switch to columns above `wide`. */
export const layout = { maxWidth: 1120, wide: 900, narrow: 600 } as const;
