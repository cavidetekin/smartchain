// Hesaplanan alan API'si (K-221, fonksiyon 106; docs/08 "Hesaplanan alan").
import { getJson, postJson, sendJson } from "../api/client";

export const RESULT_KINDS = ["Sayı", "Tarih", "Metin", "Evet/Hayır"] as const;
export type ResultKind = (typeof RESULT_KINDS)[number];
export const AGGREGATES = ["Toplam", "Ortalama", "Ağırlıklı ortalama", "En küçük", "En büyük", "Say", "Yok"] as const;
export const WEIGHTED = "Ağırlıklı ortalama";

export interface CalculatedField {
  id: number;
  table: string;
  field: string;
  label: string;
  description: string | null;
  formula: string;
  result_kind: ResultKind;
  decimals: number | null;
  is_percent: boolean;
  default_aggregate: string | null;
  weight_field: string | null;
  is_active: boolean;
  updated_at: string | null;
}

export interface CalcTarget {
  name: string;
  title: string;
  kind: "table" | "list";
  list: string;
}

export interface FormulaCheck {
  ok: boolean;
  result_kind: ResultKind | null;
  formula: string;
  references: { field: string; label: string }[];
  error: { message: string; position: number | null } | null;
}

export interface CalculatedFieldBody {
  table: string;
  label: string;
  formula: string;
  result_kind: ResultKind;
  decimals: number | null;
  is_percent: boolean;
  default_aggregate: string | null;
  weight_field: string | null;
  description: string | null;
  list?: string;
}

const BASE = "/api/calculated-fields";

export const calculatedFieldsApi = {
  list: (table?: string, signal?: AbortSignal) => getJson<CalculatedField[]>(table ? `${BASE}?table=${encodeURIComponent(table)}` : BASE, signal),
  targets: (signal?: AbortSignal) => getJson<CalcTarget[]>(`${BASE}/targets`, signal),
  check: (body: { table: string; formula: string; list?: string; id?: number }, signal?: AbortSignal) =>
    postJson<FormulaCheck>(`${BASE}/check`, body, signal),
  create: (body: CalculatedFieldBody) => postJson<CalculatedField>(BASE, body),
  update: (id: number, body: CalculatedFieldBody) => sendJson<CalculatedField>("PUT", `${BASE}/${id}`, body),
  remove: (id: number) => sendJson<unknown>("DELETE", `${BASE}/${id}`),
};
