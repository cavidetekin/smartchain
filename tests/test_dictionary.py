"""Veri sözlüğünün kurulumu (K-104, K-221): core, param, plan çıktı (K-202) ve önbellek tablolarının alanları docs/02'den, geçişle; sistem alanları
Tür "Sistem" ile (teknik kolonlar hariç); listelerin hesapladığı kolonlar API başlarken liste adıyla. System owner'ın değeri ezilmez."""
import re

import pytest
from sqlalchemy import text

from app.data.synthetic.dataset import generate as generate_data
from app.data.synthetic.load import load
from app.api.services import field_definitions
from db import dictionary, generate
from db.models import metadata

SPEC = [t for t in generate.build_spec() if t["schema"] in ("core", "param") or (t["schema"] == "planning" and t["name"] in generate.PLAN_OUTPUTS)
        or (t["schema"] == "cache" and not t["name"].endswith("CacheState"))]
VERSION_FIELDS = {n: dict(name=n, required=r, workspace=False, if_empty="", source=dictionary.SYSTEM_SOURCE) for n, _, _, r in generate.VERSION_COLS}
EXPECTED = {(t["name"], f["name"]): (t, f) for t in SPEC
            for f in [*t["fields"], *(VERSION_FIELDS[n] for n in VERSION_FIELDS if t["versioned"] and n not in {x["name"] for x in t["fields"]})]
            if f["source"] != dictionary.SYSTEM_SOURCE or not dictionary.is_technical(f["name"])}


def test_fields_match_docs():
    rows = {(r["TableName"], r["FieldName"]): r for r in dictionary.fields(metadata)}
    assert set(rows) == set(EXPECTED) and len(rows) > 400
    assert not [k for k in rows if k[1] in ("VersionFrom", "VersionTo", "BusinessKey")]
    for key, (table, field) in EXPECTED.items():
        row = rows[key]
        assert row["FieldClass"] == table["cls"], key
        assert row["FieldKind"] == ("Sistem" if field["source"] == dictionary.SYSTEM_SOURCE else "Veri"), key
        assert row["IsRequired"] == field["required"], key
        assert row["EditableInWorkspace"] == field["workspace"], key
        assert (row["IfEmpty"] or "") == field["if_empty"], key  # BOŞSA (K-138); varsayılan yok


def test_only_core_param_plan_outputs_and_cache_with_no_name_clash():
    names = [t["name"] for t in SPEC]
    assert len(names) == len(set(names))
    assert {t.schema for t in metadata.tables.values() if t.info.get("field_class")} == {"core", "param", "planning", "cache"}
    assert {t.name for t in metadata.tables.values() if t.schema == "cache" and t.info.get("field_class")} == {"ResourceCapacityDay", "MaterialPeriod"}
    assert {t.name for t in metadata.tables.values() if t.schema == "planning" and t.info.get("field_class")} == generate.PLAN_OUTPUTS   # K-202


def test_new_fields_come_in_closed(db_engine):
    """K-170, K-203: sözlüğe yeni eklenen alan "Manuel: Hayır" gelir; System owner açar. (İşlem geri alınır.)"""
    assert not any(r["ManualOverrides"] for r in dictionary.fields(metadata))
    with db_engine.connect() as c:
        try:
            c.execute(text("DELETE FROM adm.FieldDefinition WHERE TableName IN (N'ResourceGroup', N'WorkPattern', N'PlannedSupply')"))
            added = dictionary.sync(c, metadata)["added"]
            rows = c.execute(text("SELECT ManualOverrides, COUNT(*) FROM adm.FieldDefinition WHERE TableName IN (N'ResourceGroup', N'WorkPattern', N'PlannedSupply') "
                                  "GROUP BY ManualOverrides")).all()
            assert added > 20 and [tuple(r) for r in rows] == [(False, added)]
        finally:
            c.rollback()


test_new_fields_come_in_closed = pytest.mark.db(test_new_fields_come_in_closed)


def test_standard_label():
    assert dictionary.standard_label("AdditionalText3", None) == "Ek metin alanı 3"
    assert dictionary.standard_label("AdditionalNumber2", None) == "Ek sayı alanı 2"
    assert dictionary.standard_label("Name", "Malzeme adı") == "Malzeme adı"
    assert dictionary.standard_label("Status", None) == "Status"
    assert len(dictionary.standard_label("X", "a" * 300)) == dictionary.LABEL_LENGTH


UNIT = re.compile(r" \((%|gün|iş günü|dk|saat|adam-saat)\)$")


def test_standard_labels_are_short_and_turkish():
    """K-104: en çok 40 karakter, aynı tabloda tekrar yok, alan adına düşmez, parantezde yalnız birim."""
    seen = set()
    for f in dictionary.fields(metadata):
        table, field, label = f["TableName"], f["FieldName"], f["StandardLabel"]
        assert len(label) <= 40, (table, field, label)
        assert label != field, (table, field)
        assert "(" not in UNIT.sub("", label), (table, field, label)
        assert (table, label) not in seen, (table, label)
        seen.add((table, label))


def test_descriptions_come_from_docs_for_the_screen():
    """K-104: her alanda açıklama; tek satıra sığar, karar numarası ve ek alanın teknik notu yok."""
    rows = {(r["TableName"], r["FieldName"]): r["Description"] for r in dictionary.fields(metadata)}
    assert all(rows.values())
    assert max(len(v) for v in rows.values()) <= metadata.tables["adm.FieldDefinition"].c.Description.type.length
    assert not [k for k, v in rows.items() if re.search(r"K-\d", v) or "FieldDefinition" in v]
    assert rows[("ResourceGroup", "CapacityUnit")] == "Kapasite birimi (Saat, Adet, Ton…); rotadaki tüketim aynı birimde kabul edilir" and ("Resource", "CapacityUnit") not in rows  # K-180
    assert rows[("UnitOfMeasure", "Decimals")] == "Miktar ondalığı; ERP'den gelmez, Smartchain'de tutulur"
    assert rows[("Material", "AdditionalText1")] == "Ek metin alanları"
    assert rows[("Material", "ShelfLifeDays")] == "Raf ömrü; şimdilik yalnız uyarı için kullanılır"
    assert rows[("ProductionVersion", "RouteCode")] == "Rota kodu"
    assert rows[("Routing", "IsLotBasedUsage")] == "Doluysa tüketim üretilen miktardan bağımsız, lot başına sabit; pratikte hazırlık süresi"
    assert rows[("PlanningSetting", "SettingKey")] == "Parametre adı"
    assert metadata.tables["core.Material"].c.ShelfLifeDays.info["label"] == "Raf ömrü (gün)"


def test_label_and_description_are_separate():
    """K-88: ETİKET doluysa etiket odur; açıklama veritabanı yorumunda, değer listesi yerinde kalır."""
    critical = metadata.tables["core.ResourceGroup"].c.IsCritical  # kritiklik kaynak grubunda (K-180)
    assert critical.info["label"] == "Kritik" and "sonsuz kapasite" in critical.comment
    status = metadata.tables["core.SalesOrderLine"].c.Status
    assert status.info["label"] == "Sipariş durumu" and "values" not in status.info  # K-127: ham değer
    policy = metadata.tables["core.Material"].c.LotSizePolicy
    assert policy.info["label"] == "Lot politikası" and policy.info["values"] == ["Lot-for-lot", "Sabit", "Dönemsel"]
    assert metadata.tables["core.Material"].c.Name.info["label"] == "Malzeme adı"  # ETİKET boşsa AÇIKLAMA'dan


@pytest.mark.db
def test_every_field_is_in_the_dictionary(db_engine):
    """Yeni kolon eklenip geçişte sync unutulursa bu test düşer."""
    with db_engine.connect() as c:
        stored = {(r[0], r[1]) for r in c.execute(text("SELECT TableName, FieldName FROM adm.FieldDefinition WHERE FieldKind <> N'Hesaplanan'"))}
    listed = {(r["TableName"], r["FieldName"]) for r in field_definitions.list_rows()}   # listelerin hesapladığı kolonlar (K-221)
    stored -= listed
    missing = set(EXPECTED) - stored
    assert not missing, f"Sözlükte yok; geçişe db/dictionary.sync ekleyin: {sorted(missing)[:10]}"
    extra = stored - set(EXPECTED)
    assert not extra, f"Docs'ta yok: {sorted(extra)[:10]}"


@pytest.mark.db
def test_location_flags_in_the_dictionary(db_engine):
    """K-111: bayraklar etiketleriyle sözlükte; Type kalır; Name zorunlu değil."""
    with db_engine.connect() as c:
        rows = {r.FieldName: r for r in c.execute(text(
            "SELECT FieldName, StandardLabel, IsRequired, IfEmpty FROM adm.FieldDefinition WHERE TableName = N'Location'"))}
    assert rows["Type"].StandardLabel == "Lokasyon tipi" and not rows["Name"].IsRequired
    assert {n: (rows[n].StandardLabel, rows[n].IfEmpty) for n in ("IsFactory", "IsDepot", "IsSubcontractor", "IsActive")} == {  # K-138: varsayılan yok
        "IsFactory": ("Tesis", "yok"), "IsDepot": ("Depo", "yok"), "IsSubcontractor": ("Fason deposu", "yok"), "IsActive": ("Aktif", "hata (kurallardan sonra)")}


@pytest.mark.db
def test_unit_fields_in_the_dictionary(db_engine):
    """K-112: ondalığın varsayılanı yok; dönüşümün ad alanları etiketleriyle sözlükte."""
    with db_engine.connect() as c:
        decimals = c.execute(text("SELECT IfEmpty FROM adm.FieldDefinition WHERE TableName = N'UnitOfMeasure' AND FieldName = N'Decimals'")).scalar_one()
        rows = dict(c.execute(text("SELECT FieldName, StandardLabel FROM adm.FieldDefinition WHERE TableName = N'UomConversion'")).all())
        factor = c.execute(text("SELECT Description FROM adm.FieldDefinition WHERE TableName = N'UomConversion' AND FieldName = N'Factor'")).scalar_one()
    assert decimals == "bilinmiyor"  # BOŞSA (K-138)
    assert (rows["FromUomName"], rows["ToUomName"], rows["Factor"]) == ("Kaynak birim adı", "Hedef birim adı", "Çarpan")
    assert factor == "1 kaynak birim = çarpan × hedef birim"


@pytest.mark.db
def test_dictionary_holds_only_current_fields(db_engine):
    """3.1b: kalkan ya da adı değişen alanın satırı kalmaz; sözlük modelle birebir."""
    with db_engine.connect() as c:
        rows = {(r.TableName, r.FieldName) for r in c.execute(text("SELECT TableName, FieldName FROM adm.FieldDefinition WHERE FieldKind <> N'Hesaplanan'"))}
    expected = [*dictionary.fields(metadata), *field_definitions.list_rows()]
    assert rows == {(f["TableName"], f["FieldName"]) for f in expected}


@pytest.mark.db
def test_closing_changes_in_the_dictionary(db_engine):
    """K-127: ham alanlar zorunlu ve varsayılansız; teklif bayrağı; RemainingQuantity."""
    with db_engine.connect() as c:
        rows = {(r.TableName, r.FieldName): r for r in c.execute(text("SELECT TableName, FieldName, StandardLabel, IfEmpty, IsRequired FROM adm.FieldDefinition WHERE TableName IN (N'SalesOrderLine', N'WorkOrderComponent')"))}
    assert not rows[("SalesOrderLine", "Type")].IsRequired and rows[("SalesOrderLine", "Type")].IfEmpty == "bilinmiyor" and not rows[("SalesOrderLine", "Status")].IsRequired
    assert rows[("SalesOrderLine", "IsQuote")].StandardLabel == "Teklif" and rows[("SalesOrderLine", "IsQuote")].IfEmpty == "yok"
    assert ("WorkOrderComponent", "RemainingQuantity") in rows and ("WorkOrderComponent", "RemainingQty") not in rows


@pytest.mark.db
def test_material_reference_and_capacity_unit_in_the_dictionary(db_engine):
    """K-126: yeni tablo etiketleriyle; K-117, K-180: kapasite birimi kaynak grubunda, varsayılansız ve zorunlu."""
    with db_engine.connect() as c:
        rows = {(r.TableName, r.FieldName): r for r in c.execute(text("SELECT TableName, FieldName, StandardLabel, IfEmpty, IsRequired FROM adm.FieldDefinition WHERE TableName IN (N'MaterialReference', N'Resource', N'ResourceGroup')"))}
    assert rows[("MaterialReference", "MaterialId")].StandardLabel == "Benzetilen ürün" and rows[("MaterialReference", "ReferenceMaterialId")].IsRequired
    assert rows[("MaterialReference", "TimeFactor")].StandardLabel == "Süre çarpanı" and rows[("MaterialReference", "TimeFactor")].IfEmpty == "yok"
    assert rows[("MaterialReference", "ReferenceProductionVersionId")].StandardLabel == "Referans ürünün versiyonu" and not rows[("MaterialReference", "ReferenceProductionVersionId")].IsRequired
    assert rows[("ResourceGroup", "CapacityUnit")].IsRequired and rows[("ResourceGroup", "CapacityUnit")].IfEmpty == "hata (kurallardan sonra)"
    assert ("Resource", "CapacityUnit") not in rows


@pytest.mark.db
def test_purchase_and_confirmation_in_the_dictionary(db_engine):
    """K-125: eski ve kalkan alanlar yok; tip zorunlu kalır; bayraklar varsayılansız."""
    with db_engine.connect() as c:
        rows = {(r.TableName, r.FieldName): r for r in c.execute(text("SELECT TableName, FieldName, StandardLabel, IfEmpty, IsRequired FROM adm.FieldDefinition WHERE TableName IN (N'PurchaseOrderLine', N'ProductionConfirmation')"))}
    assert not {("PurchaseOrderLine", "OrderNo"), ("PurchaseOrderLine", "OpenQty")} & set(rows)
    assert not {("ProductionConfirmation", n) for n in ("OpNo", "SeqNo", "ResourceId", "ActualConsumption", "ConfirmedQty", "StartAt", "EndAt")} & set(rows)
    assert not rows[("PurchaseOrderLine", "OrderType")].IsRequired and not rows[("PurchaseOrderLine", "Status")].IsRequired and rows[("PurchaseOrderLine", "PurchaseOrderNo")].StandardLabel == "Sipariş no"
    assert rows[("PurchaseOrderLine", "IsPurchaseRequest")].StandardLabel == "Satın alma talebi" and rows[("PurchaseOrderLine", "IsPurchaseRequest")].IfEmpty == "yok"
    assert ("PurchaseOrderLine", "SalesOrderLineId") not in rows and rows[("PurchaseOrderLine", "SalesOrderLineNo")].StandardLabel == "Bağlı sipariş satırı" and rows[("PurchaseOrderLine", "ReceivedQuantity")].StandardLabel == "Teslim alınan miktar"
    assert rows[("ProductionConfirmation", "ConfirmationNo")].StandardLabel == "Teyit no" and rows[("ProductionConfirmation", "ConfirmationNo")].IsRequired
    assert rows[("ProductionConfirmation", "MaterialId")].StandardLabel == "Üretilen malzeme" and rows[("ProductionConfirmation", "ConfirmedQuantity")].IsRequired and rows[("ProductionConfirmation", "StartDate")].StandardLabel == "Başlangıç"


@pytest.mark.db
def test_work_orders_in_the_dictionary(db_engine):
    """K-124: eski adlar yok; tipin varsayılanı ve zorunluluğu kalktı; operasyonda kaynak alanı yok, kaynak grubu zorunlu (K-180)."""
    with db_engine.connect() as c:
        rows = {(r.TableName, r.FieldName): r for r in c.execute(text("SELECT TableName, FieldName, StandardLabel, IfEmpty, IsRequired FROM adm.FieldDefinition WHERE TableName LIKE N'WorkOrder%'"))}
    assert not {("WorkOrder", n) for n in ("OrderNo", "OrderType", "OrderQty", "OpenQty")} & set(rows)
    assert not {("WorkOrderComponent", "RequiredQty"), ("WorkOrderComponent", "IssuedQty"), ("WorkOrderOperation", "OpNo"), ("WorkOrderOperation", "SeqNo")} & set(rows)
    kind = rows[("WorkOrder", "ProductionOrderType")]
    assert kind.StandardLabel == "Üretim siparişi tipi" and kind.IfEmpty == "bilinmiyor" and not kind.IsRequired and not rows[("WorkOrder", "Status")].IsRequired
    assert rows[("WorkOrder", "ProductionVersionId")].StandardLabel == "Üretim versiyonu" and rows[("WorkOrder", "IsFixed")].StandardLabel == "Sabit" and rows[("WorkOrder", "IsFixed")].IfEmpty == "yok"
    assert rows[("WorkOrderComponent", "UnitUsage")].StandardLabel == "Birim kullanım" and rows[("WorkOrderComponent", "IssuedQuantity")].IfEmpty == "yok" and rows[("WorkOrderComponent", "ScrapRatio")].IfEmpty == "yok"
    assert ("WorkOrderOperation", "ResourceId") not in rows and rows[("WorkOrderOperation", "ResourceGroupId")].IsRequired and rows[("WorkOrderOperation", "ResourceRole")].IfEmpty == "hata (kurallardan sonra)" and rows[("WorkOrderOperation", "IsCompleted")].StandardLabel == "Tamamlandı"
    assert rows[("WorkOrderOperation", "SequenceNo")].StandardLabel == "Sıra no"


@pytest.mark.db
def test_stock_in_the_dictionary(db_engine):
    """K-123: durumun varsayılanı ve zorunluluğu kalktı; yeni alanlar etiketleriyle."""
    with db_engine.connect() as c:
        rows = {r.FieldName: r for r in c.execute(text("SELECT FieldName, StandardLabel, IfEmpty, IsRequired FROM adm.FieldDefinition WHERE TableName = N'Stock'"))}
    assert "StockStatus" not in rows and rows["Status"].StandardLabel == "Stok durumu" and rows["Status"].IfEmpty == "bilinmiyor" and not rows["Status"].IsRequired
    assert {n: rows[n].StandardLabel for n in ("CustomerCode", "ProjectCode", "ExpectedAcceptanceDate", "Uom", "IsAvailable", "IsInQuality", "IsBlocked", "IsActive", "IsCustomAllocated")} == {
        "CustomerCode": "Bağlı müşteri", "ProjectCode": "Bağlı proje", "ExpectedAcceptanceDate": "Beklenen kabul tarihi", "Uom": "Birim",
        "IsAvailable": "Kullanılabilir", "IsInQuality": "Kalitede", "IsBlocked": "Bloke", "IsActive": "Aktif", "IsCustomAllocated": "Özel alokasyon"}
    assert [rows[n].IfEmpty for n in ("IsAvailable", "IsInQuality", "IsBlocked", "IsActive", "IsCustomAllocated")] == ["yok", "yok", "yok", "hata (kurallardan sonra)", None]
    # K-198: eski ad yok; seviye, anahtar ve ERP'den geldiği gibi sipariş alanları sözlükte
    assert "IsCustomTracked" not in rows and {n: rows[n].StandardLabel for n in ("AllocationLevel", "AllocationKey", "SalesOrderNo", "SalesOrderLineNo", "SalesOrderLineItemNo")} == {
        "AllocationLevel": "Alokasyon seviyesi", "AllocationKey": "Alokasyon anahtarı", "SalesOrderNo": "Bağlı sipariş no", "SalesOrderLineNo": "Bağlı sipariş satırı",
        "SalesOrderLineItemNo": "Bağlı sipariş alt satırı"}
    assert not {"ProjectId", "CustomerId", "SalesOrderLineId"} & set(rows)  # iç bağlar sistem alanı: sözlükte yok


@pytest.mark.db
def test_forecast_in_the_dictionary(db_engine):
    """K-122: yeni alanlar etiketleriyle; bayrak ve teslim noktasının varsayılanı yok."""
    with db_engine.connect() as c:
        rows = {r.FieldName: r for r in c.execute(text("SELECT FieldName, StandardLabel, IfEmpty FROM adm.FieldDefinition WHERE TableName = N'Forecast'"))}
    assert {n: rows[n].StandardLabel for n in ("Uom", "Type", "DeliveryPoint", "IsActive")} == {"Uom": "Birim", "Type": "Tahmin tipi", "DeliveryPoint": "Teslim noktası", "IsActive": "Aktif"}
    assert rows["DeliveryPoint"].IfEmpty == "hata (kurallardan sonra)" and rows["IsActive"].IfEmpty == "hata (kurallardan sonra)"


@pytest.mark.db
def test_sales_order_in_the_dictionary(db_engine):
    """K-120: yeni ve adı değişen alanlar sözlükte."""
    with db_engine.connect() as c:
        rows = {(r.TableName, r.FieldName): r for r in c.execute(text("SELECT TableName, FieldName, StandardLabel, IfEmpty, IsRequired FROM adm.FieldDefinition WHERE FieldName IN (N'OpenQty', N'OpenQuantity', N'OrderedQuantity', N'Uom', N'IsOnHold')"))}
    assert ("SalesOrderLine", "OpenQty") not in rows
    assert rows[("SalesOrderLine", "OpenQuantity")].IsRequired and rows[("SalesOrderLine", "OpenQuantity")].StandardLabel == "Açık miktar"
    assert rows[("SalesOrderLine", "Uom")].StandardLabel == "Sipariş birimi" and rows[("SalesOrderLine", "IsOnHold")].IfEmpty == "yok"


@pytest.mark.db
def test_customer_and_project_in_the_dictionary(db_engine):
    """K-119: yeni ve adı değişen alanlar sözlükte; eski adlar yok; IsActive varsayılansız. K-198: proje grubu, takip kuralı ve müşterinin özel takibi yok."""
    with db_engine.connect() as c:
        rows = {(r.TableName, r.FieldName): r for r in c.execute(text("SELECT TableName, FieldName, StandardLabel, IfEmpty FROM adm.FieldDefinition WHERE TableName IN (N'Customer', N'ProjectGroup', N'Project', N'BorrowPayback')"))}
    assert not {("ProjectGroup", "IsolationRule"), ("Project", "IsolationRule"), ("Project", "IsClosed")} & set(rows)
    assert not [k for k in rows if k[0] == "ProjectGroup" or k[1] in ("TrackingRule", "ProjectGroupId", "IsCustomTracked")]
    assert rows[("Project", "IsActive")].IfEmpty == "hata (kurallardan sonra)" and rows[("BorrowPayback", "LendingProjectId")].StandardLabel == "Ödünç veren proje"


@pytest.mark.db
def test_supplier_fields_in_the_dictionary(db_engine):
    """K-118: yeni ve adı değişen alanlar sözlükte; eski adlar yok; süre zorunlu değil."""
    with db_engine.connect() as c:
        rows = {(r.TableName, r.FieldName): r for r in c.execute(text("SELECT TableName, FieldName, StandardLabel, IfEmpty, IsRequired FROM adm.FieldDefinition WHERE TableName IN (N'Supplier', N'MaterialSupplier')"))}
    assert not {f for _, f in rows} & {"LeadTimeDays", "QuotaPct", "MinOrderQty", "OrderMultiple", "MaxOrderQty"}
    assert rows[("MaterialSupplier", "QuotaRatio")].StandardLabel == "Kota oranı" and rows[("MaterialSupplier", "OrderLotSize")].StandardLabel == "Sipariş katı"
    assert not rows[("MaterialSupplier", "FixedLeadTimeDays")].IsRequired and rows[("MaterialSupplier", "LocationId")].IsRequired
    assert rows[("MaterialSupplier", "IsActive")].IfEmpty == "hata (kurallardan sonra)" and rows[("Supplier", "IsActive")].IfEmpty == "hata (kurallardan sonra)"
    assert rows[("Supplier", "Country")].StandardLabel == "Ülke" and rows[("Supplier", "City")].StandardLabel == "Şehir"


@pytest.mark.db
def test_resource_side_in_the_dictionary(db_engine):
    """K-117, K-180: kalkan tablolar ve alanlar sözlükte yok; tip, kritik ve fasoncu kaynak grubunda; grup eşleşmesi; geçici kapasite alanı zorunlu değil."""
    with db_engine.connect() as c:
        rows = {(r.TableName, r.FieldName): r for r in c.execute(text("SELECT TableName, FieldName, StandardLabel, IfEmpty, IsRequired FROM adm.FieldDefinition"))}
    assert not {t for t, _ in rows} & {"Worker", "CompetenceGroup", "WorkerCompetence", "WorkerAbsence", "ResourceGroupAssignment", "Shift", "ShiftPlan"}
    gone = ("ResourceRole", "ResourceGroupId", "IsConstrained", "SupplierId", "IsCritical", "CapacityUnit", "SubcontractorId", "IsEmployee", "IsMachine", "CapacitySource", "Quantity")
    assert not {("Resource", f) for f in gone} & set(rows)
    assert not {("ResourceGroup", "IsCompetenceGroup"), ("ResourceGroup", "IsResourceGroup"), ("Routing", "ResourceId"), ("AllocationRule", "ResourceId"), ("CapacityLoad", "ResourceId")} & set(rows)
    assert rows[("ResourceGroup", "IsCritical")].StandardLabel == "Kritik" and rows[("ResourceGroup", "IsCritical")].IfEmpty == "hata (kurallardan sonra)"
    assert rows[("ResourceGroup", "SubcontractorId")].StandardLabel == "Fasoncu" and rows[("ResourceGroup", "IsEmployee")].StandardLabel == "İşçi"
    assert rows[("ResourceGroup", "Type")].StandardLabel == "Grup tipi" and rows[("Resource", "ResourceType")].StandardLabel == "Kaynak tipi"
    assert not {("Resource", "DailyCapacity"), ("Resource", "CalendarId")} & set(rows) and not rows[("Resource", "ResourceType")].IsRequired  # kapasite alanları kalktı (K-185)
    assert rows[("ResourceGroupMember", "ResourceGroupId")].IsRequired and rows[("ResourceGroupMember", "ResourceGroupId")].StandardLabel == "Kaynak grubu"
    assert ("ResourceGroupMember", "AdditionalText3") in rows and ("ResourceGroupMember", "ValidFrom") not in rows
    assert rows[("EmployeeAbsence", "HoursPerDay")].StandardLabel == "Günlük saat"


@pytest.mark.db
def test_routing_fields_in_the_dictionary(db_engine):
    """K-116: yeni ve adı değişen alanlar sözlükte; işçilik alanları yok; kaynak zorunlu değil."""
    with db_engine.connect() as c:
        rows = {r.FieldName: r for r in c.execute(text("SELECT FieldName, StandardLabel, IfEmpty, IsRequired FROM adm.FieldDefinition WHERE TableName = N'Routing'"))}
    assert not {"OpNo", "SeqNo", "TransferLotQty", "LaborType", "LaborRefId", "LaborBasis", "CrewSize", "LaborTime"} & set(rows)
    assert {n: rows[n].StandardLabel for n in ("OperationNo", "SequenceNo", "TransferQuantity", "ResourceGroupId", "IsActive", "IsLotBasedUsage", "ProductionLocation", "WaitingTimeHours", "TransferTimeHours")} == {
        "OperationNo": "Operasyon no", "SequenceNo": "Sıra no", "TransferQuantity": "Transfer miktarı", "ResourceGroupId": "Kaynak grubu", "IsActive": "Aktif",
        "IsLotBasedUsage": "Lot bazlı kullanım", "ProductionLocation": "Üretim yeri", "WaitingTimeHours": "Bekleme süresi (saat)", "TransferTimeHours": "Taşıma süresi (saat)"}
    assert "ResourceId" not in rows and rows["ResourceGroupId"].IsRequired and rows["LocationId"].IsRequired and rows["IsActive"].IfEmpty == "hata (kurallardan sonra)"
    assert (rows["ResourceRole"].IfEmpty, rows["ResourceNumber"].IfEmpty) == ("hata (kurallardan sonra)", "hata (kurallardan sonra)")  # K-138


@pytest.mark.db
def test_bom_fields_in_the_dictionary(db_engine):
    """K-115: yeni ve adı değişen alanlar sözlükte; eski bağ yok."""
    with db_engine.connect() as c:
        rows = {r.FieldName: r for r in c.execute(text("SELECT FieldName, StandardLabel, IfEmpty, IsRequired FROM adm.FieldDefinition WHERE TableName = N'BOM'"))}
    assert not {"ProductionVersionId", "OpNo", "ScrapPct", "IsFixedQuantity"} & set(rows)
    assert {n: rows[n].StandardLabel for n in ("OperationNo", "SequenceNo", "ScrapRatio", "IsLotBasedUsage", "ComponentUom", "Code")} == {
        "OperationNo": "Operasyon no", "SequenceNo": "Sıra no", "ScrapRatio": "Fire oranı", "IsLotBasedUsage": "Lot bazlı kullanım",
        "ComponentUom": "Bileşen birimi", "Code": "Ürün ağacı kodu"}
    assert rows["Code"].IsRequired and rows["LocationId"].IsRequired and rows["MaterialId"].IsRequired


@pytest.mark.db
def test_production_version_fields_in_the_dictionary(db_engine):
    """K-114: yeni alanlar etiketleriyle sözlükte; IsDefault yok."""
    with db_engine.connect() as c:
        rows = {r.FieldName: r for r in c.execute(text("SELECT FieldName, StandardLabel, IfEmpty, IsRequired FROM adm.FieldDefinition WHERE TableName = N'ProductionVersion'"))}
        critical = c.execute(text("SELECT StandardLabel, IfEmpty FROM adm.FieldDefinition WHERE TableName = N'Material' AND FieldName = N'IsCritical'")).one()
    assert "IsDefault" not in rows and tuple(critical) == ("Kritik malzeme", "yok")
    assert {n: rows[n].StandardLabel for n in ("Name", "Type", "IsActive", "Priority", "BOMCode")} == {
        "Name": "Versiyon adı", "Type": "Versiyon tipi", "IsActive": "Aktif", "Priority": "Öncelik", "BOMCode": "Ürün ağacı kodu"}
    assert rows["BOMCode"].IsRequired and rows["LocationId"].IsRequired and rows["IsActive"].IfEmpty == "hata (kurallardan sonra)"
    assert not [k for k in EXPECTED if k[0] == "ParameterSet"]  # parametre seti kalktı (K-175)


@pytest.mark.db
def test_material_fields_in_the_dictionary(db_engine):
    """K-113: yeni ve adı değişen alanlar sözlükte; kalkanlar yok; yeni bayrakların varsayılanı yok."""
    with db_engine.connect() as c:
        rows = {r.FieldName: r for r in c.execute(text("SELECT FieldName, StandardLabel, IfEmpty FROM adm.FieldDefinition WHERE TableName = N'Material'"))}
    assert not {"DefaultProcurement", "AssemblyScrapPct", "IsProjectTracked", "ProductionLeadTimeDays", "Ownership"} & set(rows)
    assert (rows["DefaultSupplyType"].StandardLabel, rows["ScrapRatio"].StandardLabel, rows["IsCustomAllocated"].StandardLabel) == ("Tedarik türü", "Fire oranı", "Özel alokasyon") and "IsCustomTracked" not in rows
    assert [rows[n].IfEmpty for n in ("IsActive", "IsSubcontractable", "IsCustomerSupplied", "IsNonStockable")] == ["hata (kurallardan sonra)", "yok", "yok", "yok"]
    assert rows["IsNonStockable"].StandardLabel == "Stok tutulamaz"
    assert rows["QtyPerPallet"].StandardLabel == "Palet içi miktar" and rows["StockCoverageDays"].StandardLabel == "Stok gün kapsamı"


@pytest.mark.db
def test_sync_is_idempotent_and_keeps_owner_values(db_engine):
    with db_engine.connect() as conn:
        trans = conn.begin()
        try:
            assert dictionary.sync(conn, metadata) == {"added": 0, "updated": 0}
            conn.execute(text("UPDATE adm.FieldDefinition SET IsRequired = 1, Label = N'Özel', StandardLabel = N'eski', Description = N'eski' "
                              "WHERE TableName = N'Material' AND FieldName = N'Name'"))
            conn.execute(text("DELETE FROM adm.FieldDefinition WHERE TableName = N'Material' AND FieldName = N'MinLot'"))
            assert dictionary.sync(conn, metadata) == {"added": 1, "updated": 1}
            row = conn.execute(text("SELECT IsRequired, Label, StandardLabel, Description FROM adm.FieldDefinition "
                                    "WHERE TableName = N'Material' AND FieldName = N'Name'")).one()
            assert tuple(row) == (True, "Özel", "Malzeme adı", "Malzeme adı")
            assert conn.execute(text("SELECT COUNT(*) FROM adm.FieldDefinition WHERE TableName = N'Material' "
                                     "AND FieldName = N'MinLot'")).scalar_one() == 1
        finally:
            trans.rollback()


@pytest.mark.db
@pytest.mark.slow
def test_synthetic_load_writes_label_only_when_empty(db_engine):
    where = "WHERE TableName = N'Material' AND FieldName = N'AdditionalText1'"
    def label():
        with db_engine.connect() as c:
            return c.execute(text(f"SELECT Label FROM adm.FieldDefinition {where}")).scalar_one()
    data = generate_data()
    try:
        with db_engine.begin() as c:
            c.execute(text(f"UPDATE adm.FieldDefinition SET Label = NULL {where}"))
        load(db_engine, data, plans=False)   # etiket plan fikstürüne bağlı değil; fikstürü sonraki yükleme kurar (K-217)
        assert label() == "Malzeme sınıfı"
        with db_engine.begin() as c:
            c.execute(text(f"UPDATE adm.FieldDefinition SET Label = N'pytest Özel' {where}"))
        load(db_engine, data)
        assert label() == "pytest Özel"
    finally:
        with db_engine.begin() as c:
            c.execute(text(f"UPDATE adm.FieldDefinition SET Label = N'Malzeme sınıfı' {where}"))
