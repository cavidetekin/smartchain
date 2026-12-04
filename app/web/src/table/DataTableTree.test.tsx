// Ağaç kipi (K-214, docs/12 "Ağaç kipi"): ⚙ › Ağaç görünümü listede çift varsa; seçilen çiftle satırlar girintili ağaç, ▸ / ▾ ile aç-kapat;
// filtreye uymayan atalar kayıt alanının liste filtresiyle okunur ve soluk; 5.000 satırı aşınca ağaç kurulmaz; Grupla kapalı; çift görünümle saklanır.
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { mockApi } from "../test/helpers";
import { DataTable } from "./DataTable";
import { col, dataRows, EXPORT_INFO, savedView, useTableTestSetup } from "./testBackend";
import type { ListFilter, QueryRequest, SavedView } from "./types";
import { buildTree, flattenTree } from "./useTreeQuery";

useTableTestSetup();

const LIST = "/api/plan-pegging";
const TREES = [{ id: "ust-bag", label: "Üst bağa göre", key: "PeggingId", parent: "ParentPeggingId" },
               { id: "kok-talep", label: "Kök talebe göre", key: "PeggingId", parent: "RootPeggingId" }];
const COLUMNS = [
  col("PeggingId", "Bağ", "integer", "list", { values_from_server: true, default_visible: false }),
  col("ParentPeggingId", "Üst bağ", "integer", "number", { default_visible: false }),
  col("RootPeggingId", "Kök bağ", "integer", "number", { default_visible: false }),
  col("Doc", "Belge", "text", "text"),
  col("Quantity", "Miktar", "number", "number", { decimals: 0, aggregate: "sum" }),
];
// A ─ B ─ C, A ─ D, E (sunucu sırası)
const ROWS = [
  { Id: 1, PeggingId: 1, ParentPeggingId: null, RootPeggingId: 1, Doc: "A", Quantity: 10 },
  { Id: 2, PeggingId: 2, ParentPeggingId: 1, RootPeggingId: 1, Doc: "B", Quantity: 20 },
  { Id: 3, PeggingId: 3, ParentPeggingId: 2, RootPeggingId: 1, Doc: "C", Quantity: 30 },
  { Id: 4, PeggingId: 4, ParentPeggingId: 1, RootPeggingId: 1, Doc: "D", Quantity: 40 },
  { Id: 5, PeggingId: 5, ParentPeggingId: null, RootPeggingId: 5, Doc: "E", Quantity: 50 },
];

const match = (row: (typeof ROWS)[number], f: ListFilter) => {
  if (f.op === "in") return (f.values ?? []).map(String).includes(String(row[f.field as keyof typeof row]));
  if (f.op === "contains") return String(row[f.field as keyof typeof row]).includes(String(f.value));
  return true;
};

function backend({ trees = TREES as typeof TREES | null, filtered = undefined as number | undefined, views = [] as SavedView[], defaultId = null as number | null } = {}) {
  const queries: QueryRequest[] = [];
  const saved: { method: string; body: unknown }[] = [];
  mockApi({
    [`${LIST}/columns`]: { body: { chunk_size: 2, columns: COLUMNS, export: EXPORT_INFO, ...(trees ? { trees } : {}) } },
    [`${LIST}/query`]: (_url, init) => {
      const body = JSON.parse(String(init?.body)) as QueryRequest;
      queries.push(body);
      const hit = ROWS.filter((r) => body.filters.every((f) => match(r, f)));
      const rows = hit.slice(body.offset, body.offset + body.limit).map((r) => Object.fromEntries(Object.entries(r).filter(([k]) => k === "Id" || body.fields.includes(k))));
      return { body: { rows, offset: body.offset, filtered: filtered ?? hit.length, total: ROWS.length } };
    },
    [`${LIST}/totals`]: { body: { count: 5, aggregates: {}, mixed_units: [], unit_decimals: {} } },
    [`${LIST}/views`]: (_url, init) => {
      const method = init?.method ?? "GET";
      const body = init?.body ? JSON.parse(String(init.body)) : undefined;
      saved.push({ method, body });
      if (method === "GET") return { body: { views, default_view_id: defaultId } };
      return { status: 201, body: savedView(100, body.name, body.definition) };
    },
  });
  return { queries, saved };
}

const docs = () => dataRows().map((tr) => tr.querySelector("td")?.textContent ?? "");
const indents = () => dataRows().map((tr) => (tr.querySelector(".sc-tree-lead") as HTMLElement | null)?.style.paddingLeft ?? null);
const rowOf = (doc: string) => dataRows().find((tr) => tr.querySelector("td")?.textContent === doc) as HTMLElement;

async function menu(user: ReturnType<typeof userEvent.setup>) {
  await user.click(screen.getByRole("button", { name: "Tablo ayarları" }));
  return screen.getByRole("menu", { name: "Tablo ayarları" });
}

async function chooseTree(user: ReturnType<typeof userEvent.setup>, label: string) {
  await user.click(within(await menu(user)).getByRole("menuitemradio", { name: label }));
}

async function open(opts?: Parameters<typeof backend>[0], baseFilters?: ListFilter[]) {
  const api = backend(opts);
  render(<DataTable list="plan-pegging" baseFilters={baseFilters} />);
  await screen.findAllByRole("columnheader", {}, { timeout: 5000 });
  await waitFor(() => expect(api.queries.length).toBeGreaterThan(0));
  return api;
}

describe("ağaç kurma (saf işlevler)", () => {
  it("üst kaydı bulunamayan kök; kardeşler gelen sırayla; kendine bağlı kayıt kök; kapalı düğümün altı gizli", () => {
    const rows = ROWS.map((row) => ({ row, context: false }));
    const roots = buildTree(rows, { key: "PeggingId", parent: "RootPeggingId" });
    expect(flattenTree(roots, new Set()).map((i) => [i.row.Doc, i.depth])).toEqual([["A", 0], ["B", 1], ["C", 1], ["D", 1], ["E", 0]]);
    const tree = buildTree(rows, { key: "PeggingId", parent: "ParentPeggingId" });
    expect(flattenTree(tree, new Set(["2"])).map((i) => i.row.Doc)).toEqual(["A", "B", "D", "E"]);
    const cycle = buildTree([{ row: { Id: 1, K: 1, P: 2 }, context: false }, { row: { Id: 2, K: 2, P: 1 }, context: false }], { key: "K", parent: "P" });
    expect(flattenTree(cycle, new Set()).map((i) => i.row.Id)).toEqual([1, 2]);
  });
});

describe("ağaç kipi (K-214)", () => {
  it("⚙ menüsünde Ağaç görünümü yalnız listede çift varsa: Kapalı ve çiftler", async () => {
    const user = userEvent.setup();
    await open();
    const m = await menu(user);
    const group = within(m).getByRole("group", { name: "Ağaç görünümü" });
    expect(within(group).getAllByRole("menuitemradio").map((b) => b.querySelector("span")?.textContent)).toEqual(["Kapalı", "Üst bağa göre", "Kök talebe göre"]);
    expect(within(group).getByRole("menuitemradio", { name: "Kapalı" })).toHaveAttribute("aria-checked", "true");
    expect(group).toHaveClass("sc-popmenu-group");   // seçenekler menünün öteki öğeleri gibi tam genişlikte (K-214 madde 14 a)
  });

  it("çifti olmayan listede Ağaç görünümü yok", async () => {
    const user = userEvent.setup();
    await open({ trees: null });
    expect(within(await menu(user)).queryByRole("group", { name: "Ağaç görünümü" })).toBeNull();
  });

  it("çift seçilince satırlar girintili ağaç; kayıt ve üst kayıt alanı gizliyken de istenir; kapatınca alt kayıtlar gizli, klavyeyle açılır", async () => {
    const user = userEvent.setup();
    const api = await open();
    await chooseTree(user, "Üst bağa göre");
    await waitFor(() => expect(docs()).toEqual(["A", "B", "C", "D", "E"]));
    expect(indents()).toEqual(["0rem", "1.25rem", "2.5rem", "1.25rem", "0rem"]);
    const last = api.queries.at(-1)!;
    expect(last.fields).toEqual(expect.arrayContaining(["Doc", "Quantity", "PeggingId", "ParentPeggingId"]));
    expect(api.queries.filter((q) => q.fields.includes("ParentPeggingId")).map((q) => q.offset)).toEqual([0, 2, 4]);   // parça parça, hepsi
    // düğme yalnız çocuğu olan satırda
    expect(within(rowOf("A")).getByRole("button", { name: "Alt kayıtları kapat" })).toHaveAttribute("aria-expanded", "true");
    expect(within(rowOf("C")).queryByRole("button", { name: /Alt kayıtları/ })).toBeNull();
    expect(rowOf("C").querySelector(".sc-tree-spacer")).not.toBeNull();
    expect(screen.getByRole("img", { name: "Kaydedilmemiş değişiklik" })).toBeInTheDocument();

    await user.click(within(rowOf("A")).getByRole("button", { name: "Alt kayıtları kapat" }));
    expect(docs()).toEqual(["A", "E"]);
    const toggle = within(rowOf("A")).getByRole("button", { name: "Alt kayıtları aç" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    toggle.focus();
    await user.keyboard("{Enter}");
    expect(docs()).toEqual(["A", "B", "C", "D", "E"]);
    await user.keyboard(" ");
    expect(docs()).toEqual(["A", "E"]);
  });

  it("Kök talebe göre: zincirin bütün bağları kökün altında tek seviye", async () => {
    const user = userEvent.setup();
    await open();
    await chooseTree(user, "Kök talebe göre");
    await waitFor(() => expect(docs()).toEqual(["A", "B", "C", "D", "E"]));
    expect(indents()).toEqual(["0rem", "1.25rem", "1.25rem", "1.25rem", "0rem"]);
  });

  it("filtreye uymayan atalar tur tur kayıt alanının liste filtresiyle okunur ve soluk; sabit filtre ana sorguda", async () => {
    const view = savedView(7, "Ağaç", { columns: [{ field: "Doc" }, { field: "Quantity" }], filters: [{ field: "Doc", op: "contains", value: "C" }], tree: "ust-bag" });
    const base: ListFilter[] = [{ field: "Doc", op: "contains", value: "" }];
    const api = await open({ views: [view], defaultId: 7 }, base);
    await waitFor(() => expect(docs()).toEqual(["A", "B", "C"]));
    expect(indents()).toEqual(["0rem", "1.25rem", "2.5rem"]);
    expect(rowOf("A")).toHaveClass("is-context");
    expect(rowOf("B")).toHaveClass("is-context");
    expect(rowOf("C")).not.toHaveClass("is-context");
    const main = api.queries.find((q) => q.filters.some((f) => f.field === "Doc" && f.value === "C"))!;
    expect(main.filters).toEqual([...base, { field: "Doc", op: "contains", value: "C" }]);
    const ancestors = api.queries.filter((q) => q.filters.some((f) => f.field === "PeggingId"));
    expect(ancestors.map((q) => q.filters)).toEqual([[{ field: "PeggingId", op: "in", values: ["2"] }], [{ field: "PeggingId", op: "in", values: ["1"] }]]);
  });

  it("5.000 satırı aşınca ağaç kurulmaz, filtreyi daraltmak istenir; Grupla ağaçta kapalı", async () => {
    const user = userEvent.setup();
    const api = await open({ filtered: 6000 });
    await chooseTree(user, "Üst bağa göre");
    expect(await screen.findByText("Ağaç en çok 5.000 satırla kurulur; filtreyi daraltın.")).toBeInTheDocument();
    expect(dataRows()).toHaveLength(0);
    expect(api.queries.filter((q) => q.fields.includes("ParentPeggingId"))).toHaveLength(1);
    const group = screen.getByRole("button", { name: /^Grupla/ });
    expect(group).toBeDisabled();
    expect(group.getAttribute("title")).toContain("Ağaç görünümünde kullanılmaz");
    await user.click(screen.getByRole("button", { name: "Belge kolon işlemleri" }));
    const byThis = screen.getByRole("menuitem", { name: "Bu alana göre grupla" });
    expect(byThis).toBeDisabled();
    expect(byThis).toHaveAttribute("title", "Ağaç görünümünde kullanılmaz");
  });

  it("seçilen çift görünümle kaydedilir; Kapalı düz tabloya döner", async () => {
    const user = userEvent.setup();
    const api = await open();
    await chooseTree(user, "Üst bağa göre");
    await waitFor(() => expect(indents()[1]).toBe("1.25rem"));
    await user.click(within(await menu(user)).getByRole("menuitem", { name: "Farklı kaydet" }));
    const dialog = screen.getByRole("dialog", { name: "Farklı kaydet" });
    await user.type(within(dialog).getByLabelText(/Görünüm adı/), "Ağaç");
    await user.click(within(dialog).getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(api.saved.find((c) => c.method === "POST")?.body).toMatchObject({ definition: { tree: "ust-bag" } }));
    await chooseTree(user, "Kapalı");
    await waitFor(() => expect(indents().every((i) => i === null)).toBe(true));
    expect(docs()).toEqual(["A", "B", "C", "D", "E"]);
    expect(screen.getByRole("button", { name: /^Grupla/ })).toBeEnabled();
  });
});
