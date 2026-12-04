import type { ProjectStatus } from "@archnova/shared-types";
import { router } from "expo-router";
import { useState } from "react";
import { View } from "react-native";

import { Button } from "@/components/Button";
import { Choice } from "@/components/Choice";
import { ConfirmDialog, useConfirm } from "@/components/ConfirmDialog";
import { Field } from "@/components/Field";
import { Screen, Section } from "@/components/Layout";
import { Banner } from "@/components/States";
import { Text } from "@/components/Text";
import { Title } from "@/components/Title";
import { errorMessage, fieldErrors } from "@/lib/api/messages";
import { useApi } from "@/lib/auth/session";
import { formatDateTime } from "@/lib/format";
import { useProject } from "@/lib/project/context";

const STATUSES: { value: ProjectStatus; label: string; hint: string }[] = [
  { value: "draft", label: "Draft", hint: "Still setting up" },
  { value: "active", label: "Active", hint: "Being designed" },
  { value: "archived", label: "Archived", hint: "Kept for reference" },
];

export default function ProjectSettings() {
  const api = useApi();
  const { project, setProject } = useProject();
  const [name, setName] = useState(project.name);
  const [description, setDescription] = useState(project.description ?? "");
  const [status, setStatus] = useState<ProjectStatus>(project.status);
  const [errors, setErrors] = useState<{ name?: string | undefined; description?: string | undefined }>({});
  const [saveResult, setSaveResult] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const [saving, setSaving] = useState(false);

  // Until the user types a name, the copy's default follows the current name.
  const [customCopyName, setCopyName] = useState<string | null>(null);
  const copyName = customCopyName ?? `${project.name} (copy)`.slice(0, 120);
  const [copyError, setCopyError] = useState<string | null>(null);
  const [copying, setCopying] = useState(false);

  const removal = useConfirm();
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const dirty = name.trim() !== project.name || (description.trim() || null) !== (project.description ?? null) || status !== project.status;

  async function save() {
    const next = {
      name: !name.trim() ? "Give the project a name." : name.trim().length > 120 ? "At most 120 characters." : undefined,
      description: description.length > 2000 ? "At most 2,000 characters." : undefined,
    };
    setErrors(next);
    setSaveResult(null);
    if (next.name || next.description) return;
    setSaving(true);
    try {
      const updated = await api.updateProject(project.id, { name: name.trim(), description: description.trim() || null, status });
      setProject(updated);
      setName(updated.name);
      setSaveResult({ tone: "success", text: "Project details saved." });
    } catch (error) {
      const f = fieldErrors(error);
      setErrors({ name: f.name, description: f.description });
      setSaveResult({ tone: "danger", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function duplicate() {
    setCopyError(null);
    if (!copyName.trim() || copyName.trim().length > 120) {
      setCopyError("Give the copy a name of up to 120 characters.");
      return;
    }
    setCopying(true);
    try {
      const copy = await api.duplicateProject(project.id, copyName.trim());
      router.replace(`/projects/${copy.id}`);
    } catch (error) {
      setCopyError(errorMessage(error));
      setCopying(false);
    }
  }

  async function remove() {
    setDeleteError(null);
    await removal.run(async () => {
      try {
        await api.deleteProject(project.id);
        router.replace("/");
      } catch (error) {
        setDeleteError(errorMessage(error));
      }
    });
  }

  return (
    <Screen contentStyle={{ maxWidth: 720 }}>
      <Title>{`Settings · ${project.name}`}</Title>

      <Section title="Project details">
        <Field label="Project name" value={name} onChangeText={setName} error={errors.name} maxLength={120} />
        <Field label="Description" value={description} onChangeText={setDescription} error={errors.description} multiline maxLength={2000} />
        <Choice label="Status" options={STATUSES} value={status} onChange={setStatus} />
        <Text variant="small">
          Created {formatDateTime(project.createdAt)} · last modified {formatDateTime(project.updatedAt)}
        </Text>
        {saveResult ? <Banner tone={saveResult.tone}>{saveResult.text}</Banner> : null}
        <Button label="Save details" onPress={save} busy={saving} disabled={!dirty} style={{ alignSelf: "flex-start" }} />
      </Section>

      <Section title="Duplicate" intro="Copies the plot, floors, requirements and the current design (as version 1 of the copy). The version history is not copied.">
        <Field label="Name of the copy" value={copyName} onChangeText={setCopyName} maxLength={120} error={copyError ?? undefined} />
        <Button label="Duplicate project" variant="secondary" onPress={duplicate} busy={copying} style={{ alignSelf: "flex-start" }} />
      </Section>

      <Section title="Delete" intro="Removes the project and all its versions from your account.">
        {deleteError ? <Banner tone="danger">{deleteError}</Banner> : null}
        <View style={{ alignSelf: "flex-start" }}>
          <Button label="Delete project" variant="danger" onPress={removal.show} />
        </View>
      </Section>

      <ConfirmDialog visible={removal.open} title={`Delete “${project.name}”?`} confirmLabel="Delete project" destructive busy={removal.busy} onCancel={removal.hide} onConfirm={remove}>
        <Text>The project, its plot, requirements and every saved version will disappear from your account. You cannot undo this in the app.</Text>
      </ConfirmDialog>
    </Screen>
  );
}
