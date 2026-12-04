import { Text as RNText, type TextProps } from "react-native";

import { colors, type as t } from "@/theme";

type Variant = keyof typeof t;

export function Text({ variant = "body", style, ...props }: TextProps & { variant?: Variant }) {
  return <RNText {...props} style={[t[variant], style]} />;
}

/** A heading for assistive technology as well as visually. */
export function Heading({ level = 1, variant, style, ...props }: TextProps & { level?: 1 | 2 | 3; variant?: Variant }) {
  const v: Variant = variant ?? (level === 1 ? "title" : "heading");
  return <RNText role="heading" aria-level={level} {...props} style={[t[v], style]} />;
}

export function Eyebrow(props: TextProps) {
  return <RNText {...props} style={[t.label, { color: colors.graphite }, props.style]} />;
}
