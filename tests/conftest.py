import os
import re
import tempfile

os.environ.setdefault("SMARTCHAIN_LOG_DIR", tempfile.mkdtemp(prefix="smartchain-logs-"))
os.environ.setdefault("SMARTCHAIN_JOB_WATCH_SECONDS", "0.2")
os.environ.setdefault("SMARTCHAIN_EXPORT_DIR", tempfile.mkdtemp(prefix="smartchain-exports-"))  # iş süreçleri de görür
os.environ.setdefault("SMARTCHAIN_IMPORT_DIR", tempfile.mkdtemp(prefix="smartchain-imports-"))
os.environ["SMARTCHAIN_SESSION_COOKIE_SECURE"] = "false"  # test istemcisi http; Secure çerez gönderilmezdi (K-97)
os.environ["SMARTCHAIN_ALLOWED_ORIGINS"] = ""

# Testler ayrı veritabanında (K-103). Uygulama import edilmeden önce: ayarlar önbelleğe alınır, motorun iş süreçleri ve
# alembic de ortamı miras alır. Bu değişiklik yalnız test süreç ağacında geçerlidir.
import testdb
from app.api.settings import Settings, config_files

try:
    TEST_DB_URL, TEST_DB_ERROR = testdb.resolve(Settings(_env_file=config_files()).db_url), None
except testdb.WrongTestDatabase as exc:
    TEST_DB_URL, TEST_DB_ERROR = testdb.NOWHERE, str(exc)
os.environ["SMARTCHAIN_DB_URL"] = TEST_DB_URL

import pytest
from fastapi.testclient import TestClient

from app.api.db import get_session
from app.api.deps import session_user
from app.api.main import create_app
from app.api.repositories import audit as audit_repo
from app.api.services.auth import CurrentUser

from audit_guard import unreadable

# Veritabanısız testlerin oturumu (K-97): oturum denetimi veritabanı ister; bu testlerde sabit kullanıcıyla geçilir.
FAKE_USER = CurrentUser(id=3, user_name="test", full_name="Test Kullanıcı", role="Key user", session_id=1,
                        must_change_password=False, password_change_reason=None, idle_seconds_left=1800)


class FakeSession:
    """Veritabanı olmadan testler için yer tutucu; sorgular repository'de taklit edilir."""


@pytest.fixture
def app():
    application = create_app()
    application.dependency_overrides[get_session] = lambda: FakeSession()
    application.dependency_overrides[session_user] = lambda: FAKE_USER
    return application


@pytest.fixture
def client(app):
    return TestClient(app, raise_server_exceptions=False)


# --- Yazılan her izin okunur adı olmalı (K-108); çevirisi unutulan anahtar o yazmayı yapan testi düşürür ---

_real_audit_insert = audit_repo._insert


def _checked_audit_insert(session, values):
    problems = unreadable(values.get("OldValue")) + unreadable(values.get("NewValue"))
    if problems:  # pytest.fail BaseException'dır: ret izindeki except Exception yutmaz
        pytest.fail(f"Denetim izi okunur değil ({values.get('Action')}): {problems}; app/api/audit_format.py", pytrace=False)
    _real_audit_insert(session, values)


audit_repo._insert = _checked_audit_insert


# --- Atlanan veritabanı testi koşuyu düşürür (docs/08 "Testler"); SQL Server olmadan bilerek: -m "not db" ---

_skipped_db_tests: list[str] = []


def pytest_configure(config):
    """Test veritabanının adı _test ile bitmiyorsa hiçbir test çalışmaz (K-103). Performans testleri paralel koşmaz (K-217): süre ölçerler,
    işçiler aynı makinede birbirinin ölçümünü bozar."""
    if TEST_DB_ERROR:
        pytest.exit(TEST_DB_ERROR, returncode=2)
    expr = config.getoption("markexpr", "") or ""
    if config.getoption("numprocesses", None) and re.search(r"(?<!not )perf", expr):
        raise pytest.UsageError("Performans testleri paralel koşmaz (K-217): -n olmadan çalıştırın (python -m pytest -m perf).")


def pytest_itemcollected(item):
    """Veritabanı fixture'ını (db_engine) kullanan test kendiliğinden "db" işaretlidir (K-217): "-m 'not db'" onu seçmez, atlanırsa koşu
    başarısız olur (K-103)."""
    if "db_engine" in getattr(item, "fixturenames", ()) and item.get_closest_marker("db") is None:
        item.add_marker(pytest.mark.db)


def pytest_runtest_logreport(report):
    if report.skipped and "db" in report.keywords:
        _skipped_db_tests.append(report.nodeid)


def pytest_sessionfinish(session):
    if _skipped_db_tests and session.exitstatus == pytest.ExitCode.OK:
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


def pytest_terminal_summary(terminalreporter):
    if _skipped_db_tests:
        terminalreporter.write_line(
            f"Veritabanı testleri atlandı ({len(_skipped_db_tests)}): koşu başarısız. SQL Server ve sentetik veriyi denetleyin; "
            'bilerek veritabanısız çalıştırmak için -m "not db".', red=True)


# --- Veritabanı testleri (işaret: db): yerel SQL Server'da Smartchain_test (K-103; docs/08 "Testler") ---
# Geliştirme veritabanına dokunulmaz; zincir arayüz, API ve motor açıkken de çalışır.

_run_lock = None  # koşu kilidinin bağlantısı; süreç bitene kadar açık


@pytest.fixture(scope="session")
def db_engine():
    """Oturumda bir kez: veritabanı yoksa açılır, ad doğrulanır, şema güncellenir, artıklar silinir, sentetik veri kurulur."""
    from app.api.db import get_engine
    from app.api.settings import get_settings
    try:
        testdb.ensure_database(TEST_DB_URL, get_settings().db_connect_timeout)
        engine = get_engine()
        testdb.verify_connected(engine)
        global _run_lock
        _run_lock = testdb.acquire_run_lock(engine)  # aynı test veritabanında ikinci koşu baştan durur (oturum başlangıcı ötekinin verisini siler)
        if _run_lock is None:
            raise testdb.TestRunBusy(testdb.BUSY)
        testdb.upgrade_schema()
        testdb.sync_dictionary(engine)          # API başlangıcının sözlük eşitlemesi (K-221)
        testdb.clear_leftovers(engine)
        testdb.ensure_fixture_horizon(engine)   # plan fikstürünün ufuk ön koşulu (K-209); sentetik yüklemeden önce
        testdb.ensure_synthetic(engine)
    except (testdb.WrongTestDatabase, testdb.TestRunBusy) as exc:
        pytest.exit(str(exc), returncode=2)
    except Exception as exc:
        pytest.skip(f"Test veritabanı hazırlanamadı (SQL Server'a bağlanılamadı ya da yetki yok): {exc}")
    return engine


@pytest.fixture(autouse=True)
def _keep_test_sessions_alive(request):
    """Koşu yavaşlarsa ya da makine koşu sırasında uykuya geçerse testlerin paylaştığı oturumlar (auth_helpers, UserAgent "pytest") 30 dakikalık
    hareketsizlik sınırına takılmasın (K-97): veritabanı testinden önce, beş dakikadır kullanılmamış açık test oturumlarının son hareket zamanı
    tazelenir. Hareketsizlik testleri kendi oturumunu test içinde eskitir; etkilenmez."""
    if "db_engine" not in request.fixturenames:
        return
    import sqlalchemy as sa
    with request.getfixturevalue("db_engine").begin() as c:
        c.execute(sa.text("UPDATE adm.UserSession SET LastActivityAt = SYSUTCDATETIME() WHERE UserAgent = N'pytest' AND EndedAt IS NULL "
                          "AND LastActivityAt < DATEADD(minute, -5, SYSUTCDATETIME())"))


def _clear_jobs(engine):
    from sqlalchemy import text
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM adm.Job"))
        conn.execute(text("DELETE FROM adm.SystemEvent"))
        conn.execute(text("DELETE FROM adm.ServiceStatus"))


@pytest.fixture(scope="session")
def test_users(db_engine):
    """İki şifresiz deneme kullanıcısı (Job.RequestedBy adm.AppUser'a bağlı). Oturum sonunda silinir."""
    from auth_helpers import delete_users, ensure_user
    with db_engine.begin() as conn:
        ids = [ensure_user(conn, n) for n in ("test.job.1", "test.job.2")]
    yield ids
    _clear_jobs(db_engine)
    with db_engine.begin() as conn:
        delete_users(conn, ids)


@pytest.fixture
def clean_jobs(db_engine, test_users):
    _clear_jobs(db_engine)
    yield
    _clear_jobs(db_engine)


@pytest.fixture
def db_session(db_engine, clean_jobs):
    from sqlalchemy.orm import Session
    with Session(db_engine) as session:
        yield session


@pytest.fixture
def job_settings(db_session):
    from app.jobs.settings import read_settings
    return read_settings(db_session)


@pytest.fixture
def db_client(db_engine, clean_jobs, test_users):
    """Gerçek veritabanıyla API istemcisi (izleyici kapalı; lifespan çalışmaz); ilk deneme kullanıcısının oturumuyla."""
    from auth_helpers import token
    from app.api.deps import COOKIE
    client = TestClient(create_app(), raise_server_exceptions=False)
    client.cookies.set(COOKIE, token(test_users[0]))
    return client


# --- Motor testleri (0.5): referans satırları ve PlanRun temizliği ---

@pytest.fixture(scope="session")
def engine_refs(db_engine, test_users):
    """Test lokasyonu, veri versiyonu ve parametre seti; oturum sonunda silinir."""
    from sqlalchemy import text
    from app.engine.fake import ensure_fixture_warning_definitions
    from sqlalchemy.orm import Session
    with Session(db_engine) as s:
        ensure_fixture_warning_definitions(s)
        s.execute(text("IF NOT EXISTS (SELECT 1 FROM core.Location WHERE Code = N'TEST-ENG') "
                       "INSERT INTO core.Location (Code, Name, Type, IsActive, IsSynthetic) VALUES (N'TEST-ENG', N'Motor testi', N'Tesis', 1, 1)"))
        loc = s.execute(text("SELECT Id FROM core.Location WHERE Code = N'TEST-ENG'")).scalar_one()
        dv = s.execute(text("INSERT INTO adm.DataVersion (LocationId, CreatedAt, LoadType, IsSynthetic) "
                            "OUTPUT inserted.Id VALUES (:l, SYSUTCDATETIME(), N'Tam', 1)"), {"l": loc}).scalar_one()
        # motor testlerinin senaryo tanımı: pasif ve sentetik; parametreleri (sahte motor ayarları) kendisinde (K-175)
        s.execute(text("DELETE FROM param.PlanningSetting WHERE ScenarioDefinitionId IN (SELECT Id FROM param.ScenarioDefinition WHERE Name = N'Motor testi · parametreler')"))
        s.execute(text("DELETE FROM param.ScenarioDefinition WHERE Name = N'Motor testi · parametreler'"))
        ps = s.execute(text("INSERT INTO param.ScenarioDefinition (Name, IsBase, IsActive, IsSynthetic) OUTPUT inserted.Id "
                            "VALUES (N'Motor testi · parametreler', 0, 0, 1)")).scalar_one()
        s.commit()
    yield {"location_id": loc, "data_version_id": dv, "scenario_definition_id": ps, "user_id": test_users[0]}
    _clear_plan_runs(db_engine, dv)
    with db_engine.begin() as c:
        c.execute(text("DELETE FROM param.PlanningSetting WHERE ScenarioDefinitionId = :p"), {"p": ps})
        c.execute(text("DELETE FROM param.ScenarioDefinition WHERE Id = :p"), {"p": ps})
        c.execute(text("DELETE FROM adm.DataVersion WHERE Id = :d"), {"d": dv})
        c.execute(text("DELETE FROM core.Location WHERE Id = :l"), {"l": loc})


def _clear_plan_runs(engine, data_version_id):
    from sqlalchemy import text
    from app.data.cleanup import delete_plan_data
    with engine.begin() as c:
        delete_plan_data(c, [data_version_id])
        c.execute(text("DELETE FROM param.ScenarioDefinition WHERE Name = N'Motor testi'"))


@pytest.fixture
def plan_env(db_engine, engine_refs, clean_jobs):
    """Her motor testi temiz PlanRun ve iş tablosuyla başlar; sahte motor ayarları sıfırlanır."""
    _clear_plan_runs(db_engine, engine_refs["data_version_id"])
    set_fake(db_engine, engine_refs["scenario_definition_id"])
    yield engine_refs
    _clear_plan_runs(db_engine, engine_refs["data_version_id"])


def set_fake(engine, scenario_definition_id, step=0, mode="normal"):
    """Sahte motorun PlanningSetting ayarları (docs/09)."""
    from sqlalchemy import text
    with engine.begin() as c:
        c.execute(text("DELETE FROM param.PlanningSetting WHERE ScenarioDefinitionId = :p"), {"p": scenario_definition_id})
        for k, v in {"ModelType": "LP", "FakeEngineStepSeconds": str(step), "FakeEngineMode": mode}.items():
            c.execute(text("INSERT INTO param.PlanningSetting (ScenarioDefinitionId, SettingKey, Value) VALUES (:p, :k, :v)"),
                      {"p": scenario_definition_id, "k": k, "v": v})
