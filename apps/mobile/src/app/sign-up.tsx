import { Link } from "expo-router";
import { useState } from "react";
import { View } from "react-native";

import { AuthShell } from "@/components/AuthShell";
import { Button } from "@/components/Button";
import { Field } from "@/components/Field";
import { Banner } from "@/components/States";
import { Text } from "@/components/Text";
import { errorMessage, fieldErrors } from "@/lib/api/messages";
import { useSession } from "@/lib/auth/session";
import { emailError, nameError, newPasswordError } from "@/lib/auth/validation";
import { config } from "@/lib/config";
import { colors, space } from "@/theme";

type Errors = { displayName?: string | undefined; email?: string | undefined; password?: string | undefined };

export default function SignUp() {
  const { signUp } = useSession();
  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit() {
    const next: Errors = { displayName: nameError(displayName), email: emailError(email), password: newPasswordError(password) };
    setErrors(next);
    setMessage(null);
    if (next.displayName || next.email || next.password) return;
    setBusy(true);
    try {
      await signUp(displayName.trim(), email.trim(), password);
    } catch (error) {
      const fields = fieldErrors(error);
      setErrors({ displayName: fields.displayName, email: fields.email, password: fields.password });
      setMessage(errorMessage(error));
      setBusy(false);
    }
  }

  const link = { color: colors.accentDeep, textDecorationLine: "underline" } as const;
  return (
    <AuthShell
      title="Create your account"
      intro="Free during early access. Your projects are private to you."
      footer={
        <Text>
          Already have an account?{" "}
          <Link href="/sign-in" replace style={link}>
            Sign in
          </Link>
        </Text>
      }
    >
      {message ? <Banner tone="danger">{message}</Banner> : null}
      <View style={{ gap: space.lg }}>
        <Field label="Your name" value={displayName} onChangeText={setDisplayName} error={errors.displayName} autoComplete="name" textContentType="name" />
        <Field label="Email" value={email} onChangeText={setEmail} error={errors.email} autoComplete="email" keyboardType="email-address" autoCapitalize="none" inputMode="email" textContentType="emailAddress" />
        <Field label="Password" value={password} onChangeText={setPassword} error={errors.password} hint="At least 10 characters." secureTextEntry autoComplete="new-password" textContentType="newPassword" onSubmitEditing={submit} />
        <Text variant="small">
          By creating an account you agree to the{" "}
          <Link href={`${config.siteUrl}/terms`} target="_blank" style={link}>
            terms
          </Link>{" "}
          and{" "}
          <Link href={`${config.siteUrl}/privacy`} target="_blank" style={link}>
            privacy policy
          </Link>
          .
        </Text>
        <Button label="Create account" onPress={submit} busy={busy} />
      </View>
    </AuthShell>
  );
}
