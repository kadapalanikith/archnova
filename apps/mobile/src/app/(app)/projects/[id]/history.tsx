import type { Page, Version, VersionSummary } from "@archnova/shared-types";
import { useState } from "react";
import { StyleSheet, View } from "react-native";

import { Button } from "@/components/Button";
import { ConfirmDialog, useConfirm } from "@/components/ConfirmDialog";
import { Screen } from "@/components/Layout";
import { Banner, EmptyState, ErrorState, Loading } from "@/components/States";
import { Tag } from "@/components/StatusBadge";
import { Heading, Text } from "@/components/Text";
import { Title } from "@/components/Title";
import { ApiRequestError } from "@/lib/api/client";
import { errorMessage } from "@/lib/api/messages";
import { useApi } from "@/lib/auth/session";
import { formatDateTime, relativeTime, SOURCE_LABEL } from "@/lib/format";
import { useProject } from "@/lib/project/context";
import { describeDocument } from "@/lib/project/snapshot";
import { useResource } from "@/lib/use-resource";
import { colors, space } from "@/theme";

const PAGE = 20;

/**
 * Every saved version, newest first. Versions are immutable: restoring one
 * creates a new version with its content, so history is never lost.
 */
export default function History() {
  const api = useApi();
  const { project, reload } = useProject();
  const list = useResource<Page<VersionSummary>>(`history:${project.id}:${project.currentVersionId}`, () => api.listVersions(project.id, { limit: PAGE }));
  const [more, setMore] = useState<VersionSummary[]>([]);
  const [moreKey, setMoreKey] = useState(project.currentVersionId);
  const [loadingMore, setLoadingMore] = useState(false);
  const [open, setOpen] = useState<string | null>(null);
  const [target, setTarget] = useState<VersionSummary | null>(null);
  const [result, setResult] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const confirm = useConfirm();

  if (moreKey !== project.currentVersionId) {
    setMoreKey(project.currentVersionId);
    setMore([]);
  }

  if (list.status === "error" && !list.data) return <Screen><ErrorState error={list.error} onRetry={list.reload} /></Screen>;
  if (!list.data) return <Loading label="Loading history" />;

  const items = [...list.data.items, ...more];
  const total = list.data.total;

  async function loadMore() {
    setLoadingMore(true);
    try {
      const next = await api.listVersions(project.id, { limit: PAGE, offset: items.length });
      setMore((m) => [...m, ...next.items]);
    } catch (error) {
      setResult({ tone: "danger", text: errorMessage(error) });
    } finally {
      setLoadingMore(false);
    }
  }

  async function restore() {
    if (!target) return;
    await confirm.run(async () => {
      try {
        const created = await api.restoreVersion(project.id, target.id, {
          baseVersionId: project.currentVersionId,
          message: `Restored version ${target.versionNumber}`,
        });
        setResult({ tone: "success", text: `Version ${target.versionNumber} restored as version ${created.versionNumber}.` });
        reload();
      } catch (error) {
        if (error instanceof ApiRequestError && error.code === "version_conflict") reload();
        setResult({ tone: "danger", text: errorMessage(error) });
      }
    });
  }

  return (
    <Screen contentStyle={{ maxWidth: 820 }}>
      <Title>{`History · ${project.name}`}</Title>
      <View style={{ gap: space.xs }}>
        <Heading level={1}>Version history</Heading>
        <Text>
          {total === 0 ? "No versions yet." : `${total} version${total === 1 ? "" : "s"}, newest first.`} Saved versions are never changed or deleted; restoring one saves a copy of it as the newest version.
        </Text>
      </View>
      {result ? <Banner tone={result.tone}>{result.text}</Banner> : null}
      {total === 0 ? (
        <EmptyState title="No versions yet">Save the plot and floors as a first version from the workspace.</EmptyState>
      ) : null}
      <View role="list" aria-label="Versions">
        {items.map((v) => (
          <View key={v.id} role="listitem" style={[styles.row, v.isCurrent && styles.current]}>
            <View style={styles.head}>
              <Text style={styles.number}>Version {v.versionNumber}</Text>
              {v.isCurrent ? <Tag label="Current" tone="sage" /> : null}
              <Tag label={SOURCE_LABEL[v.source]} />
            </View>
            {v.message ? <Text style={{ color: colors.ink }}>{v.message}</Text> : null}
            <Text variant="small" aria-label={`Saved ${formatDateTime(v.createdAt)}`}>
              {formatDateTime(v.createdAt)} ({relativeTime(v.createdAt)})
            </Text>
            <View style={styles.actions}>
              <Button
                label={open === v.id ? "Hide details" : "Details"}
                size="sm"
                variant="secondary"
                aria-expanded={open === v.id}
                accessibilityLabel={`${open === v.id ? "Hide details of" : "Details of"} version ${v.versionNumber}`}
                onPress={() => setOpen(open === v.id ? null : v.id)}
              />
              {!v.isCurrent ? (
                <Button
                  label="Restore"
                  size="sm"
                  variant="secondary"
                  accessibilityLabel={`Restore version ${v.versionNumber}`}
                  onPress={() => {
                    setTarget(v);
                    setResult(null);
                    confirm.show();
                  }}
                />
              ) : null}
            </View>
            {open === v.id ? <VersionDetails projectId={project.id} summary={v} all={items} /> : null}
          </View>
        ))}
      </View>
      {items.length < total ? <Button label="Show older versions" variant="secondary" onPress={loadMore} busy={loadingMore} style={{ alignSelf: "center" }} /> : null}
      <ConfirmDialog
        visible={confirm.open}
        title={target ? `Restore version ${target.versionNumber}?` : "Restore version?"}
        confirmLabel="Restore"
        busy={confirm.busy}
        onCancel={confirm.hide}
        onConfirm={restore}
      >
        A copy of it becomes the newest version. The current version stays in the history.
      </ConfirmDialog>
    </Screen>
  );
}

function VersionDetails({ projectId, summary, all }: { projectId: string; summary: VersionSummary; all: VersionSummary[] }) {
  const api = useApi();
  const version = useResource<Version>(`v:${summary.id}`, () => api.getVersion(projectId, summary.id));
  const numberOf = (id: string | null) => (id ? all.find((v) => v.id === id)?.versionNumber : undefined);
  if (version.status === "error") return <ErrorState error={version.error} onRetry={version.reload} />;
  if (!version.data) return <Loading label="Loading version" />;
  const counts = describeDocument(version.data.document);
  const restoredFrom = numberOf(summary.restoredFromVersionId);
  const parent = numberOf(summary.parentVersionId);
  return (
    <View style={styles.details}>
      <Text variant="small">
        {counts.floors} floor{counts.floors === 1 ? "" : "s"} ({version.data.document.building.floors.map((f) => f.name).join(", ")}) · {counts.rooms} room{counts.rooms === 1 ? "" : "s"} · {counts.walls} wall{counts.walls === 1 ? "" : "s"}
      </Text>
      <Text variant="small">
        Schema {summary.schemaVersion}
        {parent ? ` · saved on top of version ${parent}` : ""}
        {restoredFrom ? ` · copy of version ${restoredFrom}` : ""}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  row: { gap: space.xs, paddingVertical: space.lg, paddingHorizontal: space.md, borderBottomWidth: 1, borderBottomColor: colors.rule },
  current: { backgroundColor: colors.paperRaised },
  head: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: space.sm },
  number: { fontSize: 17, fontWeight: "600", color: colors.ink },
  actions: { flexDirection: "row", flexWrap: "wrap", gap: space.sm, marginTop: space.xs },
  details: { marginTop: space.sm, padding: space.md, backgroundColor: colors.paperDeep, gap: space.xs },
});
