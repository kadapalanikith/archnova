import { Link, usePathname } from "expo-router";
import { useState } from "react";
import { Pressable, StyleSheet, useWindowDimensions, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { useSession } from "@/lib/auth/session";
import { colors, fonts, layout, space } from "@/theme";
import { Button } from "./Button";
import { ConfirmDialog } from "./ConfirmDialog";
import { Logo } from "./Logo";
import { Text } from "./Text";

const NAV = [
  { href: "/", label: "Projects", match: (p: string) => p === "/" || p.startsWith("/projects") },
  { href: "/account", label: "Account", match: (p: string) => p.startsWith("/account") },
] as const;

export function AppHeader() {
  const { user, signOut } = useSession();
  const pathname = usePathname();
  const { width } = useWindowDimensions();
  const insets = useSafeAreaInsets();
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const compact = width < layout.narrow;

  return (
    <View style={[styles.bar, { paddingTop: insets.top }]} role="banner">
      <View style={styles.inner}>
        <Link href="/" asChild>
          <Pressable aria-label="ArchNova projects">
            <Logo compact={compact} />
          </Pressable>
        </Link>
        <View role="navigation" aria-label="Main" style={styles.nav}>
          {NAV.map((item) => {
            const active = item.match(pathname);
            return (
              <Link key={item.href} href={item.href} aria-current={active ? "page" : undefined} style={[styles.link, active && styles.linkActive]}>
                {item.label}
              </Link>
            );
          })}
        </View>
        <View style={styles.right}>
          {!compact && user ? (
            <Text variant="small" numberOfLines={1} style={{ maxWidth: 180 }}>
              {user.displayName}
            </Text>
          ) : null}
          <Button label="Sign out" variant="secondary" size="sm" onPress={() => setConfirming(true)} />
        </View>
      </View>
      <ConfirmDialog
        visible={confirming}
        title="Sign out?"
        confirmLabel="Sign out"
        busy={busy}
        onCancel={() => setConfirming(false)}
        onConfirm={async () => {
          setBusy(true);
          await signOut();
        }}
      >
        You will need your email and password to sign in again on this device.
      </ConfirmDialog>
    </View>
  );
}

const styles = StyleSheet.create({
  bar: { backgroundColor: colors.paper, borderBottomWidth: 1, borderBottomColor: colors.rule },
  inner: { width: "100%", maxWidth: layout.maxWidth, alignSelf: "center", paddingHorizontal: space.lg, minHeight: 60, flexDirection: "row", alignItems: "center", gap: space.lg },
  nav: { flexDirection: "row", gap: space.xs, flexGrow: 1 },
  link: { fontFamily: fonts.sans, fontSize: 15, color: colors.inkSoft, paddingHorizontal: 10, paddingVertical: 8 },
  linkActive: { color: colors.ink, fontWeight: "600", textDecorationLine: "underline", textDecorationColor: colors.accent },
  right: { flexDirection: "row", alignItems: "center", gap: space.md },
});
