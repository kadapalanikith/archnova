import type { Page, Project, ProjectSort, ProjectStatus } from "@archnova/shared-types";
import { router } from "expo-router";
import { useEffect, useState } from "react";
import { StyleSheet, useWindowDimensions, View } from "react-native";

import { Button } from "@/components/Button";
import { Choice } from "@/components/Choice";
import { Field } from "@/components/Field";
import { PageTitle, Screen } from "@/components/Layout";
import { ProjectCard } from "@/components/ProjectCard";
import { EmptyState, ErrorState, Loading } from "@/components/States";
import { Heading, Text } from "@/components/Text";
import { Title } from "@/components/Title";
import { errorMessage } from "@/lib/api/messages";
import { useApi, useUser } from "@/lib/auth/session";
import { useRefreshOnFocus } from "@/lib/use-refresh-on-focus";
import { useResource } from "@/lib/use-resource";
import { layout, space } from "@/theme";

const PAGE = 12;
type StatusFilter = "all" | ProjectStatus;

const STATUS_OPTIONS: { value: StatusFilter; label: string }[] = [
  { value: "all", label: "All" },
  { value: "draft", label: "Draft" },
  { value: "active", label: "Active" },
  { value: "archived", label: "Archived" },
];
const SORT_OPTIONS: { value: ProjectSort; label: string }[] = [
  { value: "updated", label: "Last modified" },
  { value: "created", label: "Newest" },
  { value: "name", label: "Name" },
];

export default function Dashboard() {
  const api = useApi();
  const user = useUser();
  const { width } = useWindowDimensions();
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState<StatusFilter>("all");
  const [sort, setSort] = useState<ProjectSort>("updated");
  const [extra, setExtra] = useState<Project[]>([]);
  const [loadingMore, setLoadingMore] = useState(false);
  const [moreError, setMoreError] = useState<string | null>(null);

  // Search as the user types, without a request per keystroke.
  useEffect(() => {
    const timer = setTimeout(() => setQuery(search.trim()), 300);
    return () => clearTimeout(timer);
  }, [search]);

  const filters = { q: query || undefined, status: status === "all" ? undefined : status, sort };
  const key = JSON.stringify(filters);
  const page = useResource<Page<Project>>(key, () => api.listProjects({ ...filters, limit: PAGE, offset: 0 }));
  // A different query starts a fresh list.
  const [extraKey, setExtraKey] = useState(key);
  if (extraKey !== key) {
    setExtraKey(key);
    setExtra([]);
    setMoreError(null);
  }
  // Recent projects: the three most recently modified, whatever the filters.
  const recent = useResource<Page<Project>>("recent", () => api.listProjects({ sort: "updated", limit: 3 }));

  useRefreshOnFocus(() => {
    setExtra([]);
    page.reload();
    recent.reload();
  });

  const items = [...(page.data?.items ?? []), ...extra];
  const total = page.data?.total ?? 0;
  const filtered = Boolean(query) || status !== "all";
  const columns = width >= layout.wide ? 3 : width >= layout.narrow ? 2 : 1;
  const hasAnyProject = (recent.data?.total ?? 0) > 0;
  // With three projects or fewer, "All projects" already shows the recent ones.
  const showRecent = (recent.data?.total ?? 0) > 3;

  async function loadMore() {
    setLoadingMore(true);
    setMoreError(null);
    try {
      const next = await api.listProjects({ ...filters, limit: PAGE, offset: items.length });
      setExtra((list) => [...list, ...next.items]);
    } catch (error) {
      setMoreError(errorMessage(error));
    } finally {
      setLoadingMore(false);
    }
  }

  const newProject = <Button label="New project" icon="+" onPress={() => router.push("/projects/new")} />;

  return (
    <Screen>
      <Title>Projects</Title>
      <PageTitle title={`Welcome, ${user.displayName.split(" ")[0]}`} intro="Your homes in progress. Start a project, set up its plot and brief, and save versions as you go." actions={newProject} />

      {recent.status === "ready" && !hasAnyProject ? (
        <EmptyState title="Start your first project" action={<View style={{ alignSelf: "flex-start" }}>{newProject}</View>}>
          <View style={{ gap: space.sm }}>
            <Text>A project holds one home: its plot, floors, your requirements and every saved version of the design.</Text>
            <Text variant="small">1. Name the project · 2. Enter the plot and floors · 3. Describe the rooms you need · 4. Save a version</Text>
          </View>
        </EmptyState>
      ) : null}

      {showRecent && recent.data ? (
        <View style={{ gap: space.md }}>
          <Heading level={2}>Recent projects</Heading>
          <View style={styles.grid}>
            {recent.data.items.map((p) => (
              <View key={p.id} style={[styles.cell, { width: `${100 / columns}%` }]}>
                <ProjectCard project={p} />
              </View>
            ))}
          </View>
        </View>
      ) : null}

      {hasAnyProject ? (
        <View style={{ gap: space.lg }}>
          <Heading level={2}>All projects</Heading>
          <View style={styles.filters}>
            <View style={{ flexGrow: 1, flexBasis: 260 }}>
              <Field label="Search projects" value={search} onChangeText={setSearch} placeholder="Name or description" returnKeyType="search" autoCapitalize="none" />
            </View>
            <Choice label="Status" options={STATUS_OPTIONS} value={status} onChange={setStatus} />
            <Choice label="Sort by" options={SORT_OPTIONS} value={sort} onChange={setSort} />
          </View>

          {page.status === "error" ? <ErrorState error={page.error} onRetry={page.reload} /> : null}
          {page.status === "loading" && !page.data ? <Loading label="Loading projects" /> : null}
          {page.data ? (
            <>
              <Text variant="small" role="status" aria-live="polite">
                {total === 0 ? "No projects match." : `${total} project${total === 1 ? "" : "s"}${filtered ? " match" : ""}`}
              </Text>
              {total === 0 && filtered ? (
                <EmptyState
                  title="Nothing matches"
                  action={
                    <Button
                      label="Clear search and filters"
                      variant="secondary"
                      style={{ alignSelf: "flex-start" }}
                      onPress={() => {
                        setSearch("");
                        setQuery("");
                        setStatus("all");
                      }}
                    />
                  }
                >
                  Try another word, or include other statuses.
                </EmptyState>
              ) : null}
              <View style={styles.grid}>
                {items.map((p) => (
                  <View key={p.id} style={[styles.cell, { width: `${100 / columns}%` }]}>
                    <ProjectCard project={p} />
                  </View>
                ))}
              </View>
              {moreError ? <Text style={{ color: "#a3261b" }}>{moreError}</Text> : null}
              {items.length < total ? (
                <Button label={`Show more (${total - items.length} more)`} variant="secondary" onPress={loadMore} busy={loadingMore} style={{ alignSelf: "center" }} />
              ) : null}
            </>
          ) : null}
        </View>
      ) : null}

      {recent.status === "loading" && !recent.data ? <Loading label="Loading projects" /> : null}
      {recent.status === "error" ? <ErrorState error={recent.error} onRetry={recent.reload} /> : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  grid: { flexDirection: "row", flexWrap: "wrap", marginHorizontal: -space.sm },
  cell: { padding: space.sm },
  filters: { flexDirection: "row", flexWrap: "wrap", gap: space.lg, alignItems: "flex-start" },
});
