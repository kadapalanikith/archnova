import { useId } from "react";
import { StyleSheet, TextInput, View, type TextInputProps } from "react-native";

import { colors, fonts, space } from "@/theme";
import { Text } from "./Text";

type Props = Omit<TextInputProps, "style"> & {
  label: string;
  error?: string | undefined;
  hint?: string;
  suffix?: string;
  width?: number | "100%";
};

/** A labelled text input. The label is also the input's accessible name. */
export function Field({ label, error, hint, suffix, width = "100%", ...props }: Props) {
  const id = useId();
  return (
    <View style={[styles.wrap, { width }]}>
      <Text variant="small" nativeID={`${id}-label`} style={styles.label}>
        {label}
      </Text>
      <View style={[styles.box, error ? styles.boxError : null]}>
        <TextInput
          aria-label={label}
          placeholderTextColor={colors.graphite}
          {...props}
          style={[styles.input, props.multiline ? styles.multiline : null]}
        />
        {suffix ? <Text style={styles.suffix}>{suffix}</Text> : null}
      </View>
      {error ? (
        <Text variant="small" style={styles.error}>
          {error}
        </Text>
      ) : hint ? (
        <Text variant="small">{hint}</Text>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: 6 },
  label: { color: colors.inkSoft, fontWeight: "500" },
  box: { flexDirection: "row", alignItems: "center", borderWidth: 1, borderColor: colors.ruleStrong, backgroundColor: colors.paperRaised, borderRadius: 2 },
  boxError: { borderColor: colors.danger },
  input: { flex: 1, minHeight: 44, paddingHorizontal: space.md, fontFamily: fonts.sans, fontSize: 16, color: colors.ink, minWidth: 0 },
  multiline: { minHeight: 110, paddingTop: space.md, textAlignVertical: "top" },
  suffix: { paddingRight: space.md, fontFamily: fonts.mono, fontSize: 13, color: colors.graphite },
  error: { color: colors.danger },
});
