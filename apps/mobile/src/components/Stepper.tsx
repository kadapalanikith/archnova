import { Pressable, StyleSheet, View } from "react-native";

import { colors, fonts, space } from "@/theme";
import { Text } from "./Text";

/** A whole-number count with − and + buttons. */
export function Stepper({
  label,
  value,
  onChange,
  min = 0,
  max = 20,
  hint,
  error,
}: {
  label: string;
  value: number;
  onChange: (value: number) => void;
  min?: number;
  max?: number;
  hint?: string;
  error?: string | undefined;
}) {
  const set = (v: number) => onChange(Math.max(min, Math.min(max, v)));
  return (
    <View style={styles.wrap}>
      <View style={{ flexShrink: 1, flexGrow: 1 }}>
        <Text style={{ color: colors.ink }}>{label}</Text>
        {error ? <Text variant="small" style={{ color: colors.danger }}>{error}</Text> : hint ? <Text variant="small">{hint}</Text> : null}
      </View>
      <View style={styles.controls}>
        <Pressable
          role="button"
          aria-label={`Fewer: ${label}`}
          disabled={value <= min}
          onPress={() => set(value - 1)}
          style={({ pressed }) => [styles.btn, value <= min && styles.off, pressed && { opacity: 0.8 }]}
        >
          <Text style={styles.sign}>−</Text>
        </Pressable>
        <Text style={styles.value} aria-live="polite" aria-label={`${label}: ${value}`}>
          {value}
        </Text>
        <Pressable
          role="button"
          aria-label={`More: ${label}`}
          disabled={value >= max}
          onPress={() => set(value + 1)}
          style={({ pressed }) => [styles.btn, value >= max && styles.off, pressed && { opacity: 0.8 }]}
        >
          <Text style={styles.sign}>+</Text>
        </Pressable>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: space.md, minHeight: 52, borderBottomWidth: 1, borderBottomColor: colors.rule, paddingVertical: space.sm },
  controls: { flexDirection: "row", alignItems: "center", gap: space.sm },
  btn: { width: 40, height: 40, borderWidth: 1, borderColor: colors.ruleStrong, backgroundColor: colors.paperRaised, alignItems: "center", justifyContent: "center", borderRadius: 2 },
  off: { opacity: 0.4 },
  sign: { fontSize: 20, lineHeight: 22, color: colors.ink },
  value: { minWidth: 28, textAlign: "center", fontFamily: fonts.mono, fontSize: 16, color: colors.ink },
});
