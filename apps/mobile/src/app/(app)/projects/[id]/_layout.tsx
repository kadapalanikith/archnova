import type { Project } from "@archnova/shared-types";
import { Link, Slot, useLocalSearchParams, usePathname } from "expo-router";
import { useMemo } from "react";
import { ScrollView, StyleSheet, View } from "react-native";

import { ErrorState, Loading } from "@/components/States";
import { StatusBadge } from "@/components/StatusBadge";
import { Text } from "@/components/Text";
import { ApiRequestError } from "@/lib/api/client";
import { useApi } from "@/lib/auth/session";
import { ProjectContext } from "@/lib/project/context";
import { useResource } from "@/lib/use-resource";
import { colors, fonts, layout, space } from "@/theme";

const SECTIONS = [
  { path: "", label: "Overview" },
  { path: "/plot", label: "Plot & floors" },
  { path: "/requirements", label: "Requirements" },
  { path: "/workspace", label: "Workspace" },
  { path: "/history", label: "History" },
  { path: "/settings", label: "Settings" },
] as const;

/** Loads the project once for all its sections and shows the section tabs. */
export default function ProjectLayout() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const api = useApi();
  const pathname = usePathname();
  const resource = useResource<Project>(`project:${id}`, () => api.getProject(id));
  const { data: project, setData, reload } = resource;
  const context = useMemo(() => (project ? { project, setProject: setData, reload } : null), [project, setData, reload]);

  if (resource.status === "error" && !project) {
    const missing = resource.error instanceof ApiRequestError && (resource.error.status === 404 || resource.error.status === 422);
    return (
      <View style={styles.page}>
        <ErrorState title={missing ? "Project not found" : "This project could not be loaded"} error={resource.error} onRetry={missing ? undefined : reload} />
        <Link href="/" style={styles.back}>
          ← All projects
        </Link>
      </View>
    );
  }
  if (!context) return <Loading label="Loading project" />;

  const base = `/projects/${id}`;
  return (
    <ProjectContext.Provider value={context}>
      <View style={{ flex: 1 }}>
        <View style={styles.header}>
          <View style={styles.headerInner}>
            <Link href="/" style={styles.back}>
              ← All projects
            </Link>
            <View style={styles.titleRow}>
              <Text style={styles.name} numberOfLines={1}>
                {context.project.name}
              </Text>
              <StatusBadge status={context.project.status} />
            </View>
            <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.tabs}>
              <View role="navigation" aria-label="Project sections" style={styles.tabs}>
                {SECTIONS.map((s) => {
                  const href = `${base}${s.path}`;
                  const active = pathname === href;
                  return (
                    <Link key={s.label} href={href} aria-current={active ? "page" : undefined} style={[styles.tab, active && styles.tabActive]}>
                      {s.label}
                    </Link>
                  );
                })}
              </View>
            </ScrollView>
          </View>
        </View>
        <Slot />
      </View>
    </ProjectContext.Provider>
  );
}

const styles = StyleSheet.create({
  page: { padding: space.xl, gap: space.lg, maxWidth: layout.maxWidth, width: "100%", alignSelf: "center" },
  header: { backgroundColor: colors.paperDeep, borderBottomWidth: 1, borderBottomColor: colors.rule },
  headerInner: { width: "100%", maxWidth: layout.maxWidth, alignSelf: "center", paddingHorizontal: space.lg, paddingTop: space.md, gap: space.xs },
  back: { fontFamily: fonts.sans, fontSize: 14, color: colors.graphite, alignSelf: "flex-start", paddingVertical: 4 },
  titleRow: { flexDirection: "row", alignItems: "center", gap: space.md },
  name: { fontFamily: fonts.display, fontSize: 26, lineHeight: 32, color: colors.ink, flexShrink: 1 },
  tabs: { flexDirection: "row", gap: space.xs },
  tab: { fontFamily: fonts.sans, fontSize: 14, color: colors.inkSoft, paddingHorizontal: 12, paddingVertical: 12, borderBottomWidth: 3, borderBottomColor: "transparent" },
  tabActive: { color: colors.ink, fontWeight: "600", borderBottomColor: colors.accent },
});
