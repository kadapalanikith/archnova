import { ActivityIndicator, Pressable, StyleSheet, Text, View, type PressableProps, type StyleProp, type ViewStyle } from "react-native";

import { colors, fonts } from "@/theme";

type Variant = "primary" | "secondary" | "ghost" | "danger";

type Props = Omit<PressableProps, "style" | "children"> & {
  label: string;
  variant?: Variant;
  busy?: boolean;
  size?: "md" | "sm";
  style?: StyleProp<ViewStyle>;
  icon?: string;
};

export function Button({ label, variant = "primary", busy = false, size = "md", disabled, style, icon, ...props }: Props) {
  const inactive = disabled || busy;
  return (
    <Pressable
      role="button"
      aria-disabled={inactive || undefined}
      aria-busy={busy || undefined}
      disabled={inactive}
      {...props}
      style={({ pressed }) => [styles.base, size === "sm" && styles.sm, styles[variant], pressed && styles.pressed, inactive && styles.disabled, style]}
    >
      <View style={styles.row}>
        {busy ? <ActivityIndicator size="small" color={variant === "primary" || variant === "danger" ? colors.paper : colors.ink} /> : null}
        <Text style={[styles.label, size === "sm" && styles.labelSm, (variant === "primary" || variant === "danger") && styles.labelOnDark]}>
          {icon ? `${icon} ` : ""}
          {label}
        </Text>
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: { minHeight: 44, paddingHorizontal: 18, justifyContent: "center", alignItems: "center", borderWidth: 1, borderRadius: 2 },
  sm: { minHeight: 36, paddingHorizontal: 12 },
  row: { flexDirection: "row", alignItems: "center", gap: 8 },
  primary: { backgroundColor: colors.ink, borderColor: colors.ink },
  secondary: { backgroundColor: colors.paperRaised, borderColor: colors.ruleStrong },
  ghost: { backgroundColor: "transparent", borderColor: "transparent" },
  danger: { backgroundColor: colors.danger, borderColor: colors.danger },
  pressed: { opacity: 0.82 },
  disabled: { opacity: 0.5 },
  label: { fontFamily: fonts.sans, fontSize: 15, fontWeight: "500", color: colors.ink },
  labelSm: { fontSize: 14 },
  labelOnDark: { color: colors.paper },
});
