import type { ReactNode } from "react";
import { ActivityIndicator, StyleSheet, View } from "react-native";

import { errorMessage } from "@/lib/api/messages";
import { colors, space } from "@/theme";
import { Button } from "./Button";
import { Heading, Text } from "./Text";

export function Loading({ label = "Loading" }: { label?: string }) {
  return (
    <View style={styles.center} role="progressbar" aria-label={label} aria-busy>
      <ActivityIndicator color={colors.sage} />
      <Text variant="small">{label}…</Text>
    </View>
  );
}

export function ErrorState({ error, onRetry, title = "This could not be loaded" }: { error: unknown; onRetry?: () => void; title?: string }) {
  return (
    <View style={[styles.box, styles.error]} role="alert">
      <Heading level={2}>{title}</Heading>
      <Text>{errorMessage(error)}</Text>
      {onRetry ? <Button label="Try again" variant="secondary" onPress={onRetry} style={{ alignSelf: "flex-start" }} /> : null}
    </View>
  );
}

export function EmptyState({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <View style={[styles.box, styles.empty]}>
      <Heading level={2}>{title}</Heading>
      {typeof children === "string" ? <Text>{children}</Text> : children}
      {action}
    </View>
  );
}

type Tone = "info" | "success" | "warning" | "danger";

/** An inline message. Success and danger messages are announced. */
export function Banner({ tone = "info", children }: { tone?: Tone; children: ReactNode }) {
  const role = tone === "danger" ? "alert" : tone === "success" ? "status" : undefined;
  return (
    <View role={role} style={[styles.banner, styles[tone]]}>
      {typeof children === "string" ? <Text style={{ color: colors.ink }}>{children}</Text> : children}
    </View>
  );
}

const styles = StyleSheet.create({
  center: { paddingVertical: space.xxxl, alignItems: "center", gap: space.md },
  box: { padding: space.xl, gap: space.md, borderWidth: 1, borderRadius: 2 },
  error: { borderColor: colors.danger, backgroundColor: colors.dangerWash },
  empty: { borderColor: colors.ruleStrong, borderStyle: "dashed", backgroundColor: colors.paperRaised },
  banner: { paddingHorizontal: space.lg, paddingVertical: space.md, borderLeftWidth: 3, gap: space.xs },
  info: { borderLeftColor: colors.graphite, backgroundColor: colors.paperDeep },
  success: { borderLeftColor: colors.sage, backgroundColor: colors.sageWash },
  warning: { borderLeftColor: colors.accent, backgroundColor: colors.accentWash },
  danger: { borderLeftColor: colors.danger, backgroundColor: colors.dangerWash },
});
