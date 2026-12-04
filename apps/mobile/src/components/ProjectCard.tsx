import type { Project } from "@archnova/shared-types";
import { Link } from "expo-router";
import { Pressable, StyleSheet, View } from "react-native";

import { relativeTime } from "@/lib/format";
import { nextStep } from "@/lib/project/progress";
import { colors, fonts, space } from "@/theme";
import { StatusBadge } from "./StatusBadge";
import { Text } from "./Text";

export function ProjectCard({ project }: { project: Project }) {
  const step = nextStep(project);
  const items = [
    { label: "Plot", done: project.hasSite },
    { label: project.floorCount > 0 ? `${project.floorCount} floor${project.floorCount === 1 ? "" : "s"}` : "Floors", done: project.floorCount > 0 },
    { label: "Requirements", done: project.hasRequirements },
    { label: "Design saved", done: project.currentVersionId !== null },
  ];
  return (
    <Link href={`/projects/${project.id}`} asChild>
      <Pressable
        role="link"
        testID="project-card"
        style={({ pressed }) => [styles.card, pressed && { borderColor: colors.sage }]}
      >
        <View style={styles.top}>
          <Text style={styles.name} numberOfLines={2}>
            {project.name}
          </Text>
          <StatusBadge status={project.status} />
        </View>
        {project.description ? (
          <Text variant="small" numberOfLines={2}>
            {project.description}
          </Text>
        ) : null}
        <View style={styles.checks}>
          {items.map((item) => (
            <Text key={item.label} variant="small" style={[styles.check, item.done && styles.done]}>
              {item.done ? "✓ " : "○ "}
              {item.label}
            </Text>
          ))}
        </View>
        <View style={styles.bottom}>
          <Text variant="small" style={styles.next}>
            Next: {step.label}
          </Text>
          <Text variant="small">
            Modified {relativeTime(project.updatedAt)}
          </Text>
        </View>
      </Pressable>
    </Link>
  );
}

const styles = StyleSheet.create({
  card: { flex: 1, backgroundColor: colors.paperRaised, borderWidth: 1, borderColor: colors.rule, padding: space.lg, gap: space.md, borderRadius: 2, minHeight: 190 },
  top: { flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start", gap: space.md },
  name: { fontFamily: fonts.display, fontSize: 22, lineHeight: 26, color: colors.ink, flexShrink: 1 },
  checks: { flexDirection: "row", flexWrap: "wrap", columnGap: space.md, rowGap: 2 },
  check: { color: colors.graphite },
  done: { color: colors.sage },
  bottom: { marginTop: "auto", gap: 2, borderTopWidth: 1, borderTopColor: colors.rule, paddingTop: space.sm },
  next: { color: colors.inkSoft, fontWeight: "500" },
});
