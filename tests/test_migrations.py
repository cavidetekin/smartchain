"""Son geçişin ileri – geri – ileri denemesi (K-186): boş bir deneme veritabanında (`Smartchain_migration_test`; adı `_test` ile biter, K-103)
bütün geçişler uygulanır, son geçiş geri alınır ve yeniden uygulanır; sonunda şema modellerle aynıdır (`alembic check`). Veritabanı test sonunda
düşürülür. Ortak test veritabanına (`Smartchain_test`) dokunmaz: orada geri alış sentetik veriyi silerdi.

Geçişi her zaman "son geçiş" olarak bulur: yeni geçiş eklendiğinde aynı test onu dener.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy.engine import make_url

import testdb

pytestmark = [pytest.mark.db, pytest.mark.slow]   # modül ölçekli hazırlık yavaş (K-217)

ROOT = Path(__file__).resolve().parents[1]
NAME = testdb.worker_db("Smartchain_migration_test")   # paralel koşuda işçinin kendi deneme veritabanı (K-217)


def _alembic(url: str, *args: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "SMARTCHAIN_DB_URL": url, "PYTHONIOENCODING": "utf-8"}
    return subprocess.run([sys.executable, "-m", "alembic", "-c", "db/alembic.ini", *args], cwd=ROOT, env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=900)


SNAPSHOT = f"{NAME[:-len(testdb.SUFFIX)]}_snap{testdb.SUFFIX}"   # anlık görüntünün adı da _test ile biter
BASE = "0076"   # testlerin en erken başlangıcı (0077 testi); deneme veritabanı bir kez buraya kadar kurulur (K-217)


def _master(url: str):
    return sa.create_engine(make_url(url).set(database="master"), isolation_level="AUTOCOMMIT")


def _drop(url: str) -> None:
    assert testdb.is_test_name(NAME) and testdb.is_test_name(SNAPSHOT)
    master = _master(url)
    try:
        with master.connect() as conn:
            if conn.execute(sa.text("SELECT DB_ID(:n)"), {"n": SNAPSHOT}).scalar() is not None:
                conn.execute(sa.text(f"DROP DATABASE [{SNAPSHOT}]"))       # anlık görüntü varken veritabanı düşürülemez
            if conn.execute(sa.text("SELECT DB_ID(:n)"), {"n": NAME}).scalar() is not None:
                conn.execute(sa.text(f"ALTER DATABASE [{NAME}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE"))
                conn.execute(sa.text(f"DROP DATABASE [{NAME}]"))
    finally:
        master.dispose()


@pytest.fixture(scope="module")
def template(db_engine):
    """Deneme veritabanı modülde bir kez boştan BASE'e kadar kurulur ve anlık görüntüsü alınır (K-217): her test görüntüye döner (birkaç saniye),
    kendi başlangıcına oradan ileri gider. Eskiden her test boş veritabanını baştan kuruyordu (test başına ~35 sn). Modül sonunda ikisi de düşürülür
    (önceki koşudan kaldıysa baştan açılır)."""
    url = make_url(os.environ["SMARTCHAIN_DB_URL"]).set(database=NAME).render_as_string(hide_password=False)
    _drop(url)
    assert testdb.ensure_database(url, timeout=30)
    up = _alembic(url, "upgrade", BASE)
    assert up.returncode == 0, up.stdout + up.stderr
    master = _master(url)
    try:
        with master.connect() as conn:
            data = conn.execute(sa.text("SELECT name FROM sys.master_files WHERE database_id = DB_ID(:n) AND type = 0"), {"n": NAME}).scalar_one()
            folder = conn.execute(sa.text("SELECT CAST(SERVERPROPERTY('InstanceDefaultDataPath') AS nvarchar(400))")).scalar_one()
            conn.execute(sa.text(f"CREATE DATABASE [{SNAPSHOT}] ON (NAME = [{data}], FILENAME = N'{folder}{SNAPSHOT}.ss') AS SNAPSHOT OF [{NAME}]"))
    finally:
        master.dispose()
    try:
        yield url
    finally:
        _drop(url)


@pytest.fixture
def scratch(template):
    """Temiz deneme veritabanı, BASE geçişinde: anlık görüntüye döndürülür (önceki testin verisi ve geçişleri gider)."""
    master = _master(template)
    try:
        with master.connect() as conn:
            conn.execute(sa.text(f"ALTER DATABASE [{NAME}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE"))
            conn.execute(sa.text(f"RESTORE DATABASE [{NAME}] FROM DATABASE_SNAPSHOT = N'{SNAPSHOT}'"))
            conn.execute(sa.text(f"ALTER DATABASE [{NAME}] SET MULTI_USER"))
    finally:
        master.dispose()
    assert _version(template) == BASE
    yield template


def _tables(url: str) -> set[str]:
    engine = sa.create_engine(url)
    try:
        with engine.connect() as c:
            return {f"{s}.{t}" for s, t in c.execute(sa.text("SELECT TABLE_SCHEMA, TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_TYPE = 'BASE TABLE'"))}
    finally:
        engine.dispose()


def _version(url: str) -> str:
    engine = sa.create_engine(url)
    try:
        with engine.connect() as c:
            return c.execute(sa.text("SELECT version_num FROM dbo.alembic_version")).scalar_one()
    finally:
        engine.dispose()


def test_latest_migration_goes_forward_back_and_forward(scratch):
    script = ScriptDirectory.from_config(Config(str(ROOT / "db" / "alembic.ini")))
    head = script.get_current_head()
    previous = script.get_revision(head).down_revision
    assert head and isinstance(previous, str)

    up = _alembic(scratch, "upgrade", "head")
    assert up.returncode == 0, up.stdout + up.stderr
    assert _version(scratch) == head
    after_first = _tables(scratch)

    down = _alembic(scratch, "downgrade", previous)
    assert down.returncode == 0, down.stdout + down.stderr
    assert _version(scratch) == previous
    before = _tables(scratch)
    if head == "0067":   # K-185: yeni giriş tabloları geri alınınca kalkar, kalkan tablolar geri gelir
        assert {"param.WorkPattern", "param.OvertimeLimit", "param.FactoryCalendar"} <= after_first - before
        assert {"core.Calendar", "core.CalendarDay", "core.ResourceCapacityProfile", "core.ResourceDowntime", "param.ResourcePeriodLimit"} <= before - after_first

    again = _alembic(scratch, "upgrade", "head")
    assert again.returncode == 0, again.stdout + again.stderr
    assert _version(scratch) == head and _tables(scratch) == after_first

    check = _alembic(scratch, "check")   # şema modellerle aynı: yeni geçiş gerekmiyor
    assert check.returncode == 0, check.stdout + check.stderr


def test_0084_closes_manual_flags_but_keeps_used_and_deliberate_ones(scratch):
    """K-203 (geçiş 0084): 0052'den sonra "Evet" ile eklenen alanlar kapanır. Manuel değeri olan alan ve System owner'ın son olarak açtığı alan açık kalır;
    listede olmayan alana dokunulmaz. Geri alış listedeki alanları yeniden açar."""
    assert _alembic(scratch, "upgrade", "0083").returncode == 0
    engine = sa.create_engine(scratch)
    flag = "SELECT TableName + N'.' + FieldName, ManualOverrides FROM adm.FieldDefinition WHERE TableName + N'.' + FieldName IN :keys"
    keys = ("ResourceGroup.IsCritical", "ResourceGroup.IsMachine", "ResourceGroup.CapacityUnit", "ResourceGroupMember.AdditionalText1",
            "WorkPattern.DayMon", "Material.MaterialGroup")
    try:
        with engine.begin() as c:
            c.execute(sa.text("ALTER TABLE adm.ManualValue NOCHECK CONSTRAINT ALL"))    # deneme veritabanı: kullanıcı satırı kurulmaz
            c.execute(sa.text("UPDATE adm.FieldDefinition SET ManualOverrides = 1 WHERE TableName + N'.' + FieldName IN :keys").bindparams(
                sa.bindparam("keys", expanding=True)), {"keys": list(keys)})      # eski kurulumdaki hâl: yeni alanlar "Evet" eklenmişti
            c.execute(sa.text("INSERT INTO adm.ManualValue (TableName, RecordKey, FieldName, Value, UnderlyingSource, IsBaseChanged, CreatedBy, CreatedAt, UpdatedBy, UpdatedAt) "
                              "VALUES (N'ResourceGroup', N'1', N'IsCritical', N'1', N'ERP', 0, 1, SYSUTCDATETIME(), 1, SYSUTCDATETIME())"))
            for at, new in (("2026-11-01", "false"), ("2026-11-02", "true")):          # kapatıp yeniden açtı: bilerek açık
                c.execute(sa.text("INSERT INTO adm.AuditLog ([At], Action, ObjectType, ObjectKey, NewValue) VALUES (:at, N'Manuel değişikliği', N'FieldDefinition', "
                                  "N'ResourceGroup.CapacityUnit', :v)"), {"at": at, "v": '{"ManualOverrides": ' + new + "}"})
        up = _alembic(scratch, "upgrade", "0084")
        assert up.returncode == 0, up.stdout + up.stderr
        q = sa.text(flag).bindparams(sa.bindparam("keys", expanding=True))
        with engine.connect() as c:
            got = dict(c.execute(q, {"keys": list(keys)}).all())
            assert got == {"ResourceGroup.IsCritical": True, "ResourceGroup.CapacityUnit": True,              # manuel değeri var · bilerek açılmış
                           "ResourceGroup.IsMachine": False, "ResourceGroupMember.AdditionalText1": False, "WorkPattern.DayMon": False,
                           "Material.MaterialGroup": True}                                                     # listede değil: dokunulmadı
            assert c.execute(sa.text("SELECT COUNT(*) FROM adm.ManualValue")).scalar() == 1                    # değer silinmedi
        down = _alembic(scratch, "downgrade", "0083")
        assert down.returncode == 0, down.stdout + down.stderr
        with engine.connect() as c:
            assert dict(c.execute(q, {"keys": list(keys)}).all())["ResourceGroup.IsMachine"] is True
    finally:
        engine.dispose()


def test_0082_renames_the_saved_pegging_criterion(scratch):
    """K-202 (geçiş 0082): "Satın alma önerisi" ölçütü "Satın alma planı" oldu; senaryoların kayıtlı Arz sırası çevrilir (sıra ve yön korunur),
    geri alışta eski ada döner. Çevrilmeseydi eski ad tanımda bulunmadığı için atılır, kullanıcının sırası bozulurdu."""
    assert _alembic(scratch, "upgrade", "0081").returncode == 0
    engine = sa.create_engine(scratch)
    rows = "SELECT Side, Seq, Criterion, Direction FROM param.PeggingCriterion ORDER BY Side, Seq"
    try:
        with engine.begin() as c:
            sid = c.execute(sa.text("SELECT Id FROM param.ScenarioDefinition WHERE IsBase = 1")).scalar_one()
            for side, seq, name, direction in (("Arz", 1, "Satın alma önerisi", None), ("Arz", 2, "Dönem", "Azalan"), ("Arz", 3, "Stok", None),
                                               ("İhtiyaç", 1, "Tahmin", None)):
                c.execute(sa.text("INSERT INTO param.PeggingCriterion (ScenarioDefinitionId, Side, Seq, Criterion, Direction) VALUES (:s, :side, :seq, :n, :d)"),
                          {"s": sid, "side": side, "seq": seq, "n": name, "d": direction})
        up = _alembic(scratch, "upgrade", "0082")
        assert up.returncode == 0, up.stdout + up.stderr
        with engine.connect() as c:
            assert [tuple(r) for r in c.execute(sa.text(rows))] == [("Arz", 1, "Satın alma planı", None), ("Arz", 2, "Dönem", "Azalan"), ("Arz", 3, "Stok", None),
                                                                     ("İhtiyaç", 1, "Tahmin", None)]
            labels = dict(c.execute(sa.text("SELECT FieldName, StandardLabel FROM adm.FieldDefinition WHERE TableName = N'WorkOrder' AND FieldName IN (N'ProductionOrderType', N'Status')")).all())
            assert labels == {"ProductionOrderType": "Üretim siparişi tipi", "Status": "Üretim siparişi durumu"}          # görünen adlar sözlükte de yenilendi
        down = _alembic(scratch, "downgrade", "0081")
        assert down.returncode == 0, down.stdout + down.stderr
        with engine.connect() as c:
            assert [r[2] for r in c.execute(sa.text(rows))][0] == "Satın alma önerisi"
    finally:
        engine.dispose()


def test_0088_renames_supply_side_and_short_movement_types(scratch):
    """K-212 (geçiş 0088): kayıtlı pegging sıralarında liste "Arz" → "Tedarik", ölçüt "Arz tarihi" → "Tedarik tarihi", İhtiyaç sırasındaki üretim
    türleri kısa adla; plan çıktılarında tür yalnız ana hareketi "Üretim ihtiyacı" olan satırda kısalır (Üretim'in "Üretim planı"na dokunulmaz);
    Pegging'in etiketleri sözlükte yenilenir; geri alışta hepsi eski hâline döner."""
    assert _alembic(scratch, "upgrade", "0087").returncode == 0
    engine = sa.create_engine(scratch)
    crit = "SELECT Side, Seq, Criterion FROM param.PeggingCriterion ORDER BY Side, Seq"
    moves = "SELECT MainMovement, MovementType FROM planning.MaterialTransaction ORDER BY Id"
    peg = "SELECT SupplyMovementType, DemandMovementType FROM planning.Pegging"
    try:
        with engine.begin() as c:
            sid = c.execute(sa.text("SELECT Id FROM param.ScenarioDefinition WHERE IsBase = 1")).scalar_one()
            for side, seq, name in (("Arz", 1, "Arz tarihi"), ("Arz", 2, "Üretim planı"), ("İhtiyaç", 1, "Üretim planı ihtiyacı"), ("İhtiyaç", 2, "Üretim siparişi ihtiyacı")):
                c.execute(sa.text("INSERT INTO param.PeggingCriterion (ScenarioDefinitionId, Side, Seq, Criterion) VALUES (:s, :side, :seq, :n)"),
                          {"s": sid, "side": side, "seq": seq, "n": name})
            for table in ("planning.MaterialTransaction", "planning.Pegging"):
                c.execute(sa.text(f"ALTER TABLE {table} NOCHECK CONSTRAINT ALL"))   # deneme veritabanı: plan hesabı ve malzeme kurulmaz
            ids = []
            for main, kind, direction in (("Üretim", "Üretim planı", "+"), ("Üretim ihtiyacı", "Üretim planı ihtiyacı", "-"), ("Üretim ihtiyacı", "Üretim siparişi ihtiyacı", "-")):
                ids.append(c.execute(sa.text("INSERT INTO planning.MaterialTransaction (PlanRunId, MaterialId, LocationId, Direction, MainMovement, MovementType, Quantity, "
                                             "PeriodStart, PeriodEnd, UpdatedAt) OUTPUT inserted.Id VALUES (1, 1, 1, :d, :m, :t, 1, '2026-11-30', '2026-12-06', SYSUTCDATETIME())"),
                                     {"d": direction, "m": main, "t": kind}).scalar_one())
            c.execute(sa.text("INSERT INTO planning.Pegging (PlanRunId, MaterialId, LocationId, Quantity, SupplyTransactionId, DemandTransactionId, SupplyMainMovement, "
                              "SupplyMovementType, DemandMainMovement, DemandMovementType, UpdatedAt) VALUES (1, 1, 1, 1, :a, :b, N'Üretim', N'Üretim planı', "
                              "N'Üretim ihtiyacı', N'Üretim planı ihtiyacı', SYSUTCDATETIME())"), {"a": ids[0], "b": ids[1]})
        up = _alembic(scratch, "upgrade", "0088")
        assert up.returncode == 0, up.stdout + up.stderr
        with engine.connect() as c:
            assert [tuple(r) for r in c.execute(sa.text(crit))] == [("İhtiyaç", 1, "Üretim planı"), ("İhtiyaç", 2, "Üretim siparişi"),
                                                                     ("Tedarik", 1, "Tedarik tarihi"), ("Tedarik", 2, "Üretim planı")]
            assert [tuple(r) for r in c.execute(sa.text(moves))] == [("Üretim", "Üretim planı"), ("Üretim ihtiyacı", "Üretim planı"), ("Üretim ihtiyacı", "Üretim siparişi")]
            assert tuple(c.execute(sa.text(peg)).one()) == ("Üretim planı", "Üretim planı")
            labels = dict(c.execute(sa.text("SELECT FieldName, StandardLabel FROM adm.FieldDefinition WHERE TableName = N'Pegging' "
                                            "AND FieldName IN (N'SupplyTransactionId', N'SupplyDocumentNo')")).all())
            assert labels == {"SupplyTransactionId": "Tedarik", "SupplyDocumentNo": "Tedarik no"}                    # görünen adlar sözlükte de yenilendi
        down = _alembic(scratch, "downgrade", "0087")
        assert down.returncode == 0, down.stdout + down.stderr
        with engine.connect() as c:
            assert [tuple(r) for r in c.execute(sa.text(crit))] == [("Arz", 1, "Arz tarihi"), ("Arz", 2, "Üretim planı"),
                                                                     ("İhtiyaç", 1, "Üretim planı ihtiyacı"), ("İhtiyaç", 2, "Üretim siparişi ihtiyacı")]
            assert [r[1] for r in c.execute(sa.text(moves))] == ["Üretim planı", "Üretim planı ihtiyacı", "Üretim siparişi ihtiyacı"]
            assert tuple(c.execute(sa.text(peg)).one()) == ("Üretim planı", "Üretim planı ihtiyacı")
    finally:
        engine.dispose()


def test_0089_generalizes_the_gantt_preset_table(scratch):
    """K-213 (geçiş 0089): adm.GanttPreset → adm.ViewPreset; var olan satır Planlama › Gantt'ın kapsamına yazılır, içeriği değişmez; geri alış eski
    tabloyu ve satırı getirir."""
    assert _alembic(scratch, "upgrade", "0088").returncode == 0
    engine = sa.create_engine(scratch)
    try:
        with engine.begin() as c:
            user = c.execute(sa.text("INSERT INTO adm.AppUser (UserName, FullName, Role, MustChangePassword) OUTPUT inserted.Id "
                                     "VALUES (N'g-0089', N'G', N'System owner', 0)")).scalar_one()
            c.execute(sa.text("INSERT INTO adm.GanttPreset (Name, Definition, UpdatedAt, UpdatedBy) VALUES (N'isi-haritasi', N'{\"axes\": []}', SYSUTCDATETIME(), :u)"),
                      {"u": user})
        up = _alembic(scratch, "upgrade", "0089")
        assert up.returncode == 0, up.stdout + up.stderr
        with engine.connect() as c:
            assert tuple(c.execute(sa.text("SELECT Name, Scope, Definition FROM adm.ViewPreset")).one()) == ("isi-haritasi", "master-resource-group#gantt", '{"axes": []}')
            names = {r[0] for r in c.execute(sa.text("SELECT name FROM sys.objects WHERE parent_object_id = OBJECT_ID(N'adm.ViewPreset')"))}
            assert {"PK_ViewPreset", "FK_ViewPreset_UpdatedBy"} <= names
        down = _alembic(scratch, "downgrade", "0088")
        assert down.returncode == 0, down.stdout + down.stderr
        with engine.connect() as c:
            assert c.execute(sa.text("SELECT Name FROM adm.GanttPreset")).scalar() == "isi-haritasi"
            assert c.execute(sa.text("SELECT OBJECT_ID(N'adm.ViewPreset')")).scalar() is None
    finally:
        engine.dispose()


def test_0090_creates_and_drops_the_material_plan_cache(scratch):
    """K-214 (geçiş 0090): iki önbellek tablosu (`cache.MaterialPeriod`, `cache.PlanCacheState`) kurulur, satır yazılmaz; geri alış ikisini kaldırır."""
    assert _alembic(scratch, "upgrade", "0090").returncode == 0
    engine = sa.create_engine(scratch)
    try:
        with engine.connect() as c:
            for name in ("cache.MaterialPeriod", "cache.PlanCacheState"):
                assert c.execute(sa.text(f"SELECT COUNT(*) FROM {name}")).scalar() == 0
            pk = [r[0] for r in c.execute(sa.text("SELECT c.name FROM sys.index_columns ic JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id "
                                                  "JOIN sys.indexes i ON i.object_id = ic.object_id AND i.index_id = ic.index_id "
                                                  "WHERE i.is_primary_key = 1 AND ic.object_id = OBJECT_ID(N'cache.MaterialPeriod') ORDER BY ic.key_ordinal"))]
            assert pk == ["PlanRunId", "LocationId", "MaterialId", "PeriodStart"]
        down = _alembic(scratch, "downgrade", "0089")
        assert down.returncode == 0, down.stdout + down.stderr
        with engine.connect() as c:
            assert c.execute(sa.text("SELECT OBJECT_ID(N'cache.MaterialPeriod')")).scalar() is None
            assert c.execute(sa.text("SELECT OBJECT_ID(N'cache.PlanCacheState')")).scalar() is None
    finally:
        engine.dispose()



def test_0091_adds_fulfillment_columns_and_empties_the_cache(scratch):
    """K-216 (geçiş 0091): `cache.MaterialPeriod`'a Zamanında karşılanan, Geciken karşılanan, Vadesi gelen talep; önbellek boşaltılır (ilk kullanımda
    yeni kodla kurulur); geri alış kolonları kaldırır."""
    assert _alembic(scratch, "upgrade", "0090").returncode == 0
    engine = sa.create_engine(scratch)
    cols = "SELECT name FROM sys.columns WHERE object_id = OBJECT_ID(N'cache.MaterialPeriod')"
    try:
        with engine.begin() as c:
            c.execute(sa.text("INSERT INTO cache.PlanCacheState (CacheName, PlanRunId, CodeVersion, DateFrom, DateTo, BuiltAt) "
                              "VALUES (N'material-period', 1, 1, '2026-11-30', '2027-03-01', SYSUTCDATETIME())"))
        up = _alembic(scratch, "upgrade", "0091")
        assert up.returncode == 0, up.stdout + up.stderr
        with engine.connect() as c:
            assert {"OnTimeFulfilled", "LateFulfilled", "DueDemand"} <= {r[0] for r in c.execute(sa.text(cols))}
            assert c.execute(sa.text("SELECT COUNT(*) FROM cache.PlanCacheState")).scalar() == 0
        down = _alembic(scratch, "downgrade", "0090")
        assert down.returncode == 0, down.stdout + down.stderr
        with engine.connect() as c:
            assert not {"OnTimeFulfilled", "LateFulfilled", "DueDemand"} & {r[0] for r in c.execute(sa.text(cols))}
    finally:
        engine.dispose()


OLD_TERM = "süzgeç"   # K-226 öncesi terim; geçiş 0092 açıklamada değiştirir


def test_0092_adds_shared_component_tables_and_field_kind(scratch):
    """K-221, K-223, K-224, K-226 (geçiş 0092): hesaplanan alan, sekme, pano parçası ve ortak filtre tabloları; FieldDefinition'a FieldKind (sözlük
    docs'tan eşitlenir: sistem ve önbellek alanları Sistem, öteki satırlar Veri); ViewPreset açıklamasında "filtre". Geri alış hepsini kaldırır,
    sözlüğün Veri dışındaki satırlarını siler, açıklama eski hâline döner."""
    assert _alembic(scratch, "upgrade", "0091").returncode == 0
    engine = sa.create_engine(scratch)
    tables = "SELECT name FROM sys.tables WHERE schema_id = SCHEMA_ID(N'adm') AND name IN (N'CalculatedField', N'ScreenTab', N'DashboardPart', N'DashboardFilter')"
    desc = ("SELECT CAST(value AS nvarchar(max)) FROM sys.extended_properties WHERE major_id = OBJECT_ID(N'adm.ViewPreset') AND minor_id = 0 "
            "AND name = N'MS_Description'")
    try:
        with engine.begin() as c:
            had = c.execute(sa.text("SELECT COUNT(*) FROM adm.FieldDefinition")).scalar()
        up = _alembic(scratch, "upgrade", "0092")
        assert up.returncode == 0, up.stdout + up.stderr
        with engine.connect() as c:
            assert {r[0] for r in c.execute(sa.text(tables))} == {"CalculatedField", "ScreenTab", "DashboardPart", "DashboardFilter"}
            kinds = dict(c.execute(sa.text("SELECT FieldKind, COUNT(*) FROM adm.FieldDefinition GROUP BY FieldKind")).all())
            assert set(kinds) == {"Veri", "Sistem"} and kinds["Sistem"] > 0
            assert c.execute(sa.text("SELECT FieldKind FROM adm.FieldDefinition WHERE TableName = N'MaterialPeriod' AND FieldName = N'Demand'")).scalar() == "Sistem"
            data = kinds["Veri"]
            text = c.execute(sa.text(desc)).scalar()
            assert "filtre" in text and OLD_TERM not in text
        down = _alembic(scratch, "downgrade", "0091")
        assert down.returncode == 0, down.stdout + down.stderr
        with engine.connect() as c:
            assert not {r[0] for r in c.execute(sa.text(tables))}
            assert "FieldKind" not in {r[0] for r in c.execute(sa.text("SELECT name FROM sys.columns WHERE object_id = OBJECT_ID(N'adm.FieldDefinition')"))}
            assert c.execute(sa.text("SELECT COUNT(*) FROM adm.FieldDefinition")).scalar() == data and had >= 0
            assert OLD_TERM in c.execute(sa.text(desc)).scalar()
    finally:
        engine.dispose()


def _migration_0093():
    import importlib.util
    path = ROOT / "db" / "migrations" / "versions" / "0093_hesaplanan_alan_kod_adi_k_221.py"
    spec = importlib.util.spec_from_file_location("m0093", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_0093_name_rewrite_is_exact():
    """Geçiş 0093'ün ad çevirisi tam ad eşleşmesiyle (veritabanısız): Calc_1, Calc_10'u bozmaz; ekler ve yollar taşınır; geri çeviri ilk hâli verir."""
    m = _migration_0093()
    text = '{"columns": ["Calc_1", "Calc_10", "Calc_1__a", "MaterialId/Calc_3", "Calc_123"], "f": "[Calc_1] * 2", "x": "MyCalc_1", "y": "Calc_new"}'
    moved = m.forward(text)
    assert moved == ('{"columns": ["Calculated_01", "Calculated_10", "Calculated_01__a", "MaterialId/Calculated_03", "Calculated_123"], '
                     '"f": "[Calculated_01] * 2", "x": "MyCalc_1", "y": "Calc_new"}')
    assert m.backward(moved) == text and m.forward(moved) == moved


def test_0093_renames_calculated_fields_and_their_uses(scratch):
    """K-221 demo düzeltmesi (geçiş 0093): Calc_<n> → Calculated_<nn> hesaplanan alanda, sözlükte, formülde ve adı JSON'da taşıyan tanımlarda
    (görünüm, standart görünüm, hazır görünüm, sekme filtresi, pano parçası, ortak filtre); kolon açıklaması docs/02'den. Geri alış geri çevirir."""
    import json
    assert _alembic(scratch, "upgrade", "0092").returncode == 0
    engine = sa.create_engine(scratch)
    now = "SYSUTCDATETIME()"
    view = {"columns": ["Code", "Calc_1", "Calc_12"], "sort": [{"field": "Calc_1", "desc": True}], "widths": {"Calc_1": 120},
            "compare": {"fields": ["Calc_1__a", "Calc_1__d"]}, "rules": [{"field": "Calc_12", "against": "Calc_1"}]}
    comment = ("SELECT CAST(value AS nvarchar(max)) FROM sys.extended_properties WHERE major_id = OBJECT_ID(N'adm.CalculatedField') AND name = N'MS_Description' "
               "AND minor_id = COLUMNPROPERTY(OBJECT_ID(N'adm.CalculatedField'), N'FieldName', 'ColumnId')")
    try:
        with engine.begin() as c:
            for table in ("adm.TableView", "adm.TableViewStandard", "adm.ViewPreset", "adm.DashboardPart", "adm.DashboardFilter"):
                c.execute(sa.text(f"ALTER TABLE {table} NOCHECK CONSTRAINT ALL"))   # deneme veritabanı: kullanıcı ve sekme satırı kurulmaz
            for i, (name, formula) in enumerate((("Calc_1", "[SafetyStock] * 2"), ("Calc_12", "[Calc_1] + [Calc_10]"), ("Calc_10", "1")), start=1):
                c.execute(sa.text(f"INSERT INTO adm.CalculatedField (TableName, FieldName, Label, Formula, CreatedAt, UpdatedAt) "
                                  f"VALUES (N'Material', :n, :l, :f, {now}, {now})"), {"n": name, "l": f"alan {i}", "f": formula})
                c.execute(sa.text("INSERT INTO adm.FieldDefinition (TableName, FieldName, FieldClass, FieldKind) VALUES (N'Material', :n, N'Ana veri', N'Hesaplanan')"),
                          {"n": name})
            c.execute(sa.text(f"INSERT INTO adm.TableView (ListName, OwnerUserId, Name, IsShared, Definition, CreatedAt, UpdatedAt) "
                              f"VALUES (N'materials', 1, N'görünüm', 0, :d, {now}, {now})"), {"d": json.dumps(view, ensure_ascii=False)})
            c.execute(sa.text(f"INSERT INTO adm.TableViewStandard (ListName, Definition, KnownFields, UpdatedAt, UpdatedBy) VALUES (N'materials', :d, :k, {now}, 1)"),
                      {"d": json.dumps(view), "k": '["Code", "Calc_1"]'})
            c.execute(sa.text(f"INSERT INTO adm.ViewPreset (Name, Scope, Definition, UpdatedAt, UpdatedBy) VALUES (N'hazır', N'materials', :d, {now}, 1)"),
                      {"d": json.dumps(view)})
            tab = c.execute(sa.text(f"INSERT INTO adm.ScreenTab (ScreenNo, Area, Origin, FixedFilter, CreatedAt, UpdatedAt) OUTPUT inserted.Id "
                                    f"VALUES (N'15', N'Ekran', N'Eklenen', :f, {now}, {now})"),
                            {"f": '[{"conditions": [{"field": "Calc_12", "op": ">", "value": 1}]}]'}).scalar_one()
            c.execute(sa.text(f"INSERT INTO adm.DashboardPart (TabId, PartType, ListName, Title, Definition, UpdatedAt) VALUES (:t, N'Tablo', N'materials', N'p', :d, {now})"),
                      {"t": tab, "d": json.dumps(view)})
            c.execute(sa.text("INSERT INTO adm.DashboardFilter (TabId, Seq, TableName, FieldName) VALUES (:t, 1, N'Material', N'Calc_10')"), {"t": tab})
        up = _alembic(scratch, "upgrade", "0093")
        assert up.returncode == 0, up.stdout + up.stderr
        moved = {"columns": ["Code", "Calculated_01", "Calculated_12"], "sort": [{"field": "Calculated_01", "desc": True}], "widths": {"Calculated_01": 120},
                 "compare": {"fields": ["Calculated_01__a", "Calculated_01__d"]}, "rules": [{"field": "Calculated_12", "against": "Calculated_01"}]}
        with engine.connect() as c:
            fields = dict(c.execute(sa.text("SELECT FieldName, Formula FROM adm.CalculatedField")).all())
            assert fields == {"Calculated_01": "[SafetyStock] * 2", "Calculated_12": "[Calculated_01] + [Calculated_10]", "Calculated_10": "1"}
            assert {r[0] for r in c.execute(sa.text("SELECT FieldName FROM adm.FieldDefinition WHERE FieldKind = N'Hesaplanan'"))} == {
                "Calculated_01", "Calculated_10", "Calculated_12"}
            for q in ("SELECT Definition FROM adm.TableView", "SELECT Definition FROM adm.TableViewStandard", "SELECT Definition FROM adm.ViewPreset",
                      "SELECT Definition FROM adm.DashboardPart"):
                assert json.loads(c.execute(sa.text(q)).scalar()) == moved, q
            assert json.loads(c.execute(sa.text("SELECT KnownFields FROM adm.TableViewStandard")).scalar()) == ["Code", "Calculated_01"]
            assert "Calculated_12" in c.execute(sa.text("SELECT FixedFilter FROM adm.ScreenTab")).scalar()
            assert c.execute(sa.text("SELECT FieldName FROM adm.DashboardFilter")).scalar() == "Calculated_10"
            assert "Calculated_01" in c.execute(sa.text(comment)).scalar()
        down = _alembic(scratch, "downgrade", "0092")
        assert down.returncode == 0, down.stdout + down.stderr
        with engine.connect() as c:
            assert {r[0] for r in c.execute(sa.text("SELECT FieldName FROM adm.CalculatedField"))} == {"Calc_1", "Calc_10", "Calc_12"}
            assert c.execute(sa.text("SELECT Formula FROM adm.CalculatedField WHERE FieldName = N'Calc_12'")).scalar() == "[Calc_1] + [Calc_10]"
            assert json.loads(c.execute(sa.text("SELECT Definition FROM adm.TableView")).scalar()) == view
            assert c.execute(sa.text("SELECT FieldName FROM adm.DashboardFilter")).scalar() == "Calc_10"
            assert "Calc_1," in c.execute(sa.text(comment)).scalar()
    finally:
        engine.dispose()


def test_0077_cleans_user_definitions_and_keeps_renamed_data(scratch):
    """K-198 (geçiş 0077): kalkan alanları kullanan kullanıcı tanımları silinir ve çıktıda listelenir; malzemedeki eski adı kullananlar yeni ada
    çevrilir; malzemede elle girilmiş değer silinir, alttaki değer geçerli olur; arzın sipariş alanları bağlı satırdan doldurulur."""
    up = _alembic(scratch, "upgrade", "0076")
    assert up.returncode == 0, up.stdout + up.stderr
    engine = sa.create_engine(scratch)
    now = "SYSUTCDATETIME()"
    try:
        with engine.begin() as c:
            for table in ("adm.ManualValue", "adm.TableView", "adm.TableViewStandard", "core.Material", "core.Stock", "core.SalesOrderLine"):
                c.execute(sa.text(f"ALTER TABLE {table} NOCHECK CONSTRAINT ALL"))   # deneme veritabanı: kullanıcı, birim ve parti satırı kurulmaz
            loc = c.execute(sa.text("INSERT INTO core.Location (Code, IsActive) OUTPUT inserted.Id VALUES (N'G-1', 1)")).scalar_one()
            c.execute(sa.text(f"INSERT INTO core.Material (Id, LocationId, Code, BaseUom, VersionFrom, BusinessKey, UpdatedAt, IsCustomTracked) "
                              f"VALUES (1, :l, N'G-M', N'ADET', 1, N'k', {now}, 1)"), {"l": loc})
            c.execute(sa.text(f"INSERT INTO core.SalesOrderLine (Id, LocationId, OrderNo, [LineNo], LineItemNo, CustomerId, MaterialId, OpenQuantity, RequestedDate, "
                              f"VersionFrom, BusinessKey, UpdatedAt) VALUES (7, :l, N'G-S', 10, 2, 1, 1, 1, '2026-12-01', 1, N'k', {now})"), {"l": loc})
            c.execute(sa.text(f"INSERT INTO core.Stock (Id, LocationId, MaterialId, Quantity, SalesOrderLineId, VersionFrom, BusinessKey, UpdatedAt, IsCustomTracked) "
                              f"VALUES (1, :l, 1, 5, 7, 1, N'k1', {now}, 1), (2, :l, 1, 5, NULL, 1, N'k2', {now}, 0)"), {"l": loc})
            c.execute(sa.text(f"INSERT INTO adm.ManualValue (TableName, RecordKey, FieldName, Value, UnderlyingValue, CreatedBy, CreatedAt, UpdatedBy, UpdatedAt) "
                              f"VALUES (N'Material', N'1', N'IsCustomTracked', N'1', N'0', 1, {now}, 1, {now})"))

            def rule(entity, name, target):
                return c.execute(sa.text("INSERT INTO adm.DataRule (EntityName, Name, Seq, TargetField, ResultKind, ApplyMode, IsActive, ConditionText) OUTPUT inserted.Id "
                                         "VALUES (:e, :n, 1, :t, N'Değer', N'Boşsa', 1, N'Özel takip boş')"), {"e": entity, "n": name, "t": target}).scalar_one()

            rule("Material", "malzeme kuralı", "IsCustomTracked")
            rule("Customer", "müşteri kuralı", "IsCustomTracked")
            rule("ProjectGroup", "grup kuralı", "Priority")
            by_condition = rule("Project", "proje kuralı", "Priority")
            rule("Stock", "kalan kural", "IsActive")
            c.execute(sa.text("INSERT INTO adm.DataRuleCondition (DataRuleId, GroupNo, FieldName, Operator) VALUES (:r, 1, N'TrackingRule', N'boş')"), {"r": by_condition})

            def check(entity, name, field):
                rid = c.execute(sa.text("INSERT INTO adm.ValidationRule (EntityName, Code, Name, Kind, CheckType, Severity, Message, IsActive, IsCustomized) OUTPUT inserted.Id "
                                        "VALUES (:e, :c, :n, N'Kullanıcı', N'Mantıksal', N'Uyarı', N'm', 1, 0)"), {"e": entity, "c": f"USR.{name}", "n": name}).scalar_one()
                c.execute(sa.text("INSERT INTO adm.ValidationRuleCondition (ValidationRuleId, GroupNo, FieldName, Operator) VALUES (:r, 1, :f, N'boş')"), {"r": rid, "f": field})

            check("Stock", "stok kontrolü", "IsCustomTracked")
            check("Material", "malzeme kontrolü", "IsCustomTracked")
            for list_name, name, definition in (("transaction-stock", "stok görünümü", '{"columns": ["LotNo", "IsCustomTracked"]}'),
                                                ("transaction-project", "proje görünümü", '{"columns": ["Code", "ProjectGroupCode"]}'),
                                                ("master-customer", "müşteri görünümü", '{"columns": ["Code", "IsCustomTracked"]}'),
                                                ("transaction-sales-order", "sipariş görünümü", '{"columns": ["OrderNo", "MaterialId/IsCustomTracked"]}')):
                c.execute(sa.text(f"INSERT INTO adm.TableView (ListName, OwnerUserId, Name, IsShared, Definition, CreatedAt, UpdatedAt) "
                                  f"VALUES (:l, 1, :n, 0, :d, {now}, {now})"), {"l": list_name, "n": name, "d": definition})

        up = _alembic(scratch, "upgrade", "head")
        assert up.returncode == 0, up.stdout + up.stderr
        for line in ("Veri kuralı · Customer · müşteri kuralı", "Veri kuralı · ProjectGroup · grup kuralı", "Veri kuralı · Project · proje kuralı",
                     "Validasyon kuralı · Stock · stok kontrolü", "Kayıtlı görünüm · transaction-project · proje görünümü",
                     "Kayıtlı görünüm · master-customer · müşteri görünümü", "malzemede silinen manuel 'özel takip' değeri: 1"):
            assert line in up.stdout, (line, up.stdout)
        assert "malzeme kuralı" not in up.stdout and "kalan kural" not in up.stdout and "stok görünümü" not in up.stdout
        with engine.connect() as c:
            rules = dict(c.execute(sa.text("SELECT Name, TargetField FROM adm.DataRule")).all())
            assert rules == {"malzeme kuralı": "IsCustomAllocated", "kalan kural": "IsActive"}
            assert c.execute(sa.text("SELECT ConditionText FROM adm.DataRule WHERE Name = N'malzeme kuralı'")).scalar() == "Özel alokasyon boş"
            assert c.execute(sa.text("SELECT COUNT(*) FROM adm.DataRuleCondition")).scalar() == 0
            checks = c.execute(sa.text("SELECT r.Name, x.FieldName FROM adm.ValidationRule r JOIN adm.ValidationRuleCondition x ON x.ValidationRuleId = r.Id")).all()
            assert [tuple(r) for r in checks] == [("malzeme kontrolü", "IsCustomAllocated")]
            views = dict(c.execute(sa.text("SELECT Name, Definition FROM adm.TableView")).all())
            assert views == {"stok görünümü": '{"columns": ["LotNo", "IsCustomAllocated"]}', "sipariş görünümü": '{"columns": ["OrderNo", "MaterialId/IsCustomAllocated"]}'}
            assert c.execute(sa.text("SELECT COUNT(*) FROM adm.ManualValue")).scalar() == 0
            assert c.execute(sa.text("SELECT IsCustomAllocated FROM core.Material WHERE Id = 1")).scalar() is False   # alttaki değer geri geldi
            stock = c.execute(sa.text("SELECT Id, SalesOrderNo, SalesOrderLineNo, SalesOrderLineItemNo, IsCustomAllocated FROM core.Stock ORDER BY Id")).all()
            assert [tuple(r) for r in stock] == [(1, "G-S", 10, 2, True), (2, None, None, None, False)]   # bayrak değeri yerinde; ilk aktarım yeniden hesaplar
            assert "core.ProjectGroup" not in _tables(scratch)
    finally:
        engine.dispose()


def test_migrations_do_not_read_the_live_model_or_catalog():
    """K-197: geçiş güncel modelden (`metadata.tables`) ve uygulama kodundan (`app.*`) okumaz; yazdığı değerleri sabit taşır (`db/frozen.py`).
    İstisnalar: veri sözlüğü eşitlemesi (`sync(bind, metadata)`) ve 0055'in yalnız verili veritabanında çalışan geçmiş doldurması."""
    import re
    allowed = {"0055_alan_degisikligi_k_173.py": ("from app.history.backfill import backfill",)}
    problems = []
    for path in sorted((ROOT / "db" / "migrations" / "versions").glob("*.py")):
        text = path.read_text(encoding="utf-8")
        for line in text.splitlines():
            code = line.split("#")[0]
            if "metadata.tables" in code or re.search(r"^\s*(from|import)\s+app(\.|\s|$)", code) or re.search(r"metadata\.(sorted_tables|schema)", code):
                if code.strip() not in allowed.get(path.name, ()):
                    problems.append(f"{path.name}: {code.strip()[:100]}")
    assert not problems, problems
