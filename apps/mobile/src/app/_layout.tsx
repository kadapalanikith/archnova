import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { SafeAreaProvider } from "react-native-safe-area-context";

import { Loading } from "@/components/States";
import { SessionProvider, useSession } from "@/lib/auth/session";
import { colors } from "@/theme";

export default function RootLayout() {
  return (
    <SafeAreaProvider>
      <SessionProvider>
        <StatusBar style="dark" />
        <RootNavigator />
      </SessionProvider>
    </SafeAreaProvider>
  );
}

/**
 * Protected routing: the app group is only reachable when signed in, the
 * sign-in screens only when signed out. Expo Router redirects to the first
 * reachable screen when the session changes (for example when it expires).
 */
function RootNavigator() {
  const { state } = useSession();
  if (state.status === "loading") return <Loading label="Opening ArchNova" />;
  const signedIn = state.status === "signedIn";
  return (
    <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.paper } }}>
      <Stack.Protected guard={signedIn}>
        <Stack.Screen name="(app)" />
      </Stack.Protected>
      <Stack.Protected guard={!signedIn}>
        <Stack.Screen name="sign-in" />
        <Stack.Screen name="sign-up" />
        <Stack.Screen name="forgot-password" />
      </Stack.Protected>
      <Stack.Screen name="+not-found" />
    </Stack>
  );
}
