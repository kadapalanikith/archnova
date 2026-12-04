import { Link } from "expo-router";
import { useState } from "react";
import { View } from "react-native";

import { AuthShell } from "@/components/AuthShell";
import { Button } from "@/components/Button";
import { Field } from "@/components/Field";
import { Banner } from "@/components/States";
import { Text } from "@/components/Text";
import { errorMessage } from "@/lib/api/messages";
import { useSession } from "@/lib/auth/session";
import { emailError } from "@/lib/auth/validation";
import { colors, space } from "@/theme";

export default function SignIn() {
  const { state, signIn, retry } = useSession();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<{ email?: string | undefined; password?: string | undefined }>({});
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const reason = state.status === "signedOut" ? state.reason : "none";

  async function submit() {
    const next = { email: emailError(email), password: password ? undefined : "Enter your password." };
    setErrors(next);
    setMessage(null);
    if (next.email || next.password) return;
    setBusy(true);
    try {
      await signIn(email.trim(), password);
    } catch (error) {
      setMessage(errorMessage(error));
      setBusy(false);
    }
  }

  return (
    <AuthShell
      title="Sign in"
      intro="Continue with your projects."
      footer={
        <>
          <Text>
            New to ArchNova?{" "}
            <Link href="/sign-up" replace style={{ color: colors.accentDeep, textDecorationLine: "underline" }}>
              Create an account
            </Link>
          </Text>
          <Link href="/forgot-password" replace style={{ color: colors.accentDeep, textDecorationLine: "underline" }}>
            Forgot your password?
          </Link>
        </>
      }
    >
      {reason === "expired" ? <Banner tone="warning">Your session has ended. Please sign in again.</Banner> : null}
      {reason === "signedOut" ? <Banner tone="success">You have signed out.</Banner> : null}
      {reason === "unavailable" ? (
        <View style={{ gap: space.sm }}>
          <Banner tone="warning">ArchNova could not be reached, so your session was not restored.</Banner>
          <Button label="Try again" variant="secondary" onPress={retry} style={{ alignSelf: "flex-start" }} />
        </View>
      ) : null}
      {message ? <Banner tone="danger">{message}</Banner> : null}
      <View style={{ gap: space.lg }}>
        <Field label="Email" value={email} onChangeText={setEmail} error={errors.email} autoComplete="email" keyboardType="email-address" autoCapitalize="none" inputMode="email" textContentType="emailAddress" onSubmitEditing={submit} />
        <Field label="Password" value={password} onChangeText={setPassword} error={errors.password} secureTextEntry autoComplete="current-password" textContentType="password" onSubmitEditing={submit} />
        <Button label="Sign in" onPress={submit} busy={busy} />
      </View>
    </AuthShell>
  );
}
