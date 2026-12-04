import { Link } from "expo-router";
import { useState } from "react";
import { View } from "react-native";

import { AuthShell } from "@/components/AuthShell";
import { Button } from "@/components/Button";
import { Field } from "@/components/Field";
import { Banner } from "@/components/States";
import { errorMessage } from "@/lib/api/messages";
import { useSession } from "@/lib/auth/session";
import { emailError } from "@/lib/auth/validation";
import { config } from "@/lib/config";
import { colors, space } from "@/theme";

/**
 * Requests a reset link. The link opens the website's reset page (the API's
 * ARCHNOVA_APP_BASE_URL), which already implements the confirmation step.
 */
export default function ForgotPassword() {
  const { api } = useSession();
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | undefined>();
  const [message, setMessage] = useState<string | null>(null);
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);

  async function submit() {
    const e = emailError(email);
    setError(e);
    setMessage(null);
    if (e) return;
    setBusy(true);
    try {
      await api.requestPasswordReset(email.trim());
      setSent(true);
    } catch (err) {
      setMessage(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell
      title="Reset your password"
      intro="Enter your account's email and we'll send a link to choose a new password."
      footer={
        <Link href="/sign-in" replace style={{ color: colors.accentDeep, textDecorationLine: "underline" }}>
          Back to sign in
        </Link>
      }
    >
      {sent ? (
        <Banner tone="success">If an account uses that address, a reset link is on its way. The link opens the ArchNova website ({config.siteUrl.replace(/^https?:\/\//, "")}).</Banner>
      ) : null}
      {message ? <Banner tone="danger">{message}</Banner> : null}
      <View style={{ gap: space.lg }}>
        <Field label="Email" value={email} onChangeText={setEmail} error={error} autoComplete="email" keyboardType="email-address" autoCapitalize="none" inputMode="email" onSubmitEditing={submit} />
        <Button label="Send reset link" onPress={submit} busy={busy} />
      </View>
    </AuthShell>
  );
}
