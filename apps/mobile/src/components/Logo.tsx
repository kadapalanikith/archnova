import { StyleSheet, View } from "react-native";

import { colors, fonts } from "@/theme";
import { Text } from "./Text";

export function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <View style={styles.row} aria-label="ArchNova" role="img">
      <View style={styles.mark}>
        <View style={styles.inner} />
      </View>
      {!compact ? <Text style={styles.word}>ArchNova</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: "row", alignItems: "center", gap: 10 },
  mark: { width: 22, height: 22, borderWidth: 2, borderColor: colors.ink, alignItems: "flex-end", justifyContent: "flex-end" },
  inner: { width: 10, height: 10, backgroundColor: colors.accent },
  word: { fontFamily: fonts.display, fontSize: 22, color: colors.ink },
});
