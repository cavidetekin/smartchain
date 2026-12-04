"""docs/02-veri-modeli.md ve docs/03-entegrasyon.md'den veritabanı modelini üretir.

Tek kaynak docs'tur (K-54). Bu betik:
  1. docs'taki tablo tanımlarını okur,
  2. db/models.py dosyasını (SQLAlchemy metadata) yazar,
  3. docs/07-veritabani.md tablo haritasını yazar.

Çalıştırma:  python db/generate.py            (models.py ve docs/07)
             python db/generate.py --initial  (ilk geçiş 0001; yalnız bir kez)
Ardından yeni geçiş:  alembic -c db/alembic.ini revision --autogenerate -m "..."
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"

SCHEMA_OF_CLASS = {
    "Ana veri": "core",
    "İşlem verisi": "core",
    "Parametre": "param",
    "Plan": "planning",
    "Veri yönetimi": "adm",
    "Sistem": "adm",
    "Önbellek": "cache",
}
SCHEMA_TITLE = {
    "stg": "Entegrasyon tabloları: ERP'nin dili, ilişkiler kodla (K-58); ham katman, hiç değişmez (K-140)",
    "prc": "İşlenmiş staging: ham katmanın güncel hâli, veri kuralları uygulanmış; validasyon ve load bunu okur (K-140)",
    "core": "Ana veri ve işlem verisi",
    "param": "Planlama parametreleri ve senaryo tanımları",
    "planning": "Senaryo, çalışma ve plan çıktıları",
    "adm": "Veri yönetimi ve sistem (SQL Server'da `sys` ayrılmış olduğu için `adm`)",
    "cache": "Önbellek: girişlerden hesaplanan ara sonuçlar; veri değildir, silinirse yeniden üretilir (K-184)",
}

# Versiyonlu tablolarda her kayıtta bulunan ortak alanlar (K-40)
VERSION_COLS = [
    ("VersionFrom", "int", "Kaydın geçerli olduğu ilk veri versiyonu", True),
    ("VersionTo", "int", "Kaydın geçerli olduğu son veri versiyonu; güncel kayıtta boş", False),
    ("ImportBatchId", "bigint", "Kaydı getiren yükleme partisi", False),
    ("BusinessKey", "nvarchar(200)", "İş anahtarı; kod ya da kodların birleşimi", True),
    ("UpdatedAt", "datetime2", "Son değişiklik zamanı", True),
]
# Entegrasyon tablolarının standart alanları
STAGING_COLS = [
    ("StagingRowId", "bigint", "Satır kimliği", True),
    ("ImportBatchId", "bigint", "Yükleme partisi", True),
    ("ErrorText", "nvarchar(400)", "Hata açıklaması", False),
    ("SourceRowNo", "int", "Kaynaktaki satır no", False),
    ("IsCurrent", "bit", "Tablonun güncel hâlinde mi (K-133)", True),
    ("SupersededAt", "datetime2", "Satırın güncel hâlden çıktığı zaman (UTC; K-160)", False),
]
# İşlenmiş katman (K-140): ham katmanın güncel satırlarının kopyası; StagingRowId ham satırdan gelir, kimlik değil
PROCESSED_COLS = [
    ("StagingRowId", "bigint", "Ham satırın kimliği (kopyalanır)", True),
    ("ImportBatchId", "bigint", "Satırın geldiği parti", True),
    ("SourceRowNo", "int", "Kaynaktaki satır no", False),
    ("RowStatus", "nvarchar(15)", "Yeni | Hatalı | Aktarıldı; Hata bulgusu varsa Hatalı, load almaz (K-134)", True),
]
STAGING_DEFAULTS = {"IsCurrent": "0", "RowStatus": "Yeni"}  # sistem alanı (K-138 veri alanı değil)
LAYERS = ("stg", "prc")  # aynı sözleşmeli iki staging katmanı (K-140)
SYSTEM_DEFAULTS = {"IsSynthetic": "0"}  # veri tablosundaki sistem alanı: BOŞSA kolonunda değil, burada (K-138)
CURRENT_INDEX = "UX_{table}_Current"  # güncel hâlde anahtar bir kez (K-133)
PROCESSED_INDEX = "UX_{table}_Key"  # işlenmiş katmanda anahtar bir kez (K-140)

# Alan adı -> hedef tablo (ve kolon)
REF_TARGET = {
    "LocationId": "Location", "FromLocationId": "Location", "ToLocationId": "Location",
    "MaterialId": "Material", "ComponentMaterialId": "Material",
    "PlanRunId": "PlanRun", "CurrentPlanRunId": "PlanRun",
    "ResourceId": "Resource", "ProjectId": "Project",
    "LendingProjectId": "Project", "BorrowingProjectId": "Project",
    "WorkOrderId": "WorkOrder", "ParentWorkOrderId": "WorkOrder", "SupplierId": "Supplier",
    "ResourceGroupId": "ResourceGroup", "WorkspaceId": "Workspace", "DataVersionId": "DataVersion",
    "CalendarId": "Calendar", "ScenarioId": "Scenario", "SubcontractorId": "Supplier",
    "ImportBatchId": "ImportBatch", "DataRuleId": "DataRule", "CustomerId": "Customer",
    "CreatedBy": "AppUser", "RequestedBy": "AppUser", "CancelledBy": "AppUser", "PublishedBy": "AppUser",
    "OwnerUserId": "AppUser", "UserId": "AppUser", "IgnoredBy": "AppUser", "UploadedBy": "AppUser", "DisabledBy": "AppUser", "UpdatedBy": "AppUser",
    "ScenarioDefinitionId": "ScenarioDefinition",
    "SalesOrderLineId": "SalesOrderLine", "ProductionVersionId": "ProductionVersion",
    "ReferenceMaterialId": "Material", "ReferenceProductionVersionId": "ProductionVersion",
    "ViewId": "TableView", "FlowId": "Flow", "FlowRunId": "FlowRun", "TabId": "ScreenTab",
    "BaseUom": ("UnitOfMeasure", "Code"), "FromUom": ("UnitOfMeasure", "Code"),
    "ToUom": ("UnitOfMeasure", "Code"), "CapacityUnit": ("UnitOfMeasure", "Code"),
    "ComponentUom": ("UnitOfMeasure", "Code"), "Uom": ("UnitOfMeasure", "Code"),
    "WarningCode": ("WarningDefinition", "Code"),
    # plan çıktı tabloları (K-202)
    "PlannedDemandId": "PlannedDemand", "PlannedSupplyId": "PlannedSupply", "DemandFulfillmentId": "DemandFulfillment",
    "SupplyTransactionId": "MaterialTransaction", "DemandTransactionId": "MaterialTransaction", "ParentPeggingId": "Pegging",
    "ForecastId": "Forecast", "StockId": "Stock", "PurchaseOrderLineId": "PurchaseOrderLine", "ConsumingMaterialId": "Material",
    "RootCustomerId": "Customer", "RootProjectId": "Project",
}
# Plan çıktı tabloları (K-202): veri sözlüğüne girer (alan adı ve etiket), sınıfı "Plan"
PLAN_OUTPUTS = {"PlannedSupply", "PlannedDemand", "DemandFulfillment", "PlannedOvertime", "PlannedAllocationTransfer", "MaterialTransaction",
                "CapacityLoad", "Pegging"}

ADDITIONAL = re.compile(r"^Additional(Text|Number)1[–-](\d+)$")


def parse_rows(lines, start):
    """start: tablo başlık satırının indeksi. (kolonlar, satırlar, bitiş)."""
    split = lambda s: [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", s.strip()[1:-1])]
    head = split(lines[start])
    rows, i = [], start + 2
    while i < len(lines) and lines[i].startswith("|"):
        cells = split(lines[i])
        rows.append(dict(zip(head, cells)))
        i += 1
    return head, rows, i


def read_tables(path: Path, field_header: str):
    lines = path.read_text(encoding="utf-8").splitlines()
    tables, i = [], 0
    while i < len(lines):
        if lines[i].startswith("### "):
            name = lines[i][4:].strip()
            meta, desc, j = None, [], i + 1
            while j < len(lines) and not lines[j].startswith("### ") and not lines[j].startswith("| ALAN"):
                t = lines[j].strip()
                if t.startswith("- ") and "· Faz" in t and "versiy" in t:
                    meta = t[2:]
                elif t.startswith("- "):
                    desc.append(t[2:])
                j += 1
            if j < len(lines) and lines[j].startswith("| ALAN") and field_header in lines[j]:
                head, rows, k = parse_rows(lines, j)
                tables.append(dict(name=name, meta=meta, desc=" ".join(desc), rows=rows))
                i = k
                continue
        i += 1
    return tables


def expand(rows, keymap):
    out = []
    for r in rows:
        name = r["ALAN"]
        if name.startswith("Ortak alanlar") or name.startswith("…"):
            continue
        m = ADDITIONAL.match(name)
        if m:
            for n in range(1, int(m.group(2)) + 1):
                rr = dict(r)
                rr["ALAN"] = f"Additional{m.group(1)}{n}"
                out.append(rr)
            continue
        out.append(r)
    return [
        dict(
            name=r["ALAN"], type=r["TIP"], key=r.get("ANAHTAR", ""), desc=r.get("AÇIKLAMA", ""), label=r.get("ETİKET", ""),
            required=r.get(keymap["req"], "") == "E", default=r.get("VARSAYILAN", ""), if_empty=r.get("BOŞSA", ""),
            source=r.get(keymap["src"], ""), workspace=r.get("ÇALIŞ.", "") == "E", missing=r.get("BOŞSA", ""),
        )
        for r in out
    ]


def read_catalog() -> list[tuple]:
    """docs/03 Varlık kataloğu (K-110): (tablo, ad, sınıf, açıklama, dosya adı, sürüm)."""
    lines = (DOCS / "03-entegrasyon.md").read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("| VARLIK | AD | SINIF | AÇIKLAMA |"))
    return [(r["VARLIK"], r["AD"], r["SINIF"], r["AÇIKLAMA"], r["DOSYA ADI"], int(r["SÜRÜM"])) for r in parse_rows(lines, start)[1]]


def build_spec():
    core = read_tables(DOCS / "02-veri-modeli.md", "ANA KAYNAK")
    merged = {}
    for t in core:
        if t["name"].startswith(("stg.", "prc.")):  # staging katmanları docs/03 sözleşmesinden üretilir
            continue
        if t["name"] in merged:
            merged[t["name"]]["rows"] += t["rows"]
        else:
            merged[t["name"]] = t
    spec = []
    for t in merged.values():
        cls = t["meta"].split("·")[0].strip()
        spec.append(dict(
            name=t["name"], schema=SCHEMA_OF_CLASS[cls], cls=cls,
            versioned="versiyonlu" in t["meta"], desc=t["desc"],
            fields=expand(t["rows"], {"req": "ZOR.", "src": "ANA KAYNAK"}),
        ))
    stg = read_tables(DOCS / "03-entegrasyon.md", "BOŞSA")
    smerged = {}
    for t in stg:
        if not t["name"].startswith("stg."):
            continue
        name = t["name"][len("stg."):]
        desc = t["desc"].split("  ·  ")[0]
        if name in smerged:
            smerged[name]["rows"] += t["rows"]
        else:
            smerged[name] = dict(name=name, desc=desc, rows=t["rows"])
    for layer in LAYERS:
        for t in smerged.values():
            spec.append(dict(
                name=t["name"], schema=layer, cls="Entegrasyon", versioned=False, desc=t["desc"],
                fields=expand(t["rows"], {"req": "ZOR.", "src": "KAYNAK"}),
            ))
    return spec


# ------------------------------------------------------------------ models.py

def sa_type(t: str) -> str:
    t = t.strip().lower()
    if t == "bigint": return "sa.BigInteger()"
    if t == "int": return "sa.Integer()"
    if t == "tinyint": return "mssql.TINYINT()"
    if t == "bit": return "sa.Boolean()"
    if t == "date": return "mssql.DATE()"
    if t == "time": return "mssql.TIME()"
    if t == "datetime2": return "mssql.DATETIME2()"
    if t == "nvarchar(max)": return "mssql.NVARCHAR()"
    if t == "varbinary(max)": return "mssql.VARBINARY(\"max\")"
    m = re.match(r"varbinary\((\d+)\)", t)
    if m: return f"mssql.VARBINARY({m.group(1)})"
    m = re.match(r"nvarchar\((\d+)\)", t)
    if m: return f"sa.Unicode({m.group(1)})"
    m = re.match(r"decimal\((\d+),(\d+)\)", t)
    if m: return f"sa.Numeric({m.group(1)}, {m.group(2)})"
    raise ValueError(f"bilinmeyen tip: {t}")


def default_sql(f) -> str | None:
    d = f["default"].strip() or (SYSTEM_DEFAULTS.get(f["name"], "") if f.get("source") == "Sistem" else "")
    if not d:
        return None
    t = f["type"].lower()
    if t == "bit":
        return "1" if d in ("1", "E", "true") else "0"
    if t.startswith(("int", "bigint", "tinyint", "decimal")):
        return d.replace(",", ".") if re.match(r"^-?\d+([.,]\d+)?$", d) else None
    if t.startswith("nvarchar"):
        return "N'" + d.replace("'", "''") + "'"
    return None


def q(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def render_models(spec) -> str:
    by_name = {(t["schema"], t["name"]): t for t in spec}
    core_names = {t["name"]: t for t in spec if t["schema"] not in LAYERS}
    out = [
        '"""Üretilmiş dosya: db/generate.py. Elle değiştirmeyin; önce docs, sonra generate (K-54)."""',
        "import sqlalchemy as sa",
        "from sqlalchemy.dialects import mssql",
        "",
        "metadata = sa.MetaData(naming_convention={",
        '    "pk": "PK_%(table_name)s",',
        '    "fk": "FK_%(table_name)s_%(column_0_name)s",',
        '    "uq": "UQ_%(table_name)s_%(column_0_name)s",',
        '    "ix": "IX_%(table_name)s_%(column_0_name)s",',
        '    "ck": "CK_%(table_name)s_%(constraint_name)s",',
        "})",
        "",
        "SCHEMAS = " + repr(list(SCHEMA_TITLE)),
        "",
        "# docs/03 Varlık kataloğu (K-110): tablo, ad, sınıf, açıklama, dosya adı, sürüm",
        "ENTITY_CATALOG = (",
        *[f"    {row!r}," for row in read_catalog()],
        ")",
        "",
    ]
    for t in spec:
        schema, name = t["schema"], t["name"]
        fields = list(t["fields"])
        cols, extra = [], []
        # veri sözlüğü (K-104, K-202, K-221): önbellek tabloları da, durum tabloları (…CacheState) hariç
        in_dictionary = (schema in ("core", "param") or (schema == "planning" and name in PLAN_OUTPUTS)
                         or (schema == "cache" and not name.endswith("CacheState")))
        if schema in LAYERS:
            system = STAGING_COLS if schema == "stg" else PROCESSED_COLS
            fields = [dict(name=n, type=ty, key="", desc=d, required=r, default=STAGING_DEFAULTS.get(n, ""), source="Sistem")
                      for n, ty, d, r in system] + [dict(f, required=False, contract_required=f["required"]) for f in fields
                                                    if f["name"] not in ("ImportBatchId",)]
        elif t["versioned"]:
            have = {f["name"] for f in fields}
            fields += [dict(name=n, type=ty, key="", desc=d, required=r, default="", source="Sistem")
                       for n, ty, d, r in VERSION_COLS if n not in have]
        pk = [f["name"] for f in fields if "PK" in f["key"]]
        if schema in LAYERS:
            pk = ["StagingRowId"]
        if t["versioned"] and "VersionFrom" not in pk:
            pk = pk + ["VersionFrom"]
        uk = [f["name"] for f in fields if "UK" in f["key"]]
        for f in fields:
            args = [q(f["name"]), sa_type(f["type"])]
            kw = []
            target = REF_TARGET.get(f["name"]) if schema not in LAYERS else None
            if f["name"] == "ImportBatchId" and schema == "stg":
                target = "ImportBatch"
            if target and ("FK" in f["key"] or f["name"] in ("ImportBatchId",) or schema == "stg"):
                tname, tcol = (target, "Id") if isinstance(target, str) else target
                tt = core_names.get(tname)
                # Versiyonlu hedefe fiziksel FK yok: Id kayıt versiyonları boyunca sabittir,
                # tekil değildir; bütünlük aktarımda (kod→Id) sağlanır.
                if tt and not tt["versioned"] and not (tt["schema"] == schema == "stg"):
                    cyc = {"PlanRun", "Scenario", "Workspace"}
                    ua = ", use_alter=True" if name in cyc and tname in cyc else ""
                    args.append(f'sa.ForeignKey("{tt["schema"]}.{tname}.{tcol}"{ua})')
                elif tt:
                    kw.append("index=True")
            if "IX" in f["key"] and "index=True" not in kw:
                kw.append("index=True")
            if f["name"] in pk:
                kw.append("primary_key=True")
                ident = (len(pk) == 1 and f["type"].lower() in ("int", "bigint") and not t["versioned"]
                         and f["name"] in ("Id", "StagingRowId") and schema != "prc")
                kw.append(f"autoincrement={ident}")
            else:
                kw.append(f"nullable={not f['required']}")
            d = default_sql(f)
            if d is not None:
                kw.append(f"server_default=sa.text({q(d)})")
            if f["desc"]:
                kw.append(f"comment={q(f['desc'])}")
            label, values = field_label(f), value_list(f["desc"])
            if schema not in LAYERS and (label or values or in_dictionary):
                info = ([f"'label': {q(label)}"] if label else []) + ([f"'values': {json.dumps(values, ensure_ascii=False)}"] if values else [])
                if in_dictionary:  # veri sözlüğü (K-104, db/dictionary.py); DDL'e girmez
                    info += [f"'source': {q(f.get('source', ''))}", f"'workspace': {bool(f.get('workspace'))}"]
                    info += [f"'default': {q(f['default'])}"] if f.get("default") else []
                    info += [f"'if_empty': {q(f['if_empty'])}"] if f.get("if_empty") else []  # BOŞSA (K-138)
                kw.append(f"info={{{', '.join(info)}}}")
            if "contract_required" in f:  # sözleşme (K-110): kolon boş kalabilir (ham veri), şablon ve doğrulama buradan okur
                info = ([f"'label': {q(label)}"] if label else []) + ([f"'values': {json.dumps(values, ensure_ascii=False)}"] if values else [])
                info += [f"'required': {f['contract_required']}", f"'key': {q(f['key'])}", f"'missing': {q(f['missing'])}"]
                kw.append(f"info={{{', '.join(info)}}}")
            cols.append(f"    sa.Column({', '.join(args + kw)}),")
        if uk and schema not in LAYERS:  # stg ham veridir: anahtar sözleşmede kalır, tekrar kontrolü onu okur (K-129)
            where = ', mssql_where=sa.text("VersionTo IS NULL")' if t["versioned"] else ""
            index = f'UX_{name}_{"_".join(uk)}'
            if len(index) > 128:  # SQL Server ad sınırı (K-198: Stok'un anahtarı on alan)
                index = f"UX_{name}_Key"
            extra.append(f'    sa.Index("{index}", {", ".join(q(u) for u in uk)}, unique=True{where}),')
        if uk and schema == "stg":  # güncel hâlde anahtar bir kez (K-133)
            extra.append(f'    sa.Index("{CURRENT_INDEX.format(table=name)}", {", ".join(q(u) for u in uk)}, unique=True, mssql_where=sa.text("IsCurrent = 1")),')
        if uk and schema == "prc":  # işlenmiş katman güncel hâlin kopyasıdır: anahtar bir kez (K-140)
            extra.append(f'    sa.Index("{PROCESSED_INDEX.format(table=name)}", {", ".join(q(u) for u in uk)}, unique=True),')
        out.append(f"{name if schema not in LAYERS else schema + '_' + name} = sa.Table(")
        out.append(f"    {q(name)}, metadata,")
        out += cols + extra
        out.append(f"    schema={q(schema)},")
        if in_dictionary:
            out.append(f"    info={{'field_class': {q(t['cls'])}}},")
        if t["desc"]:
            out.append(f"    comment={q(t['desc'])},")
        out.append(")")
        out.append("")
    return "\n".join(out)


# ------------------------------------------------------------------ docs/07

def render_map(spec) -> str:
    L = [
        "# Veritabanı haritası",
        "",
        "Üretilmiş dosya: `db/generate.py`. Kaynak `docs/02-veri-modeli.md` ve `docs/03-entegrasyon.md`.",
        "",
        "## Kurallar",
        "",
        "- **Altı şema:** `stg` entegrasyon (ham), `prc` işlenmiş staging, `core` ana veri ve işlem verisi, `param` parametreler, `planning` plan çıktıları, `adm` veri yönetimi ve sistem (K-62, K-140).",
        "- **Aynı ad, üç katman:** `stg.Material` ERP'den geldiği haliyle (kodlarla, hiç değişmez), `prc.Material` güncel hâli veri kuralları uygulanmış, `core.Material` Smartchain'in tablosu (Id ile). Kurallar `prc`'de çalışır, aktarım `prc`'den `core`'a yapılır (K-58, K-140).",
        "- **Versiyonlu tablolar:** `VersionFrom`, `VersionTo`, `ImportBatchId`, `BusinessKey`, `UpdatedAt` alanlarını taşır. Birincil anahtar `Id + VersionFrom`; `Id` bir kaydın bütün versiyonlarında aynıdır. Güncel kayıtta `VersionTo` boştur; tekillik (UK) yalnız güncel kayıtlarda aranır.",
        "- **İlişkiler:** Versiyonsuz tabloya giden ilişkiler veritabanında yabancı anahtarla (FK) korunur. Versiyonlu tabloya giden ilişkilerde FK yoktur, yalnız indeks vardır; bütünlüğü aktarım adımı (kod→Id) sağlar.",
        "- **Entegrasyon tablolarının standart alanları:** `stg`'de `StagingRowId`, `ImportBatchId`, `ErrorText`, `SourceRowNo`, `IsCurrent` (K-133), `SupersededAt` (K-160); `prc`'de `StagingRowId` (ham satırdan), `ImportBatchId`, `SourceRowNo`, `RowStatus` (Yeni, Hatalı, Aktarıldı). Bu tablolarda zorunluluk veritabanında değil, doğrulama adımında kontrol edilir.",
        "- **Açıklamalar:** Her tablo ve alanın Türkçe açıklaması veritabanına da yazılır; SQL Server Management Studio'da tablo ve kolon özelliklerinde görünür.",
        "",
    ]
    for s, title in SCHEMA_TITLE.items():
        ts = [t for t in spec if t["schema"] == s]
        L += [f"## `{s}` · {title} ({len(ts)} tablo)", "", "| Tablo | Açıklama | Sınıf | Versiyonlu | Alan |", "|---|---|---|---|---|"]
        for t in ts:
            L.append(f"| `{s}.{t['name']}` | {t['desc'].replace('|', '/')} | {t['cls']} | {'evet' if t['versioned'] else ''} | {len(t['fields'])} |")
        L.append("")
    return "\n".join(L)


def write_initial_migration():
    """0001 geçişini metadata'dan yazar. Yalnız ilk kurulumda; sonraki geçişler autogenerate ile."""
    import importlib, sys
    from alembic.operations import ops
    from alembic.autogenerate import render_python_code
    sys.path.insert(0, str(ROOT / "db"))
    models = importlib.import_module("models")
    importlib.reload(models)
    tables = models.metadata.sorted_tables
    up = [ops.ExecuteSQLOp(f"CREATE SCHEMA [{s}]") for s in models.SCHEMAS]
    for t in tables:
        up.append(ops.CreateTableOp.from_table(t))
        up += [ops.CreateIndexOp.from_index(ix) for ix in sorted(t.indexes, key=lambda i: i.name)]
    alter = []
    for t in tables:
        for fk in t.foreign_key_constraints:
            if fk.use_alter:
                alter.append(ops.CreateForeignKeyOp.from_constraint(fk))
    up += alter
    down = [ops.DropConstraintOp(o.constraint_name, o.source_table, type_="foreignkey",
                                 schema=o.kw.get("source_schema")) for o in alter]
    down += [ops.DropTableOp.from_table(t) for t in reversed(tables)]
    down += [ops.ExecuteSQLOp(f"DROP SCHEMA [{s}]") for s in reversed(models.SCHEMAS)]
    body = (
        '"""0001 · İlk şema: stg, core, param, planning, adm (MDD 21 ve 26; K-58, K-59, K-61)\n\n'
        'Revision ID: 0001\nRevises:\nCreate Date: 2026-10-26\n"""\n'
        "from alembic import op\nimport sqlalchemy as sa\nfrom sqlalchemy.dialects import mssql\n\n"
        'revision = "0001"\ndown_revision = None\nbranch_labels = None\ndepends_on = None\n\n\n'
        f"def upgrade():\n{render_python_code(ops.UpgradeOps(ops=up))}\n\n\n"
        f"def downgrade():\n{render_python_code(ops.DowngradeOps(ops=down))}\n"
    )
    (ROOT / "db" / "migrations" / "versions" / "0001_ilk_sema.py").write_text(body, encoding="utf-8")


def value_list(desc: str) -> list[str]:
    """Açıklamadaki değer listesi: 'A | B | C'. 'Fasonda: …' gibi ön ek, parantez içi açıklama ve '…' atılır."""
    if "|" not in desc:
        return []
    head = desc.split("|", 1)[0]
    if ":" in head:
        desc = desc.split(":", 1)[1]
    return [v for v in (re.sub(r"\s*\(.*?\)", "", v).strip(" …") for v in desc.split("|")) if v]


# Liste tanımı olan tablolar (app/api/lists): etiketleri K-88 kontrolüne girer. Yeni liste eklenince buraya da yazılır.
LIST_TABLES = {("core", "Material")}
LABEL_MAX = 40
ADDITIONAL_FIELD = re.compile(r"Additional(Text|Number)\d+$")


def field_label(f) -> str:
    """K-88: kolon etiketi ETİKET kolonundan, boşsa AÇIKLAMA'dan. Değer listesinde ':' öncesi, diğerlerinde ilk ';' öncesi.
    Ek alanların (K-59) etiketi FieldDefinition.Label'dadır; burada boş kalır."""
    desc = f["desc"].strip()
    if ADDITIONAL_FIELD.match(f["name"]):
        return ""
    if f.get("label"):
        return f["label"]
    if "|" in desc:
        head = desc.split("|", 1)[0]
        return head.split(":", 1)[0].strip() if ":" in head else ""
    return desc.split(";", 1)[0].strip()


def label_problems(spec) -> list[str]:
    """K-88: liste tablolarında her alanın (ek alanlar hariç) 1–40 karakterlik etiketi olmalı."""
    problems = []
    for t in spec:
        if (t["schema"], t["name"]) not in LIST_TABLES:
            continue
        common = [dict(name=n, desc=d) for n, _, d, _ in VERSION_COLS] if t["versioned"] else []
        for f in list(t["fields"]) + common:
            if ADDITIONAL_FIELD.match(f["name"]):
                continue
            label = field_label(f)
            if not label or len(label) > LABEL_MAX:
                problems.append(f"{t['schema']}.{t['name']}.{f['name']}: '{label}' ({len(label)} karakter)")
    return problems


def length_problems(spec) -> list[str]:
    """K-80: değer listesindeki en uzun değer ve varsayılan değer alan uzunluğuna sığmalı."""
    problems = []
    for t in spec:
        for f in t["fields"]:
            m = re.match(r"n?varchar\((\d+)\)", f["type"].lower())
            if not m:
                continue
            size = int(m.group(1))
            for v in value_list(f["desc"]) + ([f["default"].strip()] if f["default"].strip() else []):
                if len(v) > size:
                    problems.append(f"{t['schema']}.{t['name']}.{f['name']} {f['type']}: '{v}' ({len(v)} karakter)")
    return problems


def main():
    spec = build_spec()
    problems = length_problems(spec)
    if problems:
        raise SystemExit("Değer alanına sığmıyor (K-80):\n  " + "\n  ".join(problems))
    problems = label_problems(spec)
    if problems:
        raise SystemExit("Etiket eksik ya da uzun (K-88):\n  " + "\n  ".join(problems))
    (ROOT / "db" / "models.py").write_text(render_models(spec) + "\n", encoding="utf-8")
    (DOCS / "07-veritabani.md").write_text(render_map(spec) + "\n", encoding="utf-8")
    counts = {s: sum(1 for t in spec if t["schema"] == s) for s in SCHEMA_TITLE}
    print("tablolar:", counts, "toplam", len(spec))
    import sys
    if "--initial" in sys.argv:
        write_initial_migration()
        print("0001 geçişi yazıldı")


if __name__ == "__main__":
    main()
