import type { ReactNode } from "react";
import { ScrollView, StyleSheet, View, type StyleProp, type ViewStyle } from "react-native";

import { colors, layout, space } from "@/theme";
import { Heading, Text } from "./Text";

/** A scrolling page with the content centred and width-capped. */
export function Screen({ children, contentStyle }: { children: ReactNode; contentStyle?: StyleProp<ViewStyle> }) {
  return (
    <ScrollView style={styles.scroll} contentContainerStyle={styles.scrollContent} keyboardShouldPersistTaps="handled">
      <View style={[styles.content, contentStyle]}>{children}</View>
    </ScrollView>
  );
}

export function PageTitle({ title, intro, actions }: { title: string; intro?: string; actions?: ReactNode }) {
  return (
    <View style={styles.titleRow}>
      <View style={{ flexShrink: 1, flexGrow: 1, gap: space.xs }}>
        <Heading level={1}>{title}</Heading>
        {intro ? <Text>{intro}</Text> : null}
      </View>
      {actions ? <View style={styles.actions}>{actions}</View> : null}
    </View>
  );
}

/** A titled block of a form or page. */
export function Section({ title, intro, children, style }: { title: string; intro?: string; children: ReactNode; style?: StyleProp<ViewStyle> }) {
  return (
    <View style={[styles.section, style]}>
      <View style={{ gap: 4 }}>
        <Heading level={2}>{title}</Heading>
        {intro ? <Text variant="small">{intro}</Text> : null}
      </View>
      {children}
    </View>
  );
}

export function Card({ children, style }: { children: ReactNode; style?: StyleProp<ViewStyle> }) {
  return <View style={[styles.card, style]}>{children}</View>;
}

const styles = StyleSheet.create({
  scroll: { flex: 1, backgroundColor: colors.paper },
  scrollContent: { flexGrow: 1 },
  content: { width: "100%", maxWidth: layout.maxWidth, alignSelf: "center", paddingHorizontal: space.lg, paddingTop: space.xl, paddingBottom: space.xxxl, gap: space.xl },
  titleRow: { flexDirection: "row", flexWrap: "wrap", alignItems: "flex-end", justifyContent: "space-between", gap: space.lg },
  actions: { flexDirection: "row", flexWrap: "wrap", gap: space.sm },
  section: { gap: space.lg, borderTopWidth: 1, borderTopColor: colors.rule, paddingTop: space.lg },
  card: { backgroundColor: colors.paperRaised, borderWidth: 1, borderColor: colors.rule, padding: space.lg, gap: space.md, borderRadius: 2 },
});
