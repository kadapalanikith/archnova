import { Pressable, StyleSheet, View } from "react-native";

import { colors, fonts, space } from "@/theme";
import { Text } from "./Text";

type Option<T extends string> = { value: T; label: string; hint?: string };

/** A single choice from a few options (radio group), laid out as chips. */
export function Choice<T extends string>({
  label,
  options,
  value,
  onChange,
  error,
}: {
  label: string;
  options: readonly Option<T>[];
  value: T;
  onChange: (value: T) => void;
  error?: string | undefined;
}) {
  return (
    <View style={styles.wrap}>
      <Text variant="small" style={styles.label}>
        {label}
      </Text>
      <View role="radiogroup" aria-label={label} style={styles.row}>
        {options.map((o) => {
          const selected = o.value === value;
          return (
            <Pressable
              key={o.value}
              role="radio"
              aria-checked={selected}
              aria-label={o.hint ? `${o.label}: ${o.hint}` : o.label}
              onPress={() => onChange(o.value)}
              style={({ pressed }) => [styles.chip, selected && styles.selected, pressed && { opacity: 0.85 }]}
            >
              <Text style={[styles.chipText, selected && styles.selectedText]}>{o.label}</Text>
              {o.hint ? <Text style={[styles.hint, selected && styles.selectedHint]}>{o.hint}</Text> : null}
            </Pressable>
          );
        })}
      </View>
      {error ? <Text variant="small" style={{ color: colors.danger }}>{error}</Text> : null}
    </View>
  );
}

/** An on/off option shown as a checkbox. */
export function Check({ label, checked, onChange, hint }: { label: string; checked: boolean; onChange: (v: boolean) => void; hint?: string }) {
  return (
    <Pressable
      role="checkbox"
      aria-checked={checked}
      aria-label={label}
      onPress={() => onChange(!checked)}
      style={({ pressed }) => [styles.check, pressed && { opacity: 0.85 }]}
    >
      <View style={[styles.box, checked && styles.boxOn]}>{checked ? <Text style={styles.tick}>✓</Text> : null}</View>
      <View style={{ flexShrink: 1 }}>
        <Text style={{ color: colors.ink }}>{label}</Text>
        {hint ? <Text variant="small">{hint}</Text> : null}
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: 6 },
  label: { color: colors.inkSoft, fontWeight: "500" },
  row: { flexDirection: "row", flexWrap: "wrap", gap: space.sm },
  chip: { minHeight: 40, paddingHorizontal: 14, paddingVertical: 8, borderWidth: 1, borderColor: colors.ruleStrong, backgroundColor: colors.paperRaised, borderRadius: 2, justifyContent: "center" },
  selected: { backgroundColor: colors.sage, borderColor: colors.sage },
  chipText: { fontFamily: fonts.sans, fontSize: 14, color: colors.ink },
  selectedText: { color: colors.paper },
  hint: { fontFamily: fonts.sans, fontSize: 12, color: colors.graphite },
  selectedHint: { color: colors.sageWash },
  check: { flexDirection: "row", alignItems: "center", gap: space.md, minHeight: 44 },
  box: { width: 22, height: 22, borderWidth: 1.5, borderColor: colors.ruleStrong, backgroundColor: colors.paperRaised, alignItems: "center", justifyContent: "center", borderRadius: 2 },
  boxOn: { backgroundColor: colors.sage, borderColor: colors.sage },
  tick: { color: colors.paper, fontSize: 14, lineHeight: 16, fontWeight: "700" },
});
