import type { Version } from "@archnova/shared-types";
import { Link } from "expo-router";
import { useState } from "react";
import { StyleSheet, useWindowDimensions, View } from "react-native";

import { Button } from "@/components/Button";
import { Choice } from "@/components/Choice";
import { Field } from "@/components/Field";
import { Card, Screen } from "@/components/Layout";
import { PlotPreview } from "@/components/PlotPreview";
import { Banner, ErrorState, Loading } from "@/components/States";
import { Tag } from "@/components/StatusBadge";
import { Heading, Text } from "@/components/Text";
import { Title } from "@/components/Title";
import { ApiRequestError } from "@/lib/api/client";
import { errorMessage } from "@/lib/api/messages";
import { useApi, useUser } from "@/lib/auth/session";
import { formatDateTime, SOURCE_LABEL } from "@/lib/format";
import { useProject } from "@/lib/project/context";
import { edgeLabels, fromSiteOut } from "@/lib/project/plot";
import { buildSnapshot, describeDocument } from "@/lib/project/snapshot";
import { useProjectSetup } from "@/lib/project/use-setup";
import { WORKSPACE_TOOLS } from "@/lib/project/workspace-tools";
import { useResource } from "@/lib/use-resource";
import { colors, layout, space } from "@/theme";

/**
 * The design workspace. Today it shows the saved design and the plot, and
 * saves versions from the plot and floor programme. The generator, editor,
 * 3D viewer, Vastu analysis and assistant will plug in here (see
 * WORKSPACE_TOOLS); none of them exists yet, and the workspace says so.
 */
export default function Workspace() {
  const api = useApi();
  const user = useUser();
  const { project, reload } = useProject();
  const { width } = useWindowDimensions();
  const setup = useProjectSetup(project.id, project.updatedAt);
  const current = useResource<Version | null>(`version:${project.id}:${project.currentVersionId}`, () =>
    project.currentVersionId ? api.getVersion(project.id, project.currentVersionId) : Promise.resolve(null),
  );
  const [level, setLevel] = useState<string>("0");
  const [message, setMessage] = useState("");
  const [result, setResult] = useState<{ tone: "success" | "danger" | "warning"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const wide = width >= layout.wide;

  const failed = setup.status === "error" ? setup.error : current.status === "error" ? current.error : null;
  if (failed && (!setup.data || (project.currentVersionId && !current.data))) {
    return (
      <Screen>
        <ErrorState
          error={failed}
          onRetry={() => {
            setup.reload();
            current.reload();
          }}
        />
      </Screen>
    );
  }
  if (!setup.data || (project.currentVersionId && !current.data)) return <Loading label="Opening the workspace" />;

  const doc = current.data?.document ?? null;
  const floors = doc ? doc.building.floors : setup.data.floors.map((f) => ({ id: f.id, level: f.level, name: f.name, heightMm: f.heightMm }));
  const shownFloor = floors.find((f) => String(f.level) === level) ?? floors.find((f) => f.level === 0) ?? floors[0];
  const site = doc?.site ?? setup.data.site?.site ?? null;
  const counts = doc ? describeDocument(doc) : null;

  async function save() {
    if (!setup.data) return;
    setResult(null);
    const snapshot = buildSnapshot({ projectName: project.name, units: user.preferredUnits, site: setup.data.site, floors: setup.data.floors, current: doc });
    if (!snapshot.ok) {
      const text =
        snapshot.reason === "no_site"
          ? "Set up the plot first: a version needs a plot."
          : snapshot.reason === "no_floors"
            ? "Add at least one floor on the plot page first."
            : snapshot.reason === "would_remove_content" && `The floor programme no longer includes level${snapshot.levels.length === 1 ? "" : "s"} ${snapshot.levels.join(", ")}, which ${snapshot.levels.length === 1 ? "has" : "have"} rooms or walls in the current design. Nothing was saved.`;
      setResult({ tone: "warning", text: text || "This version could not be built." });
      return;
    }
    setBusy(true);
    try {
      const saved = await api.saveVersion(project.id, {
        baseVersionId: project.currentVersionId,
        document: snapshot.document,
        message: message.trim() || null,
        source: "manual",
      });
      setMessage("");
      setResult({ tone: "success", text: `Saved as version ${saved.versionNumber}.` });
      reload();
    } catch (error) {
      if (error instanceof ApiRequestError && error.code === "version_conflict") reload();
      setResult({ tone: "danger", text: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  const plotForm = setup.data.site ? fromSiteOut(setup.data.site, user.preferredUnits) : null;

  return (
    <Screen>
      <Title>{`Workspace · ${project.name}`}</Title>
      <View style={[styles.columns, wide && { flexDirection: "row", alignItems: "flex-start" }]}>
        <View style={[{ gap: space.lg }, wide && { flex: 3 }]}>
          <View style={styles.headRow}>
            <Heading level={2}>Design</Heading>
            {current.data ? <Tag label={`Version ${current.data.versionNumber}`} tone="sage" /> : <Tag label="No version yet" />}
          </View>
          {floors.length > 1 ? (
            <Choice label="Floor" options={[...floors].sort((a, b) => b.level - a.level).map((f) => ({ value: String(f.level), label: f.name }))} value={String(shownFloor?.level ?? 0)} onChange={setLevel} />
          ) : null}
          <View style={styles.canvas}>
            {site && plotForm ? (
              <PlotPreview
                points={site.boundary}
                roads={Array.from({ length: site.boundary.length }, (_, i) => (site.roads ?? []).some((r) => r.edgeIndex === i))}
                edgeLabels={edgeLabels(plotForm)}
                northAngleDeg={site.northAngleDeg ?? 0}
                units={user.preferredUnits}
                height={wide ? 420 : 300}
                title={`Plot outline${shownFloor ? `, ${shownFloor.name}` : ""}`}
              />
            ) : (
              <View style={styles.empty}>
                <Text>No plot yet.</Text>
                <Link href={`/projects/${project.id}/plot`} style={styles.link}>
                  Set up the plot
                </Link>
              </View>
            )}
            <Text variant="small">
              {shownFloor ? `${shownFloor.name}: ` : ""}
              {counts && counts.rooms > 0
                ? `${doc?.building.floors.find((f) => f.level === shownFloor?.level)?.rooms?.length ?? 0} rooms on this floor. Drawing rooms needs the 2D editor (Phase 6).`
                : "No rooms yet. Room layouts will come from floor-plan generation (Phase 5) and the 2D editor (Phase 6)."}
            </Text>
          </View>

          <Card>
            <Heading level={2}>Save a version</Heading>
            <Text variant="small">
              Saves the current plot and floors as a new, permanent version of the design{doc ? ", keeping everything already in it" : ""}. Versions are never overwritten; you can restore any of them from History.
            </Text>
            <Field label="What changed (optional)" value={message} onChangeText={setMessage} maxLength={500} placeholder="e.g. Wider plot after survey" />
            {result ? <Banner tone={result.tone}>{result.text}</Banner> : null}
            <View style={{ flexDirection: "row", flexWrap: "wrap", gap: space.md, alignItems: "center" }}>
              <Button label="Save version" onPress={save} busy={busy} disabled={!setup.data.site} />
              <Link href={`/projects/${project.id}/history`} style={styles.link}>
                Version history
              </Link>
            </View>
          </Card>

          {current.data && counts ? (
            <Text variant="small">
              Version {current.data.versionNumber} · {SOURCE_LABEL[current.data.source]} · {formatDateTime(current.data.createdAt)} · {counts.floors} floor{counts.floors === 1 ? "" : "s"}, {counts.rooms} room{counts.rooms === 1 ? "" : "s"}
            </Text>
          ) : null}
        </View>

        <View style={[{ gap: space.md }, wide && { flex: 2 }]} role="region" aria-label="Design tools">
          <Heading level={2}>Design tools</Heading>
          <Text variant="small">These tools will work on this design as they are built. None is available yet.</Text>
          {WORKSPACE_TOOLS.map((tool) => (
            <View key={tool.id} style={styles.tool} aria-disabled>
              <View style={styles.headRow}>
                <Text style={{ color: colors.ink, fontWeight: "600", flexShrink: 1 }}>{tool.name}</Text>
                <Tag label={`Phase ${tool.phase} · not built`} />
              </View>
              <Text variant="small">{tool.purpose}</Text>
            </View>
          ))}
        </View>
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  columns: { gap: space.xl },
  headRow: { flexDirection: "row", alignItems: "center", flexWrap: "wrap", gap: space.sm, justifyContent: "space-between" },
  canvas: { gap: space.sm },
  empty: { height: 260, borderWidth: 1, borderStyle: "dashed", borderColor: colors.ruleStrong, alignItems: "center", justifyContent: "center", gap: space.sm },
  tool: { borderWidth: 1, borderColor: colors.rule, borderStyle: "dashed", padding: space.md, gap: space.xs, backgroundColor: colors.paper },
  link: { color: colors.accentDeep, textDecorationLine: "underline", fontSize: 15, paddingVertical: 8 },
});
