// Ağaç kipi (K-214, docs/12 "Ağaç kipi"): filtreden geçen satırların hepsi sıralamayla sunucudan parça parça okunur (en çok 5.000), filtreye
// uymayan atalar kayıt alanının liste filtresiyle (`in`) tur tur eklenir; satırlar kayıt ve üst kayıt alanıyla ağaca dizilir.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { ApiError } from "../api/client";
import { dataKeyOf, type ListRequest, queryBody, withRuleIds } from "./useListQuery";
import { listApi, type ListFilter, type Row, type TreePair } from "./types";

/** Ağacın kurulduğu en çok satır (filtreden geçen); aşılırsa ağaç kurulmaz. */
export const TREE_MAX_ROWS = 5000;
/** Ataların aranacağı en çok tur (her turda bir üst seviye). */
export const TREE_ANCESTOR_ROUNDS = 10;
/** Kayıt alanı liste filtresi değilse (eşittir) bir turda en çok bu kadar ata aranır. */
const EQ_LOOKUPS = 100;

export interface TreeNode {
  key: string;
  row: Row;
  /** Filtreye uymayan ata (soluk yazılır). */
  context: boolean;
  children: TreeNode[];
}

/** Ekrandaki satır: düğüm, derinlik, çocuğu var mı, açık mı. */
export interface TreeItem {
  key: string;
  row: Row;
  depth: number;
  context: boolean;
  hasChildren: boolean;
  open: boolean;
}

const keyText = (v: unknown): string | null => (v === null || v === undefined || v === "" ? null : String(v));

/** Satırları ağaca dizer: üst kaydı boş ya da bulunamayan satır köktür; kardeşler gelen sırayla. Döngüdeki satırlar da (kökten erişilemeyen) köke alınır. */
export function buildTree(rows: { row: Row; context: boolean }[], pair: Pick<TreePair, "key" | "parent">): TreeNode[] {
  const nodes: TreeNode[] = rows.map(({ row, context }, i) => ({ key: keyText(row[pair.key]) ?? `#${i}`, row, context, children: [] }));
  const byKey = new Map<string, TreeNode>();
  nodes.forEach((n) => { if (!byKey.has(n.key)) byKey.set(n.key, n); });
  const roots: TreeNode[] = [];
  nodes.forEach((n) => {
    const p = keyText(n.row[pair.parent]);
    const parent = p === null ? undefined : byKey.get(p);
    if (parent && parent !== n) parent.children.push(n);
    else roots.push(n);
  });
  const seen = new Set<TreeNode>();
  const walk = (n: TreeNode) => {
    if (seen.has(n)) return;
    seen.add(n);
    n.children.forEach(walk);
  };
  roots.forEach(walk);
  nodes.forEach((n) => {
    if (seen.has(n)) return;
    roots.push(n);
    walk(n);
  });
  return roots;
}

/** Derinlik öncelikli düz liste; kapalı düğümün altı gizli. */
export function flattenTree(roots: TreeNode[], closed: ReadonlySet<string>): TreeItem[] {
  const out: TreeItem[] = [];
  const seen = new Set<TreeNode>();
  const visit = (n: TreeNode, depth: number) => {
    if (seen.has(n)) return;
    seen.add(n);
    const open = !closed.has(n.key);
    out.push({ key: n.key, row: n.row, depth, context: n.context, hasChildren: n.children.length > 0, open });
    if (open) n.children.forEach((c) => visit(c, depth + 1));
  };
  roots.forEach((r) => visit(r, 0));
  return out;
}

export interface TreeQuery {
  /** tooMany: filtreden geçen satır 5.000'i aşıyor, ağaç kurulmadı. */
  status: "loading" | "ready" | "error" | "tooMany";
  error: ApiError | null;
  filtered: number;
  total: number;
  roots: TreeNode[];
  retry(): void;
  /** Ağaç yerinde kalır, satırlar yeniden okunur. */
  refresh(): void;
}

interface Loaded { key: string; status: TreeQuery["status"]; error: ApiError | null; filtered: number; total: number; roots: TreeNode[] }
const EMPTY: Loaded = { key: "", status: "loading", error: null, filtered: 0, total: 0, roots: [] };

/** keyOp: kayıt alanının filtresi; "in" liste filtresinde (atalar toplu okunur), "eq" sayı filtresinde (atalar tek tek). */
export function useTreeQuery(list: string, request: ListRequest | null, pair: TreePair | null, chunkSize: number,
                             keyOp: "in" | "eq"): TreeQuery {
  const api = useMemo(() => listApi(list), [list]);
  const key = request && pair && chunkSize
    ? JSON.stringify([dataKeyOf(request), request.rules ?? [], pair.id, pair.key, pair.parent, keyOp, chunkSize]) : "";
  const [nonce, setNonce] = useState(0);
  const [data, setData] = useState<Loaded>(EMPTY);
  const requestRef = useRef(request);
  requestRef.current = request;
  const pairRef = useRef(pair);
  pairRef.current = pair;

  useEffect(() => {
    const req = requestRef.current;
    const p = pairRef.current;
    if (!key || !req || !p) return undefined;
    const ctrl = new AbortController();
    setData((d) => (d.key === key ? d : { ...EMPTY, key }));   // yenilemede eski ağaç yerinde kalır
    const fields = [...new Set([...req.fields, p.key, p.parent])];
    const base = queryBody({ ...req, fields });
    void (async () => {
      try {
        const first = await api.query({ ...base, offset: 0, limit: chunkSize }, ctrl.signal);
        if (first.filtered > TREE_MAX_ROWS) {
          setData({ key, status: "tooMany", error: null, filtered: first.filtered, total: first.total, roots: [] });
          return;
        }
        const rest = [];
        for (let offset = chunkSize; offset < first.filtered; offset += chunkSize) rest.push(api.query({ ...base, offset, limit: chunkSize }, ctrl.signal));
        const pages = [first, ...(await Promise.all(rest))];
        const rows = pages.flatMap((pg) => withRuleIds(pg.rows, req.rules)).map((row) => ({ row, context: false }));
        // Filtreye uymayan atalar: yalnız kayıt alanıyla (tablonun ve sabit filtrenin dışında), sıralama aynı
        const ancestors = queryBody({ fields, sort: req.sort, filters: [], rules: req.rules });
        const read = async (filters: ListFilter[]) =>
          withRuleIds((await api.query({ ...ancestors, filters, offset: 0, limit: chunkSize }, ctrl.signal)).rows, req.rules);
        const keys = new Set(rows.map((r) => keyText(r.row[p.key])).filter((k): k is string => k !== null));
        const asked = new Set<string>();
        for (let round = 0; round < TREE_ANCESTOR_ROUNDS; round++) {
          const missing = [...new Set(rows.map((r) => keyText(r.row[p.parent])))]
            .filter((k): k is string => k !== null && !keys.has(k) && !asked.has(k));
          if (!missing.length) break;
          missing.forEach((k) => asked.add(k));
          const batches: Promise<Row[]>[] = [];
          if (keyOp === "in") {
            for (let i = 0; i < missing.length; i += chunkSize) batches.push(read([{ field: p.key, op: "in", values: missing.slice(i, i + chunkSize) }]));
          } else {
            missing.slice(0, EQ_LOOKUPS).forEach((k) => batches.push(read([{ field: p.key, op: "eq", value: Number(k) }])));
          }
          (await Promise.all(batches)).flat().forEach((row) => {
            const k = keyText(row[p.key]);
            if (k === null || keys.has(k)) return;
            keys.add(k);
            rows.push({ row, context: true });
          });
        }
        setData({ key, status: "ready", error: null, filtered: first.filtered, total: first.total, roots: buildTree(rows, p) });
      } catch (e) {
        if (ctrl.signal.aborted) return;
        const err = e instanceof ApiError ? e : new ApiError(0, "network", String(e));
        setData((d) => ({ ...d, key, status: "error", error: err }));
      }
    })();
    return () => ctrl.abort();
  }, [api, key, nonce, chunkSize, keyOp]);

  const retry = useCallback(() => {
    setData(EMPTY);
    setNonce((n) => n + 1);
  }, []);
  const refresh = useCallback(() => setNonce((n) => n + 1), []);
  const current = key && data.key === key ? data : { ...EMPTY, key };
  return { status: current.status, error: current.error, filtered: current.filtered, total: current.total, roots: current.roots, retry, refresh };
}
