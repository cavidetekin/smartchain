// Karşılaştırma kipinde planların adı (8.4A, K-225 demo düzeltmesi; docs/12 "Karşılaştırma kipi ve görselleri"): alan adlarında A / B yerine planın
// adı. Senaryo karşılaştırmasında iki senaryonun adı ("Toplam tedarik (Baz)", "Toplam tedarik (Fazla mesaili)"), önceki planla "(Güncel plan)" ve
// "(Önceki plan)"; Fark ve Fark % "Toplam tedarik · Fark", "Toplam tedarik · Fark %". Tablo, pivot, kart ve grafik adları yalnız buradan çıkar;
// sunucu Excel'de aynı kuralla yazar (app/api/lists/compare.py `part_label`).
import { useEffect, useMemo, useState } from "react";

import { tr } from "../i18n/tr";
import { useShell } from "../shell/ShellContext";
import { type ScenarioOption, scenarioApi } from "../shell/scenarioApi";
import type { ComparePart, CompareSpec, ListColumn } from "./types";

/** İki planın adı: `a` kendi plan (bağlam çubuğundaki senaryonun en son biten planı), `b` karşılaştırılan. */
export interface CompareNames { a: string; b: string }

const T = tr.compare;
/** Ad bilinmezken (senaryo listesi gelmeden, kendisiyle karşılaştırma): sunucunun sabit kolon adlarıyla aynı genel adlar. */
export const GENERIC_NAMES: CompareNames = { a: T.ownPlan, b: T.otherPlan };

/** Planların adı: önceki planda "Güncel plan" · "Önceki plan"; senaryoda iki senaryonun adı (aynı adda ya da bilinmiyorsa genel ad). */
export function compareNames(spec: CompareSpec | null | undefined, ownName: string | null | undefined, options: readonly ScenarioOption[]): CompareNames {
  if (!spec) return GENERIC_NAMES;
  if (spec.kind === "previous") return { a: T.currentPlan, b: T.previous };
  const a = ownName || GENERIC_NAMES.a;
  const b = options.find((o) => o.id === spec.scenario_id)?.name || GENERIC_NAMES.b;
  return a === b ? GENERIC_NAMES : { a, b };
}

/** Parçanın kısa adı (tablo ve pivot alt başlığı): planın adı ya da "Fark", "Fark %". */
export const partName = (part: ComparePart, names: CompareNames): string => (part === "a" ? names.a : part === "b" ? names.b : T.parts[part]);

/** Alanın parça etiketi: "Toplam tedarik (Baz)", "Toplam tedarik · Fark", "Toplam tedarik · Fark %". */
export function partLabel(base: string, part: ComparePart, names: CompareNames): string {
  return part === "a" || part === "b" ? `${base} (${partName(part, names)})` : `${base} · ${partName(part, names)}`;
}

/** Sanal kolonların etiketi planların adıyla (ana alanın etiketinden); öteki kolonlar olduğu gibi. */
export function withCompareNames(columns: ListColumn[], names: CompareNames): ListColumn[] {
  const base = new Map(columns.filter((c) => !c.compare).map((c) => [c.field, c.label]));
  return columns.map((c) => {
    const m = c.compare;
    if (!m || m.part === "side" || !m.field) return c;
    const label = partLabel(base.get(m.field) ?? m.field, m.part, names);
    return label === c.label ? c : { ...c, label };
  });
}

/** Senaryo seçeneklerinin bir kez okunması (yalnız senaryo karşılaştırmasında). */
function useOptions(active: boolean): ScenarioOption[] {
  const [options, setOptions] = useState<ScenarioOption[]>([]);
  useEffect(() => {
    if (!active) return undefined;
    const ctrl = new AbortController();
    scenarioApi.options(ctrl.signal).then(setOptions).catch(() => undefined);
    return () => ctrl.abort();
  }, [active]);
  return options;
}

/** Bileşen içinde planların adı (kendi planın adı bağlam çubuğundaki senaryodan). options verilirse senaryo listesi yeniden okunmaz. */
export function useCompareNames(spec: CompareSpec | null | undefined, options?: readonly ScenarioOption[]): CompareNames {
  const { scenario } = useShell();
  const fetched = useOptions(!options && spec?.kind === "scenario");
  const list = options ?? fetched;
  const key = spec ? `${spec.kind}:${spec.scenario_id ?? ""}` : "";
  return useMemo(() => compareNames(spec, scenario?.name, list), [key, scenario?.name, list]);  // eslint-disable-line react-hooks/exhaustive-deps
}
