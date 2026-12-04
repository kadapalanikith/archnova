import { useState, type ReactNode } from "react";
import { Modal, Pressable, StyleSheet, View } from "react-native";

import { colors, space } from "@/theme";
import { Button } from "./Button";
import { Heading, Text } from "./Text";

/** A modal confirmation (works on the web, unlike Alert.alert). */
export function ConfirmDialog({
  visible,
  title,
  children,
  confirmLabel,
  destructive = false,
  busy = false,
  onConfirm,
  onCancel,
}: {
  visible: boolean;
  title: string;
  children?: ReactNode;
  confirmLabel: string;
  destructive?: boolean;
  busy?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  return (
    <Modal visible={visible} transparent animationType="fade" onRequestClose={onCancel}>
      <Pressable style={styles.backdrop} onPress={onCancel} aria-label="Close dialog" role="button" />
      <View style={styles.center} pointerEvents="box-none">
        <View style={styles.dialog} role="dialog" aria-modal aria-label={title}>
          <Heading level={2}>{title}</Heading>
          {typeof children === "string" ? <Text>{children}</Text> : children}
          <View style={styles.actions}>
            <Button label="Cancel" variant="secondary" onPress={onCancel} disabled={busy} />
            <Button label={confirmLabel} variant={destructive ? "danger" : "primary"} onPress={onConfirm} busy={busy} />
          </View>
        </View>
      </View>
    </Modal>
  );
}

/** Small helper for "confirm, then run an async action" flows. */
export function useConfirm() {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  return {
    open,
    busy,
    show: () => setOpen(true),
    hide: () => !busy && setOpen(false),
    run: async (action: () => Promise<void>) => {
      setBusy(true);
      try {
        await action();
        setOpen(false);
      } finally {
        setBusy(false);
      }
    },
  };
}

const styles = StyleSheet.create({
  backdrop: { ...StyleSheet.absoluteFill, backgroundColor: "rgba(26,25,23,0.45)" },
  center: { ...StyleSheet.absoluteFill, alignItems: "center", justifyContent: "center", padding: space.lg },
  dialog: { width: "100%", maxWidth: 460, backgroundColor: colors.paperRaised, borderWidth: 1, borderColor: colors.ruleStrong, padding: space.xl, gap: space.lg, borderRadius: 2 },
  actions: { flexDirection: "row", justifyContent: "flex-end", flexWrap: "wrap", gap: space.sm },
});
