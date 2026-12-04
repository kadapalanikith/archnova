import type { ProjectStatus } from "@archnova/shared-types";
import { StyleSheet, View } from "react-native";

import { STATUS_LABEL } from "@/lib/format";
import { colors, fonts } from "@/theme";
import { Text } from "./Text";

const tone: Record<ProjectStatus, { bg: string; fg: string }> = {
  draft: { bg: colors.paperDeep, fg: colors.inkSoft },
  active: { bg: colors.sageWash, fg: colors.sage },
  archived: { bg: colors.rule, fg: colors.graphite },
};

export function StatusBadge({ status }: { status: ProjectStatus }) {
  return (
    <View style={[styles.badge, { backgroundColor: tone[status].bg }]}>
      <Text style={[styles.text, { color: tone[status].fg }]}>{STATUS_LABEL[status]}</Text>
    </View>
  );
}

export function Tag({ label, tone: t = "neutral" }: { label: string; tone?: "neutral" | "accent" | "sage" }) {
  const c = t === "accent" ? { bg: colors.accentWash, fg: colors.accentDeep } : t === "sage" ? { bg: colors.sageWash, fg: colors.sage } : { bg: colors.paperDeep, fg: colors.inkSoft };
  return (
    <View style={[styles.badge, { backgroundColor: c.bg }]}>
      <Text style={[styles.text, { color: c.fg }]}>{label}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  badge: { alignSelf: "flex-start", paddingHorizontal: 8, paddingVertical: 3, borderRadius: 2 },
  text: { fontFamily: fonts.mono, fontSize: 11, letterSpacing: 0.8, textTransform: "uppercase" },
});
