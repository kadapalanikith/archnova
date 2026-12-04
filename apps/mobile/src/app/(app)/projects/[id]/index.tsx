import type { Page, VersionSummary } from "@archnova/shared-types";
import { Link } from "expo-router";
import { StyleSheet, useWindowDimensions, View } from "react-native";

import { Card, Screen } from "@/components/Layout";
import { PlotPreview } from "@/components/PlotPreview";
import { ErrorState, Loading } from "@/components/States";
import { Tag } from "@/components/StatusBadge";
import { Heading, Text } from "@/components/Text";
import { Title } from "@/components/Title";
import { useApi, useUser } from "@/lib/auth/session";
import { formatDateTime, relativeTime, SOURCE_LABEL } from "@/lib/format";
import { useProject } from "@/lib/project/context";
import { perimeter, signedArea } from "@/lib/project/geometry";
import { bearingOf, directionName, FRONT } from "@/lib/project/orientation";
import { edgeLabels, fromSiteOut } from "@/lib/project/plot";
import { nextStep } from "@/lib/project/progress";
import { summarise } from "@/lib/project/requirements";
import { useProjectSetup } from "@/lib/project/use-setup";
import { useRefreshOnFocus } from "@/lib/use-refresh-on-focus";
import { useResource } from "@/lib/use-resource";
import { formatArea, formatLength } from "@/lib/units";
import { colors, layout, space } from "@/theme";

export default function ProjectOverview() {
  const { project } = useProject();
  const user = useUser();
  const api = useApi();
  const units = user.preferredUnits;
  const { width } = useWindowDimensions();
  const setup = useProjectSetup(project.id, project.updatedAt);
  const versions = useResource<Page<VersionSummary>>(`versions:${project.id}:${project.currentVersionId}`, () => api.listVersions(project.id, { limit: 3 }));
  useRefreshOnFocus(() => {
    setup.reload();
    versions.reload();
  });
  const base = `/projects/${project.id}` as const;
  const step = nextStep(project);
  const wide = width >= layout.wide;

  const steps = [
    { done: project.hasSite && project.floorCount > 0, title: "Plot and floors", text: "Dimensions, shape, orientation, roads, setbacks and floors.", href: `${base}/plot` },
    { done: project.hasRequirements, title: "Requirements", text: "Bedrooms, bathrooms, kitchen, parking and other rooms.", href: `${base}/requirements` },
    { done: project.currentVersionId !== null, title: "First version", text: "Save the plot and floors as a design version.", href: `${base}/workspace` },
  ];

  return (
    <Screen>
      <Title>{project.name}</Title>
      {project.description ? <Text>{project.description}</Text> : null}

      <View style={{ gap: space.md }}>
        <Heading level={2}>Set-up</Heading>
        <View style={[styles.steps, wide && { flexDirection: "row" }]}>
          {steps.map((s, i) => (
            <Link key={s.title} href={s.href} style={[styles.step, wide && { flex: 1 }, s.done ? styles.stepDone : null]}>
              <Text style={styles.stepNumber}>{s.done ? "✓ Done" : `Step ${i + 1}`}</Text>
              {"\n"}
              <Text style={styles.stepTitle}>{s.title}</Text>
              {"\n"}
              <Text variant="small">{s.text}</Text>
            </Link>
          ))}
        </View>
        <Text variant="small">Next: {step.label}.</Text>
      </View>

      {setup.status === "error" ? <ErrorState error={setup.error} onRetry={setup.reload} /> : null}
      {!setup.data && setup.status === "loading" ? <Loading label="Loading plot and requirements" /> : null}
      {setup.data ? (
        <View style={[styles.columns, wide && { flexDirection: "row", alignItems: "flex-start" }]}>
          <Card style={wide ? { flex: 1 } : undefined}>
            <Heading level={2}>Plot</Heading>
            {setup.data.site ? (
              (() => {
                const form = fromSiteOut(setup.data.site, units);
                const boundary = setup.data.site.site.boundary;
                const angle = setup.data.site.site.northAngleDeg ?? 0;
                return (
                  <>
                    <PlotPreview
                      points={boundary}
                      roads={form.roads}
                      edgeLabels={edgeLabels(form)}
                      northAngleDeg={angle}
                      units={units}
                      height={240}
                      title={`Plot outline, ${formatArea(Math.abs(signedArea(boundary)), units)}`}
                    />
                    <Text>
                      {formatArea(Math.abs(signedArea(boundary)), units)} · perimeter {formatLength(perimeter(boundary), units)}
                    </Text>
                    {form.shape !== "custom" ? <Text variant="small">Front faces {directionName(bearingOf(FRONT, angle))}.</Text> : null}
                    <Text variant="small">
                      {setup.data.floors.length > 0 ? setup.data.floors.map((f) => f.name).join(", ") : "No floors yet."}
                    </Text>
                  </>
                );
              })()
            ) : (
              <Text>Not set up yet.</Text>
            )}
            <Link href={`${base}/plot`} style={styles.link}>
              {setup.data.site ? "Edit plot and floors" : "Set up the plot"}
            </Link>
          </Card>
          <View style={[{ gap: space.lg }, wide && { flex: 1 }]}>
            <Card>
              <Heading level={2}>Requirements</Heading>
              <Text>{setup.data.requirements ? summarise(setup.data.requirements.requirements) : "Not added yet."}</Text>
              {setup.data.requirements?.requirements.notes ? (
                <Text variant="small" numberOfLines={3}>
                  “{setup.data.requirements.requirements.notes}”
                </Text>
              ) : null}
              <Link href={`${base}/requirements`} style={styles.link}>
                {setup.data.requirements ? "Edit requirements" : "Add requirements"}
              </Link>
            </Card>
            <Card>
              <Heading level={2}>Recent versions</Heading>
              {versions.status === "error" ? <ErrorState error={versions.error} onRetry={versions.reload} /> : null}
              {versions.data && versions.data.items.length === 0 ? <Text>No versions saved yet.</Text> : null}
              {versions.data?.items.map((v) => (
                <View key={v.id} style={styles.version}>
                  <Text style={{ color: colors.ink, fontWeight: "600" }}>Version {v.versionNumber}</Text>
                  {v.isCurrent ? <Tag label="Current" tone="sage" /> : null}
                  <Text variant="small" aria-label={formatDateTime(v.createdAt)}>
                    {SOURCE_LABEL[v.source]} · {relativeTime(v.createdAt)}
                  </Text>
                </View>
              ))}
              <Link href={`${base}/history`} style={styles.link}>
                Version history
              </Link>
            </Card>
          </View>
        </View>
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  steps: { gap: space.md },
  step: { padding: space.lg, borderWidth: 1, borderColor: colors.ruleStrong, backgroundColor: colors.paperRaised, borderRadius: 2 },
  stepDone: { borderColor: colors.sage, backgroundColor: colors.sageWash },
  stepNumber: { fontFamily: "monospace", fontSize: 11, letterSpacing: 1.2, textTransform: "uppercase", color: colors.graphite },
  stepTitle: { fontSize: 17, fontWeight: "600", color: colors.ink },
  columns: { gap: space.lg },
  link: { color: colors.accentDeep, textDecorationLine: "underline", fontSize: 15, alignSelf: "flex-start", paddingVertical: 4 },
  version: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: space.sm, borderBottomWidth: 1, borderBottomColor: colors.rule, paddingBottom: space.sm },
});
