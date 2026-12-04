import { Stack } from "expo-router";
import { View } from "react-native";

import { AppHeader } from "@/components/AppHeader";
import { colors } from "@/theme";

/** The signed-in app: a persistent header above a stack of screens. */
export default function AppLayout() {
  return (
    <View style={{ flex: 1, backgroundColor: colors.paper }}>
      <AppHeader />
      <View style={{ flex: 1 }} role="main">
        <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.paper } }} />
      </View>
    </View>
  );
}
