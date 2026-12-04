"""Hesaplanan alanın formül dili (K-221; docs/08 "Hesaplanan alan"): ayrıştırma, tür, hata metinleri, enjeksiyon reddi ve SQL'deki sonuçlar
(sıfıra bölme boş, Eğer, En küçük / En büyük boşları atlar, Yuvarla, Tarih farkı). Veritabanı testleri yerel SQL Server'da sabit değerler üzerinde."""
from datetime import date

import pytest
import sqlalchemy as sa
from sqlalchemy.dialects import mssql

from app.calc.formula import BOOL, DATE, NUMBER, TEXT, Compiler, FormulaError, Ref, analyze, fold, parse

FIELDS = {"Talep": NUMBER, "Zamanında": NUMBER, "Geciken": NUMBER, "Vade": DATE, "Karşılama": DATE, "Durum": TEXT, "Kritik": BOOL, "Boş": NUMBER}
NAMES = {"Talep": "DemandQuantity", "Zamanında": "OnTimeQuantity", "Geciken": "LateQuantity", "Vade": "DueDate", "Karşılama": "FulfilledDate",
         "Durum": "Status", "Kritik": "IsCritical", "Boş": "Empty"}


def lookup(raw: str) -> Ref | None:
    for label, name in NAMES.items():
        if raw in (name, label) or fold(raw) == fold(label):
            return Ref(name, FIELDS[label], label)
    return None


def kind(text: str) -> str:
    return analyze(text, lookup).kind


def fails(text: str) -> FormulaError:
    with pytest.raises(FormulaError) as exc:
        analyze(text, lookup)
    return exc.value


# --- işlemler ve türler ------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text, expected", [
    ("[Geciken] / [Talep] * 100", NUMBER), ("[Geciken] ÷ [Talep] × 100", NUMBER), ("[Talep] − [Geciken] + 1", NUMBER), ("-[Talep]", NUMBER),
    ("([Talep] + [Geciken]) * 0,5", NUMBER), ("[Talep] * 0.5", NUMBER), ("[Karşılama] - [Vade]", NUMBER), ("[Vade] + 7", DATE), ("[Vade] - 7", DATE),
    ("[Talep] > 0", BOOL), ("[Talep] ≥ [Geciken]", BOOL), ("[Talep] <> 0", BOOL), ("[Talep] ≠ 0", BOOL), ("[Durum] = \"Geciken\"", BOOL),
    ("[Vade] ≤ [Karşılama]", BOOL), ("[Kritik] = [Kritik]", BOOL), ("[Talep] = boş", BOOL), ("[Kritik]", BOOL), ("\"Sabit\"", TEXT),
    ("Eğer([Talep] > 0; [Zamanında] / [Talep] × 100; boş)", NUMBER), ("eger([Kritik]; \"Evet\"; \"Hayır\")", TEXT),
    ("Eğer([Talep] > 0; boş; [Vade])", DATE), ("EĞER([Talep] > 0; [Talep] > 1; [Kritik])", BOOL),
    ("En küçük([Talep]; [Geciken]; 5)", NUMBER), ("EnKüçük([Vade]; [Karşılama])", DATE), ("en buyuk([Talep]; boş)", NUMBER),
    ("Yuvarla([Geciken] / [Talep]; 2)", NUMBER), ("Tarih farkı([Vade]; [Karşılama])", NUMBER), ("TARİH FARKI([Vade]; [Karşılama])", NUMBER),
    ("[DemandQuantity] + [talep]", NUMBER),
])
def test_operators_functions_and_types(text, expected):
    assert kind(text) == expected


def test_canonical_and_display_keep_the_writing():
    f = analyze("Eğer( [talep] > 0 ;[Zamanında]/[Talep]*100 ; boş )", lookup)
    assert f.canonical() == "Eğer( [DemandQuantity] > 0 ;[OnTimeQuantity]/[DemandQuantity]*100 ; boş )"
    assert analyze(f.canonical(), lookup).display() == "Eğer( [Talep] > 0 ;[Zamanında]/[Talep]*100 ; boş )"
    assert [r.name for r in f.refs] == ["DemandQuantity", "OnTimeQuantity"]
    assert f.result_kind == "Sayı"


def test_string_escape_and_typographic_quotes():
    assert kind('[Durum] = "Ge""ciken"') == BOOL
    assert kind("[Durum] = “Geciken”") == BOOL


# --- hata metinleri ----------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text, message, position", [
    ("", "Formül boş", 1),
    ("[Talepp] + 1", "Bilinmeyen alan [Talepp]", 1),
    ("([Talep] + 1", "Parantez kapanmamış", 1),
    ("[Talep] + 1)", "Beklenmeyen ')'", 12),
    ("[Talep", "Köşeli parantez kapanmamış", 1),
    ("[]", "Alan adı boş", 1),
    ("\"abc", "Tırnak kapanmamış", 1),
    ("[Talep] +", "Formül eksik bitti", 10),
    ("[Talep] ; 1", "Beklenmeyen ';'", 9),
    ("Topla([Talep])", "Bilinmeyen fonksiyon Topla", 1),
    ("Talep + 1", "Bilinmeyen ad Talep; alan köşeli parantezle yazılır: [Talep]", 1),
    ("Eğer", "Eğer parantezle yazılır", 1),
    ("Eğer([Talep] > 0; 1)", "Eğer üç değer alır", 1),
    ("Eğer([Talep]; 1; 2)", "Eğer'in koşulu karşılaştırma ya da evet/hayır alanı olmalı", 6),
    ("Eğer([Talep] > 0; 1; \"a\")", "Eğer'in iki değeri aynı türde olmalı (sayı ve metin)", 22),
    ("Eğer([Talep] > 0; boş; boş)", "Eğer'in iki değeri de boş olamaz", 1),
    ("[Talep] + \"a\"", "Sayı ile metin toplanamaz", 9),
    ("[Durum] * 2", "Metin ile sayı çarpılamaz", 9),
    ("[Vade] + [Vade]", "Tarih ile tarih toplanamaz", 8),
    ("[Talep] > \"a\"", "Sayı ile metin karşılaştırılamaz", 9),
    ("[Talep] > 1 > 0", "Karşılaştırmalar zincirlenemez; Eğer kullanın", 13),
    ("[Talep] > boş", "Boş yalnız = ve ≠ ile karşılaştırılır", 9),
    ("[Kritik] > [Kritik]", "Evet/hayır yalnız = ve ≠ ile karşılaştırılır", 10),
    ("En küçük([Talep])", "En küçük en az iki değer alır", 1),
    ("En büyük([Talep]; [Vade])", "En büyük yalnız sayı ya da yalnız tarih alır", 1),
    ("Yuvarla([Talep]; [Geciken])", "Yuvarla'nın basamağı 0–10 arası tam sayı olmalı", 18),
    ("Yuvarla([Talep]; 11)", "Yuvarla'nın basamağı 0–10 arası tam sayı olmalı", 18),
    ("Yuvarla([Talep]; 1,5)", "Yuvarla'nın basamağı 0–10 arası tam sayı olmalı", 18),
    ("Tarih farkı([Vade]; 3)", "Tarih farkı iki tarih alır", 1),
    ("boş", "Formülün sonucu yalnız boş olamaz", 1),
    ("-[Durum]", "Eksi yalnız sayıda kullanılır (metin)", 1),
    ("[Talep] % 2", "Beklenmeyen karakter '%'", 9),
])
def test_errors_are_turkish_with_position(text, message, position):
    err = fails(text)
    assert (err.message, err.position) == (message, position)


def test_depth_and_length_limits():
    assert fails("(" * 25 + "1" + ")" * 25).message == "İç içe en çok 20 düzey yazılabilir"
    assert fails("1+" * 2001 + "1").message == "Formül en çok 4000 karakter olabilir"


@pytest.mark.parametrize("text", [
    "[Talep]; DROP TABLE adm.AppUser",
    "[Talep] -- yorum",
    "[Talep] /* x */",
    "1; SELECT 1",
    "__import__('os')",
    "[Talep] + exec('x')",
    "[Talep] OR 1=1",
    "[x]] + 1",
])
def test_injection_attempts_are_rejected(text):
    with pytest.raises(FormulaError):
        analyze(text, lookup)


def test_field_text_never_reaches_sql_unresolved():
    """Köşeli parantezdeki metin yalnız çözücünün verdiği kolona dönüşür; metin değeri parametredir."""
    f = analyze("Eğer([Durum] = \"'; DROP TABLE x; --\"; 1; 0)", lookup)
    t = sa.table("t", sa.column("Status", sa.Unicode()))
    sql = str(sa.select(Compiler(lambda ref: t.c[ref.name]).expression(f)).compile(dialect=mssql.dialect()))
    assert "DROP" not in sql and "Status" in sql


def test_parse_is_pure_syntax():
    tree = parse("[A] + [B/C] * 2")
    assert tree is not None


# --- SQL'deki sonuç ---------------------------------------------------------------------------------------------------------------------

def _eval(engine, text: str, row: dict):
    """Formülü bir satırlık sabit kaynakta çalıştırır."""
    types = {NUMBER: sa.Numeric(18, 4), DATE: sa.Date(), TEXT: sa.Unicode(50), BOOL: sa.Boolean()}
    src = sa.select(*[sa.cast(sa.literal(row.get(n)), types[FIELDS[label]]).label(n) for label, n in NAMES.items()]).subquery("src")
    f = analyze(text, lookup)
    with engine.connect() as c:
        return c.execute(sa.select(Compiler(lambda ref: src.c[ref.name]).expression(f))).scalar()


ROW = {"DemandQuantity": 200, "OnTimeQuantity": 150, "LateQuantity": 0, "DueDate": date(2026, 12, 1), "FulfilledDate": date(2026, 12, 11),
       "Status": "Geciken", "IsCritical": True, "Empty": None}


@pytest.mark.db
@pytest.mark.parametrize("text, expected", [
    ("[Zamanında] / [Talep] * 100", 75.0),
    ("[Talep] / [Geciken]", None),                       # sıfıra bölme boş
    ("[Talep] / [Boş]", None),
    ("[Talep] + [Boş]", None),                           # boşla işlem boş
    ("Eğer([Talep] > 0; [Zamanında] / [Talep] × 100; boş)", 75.0),
    ("Eğer([Geciken] > 0; 1; boş)", None),
    ("Eğer([Durum] = \"geciken\"; \"G\"; \"Z\")", "G"),   # Türkçe, büyük/küçük harf duyarsız
    ("Eğer([Kritik]; 1; 0)", 1.0),
    ("Eğer([Boş] = boş; 1; 0)", 1.0),
    ("En küçük([Talep]; [Zamanında]; [Boş])", 150.0),    # boş atlanır
    ("En büyük([Boş]; [Talep]; [Zamanında]; 300)", 300.0),
    ("En küçük([Boş]; [Boş])", None),
    ("Yuvarla([Talep] / 3; 2)", 66.67),
    ("Tarih farkı([Vade]; [Karşılama])", 10.0),
    ("[Karşılama] - [Vade]", 10.0),
    ("[Vade] + 7", date(2026, 12, 8)),
    ("[Vade] - 1", date(2026, 11, 30)),
    ("[Talep] > [Zamanında]", True),
    ("[Talep] < [Zamanında]", False),
    ("-[Talep] + 1,5", -198.5),
])
def test_values_in_sql(db_engine, text, expected):
    got = _eval(db_engine, text, ROW)
    if isinstance(expected, float):
        assert got == pytest.approx(expected)
    else:
        assert got == expected
