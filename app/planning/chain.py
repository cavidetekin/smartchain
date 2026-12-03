"""Pegging zinciri (K-214 madde 10; docs/08 "Pegging zinciri"): bir kaydın pegging bağlarıyla yukarı (kök talebe) ve aşağı (tedariklere) zinciri.

Kutu belgedir: aynı yön, ana hareket, tür, no ve malzemenin hareketleri tek belgedir (döneme bölünmüş sipariş tek kutu; stok ve tahminde no yok).
- **Tedarik belgesi** (`supply`, + hareketler): solunda ona peg edilen ihtiyaçların sahibi (talep belgesi ya da üretim ihtiyacını doğuran üretim
  belgesi); sağında, üretim belgesiyse bileşen ihtiyaçlarına peg edilen tedarikler.
- **İhtiyaç belgesi** (`demand`, − hareketler): sağında ona peg edilen tedarikler; üretim ihtiyacıysa solunda onu doğuran üretim belgesi.
Okun etiketi pegging miktarı ve birimi (üretim ihtiyacından sahibine: ihtiyaç miktarı). Aynı belge iki yolda iki kutu olur (çizim standardı).
Her düğüm kutunun ipucu satırlarını taşır (`details`, K-214 madde 14 c): alanlar kaydın türüne göre (üretim, satın alma, stok, talep, üretim ihtiyacı).
"""
import json
from collections import OrderedDict
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.periods import periods as period_list

from . import movements as mv

MAX_DEPTH = 6
SUPPLY, DEMAND = "supply", "demand"


class ChainNotFound(LookupError):
    pass


def _ids(values) -> str:
    return "N'" + json.dumps(sorted({int(v) for v in values})) + "'"


def _num(v) -> float:
    return float(v) if isinstance(v, Decimal) else (v or 0)


class Chain:
    """Bir plan hesabının zinciri: hareketleri ve pegging bağlarını gerektikçe okur."""

    def __init__(self, session: Session, plan_run_id: int, data_version: int, periods: list[period_list.Period]):
        self.s, self.run, self.version = session, int(plan_run_id), int(data_version)
        self.labels = {p.start: p.label for p in periods}
        self.materials: dict[int, dict] = {}

    # --- okuma -------------------------------------------------------------------------------------------------------------------------
    def _rows(self, where: str) -> list[dict]:
        return [dict(r) for r in self.s.execute(sa.text(
            "SELECT t.Id, t.MaterialId, t.Direction, t.MainMovement, t.MovementType, t.DocumentNo, t.Quantity, t.Uom, t.PeriodStart, t.PlannedSupplyId, "
            "t.MovementDate, t.StockId, t.PurchaseOrderLineId, t.DemandFulfillmentId "
            f"FROM planning.MaterialTransaction t WHERE t.PlanRunId = {self.run} AND ({where})")).mappings()]

    def movements(self, ids) -> list[dict]:
        return self._rows(f"t.Id IN (SELECT CAST(value AS bigint) FROM OPENJSON({_ids(ids)}))") if ids else []

    def document(self, m: dict) -> list[dict]:
        """Hareketin belgesi: aynı yön, ana hareket, tür, no ve malzemenin bütün hareketleri."""
        no = "t.DocumentNo IS NULL" if m["DocumentNo"] is None else "t.DocumentNo = :no"
        rows = self.s.execute(sa.text(
            "SELECT t.Id FROM planning.MaterialTransaction t WHERE t.PlanRunId = :r AND t.Direction = :d AND t.MainMovement = :main AND t.MovementType = :type "
            f"AND t.MaterialId = :m AND {no}"), {"r": self.run, "d": m["Direction"], "main": m["MainMovement"], "type": m["MovementType"],
                                                  "m": m["MaterialId"], "no": m["DocumentNo"]}).scalars().all()
        return self.movements(rows)

    def _material(self, ids) -> None:
        need = {int(i) for i in ids} - set(self.materials)
        if not need:
            return
        for r in self.s.execute(sa.text(
                f"SELECT Id, Code, Name, MaterialLevel FROM core.Material WHERE Id IN (SELECT CAST(value AS bigint) FROM OPENJSON({_ids(need)})) "
                f"AND VersionFrom <= {self.version} AND (VersionTo IS NULL OR VersionTo >= {self.version})")).mappings():
            self.materials[int(r["Id"])] = {"id": int(r["Id"]), "code": r["Code"], "name": r["Name"], "level": r["MaterialLevel"]}

    def _pegs(self, column: str, ids) -> list[dict]:
        if not ids:
            return []
        return [dict(r) for r in self.s.execute(sa.text(
            "SELECT g.SupplyTransactionId, g.DemandTransactionId, g.Quantity, g.Uom FROM planning.Pegging g "
            f"WHERE g.PlanRunId = {self.run} AND g.{column} IN (SELECT CAST(value AS bigint) FROM OPENJSON({_ids(ids)}))")).mappings()]

    def _owner(self, supply_ids) -> list[dict]:
        """Üretim ihtiyacını doğuran üretim belgesinin + hareketleri."""
        ids = [i for i in supply_ids if i is not None]
        return self._rows(f"t.Direction = N'{mv.PLUS}' AND t.PlannedSupplyId IN (SELECT CAST(value AS bigint) FROM OPENJSON({_ids(ids)}))") if ids else []

    def _requirements(self, supply_ids) -> list[dict]:
        ids = [i for i in supply_ids if i is not None]
        return self._rows(f"t.Direction = N'{mv.MINUS}' AND t.MainMovement = N'{mv.MAIN_PRODUCTION_NEED}' "
                          f"AND t.PlannedSupplyId IN (SELECT CAST(value AS bigint) FROM OPENJSON({_ids(ids)}))") if ids else []

    # --- düğüm -------------------------------------------------------------------------------------------------------------------------
    def node(self, rows: list[dict], edge: tuple[float, str | None] | None = None) -> dict:
        first = rows[0]
        self._material([first["MaterialId"]])
        periods = sorted({r["PeriodStart"] for r in rows})
        out = {"ref": ("s:" if first["Direction"] == mv.PLUS else "d:") + ",".join(str(i) for i in sorted(r["Id"] for r in rows)),
               "role": SUPPLY if first["Direction"] == mv.PLUS else DEMAND, "main": first["MainMovement"], "type": first["MovementType"],
               "no": first["DocumentNo"], "material": self.materials.get(int(first["MaterialId"])), "quantity": sum(_num(r["Quantity"]) for r in rows),
               "uom": first["Uom"], "periods": [self.labels.get(p, p.isoformat()) for p in periods]}
        if edge is not None:
            out["edge"] = {"quantity": edge[0], "uom": edge[1]}
        out["details"] = self.details(rows, out, edge)
        return out

    # --- ipucu ----------------------------------------------------------------------------------------------------------------------------
    def _valid(self, alias: str) -> str:
        return f"{alias}.VersionFrom <= {self.version} AND ({alias}.VersionTo IS NULL OR {alias}.VersionTo >= {self.version})"

    def _all(self, sql: str) -> list[dict]:
        return [dict(r) for r in self.s.execute(sa.text(sql)).mappings()]

    def details(self, rows: list[dict], node: dict, edge: tuple[float, str | None] | None) -> list[dict]:
        """Kutunun ipucu satırları (sırayla; boş değer yazılmaz). Tarih ISO metni ya da metin listesi; sayı birimiyle."""
        out: list[dict] = []

        def add(key: str, label: str, value, kind: str = "text", uom: str | None = None) -> None:
            if value is None or value == "" or value == []:
                return
            out.append({"key": key, "label": label, "value": value, "type": kind, **({"uom": uom} if uom else {})})

        first, main, uom = rows[0], node["main"], node["uom"]
        m = node["material"] or {}
        material = " · ".join(x for x in (m.get("code"), m.get("name")) if x)
        periods = [p.isoformat() for p in sorted({r["PeriodStart"] for r in rows if r["PeriodStart"] is not None})]
        link = lambda: add("edge", "Bu bağın miktarı", edge[0], "number", edge[1]) if edge is not None else None  # noqa: E731
        ids = lambda f: sorted({int(r[f]) for r in rows if r.get(f) is not None})  # noqa: E731
        if main == mv.MAIN_PRODUCTION:
            ps = self._all(f"SELECT PeriodStart, PeriodEnd, IsSubcontract, IsFixed FROM planning.PlannedSupply WHERE PlanRunId = {self.run} "
                           f"AND Id IN (SELECT CAST(value AS bigint) FROM OPENJSON({_ids(ids('PlannedSupplyId') or [0])}))")
            add("no", "No", node["no"])
            add("material", "Malzeme", material)
            add("quantity", "Miktar", node["quantity"], "number", uom)
            add("start", "Başlangıç tarihi", min((p["PeriodStart"] for p in ps), default=None) and min(p["PeriodStart"] for p in ps).isoformat(), "date")
            add("end", "Bitiş tarihi", max((p["PeriodEnd"] for p in ps), default=None) and max(p["PeriodEnd"] for p in ps).isoformat(), "date")
            add("period", "Dönem", periods, "date")
            if ps:
                add("subcontract", "Fason", any(p["IsSubcontract"] for p in ps), "bool")
                add("fixed", "Sabitlendi", any(p["IsFixed"] for p in ps), "bool")
            link()
        elif main == mv.MAIN_PURCHASE:
            plan = ids("PlannedSupplyId")
            order = ids("PurchaseOrderLineId")
            suppliers = []
            if plan:
                suppliers += self._all(f"SELECT DISTINCT s.Code, s.Name FROM planning.PlannedSupply p JOIN core.Supplier s ON s.Id = p.SupplierId AND {self._valid('s')} "
                                       f"WHERE p.PlanRunId = {self.run} AND p.Id IN (SELECT CAST(value AS bigint) FROM OPENJSON({_ids(plan)}))")
            if order:
                suppliers += self._all(f"SELECT DISTINCT s.Code, s.Name FROM core.PurchaseOrderLine o JOIN core.Supplier s ON s.Id = o.SupplierId AND {self._valid('s')} "
                                       f"WHERE {self._valid('o')} AND o.Id IN (SELECT CAST(value AS bigint) FROM OPENJSON({_ids(order)}))")
            dates = sorted({r["MovementDate"] for r in rows if r.get("MovementDate") is not None})
            add("no", "No", node["no"])
            add("material", "Malzeme", material)
            add("supplier", "Tedarikçi", ", ".join(dict.fromkeys(" · ".join(x for x in (s["Code"], s["Name"]) if x) for s in suppliers)))
            add("quantity", "Miktar", node["quantity"], "number", uom)
            add("delivery", "Teslim tarihi", [d.isoformat() for d in dates], "date")
            add("period", "Dönem", periods, "date")
            link()
        elif main == mv.MAIN_STOCK:
            stock = ids("StockId")
            houses = self._all(f"SELECT DISTINCT k.Warehouse FROM core.Stock k WHERE {self._valid('k')} AND k.Id IN (SELECT CAST(value AS bigint) "
                               f"FROM OPENJSON({_ids(stock)})) AND k.Warehouse IS NOT NULL") if stock else []
            quality = self.s.execute(sa.text(
                f"SELECT SUM(Quantity) FROM planning.MaterialTransaction WHERE PlanRunId = {self.run} AND MaterialId = :m AND MainMovement = :main "
                "AND MovementType = :t"), {"m": first["MaterialId"], "main": mv.MAIN_STOCK, "t": mv.QUALITY_STOCK}).scalar()
            add("material", "Malzeme", material)
            add("warehouse", "Depo", ", ".join(sorted(h["Warehouse"] for h in houses)))
            add("quantity", "Miktar", node["quantity"], "number", uom)
            add("quality", "Kalitedeki stok", _num(quality), "number", uom)
            link()
        elif main == mv.MAIN_DEMAND:
            df = ids("DemandFulfillmentId")
            demands = self._all(
                "SELECT d.OrderNo, d.[LineNo], d.DemandType, d.DueDate, d.DemandQuantity, d.FulfilledQuantity, d.OnTimeQuantity, d.LateQuantity, "
                "d.UnmetQuantity, d.LastFulfillmentPeriodStart, c.Code AS CustomerCode, c.Name AS CustomerName, p.Code AS ProjectCode, p.Name AS ProjectName "
                f"FROM planning.PlannedDemand d LEFT JOIN core.Customer c ON c.Id = d.CustomerId AND {self._valid('c')} "
                f"LEFT JOIN core.Project p ON p.Id = d.ProjectId AND {self._valid('p')} WHERE d.PlanRunId = {self.run} AND d.Id IN "
                f"(SELECT f.PlannedDemandId FROM planning.DemandFulfillment f WHERE f.PlanRunId = {self.run} AND f.Id IN "
                f"(SELECT CAST(value AS bigint) FROM OPENJSON({_ids(df or [0])})))") if df else []
            names = lambda a, b: ", ".join(dict.fromkeys(" · ".join(x for x in (d[a], d[b]) if x) for d in demands if d[a] or d[b]))  # noqa: E731
            total = lambda f: sum(_num(d[f]) for d in demands) if demands else None  # noqa: E731
            add("order", "Sipariş no / satır", ", ".join(dict.fromkeys(f"{d['OrderNo']} / {d['LineNo']}" if d["LineNo"] is not None else d["OrderNo"]
                                                                          for d in demands if d["OrderNo"])))
            add("customer", "Müşteri", names("CustomerCode", "CustomerName"))
            add("project", "Proje", names("ProjectCode", "ProjectName"))
            add("type", "Talep türü", ", ".join(dict.fromkeys(d["DemandType"] for d in demands if d["DemandType"])) or node["type"])
            add("due", "Vade tarihi", [x.isoformat() for x in sorted({d["DueDate"] for d in demands if d["DueDate"] is not None})], "date")
            add("ordered", "Sipariş miktarı", total("DemandQuantity"), "number", uom)
            add("fulfilled", "Karşılanan", total("FulfilledQuantity"), "number", uom)
            add("on_time", "Zamanında", total("OnTimeQuantity"), "number", uom)
            add("late", "Geciken", total("LateQuantity"), "number", uom)
            add("unmet", "Karşılanmayan", total("UnmetQuantity"), "number", uom)
            last = max((d["LastFulfillmentPeriodStart"] for d in demands if d["LastFulfillmentPeriodStart"] is not None), default=None)
            add("last", "Son karşılama dönemi", last.isoformat() if last else None, "date")
        else:   # üretim ihtiyacı
            add("no", "No", node["no"])
            add("material", "Malzeme", material)
            add("quantity", "Miktar", node["quantity"], "number", uom)
            add("period", "Dönem", periods, "date")
            link()
        return out

    @staticmethod
    def parse(ref: str) -> tuple[str, list[int]]:
        kind, _, rest = (ref or "").partition(":")
        if kind not in ("s", "d") or not rest:
            raise ChainNotFound("Düğüm bulunamadı.")
        try:
            return (SUPPLY if kind == "s" else DEMAND), [int(x) for x in rest.split(",") if x]
        except ValueError as exc:
            raise ChainNotFound("Düğüm bulunamadı.") from exc

    def _grouped(self, pairs: list[tuple[dict, float, str | None]]) -> list[dict]:
        """(belgenin bir hareketi, ok miktarı, birim) → belge başına tek çocuk; ok miktarları toplanır; ilk görülme sırasıyla."""
        docs: OrderedDict[tuple, dict] = OrderedDict()
        for m, qty, uom in pairs:
            key = (m["Direction"], m["MainMovement"], m["MovementType"], m["DocumentNo"], m["MaterialId"])
            entry = docs.setdefault(key, {"m": m, "qty": 0.0, "uom": uom})
            entry["qty"] += qty
        return [self.node(self.document(e["m"]), (e["qty"], e["uom"])) for e in docs.values()]

    def children(self, role: str, ids: list[int], side: str) -> list[dict]:
        rows = self.movements(ids)
        if not rows:
            return []
        if role == SUPPLY and side == "left":   # ona peg edilen ihtiyaçların sahipleri
            pegs = self._pegs("SupplyTransactionId", [r["Id"] for r in rows])
            needs = {m["Id"]: m for m in self.movements([g["DemandTransactionId"] for g in pegs])}
            owners = {m["PlannedSupplyId"]: m for m in self._owner({n["PlannedSupplyId"] for n in needs.values() if n["MainMovement"] == mv.MAIN_PRODUCTION_NEED})}
            pairs = []
            for g in pegs:
                need = needs.get(g["DemandTransactionId"])
                if need is None:
                    continue
                if need["MainMovement"] == mv.MAIN_DEMAND:
                    pairs.append((need, _num(g["Quantity"]), g["Uom"]))
                elif need["MainMovement"] == mv.MAIN_PRODUCTION_NEED and need["PlannedSupplyId"] in owners:
                    pairs.append((owners[need["PlannedSupplyId"]], _num(g["Quantity"]), g["Uom"]))
            return self._grouped(pairs)
        if role == SUPPLY and side == "right":  # üretim belgesinde bileşen ihtiyaçlarına peg edilen tedarikler
            if rows[0]["MainMovement"] != mv.MAIN_PRODUCTION:
                return []
            reqs = self._requirements({r["PlannedSupplyId"] for r in rows})
            return self._supplies(self._pegs("DemandTransactionId", [r["Id"] for r in reqs]))
        if role == DEMAND and side == "right":  # ona peg edilen tedarikler
            return self._supplies(self._pegs("DemandTransactionId", [r["Id"] for r in rows]))
        if role == DEMAND and side == "left":   # üretim ihtiyacını doğuran üretim belgesi
            if rows[0]["MainMovement"] != mv.MAIN_PRODUCTION_NEED:
                return []
            owners = {m["PlannedSupplyId"]: m for m in self._owner({r["PlannedSupplyId"] for r in rows})}
            return self._grouped([(owners[r["PlannedSupplyId"]], _num(r["Quantity"]), r["Uom"]) for r in rows if r["PlannedSupplyId"] in owners])
        return []

    def _supplies(self, pegs: list[dict]) -> list[dict]:
        supplies = {m["Id"]: m for m in self.movements([g["SupplyTransactionId"] for g in pegs])}
        return self._grouped([(supplies[g["SupplyTransactionId"]], _num(g["Quantity"]), g["Uom"]) for g in pegs if g["SupplyTransactionId"] in supplies])

    def _ref_ids(self, node: dict) -> tuple[str, list[int]]:
        return self.parse(node["ref"])

    def has(self, node: dict, side: str) -> bool:
        role, ids = self._ref_ids(node)
        if role == DEMAND and side == "left":
            return node["main"] == mv.MAIN_PRODUCTION_NEED
        if role == SUPPLY and side == "right" and node["main"] != mv.MAIN_PRODUCTION:
            return False
        if role == SUPPLY and side == "left":
            return bool(self._pegs("SupplyTransactionId", ids))
        if role == DEMAND and side == "right":
            return bool(self._pegs("DemandTransactionId", ids))
        return bool(self._pegs("DemandTransactionId", [r["Id"] for r in self._requirements({r["PlannedSupplyId"] for r in self.movements(ids)})]))

    def grow(self, node: dict, side: str, depth: int) -> dict:
        """Düğümü o yönde `depth` seviye açar; en derindeki düğümlerde yalnız açılacak bir şey olup olmadığı yazılır."""
        node[f"has_{side}"] = self.has(node, side)
        if depth > 0 and node[f"has_{side}"]:
            role, ids = self._ref_ids(node)
            node[side] = [self.grow(c, side, depth - 1) for c in self.children(role, ids, side)]
        return node


def start_rows(chain: Chain, kind: str, record_id: int) -> list[dict]:
    """Başlangıç kaydının belgesi: hareket; tedarik planı kaydının girişi; pegging satırının tedarik tarafı; Talep karşılama satırının karşılama
    hareketleri (`demand`, K-216; karşılaması yoksa bulunamaz)."""
    s = chain.s
    if kind == "transaction":
        found = chain.movements([record_id])
    elif kind == "supply":
        found = chain._rows(f"t.Direction = N'{mv.PLUS}' AND t.PlannedSupplyId = {int(record_id)}")
    elif kind == "pegging":
        sid = s.execute(sa.text("SELECT SupplyTransactionId FROM planning.Pegging WHERE PlanRunId = :r AND Id = :i"), {"r": chain.run, "i": record_id}).scalar()
        found = chain.movements([sid]) if sid else []
    elif kind == "demand":
        found = chain._rows(f"t.MainMovement = N'{mv.MAIN_DEMAND}' AND t.DemandFulfillmentId IN (SELECT f.Id FROM planning.DemandFulfillment f "
                            f"WHERE f.PlanRunId = {chain.run} AND f.PlannedDemandId = {int(record_id)})")
    else:
        found = []
    found = [m for m in found if m["MainMovement"] != mv.MAIN_TRANSFER]
    if not found:
        raise ChainNotFound("Kayıt bu planda bulunamadı.")
    return chain.document(found[0])


def build(chain: Chain, kind: str, record_id: int, depth: int = 1) -> dict:   # açılışta her yönde 1 seviye (K-215)
    root = chain.node(start_rows(chain, kind, record_id))
    depth = max(1, min(int(depth), MAX_DEPTH))
    chain.grow(root, "left", depth)
    chain.grow(root, "right", depth)
    return root


def expand(chain: Chain, ref: str, side: str) -> list[dict]:
    role, ids = Chain.parse(ref)
    return [chain.grow(c, side, 0) for c in chain.children(role, ids, side)]
