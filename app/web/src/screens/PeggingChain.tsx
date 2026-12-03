// Pegging zinciri penceresi (K-214 madde 10 ve 14; docs/12 "Akış çizimi standardı"): kayıttan açılan tam pencere (Üretim akışı gibi; ✕ ya da Esc
// kapatır, alttaki ekran olduğu gibi kalır). Başlangıç kaydının belgesi ortada (nane); solda onun peg edildiği ihtiyaçların sahipleri kök talebe
// kadar, sağda ona peg edilen tedarikler (üretimde bileşenlerinin tedarikleri). Oklar tedarikten ihtiyaca; okun üstünde pegging miktarı ve birimi.
// Kutular belgedir: ana başlık Tür · Malzeme, alt başlık No · miktar; renk malzeme seviyesine göre. Açılışta başlangıçtan her iki yönde 1 seviye açık
// (bir alt, bir üst; sunucu açar; K-215), daha derinde + ile seviye seviye (`/api/plan-flow/expand`). Aynı belge iki yolda iki kutudur (düğümün kimliği yoludur). Bir dalda
// 20'den çok belge varsa ilk 20 ve "+N belge". Kutunun ipucu kaydın türüne göre ipucu tablosu (sunucunun `details`'i). Kutuya çift tık (Enter)
// zinciri o kayıttan sıfırdan kurar (ortak kural). Başlıkta − · + · Sığdır · %100 · PNG; alt satırda renk açıklaması ve Kapat.
import { Download, Scan, ZoomIn, ZoomOut } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { ApiError, emitNotice, postJson, saveBlob } from "../api/client";
import { formatDate, formatNumber } from "../format";
import { tr } from "../i18n/tr";
import { useShell } from "../shell/ShellContext";
import { useRowMenu } from "../table/rowMenu";
import { Alert, Dialog } from "../ui";
import type { TipRow } from "../ui/Tooltip";
import { type FlowApi, FlowDiagram, ZOOM_STEPS } from "../ui/flow/FlowDiagram";
import type { FlowBranch, FlowModel, FlowNode, FlowSide } from "../ui/flow/flowLayout";

const T = tr.materialPlan.chain;
const Z = tr.productionFlow;
export const FIRST = 20;
export const STEP = 200;
export const BOX_WIDTH = 19;   // rem: "Satın alma siparişi · SAT-003" sığsın (Üretim akışında 13)

/** Zincirin başlangıcı (docs/08): hareket, tedarik planı kaydı, pegging satırı ya da Talep karşılama satırı (`demand`, K-216). */
export type ChainStart = { kind: "transaction" | "supply" | "pegging" | "demand"; id: number };
/** İpucu satırı (sunucu, docs/08): tarih ISO metni ya da listesi; sayı birimiyle. */
export interface ChainDetail { key: string; label: string; value: string | number | boolean | string[]; type: "text" | "number" | "date" | "bool"; uom?: string }
export interface ChainNode {
  ref: string; role: "supply" | "demand"; main: string; type: string; no: string | null;
  material: { id: number; code: string; name: string | null; level: string | null } | null;
  quantity: number; uom: string | null; periods: string[];
  edge?: { quantity: number; uom: string | null };
  details?: ChainDetail[];
  has_left?: boolean; has_right?: boolean; left?: ChainNode[]; right?: ChainNode[];
}

/** Pegging satırının menüsü (K-216 madde 11 c, docs/12): `plan-pegging` satırları hangi ekranda gösterilirse gösterilsin sağ tık menüsünde
 * "Pegging zincirini göster"; zincir o bağdan açılır. */
export function usePeggingMenu(onChain: (start: ChainStart) => void) {
  return useRowMenu((r) => tr.materialPlan.rowActions(String(r.SupplyDocumentNo ?? r.SupplyMovementType ?? "")),
                    (r) => [{ label: tr.materialPlan.chainShow, onClick: () => onChain({ kind: "pegging", id: Number(r.Id) }) }]);
}

export const peggingChainApi = {
  build: (scenarioId: number | undefined, start: ChainStart, signal?: AbortSignal) =>
    postJson<{ root: ChainNode }>("/api/plan-flow", { scenario_id: scenarioId, start, depth: 1 }, signal),
  expand: (scenarioId: number | undefined, ref: string, side: FlowSide) =>
    postJson<{ children: ChainNode[] }>("/api/plan-flow/expand", { scenario_id: scenarioId, ref, side }),
  exportLog: (no: string) => postJson<{ file_name: string }>("/api/plan-flow/export-log", { no }),
};

const LEVEL_TONE: Record<string, string> = { "Nihai ürün": "final", "Yarı mamul": "semi", Hammadde: "raw" };
export const LEGEND: { label: string; tone: string }[] = [
  { label: T.keyStart, tone: "current" }, { label: "Nihai ürün", tone: "final" }, { label: "Yarı mamul", tone: "semi" }, { label: "Hammadde", tone: "raw" }];

const digits = (q: number) => Math.min(3, (String(Number(q.toFixed(6))).split(".")[1] ?? "").length);
const amount = (q: number, uom: string | null | undefined) => `${formatNumber(q, digits(q))}${uom ? ` ${uom}` : ""}`;
const day = (iso: string) => {
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return y && m && d ? formatDate(new Date(y, m - 1, d)) : iso;
};
/** Kutunun ana başlığı: Tür · Malzeme (üretim ihtiyacında "Üretim ihtiyacı"; tür adı tek başına tekil değil, K-212). */
export const titleOf = (n: ChainNode) => `${n.main === "Üretim ihtiyacı" ? T.need : n.type} · ${n.material?.code ?? "?"}`;
export const subOf = (n: ChainNode) => [n.no, amount(n.quantity, n.uom)].filter(Boolean).join(" · ");
/** İpucu tablosunun satırları (K-214 madde 14 c): tarih gg.aa.yyyy, sayı Türkçe biçimde birimiyle, evet/hayır yazıyla. */
export function tipOf(n: ChainNode): TipRow[] {
  return (n.details ?? []).map((d) => {
    const v = d.value;
    const text = d.type === "number" ? amount(Number(v), d.uom) : d.type === "date" ? (Array.isArray(v) ? v : [String(v)]).map(day).join(", ")
      : d.type === "bool" ? (v ? T.yes : T.no) : Array.isArray(v) ? v.join(", ") : String(v);
    return { key: d.key, label: d.label, value: text, numeric: d.type === "number" || d.type === "date" };
  });
}
/** Düğümün belgesinin bir hareketi: çift tıkta zincir o kayıttan yeniden kurulur. */
export const startOf = (n: ChainNode): ChainStart | null => {
  const id = Number(n.ref.split(":")[1]?.split(",")[0]);
  return Number.isFinite(id) && id > 0 ? { kind: "transaction", id } : null;
};

interface Branch { state: "closed" | "busy" | "open" | "error"; shown: number; error?: string }

export function PeggingChain({ start, onClose }: { start: ChainStart; onClose(): void }) {
  const { scenario } = useShell();
  const [current, setCurrent] = useState<ChainStart>(start);
  const [root, setRoot] = useState<ChainNode | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [branches, setBranches] = useState<Record<string, Branch>>({});
  const [loaded, setLoaded] = useState(0);
  const [anchor, setAnchor] = useState<string | null>(null);
  const [zoom, setZoom] = useState(1);
  const [saving, setSaving] = useState(false);
  const flow = useRef<FlowApi>(null);
  const picked = useRef(false);                               // başlangıç pencerenin içinden değişti: odak yeni başlangıç kutusuna
  const kids = useRef(new Map<string, ChainNode[]>());          // yol:yön → çocuklar (açılmış dallar yeniden istenmez)
  const nodes = useRef(new Map<string, { node: ChainNode; side: FlowSide }>());

  useEffect(() => { setCurrent(start); }, [start.kind, start.id]);  // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const ctrl = new AbortController();
    setRoot(null); setError(null); setBranches({}); kids.current.clear(); setAnchor(null);
    peggingChainApi.build(scenario?.id, current, ctrl.signal)
      .then((r) => setRoot(r.root))
      .catch((e: unknown) => { if (!ctrl.signal.aborted) setError(e instanceof ApiError ? e.message : T.failed); });
    return () => ctrl.abort();
  }, [scenario?.id, current.kind, current.id]);  // eslint-disable-line react-hooks/exhaustive-deps

  /** Sunucunun açtığı seviyeler açık gelir; ötekiler kapalı. */
  useEffect(() => {
    if (!root) return;
    const open: Record<string, Branch> = {};
    const walk = (n: ChainNode, path: string, side: FlowSide) => {
      const children = n[side];
      if (children) {
        kids.current.set(`${path}:${side}`, children);
        open[`${path}:${side}`] = { state: "open", shown: FIRST };
        children.forEach((c, i) => walk(c, `${path}/${side[0]}${i}`, side));
      }
    };
    walk(root, "r", "left");
    walk(root, "r", "right");
    setBranches(open);
  }, [root]);

  const model = useMemo<FlowModel | null>(() => {
    if (!root) return null;
    nodes.current.clear();
    const make = (n: ChainNode, path: string, side: FlowSide, depth: number): FlowNode => {
      nodes.current.set(path, { node: n, side });
      const node: FlowNode = { id: path, kind: "box", title: titleOf(n), text: subOf(n), meta: n.material?.name ?? undefined,
                               tone: n.material?.level ? LEVEL_TONE[n.material.level] : undefined,
                               edge: n.edge ? amount(n.edge.quantity, n.edge.uom) : undefined };
      if (depth > 0) node.branch = branchOf(n, path, side);
      return node;
    };
    const branchOf = (n: ChainNode, path: string, side: FlowSide): FlowBranch => {
      const has = side === "left" ? n.has_left : n.has_right;
      const b = branches[`${path}:${side}`];
      if (!has) return { state: "none" };
      if (!b || b.state === "closed") return { state: "closed" };
      if (b.state === "busy" || b.state === "error") return { state: b.state, error: b.error };
      const all = kids.current.get(`${path}:${side}`) ?? [];
      const shown = all.slice(0, b.shown).map((c, i) => make(c, `${path}/${side[0]}${i}`, side, 1));
      if (all.length > b.shown) shown.push({ id: `${path}:${side}/+`, kind: "more", title: T.more(formatNumber(all.length - b.shown, 0)) });
      return { state: "open", children: shown };
    };
    const top = make(root, "r", "right", 0);
    return { root: top, left: branchOf(root, "r", "left"), right: branchOf(root, "r", "right"), boxWidth: BOX_WIDTH };
  }, [root, branches, loaded]);  // eslint-disable-line react-hooks/exhaustive-deps

  const set = (key: string, b: Branch) => setBranches((all) => ({ ...all, [key]: b }));
  const toggle = useCallback((node: FlowNode, side: FlowSide) => {
    const found = nodes.current.get(node.id);
    if (!found) return;
    const s: FlowSide = node.id === "r" ? side : found.side;
    const key = `${node.id}:${s}`;
    const now = branches[key];
    setAnchor(node.id);
    if (now?.state === "busy") return;
    if (now?.state === "open") { set(key, { ...now, state: "closed" }); return; }
    if (kids.current.has(key)) { set(key, { state: "open", shown: now?.shown ?? FIRST }); return; }
    set(key, { state: "busy", shown: FIRST });
    peggingChainApi.expand(scenario?.id, found.node.ref, s)
      .then((r) => { kids.current.set(key, r.children); setLoaded((n) => n + 1); set(key, { state: "open", shown: FIRST }); })
      .catch((e: unknown) => set(key, { state: "error", shown: FIRST, error: e instanceof ApiError ? e.message : T.failed }));
  }, [branches, scenario?.id]);

  const more = useCallback((node: FlowNode) => {
    const key = node.id.slice(0, -2);
    const now = branches[key];
    if (!now) return;
    setAnchor(node.id);
    set(key, { ...now, shown: now.shown + STEP });
  }, [branches]);

  /** Çift tık (Enter): zincir o kayıttan sıfırdan kurulur; önceki zincirde gelinen yol değil, kaydın bütün pegging bağları (ortak kural). */
  const pick = useCallback((node: FlowNode) => {
    const found = nodes.current.get(node.id);
    const next = found ? startOf(found.node) : null;
    if (!next) return;
    picked.current = true;
    setCurrent(next);
  }, []);

  const tip = useCallback((node: FlowNode) => {
    const found = nodes.current.get(node.id);
    return found ? tipOf(found.node) : null;
  }, []);

  const headline = root ? `${titleOf(root)} · ${subOf(root)}` : "";
  const download = async () => {
    const layout = flow.current?.layout();
    if (!layout || !root || saving) return;
    setSaving(true);
    try {
      const { flowPng } = await import("../ui/flow/flowImage");
      const image = await flowPng(layout, { title: `${T.title} · ${headline}`, legend: LEGEND });
      const { file_name } = await peggingChainApi.exportLog(root.no ?? root.material?.code ?? "");
      saveBlob(image, file_name);
    } catch (e) {
      emitNotice(e instanceof ApiError ? e.message : T.downloadFailed);
    } finally {
      setSaving(false);
    }
  };

  const tools = (
    <div className="sc-flow-tools">
      <span className="sc-flow-zoom" aria-live="polite">{Z.zoomLevel(Math.round(zoom * 100))}</span>
      <button type="button" className="sc-tool-btn" aria-label={Z.zoomOut} title={Z.zoomOut} disabled={!model || zoom <= ZOOM_STEPS[0] + 0.001}
              onClick={() => flow.current?.zoomOut()}><ZoomOut aria-hidden="true" /></button>
      <button type="button" className="sc-tool-btn" aria-label={Z.zoomIn} title={Z.zoomIn} disabled={!model || zoom >= ZOOM_STEPS[ZOOM_STEPS.length - 1] - 0.001}
              onClick={() => flow.current?.zoomIn()}><ZoomIn aria-hidden="true" /></button>
      <button type="button" className="sc-tool-btn" aria-label={Z.zoomFit} title={Z.zoomFit} disabled={!model} onClick={() => flow.current?.fit()}><Scan aria-hidden="true" /></button>
      <button type="button" className="sc-tool-btn sc-tool-btn--text" aria-label={Z.zoomResetTitle} title={Z.zoomResetTitle} disabled={!model || Math.abs(zoom - 1) < 0.001}
              onClick={() => flow.current?.reset()}>{Z.zoomReset}</button>
      <button type="button" className="sc-tool-btn" aria-label={T.download} title={T.download} disabled={!model || saving} aria-busy={saving || undefined}
              onClick={() => void download()}><Download aria-hidden="true" /></button>
    </div>
  );
  const legend = (
    <ul className="sc-flow-key" aria-label={T.key}>
      {LEGEND.map((item) => <li key={item.tone}><i className={`sc-flow-swatch sc-flow-swatch--${item.tone}`} />{item.label}</li>)}
    </ul>
  );

  return (
    <Dialog title={T.title} subtitle={headline || undefined} onClose={onClose} onSubmit={onClose} submitLabel={tr.ui.close} noCancel full titleAside={tools}
            extraActions={legend}>
      {error && <Alert tone="error">{error}</Alert>}
      {!error && !model && <p className="sc-muted">{T.loading}</p>}
      {model && (
        <FlowDiagram model={model} label={T.title} anchor={anchor} centerKey={`${current.kind}:${current.id}`} focusCurrent={picked.current} api={flow}
                     onZoom={setZoom} onToggle={toggle} onPick={pick} onMore={more} tipOf={tip}
                     labels={{ busy: T.loading, toggle: (n, side, isOpen) => T.toggle(n.title, side, isOpen) }} />
      )}
    </Dialog>
  );
}
