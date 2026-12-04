import type { BuildingRequirements, CustomRoom, RoomType } from "@archnova/shared-types";
import { Link } from "expo-router";
import { useState } from "react";
import { StyleSheet, useWindowDimensions, View } from "react-native";

import { Button } from "@/components/Button";
import { Check, Choice } from "@/components/Choice";
import { Field } from "@/components/Field";
import { Screen, Section } from "@/components/Layout";
import { Banner, ErrorState, Loading } from "@/components/States";
import { Stepper } from "@/components/Stepper";
import { Text } from "@/components/Text";
import { Title } from "@/components/Title";
import { errorMessage, fieldErrors } from "@/lib/api/messages";
import { useApi } from "@/lib/auth/session";
import { useProject } from "@/lib/project/context";
import { ADDITIONAL_ROOMS, DEFAULT_REQUIREMENTS, DINING, KITCHEN_STYLES, LIMITS, STAIRCASES, summarise, validateRequirements } from "@/lib/project/requirements";
import { useProjectSetup } from "@/lib/project/use-setup";
import { colors, layout, space } from "@/theme";

export default function RequirementsScreen() {
  const { project } = useProject();
  const setup = useProjectSetup(project.id);
  if (setup.status === "error" && !setup.data) return <Screen><ErrorState error={setup.error} onRetry={setup.reload} /></Screen>;
  if (!setup.data) return <Loading label="Loading requirements" />;
  return <RequirementsEditor initial={setup.data.requirements?.requirements ?? null} floorCount={setup.data.floors.length} />;
}

type CustomDraft = { name: string; count: number; area: string };

function RequirementsEditor({ initial, floorCount }: { initial: BuildingRequirements | null; floorCount: number }) {
  const api = useApi();
  const { project, reload } = useProject();
  const { width } = useWindowDimensions();
  const [r, setR] = useState<BuildingRequirements>(initial ?? DEFAULT_REQUIREMENTS);
  const [custom, setCustom] = useState<CustomDraft[]>(() =>
    (initial?.customRooms ?? []).map((c) => ({ name: c.name, count: c.count ?? 1, area: c.approxAreaSqm != null ? String(c.approxAreaSqm) : "" })),
  );
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [result, setResult] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const wide = width >= layout.wide;

  const set = (patch: Partial<BuildingRequirements>) => {
    setR((prev) => ({ ...prev, ...patch }));
    setResult(null);
  };
  const extra = (type: RoomType) => r.additionalRooms.find((a) => a.type === type);
  const setExtra = (type: RoomType, count: number) =>
    set({
      additionalRooms:
        count <= 0
          ? r.additionalRooms.filter((a) => a.type !== type)
          : extra(type)
            ? r.additionalRooms.map((a) => (a.type === type ? { ...a, count } : a))
            : [...r.additionalRooms, { type, count }],
    });

  function build(): { value: BuildingRequirements; areaErrors: Record<string, string> } {
    const areaErrors: Record<string, string> = {};
    const customRooms: CustomRoom[] = custom.map((c, i) => {
      const text = c.area.trim().replace(",", ".");
      let approxAreaSqm: number | null = null;
      if (text) {
        const n = Number(text);
        if (!Number.isFinite(n)) areaErrors[`customRooms.${i}.approxAreaSqm`] = "Enter a number.";
        else approxAreaSqm = n;
      }
      return { name: c.name.trim(), count: c.count, approxAreaSqm };
    });
    return { value: { ...r, notes: r.notes.trim(), customRooms }, areaErrors };
  }

  async function save() {
    setResult(null);
    const { value, areaErrors } = build();
    const local = { ...validateRequirements(value), ...areaErrors };
    setErrors(local);
    if (Object.keys(local).length > 0) {
      setResult({ tone: "danger", text: "Please correct the highlighted fields." });
      return;
    }
    setBusy(true);
    try {
      const saved = await api.putRequirements(project.id, value);
      setR(saved.requirements);
      setResult({ tone: "success", text: `Requirements saved: ${summarise(saved.requirements)}.` });
      reload();
    } catch (error) {
      const f = fieldErrors(error);
      setErrors(Object.fromEntries(Object.entries(f).map(([k, v]) => [k.replace(/^requirements\./, ""), v])));
      setResult({ tone: "danger", text: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen>
      <Title>{`Requirements · ${project.name}`}</Title>
      <Text>
        Describe what the home needs. Counts are for the whole building{floorCount > 1 ? `, across all ${floorCount} floors` : ""}. These are saved as your brief; layouts that meet them will come from the generator, which is not built yet.
      </Text>

      <View style={[styles.columns, wide && { flexDirection: "row", alignItems: "flex-start" }]}>
        <View style={[{ gap: space.xl }, wide && { flex: 1 }]}>
          <Section title="Bedrooms and bathrooms">
            <View>
              <Stepper label="Bedrooms" value={r.bedrooms} min={LIMITS.bedrooms[0]} max={LIMITS.bedrooms[1]} onChange={(bedrooms) => set({ bedrooms })} />
              <Stepper label="Bathrooms" value={r.bathrooms} min={LIMITS.bathrooms[0]} max={LIMITS.bathrooms[1]} onChange={(bathrooms) => set({ bathrooms })} />
              <Stepper label="Attached to a bedroom" hint="How many bathrooms are en-suite" value={r.attachedBathrooms} min={0} max={LIMITS.attachedBathrooms[1]} error={errors.attachedBathrooms} onChange={(attachedBathrooms) => set({ attachedBathrooms })} />
            </View>
          </Section>

          <Section title="Kitchen, living and dining">
            <View>
              <Stepper label="Kitchens" value={r.kitchen.count} min={LIMITS.kitchens[0]} max={LIMITS.kitchens[1]} onChange={(count) => set({ kitchen: { ...r.kitchen, count } })} />
              <Stepper label="Living rooms" value={r.livingRooms} min={LIMITS.livingRooms[0]} max={LIMITS.livingRooms[1]} onChange={(livingRooms) => set({ livingRooms })} />
            </View>
            {r.kitchen.count > 0 ? <Choice label="Kitchen style" options={KITCHEN_STYLES} value={r.kitchen.style} onChange={(style) => set({ kitchen: { ...r.kitchen, style } })} /> : null}
            <Choice label="Dining" options={DINING} value={r.dining} onChange={(dining) => set({ dining })} />
          </Section>

          <Section title="Parking, balconies and stairs">
            <View>
              <Stepper label="Cars" value={r.parking.cars} min={LIMITS.cars[0]} max={LIMITS.cars[1]} onChange={(cars) => set({ parking: { ...r.parking, cars } })} />
              <Stepper label="Two-wheelers" value={r.parking.twoWheelers} min={LIMITS.twoWheelers[0]} max={LIMITS.twoWheelers[1]} onChange={(twoWheelers) => set({ parking: { ...r.parking, twoWheelers } })} />
            </View>
            {r.parking.cars + r.parking.twoWheelers > 0 ? <Check label="Covered parking" checked={r.parking.covered} onChange={(covered) => set({ parking: { ...r.parking, covered } })} /> : null}
            <View>
              <Stepper label="Balconies" value={r.balconies} min={LIMITS.balconies[0]} max={LIMITS.balconies[1]} onChange={(balconies) => set({ balconies })} />
            </View>
            <Choice label="Staircase" options={STAIRCASES} value={r.staircase} onChange={(staircase) => set({ staircase })} />
            {r.staircase === "none" && floorCount > 1 ? <Banner tone="warning">The plot has {floorCount} floors but no staircase. Upper floors would need another way up.</Banner> : null}
          </Section>
        </View>

        <View style={[{ gap: space.xl }, wide && { flex: 1 }]}>
          <Section title="Additional rooms">
            <View>
              {ADDITIONAL_ROOMS.map((room) => (
                <Stepper key={room.type} label={room.label} value={extra(room.type)?.count ?? 0} min={0} max={LIMITS.roomCount[1]} onChange={(count) => setExtra(room.type, count)} />
              ))}
            </View>
          </Section>

          <Section title="Custom rooms" intro="Anything not listed: a home office, gym, workshop…">
            {custom.map((c, i) => (
              <View key={i} style={styles.custom}>
                <Field width={220} label={`Custom room ${i + 1} name`} value={c.name} maxLength={LIMITS.customName} error={errors[`customRooms.${i}.name`]} onChangeText={(name) => setCustom((list) => list.map((x, j) => (j === i ? { ...x, name } : x)))} />
                <Field width={150} label={`Custom room ${i + 1} approximate area`} suffix="m²" value={c.area} inputMode="decimal" error={errors[`customRooms.${i}.approxAreaSqm`]} onChangeText={(area) => setCustom((list) => list.map((x, j) => (j === i ? { ...x, area } : x)))} />
                <View style={{ width: 220 }}>
                  <Stepper label="How many" value={c.count} min={1} max={LIMITS.roomCount[1]} onChange={(count) => setCustom((list) => list.map((x, j) => (j === i ? { ...x, count } : x)))} />
                </View>
                <Button label={`Remove custom room ${i + 1}`} size="sm" variant="ghost" onPress={() => setCustom((list) => list.filter((_, j) => j !== i))} />
              </View>
            ))}
            {custom.length < LIMITS.customRooms ? (
              <Button label="Add a custom room" size="sm" variant="secondary" style={{ alignSelf: "flex-start" }} onPress={() => setCustom((list) => [...list, { name: "", count: 1, area: "" }])} />
            ) : null}
          </Section>

          <Section title="Anything else">
            <Field label="Notes for the design" value={r.notes} multiline maxLength={LIMITS.notes} error={errors.notes} placeholder="e.g. Elderly parents: one bedroom on the ground floor. Lots of daylight in the kitchen." onChangeText={(notes) => set({ notes })} hint={`${r.notes.length} / ${LIMITS.notes}`} />
          </Section>
        </View>
      </View>

      {result ? <Banner tone={result.tone}>{result.text}</Banner> : null}
      <View style={styles.actions}>
        <Button label="Save requirements" onPress={save} busy={busy} />
        {result?.tone === "success" ? (
          <Link href={`/projects/${project.id}/workspace`} style={styles.next}>
            Next: open the workspace →
          </Link>
        ) : null}
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  columns: { gap: space.xl },
  custom: { flexDirection: "row", flexWrap: "wrap", gap: space.md, alignItems: "flex-end", borderBottomWidth: 1, borderBottomColor: colors.rule, paddingBottom: space.md },
  actions: { flexDirection: "row", flexWrap: "wrap", gap: space.md, alignItems: "center" },
  next: { color: colors.accentDeep, textDecorationLine: "underline", fontSize: 15, paddingVertical: 12 },
});
