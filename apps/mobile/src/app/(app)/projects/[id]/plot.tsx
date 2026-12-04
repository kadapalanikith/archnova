import type { FloorOut } from "@archnova/shared-types";
import { Link } from "expo-router";
import { useState } from "react";
import { Platform, StyleSheet, useWindowDimensions, View, type ViewStyle } from "react-native";

import { Button } from "@/components/Button";
import { Check, Choice } from "@/components/Choice";
import { Field } from "@/components/Field";
import { Screen, Section } from "@/components/Layout";
import { PlotPreview } from "@/components/PlotPreview";
import { Banner, ErrorState, Loading } from "@/components/States";
import { Stepper } from "@/components/Stepper";
import { Text } from "@/components/Text";
import { Title } from "@/components/Title";
import { errorMessage, fieldErrors } from "@/lib/api/messages";
import { useApi, useUser } from "@/lib/auth/session";
import { useProject } from "@/lib/project/context";
import { DEFAULT_HEIGHT_MM, defaultFloorsForm, floorName, fromFloorsOut, levelsOf, MAX_ABOVE, MAX_BASEMENTS, toFloorsIn, convertFloorsForm, type FloorsForm } from "@/lib/project/floors";
import { signedArea } from "@/lib/project/geometry";
import { bearingOf, DIRECTIONS, directionName, FRONT, northAngleFor } from "@/lib/project/orientation";
import {
  convertPlotForm,
  cornerLabel,
  edgeLabels,
  emptyPlotForm,
  fromSiteOut,
  polygonOf,
  SHAPES,
  toSiteIn,
  withEdgeCount,
  type PlotForm,
  type PlotShape,
} from "@/lib/project/plot";
import { useProjectSetup, type ProjectSetup } from "@/lib/project/use-setup";
import { formatArea, toDisplay, unitLabel, type Units } from "@/lib/units";
import { colors, layout, space } from "@/theme";

export default function PlotScreen() {
  const { project } = useProject();
  const setup = useProjectSetup(project.id);
  if (setup.status === "error" && !setup.data) return <Screen><ErrorState error={setup.error} onRetry={setup.reload} /></Screen>;
  if (!setup.data) return <Loading label="Loading plot" />;
  return <PlotEditor initial={setup.data} />;
}

function PlotEditor({ initial }: { initial: ProjectSetup }) {
  const api = useApi();
  const user = useUser();
  const { project, reload } = useProject();
  const { width } = useWindowDimensions();
  const [units, setUnits] = useState<Units>(user.preferredUnits);
  const [form, setForm] = useState<PlotForm>(() => (initial.site ? fromSiteOut(initial.site, user.preferredUnits) : emptyPlotForm()));
  const [floors, setFloors] = useState<FloorsForm>(() => (initial.floors.length > 0 ? fromFloorsOut(initial.floors, user.preferredUnits) : defaultFloorsForm(user.preferredUnits)));
  const [savedFloors, setSavedFloors] = useState<FloorOut[]>(initial.floors);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [result, setResult] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const wide = width >= layout.wide;
  const u = unitLabel(units);

  const update = (patch: Partial<PlotForm>) => {
    setForm((f) => withEdgeCount({ ...f, ...patch }));
    setResult(null);
  };
  const changeUnits = (next: Units) => {
    setForm((f) => convertPlotForm(f, units, next));
    setFloors((f) => convertFloorsForm(f, units, next));
    setUnits(next);
  };

  const labels = edgeLabels(form);
  const polygon = polygonOf(form, units);
  const angle = Number(form.northAngle);
  const angleValid = Number.isFinite(angle) && angle >= 0 && angle < 360;

  async function save() {
    setResult(null);
    const site = toSiteIn(form, units);
    const programme = toFloorsIn(floors, units, savedFloors);
    const nextErrors = { ...(site.ok ? {} : site.errors), ...(programme.ok ? {} : programme.errors) };
    setErrors(nextErrors);
    if (!site.ok || !programme.ok) {
      setResult({ tone: "danger", text: "Please correct the highlighted fields." });
      return;
    }
    setBusy(true);
    try {
      await api.putSite(project.id, site.value);
      const saved = await api.putFloors(project.id, programme.value);
      setSavedFloors(saved.floors);
      setResult({ tone: "success", text: "Plot and floors saved." });
      reload();
    } catch (error) {
      const f = fieldErrors(error);
      setErrors(f);
      setResult({ tone: "danger", text: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  const shapeFields =
    form.shape === "custom" ? (
      <View style={{ gap: space.md }}>
        <Text variant="small">
          Measure each corner from one corner of the plot (A at 0, 0): x to the right, y away from you, as on a site survey. List the corners in order around the plot.
        </Text>
        {form.corners.map((c, i) => (
          <View key={i} style={styles.row}>
            <Text style={styles.cornerLabel}>{cornerLabel(i)}</Text>
            <Field width={130} label={`Corner ${cornerLabel(i)} x`} suffix={u} value={c.x} inputMode="decimal" error={errors[`corners.${i}.x`]} onChangeText={(x) => update({ corners: form.corners.map((p, j) => (j === i ? { ...p, x } : p)) })} />
            <Field width={130} label={`Corner ${cornerLabel(i)} y`} suffix={u} value={c.y} inputMode="decimal" error={errors[`corners.${i}.y`]} onChangeText={(y) => update({ corners: form.corners.map((p, j) => (j === i ? { ...p, y } : p)) })} />
            {form.corners.length > 3 ? (
              <Button label={`Remove ${cornerLabel(i)}`} size="sm" variant="ghost" onPress={() => update({ corners: form.corners.filter((_, j) => j !== i), roads: form.roads.filter((_, j) => j !== i), setbacks: form.setbacks.filter((_, j) => j !== i) })} />
            ) : null}
          </View>
        ))}
        {errors.corners ? <Text style={{ color: colors.danger }}>{errors.corners}</Text> : null}
        {form.corners.length < 24 ? (
          <Button label="Add a corner" size="sm" variant="secondary" style={{ alignSelf: "flex-start" }} onPress={() => update({ corners: [...form.corners, { x: "", y: "" }] })} />
        ) : null}
      </View>
    ) : (
      <View style={styles.row}>
        <Field width={170} label={form.shape === "trapezoid" ? "Front width" : "Width (frontage)"} suffix={u} value={form.width} inputMode="decimal" error={errors.width} onChangeText={(width) => update({ width })} />
        <Field width={170} label="Depth" suffix={u} value={form.depth} inputMode="decimal" error={errors.depth} onChangeText={(depth) => update({ depth })} />
        {form.shape === "trapezoid" ? (
          <>
            <Field width={170} label="Rear width" suffix={u} value={form.rearWidth} inputMode="decimal" error={errors.rearWidth} onChangeText={(rearWidth) => update({ rearWidth })} />
            <Field width={190} label="Rear shift to the right" suffix={u} value={form.rearOffset} inputMode="decimal" hint="Negative shifts it left" error={errors.rearOffset} onChangeText={(rearOffset) => update({ rearOffset })} />
          </>
        ) : null}
      </View>
    );

  const orientation =
    form.shape === "custom" ? (
      <Choice
        label="True north points towards the drawing's…"
        options={[
          { value: "0", label: "Top" },
          { value: "45", label: "Top right" },
          { value: "90", label: "Right" },
          { value: "135", label: "Bottom right" },
          { value: "180", label: "Bottom" },
          { value: "225", label: "Bottom left" },
          { value: "270", label: "Left" },
          { value: "315", label: "Top left" },
        ]}
        value={angleValid ? String(angle) : ""}
        onChange={(northAngle) => update({ northAngle })}
      />
    ) : (
      <Choice
        label="The front of the plot faces"
        options={DIRECTIONS.map((d) => ({ value: String(d.bearing), label: d.name }))}
        value={angleValid ? String(bearingOf(FRONT, angle)) : ""}
        onChange={(bearing) => update({ northAngle: String(northAngleFor(FRONT, Number(bearing))) })}
      />
    );

  return (
    <Screen>
      <Title>{`Plot and floors · ${project.name}`}</Title>
      <View style={[styles.layout, wide && { flexDirection: "row", alignItems: "flex-start" }]}>
        <View style={[{ gap: space.xl }, wide && { flex: 3 }]}>
          <Choice label="Measurement units" options={[{ value: "metric", label: "Metres" }, { value: "imperial", label: "Feet" }]} value={units} onChange={changeUnits} />

          <Section title="Shape and size" intro="Rectangles and tapered plots are measured from the front, the side you enter from.">
            <Choice label="Plot shape" options={SHAPES} value={form.shape} onChange={(shape: PlotShape) => update({ shape })} />
            {shapeFields}
            {errors.shape ? <Banner tone="danger">{errors.shape}</Banner> : null}
          </Section>

          <Section title="Orientation" intro="Which way the plot faces decides where sun and, if you use it, Vastu direction zones fall.">
            {orientation}
            <Field width={220} label="Exact north angle" suffix="°" value={form.northAngle} inputMode="decimal" error={errors.northAngle} hint="Clockwise from the top of the drawing to true north" onChangeText={(northAngle) => update({ northAngle })} />
            {angleValid && form.shape !== "custom" ? <Text variant="small">The front faces {directionName(bearingOf(FRONT, angle))}.</Text> : null}
          </Section>

          <Section title="Roads" intro="Mark every side that touches a road (corner plots have two).">
            <View style={{ gap: space.xs }}>
              {labels.map((label, i) => (
                <Check key={label} label={`${label} is on a road`} checked={form.roads[i] ?? false} onChange={(v) => update({ roads: form.roads.map((r, j) => (j === i ? v : r)) })} />
              ))}
            </View>
            {form.roads.some(Boolean) ? (
              <Field width={200} label="Road width" suffix={u} value={form.roadWidth} inputMode="decimal" error={errors.roadWidth} onChangeText={(roadWidth) => update({ roadWidth })} />
            ) : null}
          </Section>

          <Section title="Setbacks" intro="The open margin your local authority requires along each side. Leave blank for none. ArchNova does not know your local rules: check them with your authority.">
            <View style={styles.row}>
              {labels.map((label, i) => (
                <Field key={label} width={170} label={label} suffix={u} value={form.setbacks[i] ?? ""} inputMode="decimal" error={errors[`setbacks.${i}`]} onChangeText={(v) => update({ setbacks: form.setbacks.map((s, j) => (j === i ? v : s)) })} />
              ))}
            </View>
          </Section>

          <Section title="Floors" intro="How many floors you intend to build. Each floor's height is floor to floor.">
            <View style={{ maxWidth: 480 }}>
              <Stepper label="Floors above ground (including ground)" value={floors.above} min={1} max={MAX_ABOVE} error={errors.above} onChange={(above) => setFloors((f) => ({ ...f, above }))} />
              <Stepper label="Basements" value={floors.basements} min={0} max={MAX_BASEMENTS} error={errors.basements} onChange={(basements) => setFloors((f) => ({ ...f, basements }))} />
            </View>
            <View style={styles.row}>
              {levelsOf(floors)
                .slice()
                .reverse()
                .map((level) => (
                  <Field
                    key={level}
                    width={170}
                    label={`${savedFloors.find((f) => f.level === level)?.name ?? floorName(level)} height`}
                    suffix={u}
                    inputMode="decimal"
                    value={floors.heights[level] ?? toDisplay(DEFAULT_HEIGHT_MM, units)}
                    error={errors[`heights.${level}`]}
                    onChangeText={(v) => setFloors((f) => ({ ...f, heights: { ...f.heights, [level]: v } }))}
                  />
                ))}
            </View>
          </Section>

          <Section title="Local limits (optional)" intro="If your authority sets limits, record them here so later stages can check against them. They are not checked yet.">
            <View style={styles.row}>
              <Field width={170} label="Maximum floors" value={form.limits.maxFloors} inputMode="numeric" error={errors["limits.maxFloors"]} onChangeText={(maxFloors) => update({ limits: { ...form.limits, maxFloors } })} />
              <Field width={170} label="Maximum height" suffix={u} value={form.limits.maxHeight} inputMode="decimal" error={errors["limits.maxHeight"]} onChangeText={(maxHeight) => update({ limits: { ...form.limits, maxHeight } })} />
              <Field width={170} label="Ground coverage" suffix="%" value={form.limits.coveragePercent} inputMode="decimal" error={errors["limits.coveragePercent"]} onChangeText={(coveragePercent) => update({ limits: { ...form.limits, coveragePercent } })} />
              <Field width={170} label="Floor area ratio" value={form.limits.floorAreaRatio} inputMode="decimal" error={errors["limits.floorAreaRatio"]} onChangeText={(floorAreaRatio) => update({ limits: { ...form.limits, floorAreaRatio } })} />
            </View>
          </Section>

          {result ? <Banner tone={result.tone}>{result.text}</Banner> : null}
          <View style={styles.row}>
            <Button label="Save plot and floors" onPress={save} busy={busy} />
            {result?.tone === "success" ? (
              <Link href={`/projects/${project.id}/requirements`} style={styles.next}>
                Next: requirements →
              </Link>
            ) : null}
          </View>
        </View>

        <View style={[{ gap: space.sm }, wide && styles.aside]}>
          <Text variant="label">Preview</Text>
          {polygon.ok ? (
            <>
              <PlotPreview points={polygon.value} roads={form.roads} edgeLabels={labels} northAngleDeg={angleValid ? angle : 0} units={units} title={`Plot preview, ${formatArea(Math.abs(signedArea(polygon.value)), units)}`} height={wide ? 380 : 300} />
              <Text variant="small">Area {formatArea(Math.abs(signedArea(polygon.value)), units)}. Drawn to scale from your measurements.</Text>
            </>
          ) : (
            <View style={styles.placeholder}>
              <Text variant="small">Enter the plot&apos;s measurements to see it drawn to scale.</Text>
            </View>
          )}
        </View>
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  layout: { gap: space.xl },
  // Keeps the preview in view while scrolling the form (web only).
  aside: { flex: 2, ...(Platform.OS === "web" ? ({ position: "sticky", top: space.lg } as unknown as ViewStyle) : null) },
  row: { flexDirection: "row", flexWrap: "wrap", gap: space.md, alignItems: "flex-start" },
  cornerLabel: { width: 24, paddingTop: 34, fontWeight: "600", color: colors.ink },
  placeholder: { height: 220, borderWidth: 1, borderStyle: "dashed", borderColor: colors.ruleStrong, alignItems: "center", justifyContent: "center", padding: space.lg },
  next: { color: colors.accentDeep, textDecorationLine: "underline", fontSize: 15, paddingVertical: 12 },
});
