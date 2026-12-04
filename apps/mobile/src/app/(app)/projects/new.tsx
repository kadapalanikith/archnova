import { router } from "expo-router";
import { useState } from "react";
import { View } from "react-native";

import { Button } from "@/components/Button";
import { Field } from "@/components/Field";
import { PageTitle, Screen } from "@/components/Layout";
import { Banner } from "@/components/States";
import { Title } from "@/components/Title";
import { errorMessage, fieldErrors } from "@/lib/api/messages";
import { useApi } from "@/lib/auth/session";
import { space } from "@/theme";

export default function NewProject() {
  const api = useApi();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [errors, setErrors] = useState<{ name?: string | undefined; description?: string | undefined }>({});
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function create() {
    const next = {
      name: !name.trim() ? "Give the project a name." : name.trim().length > 120 ? "At most 120 characters." : undefined,
      description: description.length > 2000 ? "At most 2,000 characters." : undefined,
    };
    setErrors(next);
    setMessage(null);
    if (next.name || next.description) return;
    setBusy(true);
    try {
      const project = await api.createProject({ name: name.trim(), description: description.trim() || null });
      router.replace(`/projects/${project.id}/plot`);
    } catch (error) {
      const f = fieldErrors(error);
      setErrors({ name: f.name, description: f.description });
      setMessage(errorMessage(error));
      setBusy(false);
    }
  }

  return (
    <Screen contentStyle={{ maxWidth: 640 }}>
      <Title>New project</Title>
      <PageTitle title="New project" intro="Name it after the home or the plot. You can change everything later." />
      {message ? <Banner tone="danger">{message}</Banner> : null}
      <View style={{ gap: space.lg }}>
        <Field label="Project name" value={name} onChangeText={setName} error={errors.name} placeholder="e.g. Family home, Plot 42" maxLength={120} autoFocus onSubmitEditing={create} />
        <Field label="Description (optional)" value={description} onChangeText={setDescription} error={errors.description} multiline maxLength={2000} placeholder="Anything worth remembering about this project" />
        <View style={{ flexDirection: "row", gap: space.sm, flexWrap: "wrap" }}>
          <Button label="Create and set up the plot" onPress={create} busy={busy} />
          <Button label="Cancel" variant="ghost" onPress={() => (router.canGoBack() ? router.back() : router.replace("/"))} />
        </View>
      </View>
    </Screen>
  );
}
