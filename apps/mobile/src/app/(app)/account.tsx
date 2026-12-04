import type { PreferredUnits } from "@archnova/shared-types";
import { useState } from "react";

import { Button } from "@/components/Button";
import { Choice } from "@/components/Choice";
import { ConfirmDialog, useConfirm } from "@/components/ConfirmDialog";
import { Field } from "@/components/Field";
import { PageTitle, Screen, Section } from "@/components/Layout";
import { Banner } from "@/components/States";
import { Text } from "@/components/Text";
import { Title } from "@/components/Title";
import { errorMessage, fieldErrors } from "@/lib/api/messages";
import { useSession, useUser } from "@/lib/auth/session";
import { nameError, newPasswordError } from "@/lib/auth/validation";
import { formatDate } from "@/lib/format";

export default function Account() {
  const { api, setUser, signOut } = useSession();
  const user = useUser();
  const [displayName, setDisplayName] = useState(user.displayName);
  const [units, setUnits] = useState<PreferredUnits>(user.preferredUnits);
  const [nameErr, setNameErr] = useState<string | undefined>();
  const [profileResult, setProfileResult] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const [savingProfile, setSavingProfile] = useState(false);

  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [pwErrors, setPwErrors] = useState<{ current?: string | undefined; next?: string | undefined }>({});
  const [pwResult, setPwResult] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const [savingPw, setSavingPw] = useState(false);

  const everywhere = useConfirm();

  async function saveProfile() {
    const e = nameError(displayName);
    setNameErr(e);
    setProfileResult(null);
    if (e) return;
    setSavingProfile(true);
    try {
      const updated = await api.updateMe({ displayName: displayName.trim(), preferredUnits: units });
      setUser(updated);
      setProfileResult({ tone: "success", text: "Profile saved." });
    } catch (error) {
      setNameErr(fieldErrors(error).displayName);
      setProfileResult({ tone: "danger", text: errorMessage(error) });
    } finally {
      setSavingProfile(false);
    }
  }

  async function changePassword() {
    const errs = { current: current ? undefined : "Enter your current password.", next: newPasswordError(next) };
    setPwErrors(errs);
    setPwResult(null);
    if (errs.current || errs.next) return;
    setSavingPw(true);
    try {
      await api.changePassword({ currentPassword: current, newPassword: next });
      setCurrent("");
      setNext("");
      setPwResult({ tone: "success", text: "Password changed. Your other devices have been signed out." });
    } catch (error) {
      const code = (error as { code?: string }).code;
      setPwErrors(code === "invalid_current_password" ? { current: "That is not your current password." } : { next: fieldErrors(error).newPassword });
      setPwResult({ tone: "danger", text: code === "invalid_current_password" ? "Your current password was not accepted." : errorMessage(error) });
    } finally {
      setSavingPw(false);
    }
  }

  return (
    <Screen contentStyle={{ maxWidth: 720 }}>
      <Title>Account</Title>
      <PageTitle title="Account" intro={`${user.email} · member since ${formatDate(user.createdAt)}`} />

      <Section title="Profile">
        <Field label="Your name" value={displayName} onChangeText={setDisplayName} error={nameErr} maxLength={80} autoComplete="name" />
        <Choice
          label="Default units"
          options={[
            { value: "metric", label: "Metric", hint: "metres" },
            { value: "imperial", label: "Imperial", hint: "feet" },
          ]}
          value={units}
          onChange={setUnits}
        />
        <Text variant="small">Measurements are always stored precisely; units only change how they are shown and entered.</Text>
        {profileResult ? <Banner tone={profileResult.tone}>{profileResult.text}</Banner> : null}
        <Button label="Save profile" onPress={saveProfile} busy={savingProfile} style={{ alignSelf: "flex-start" }} />
      </Section>

      <Section title="Password">
        <Field label="Current password" value={current} onChangeText={setCurrent} error={pwErrors.current} secureTextEntry autoComplete="current-password" />
        <Field label="New password" value={next} onChangeText={setNext} error={pwErrors.next} hint="At least 10 characters." secureTextEntry autoComplete="new-password" />
        {pwResult ? <Banner tone={pwResult.tone}>{pwResult.text}</Banner> : null}
        <Button label="Change password" variant="secondary" onPress={changePassword} busy={savingPw} style={{ alignSelf: "flex-start" }} />
      </Section>

      <Section title="Sessions">
        <Text>Signed in somewhere you no longer use? End every session, including this one.</Text>
        <Button label="Sign out everywhere" variant="secondary" onPress={everywhere.show} style={{ alignSelf: "flex-start" }} />
      </Section>

      <ConfirmDialog
        visible={everywhere.open}
        title="Sign out everywhere?"
        confirmLabel="Sign out everywhere"
        busy={everywhere.busy}
        onCancel={everywhere.hide}
        onConfirm={() =>
          everywhere.run(async () => {
            try {
              await api.logoutAll();
            } finally {
              await signOut();
            }
          })
        }
      >
        Every device, including this one, will need your password again.
      </ConfirmDialog>
    </Screen>
  );
}
