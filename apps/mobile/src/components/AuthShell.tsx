import type { ReactNode } from "react";
import { KeyboardAvoidingView, Platform, ScrollView, StyleSheet, View } from "react-native";

import { colors, space } from "@/theme";
import { Logo } from "./Logo";
import { Heading, Text } from "./Text";
import { Title } from "./Title";

export function AuthShell({ title, intro, children, footer }: { title: string; intro?: string; children: ReactNode; footer?: ReactNode }) {
  return (
    <KeyboardAvoidingView style={{ flex: 1, backgroundColor: colors.paper }} behavior={Platform.OS === "ios" ? "padding" : undefined}>
      <Title>{title}</Title>
      <ScrollView contentContainerStyle={styles.scroll} keyboardShouldPersistTaps="handled">
        <View style={styles.card} role="main">
          <Logo />
          <View style={{ gap: space.sm }}>
            <Heading level={1}>{title}</Heading>
            {intro ? <Text>{intro}</Text> : null}
          </View>
          {children}
          {footer ? <View style={styles.footer}>{footer}</View> : null}
        </View>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  scroll: { flexGrow: 1, justifyContent: "center", padding: space.lg },
  card: { width: "100%", maxWidth: 440, alignSelf: "center", gap: space.xl, backgroundColor: colors.paperRaised, borderWidth: 1, borderColor: colors.rule, padding: space.xl, borderRadius: 2 },
  footer: { borderTopWidth: 1, borderTopColor: colors.rule, paddingTop: space.lg, gap: space.sm },
});
