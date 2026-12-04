"""Bilgi sayfası metinleri (K-91): filtre, sıralama, gruplama ve ara toplam açıklamaları; ekrandaki etiketlerle aynı dil (U-12)."""
from datetime import date

TEXT_OPS = {"contains": "içerir", "not_contains": "içermez", "equals": "eşittir", "starts_with": "ile başlar"}
RELATIVE = {"this_week": "bu hafta", "next_4_weeks": "sonraki 4 hafta"}
AGG = {"sum": "toplam", "avg": "ortalama (boşlar hariç)", "avg_nonzero": "ortalama (sıfırlar hariç)", "wavg": "ağırlıklı ortalama",
       "min": "en küçük", "max": "en büyük", "count": "sayı (dolu satır)"}


def tr_number(v: float, decimals: int | None = None) -> str:
    """Türkçe sayı: 1.234,5 (U-19)."""
    d = decimals if decimals is not None else (0 if float(v).is_integer() else 2)
    s = f"{float(v):,.{d}f}"
    return s.replace(",", "\0").replace(".", ",").replace("\0", ".")


def tr_percent(v: float, decimals: int | None = None) -> str:
    """Oran → Türkçe yüzde: 0,05 → %5,00 (K-113)."""
    return "%" + tr_number(float(v) * 100, 2 if decimals is None else decimals)


def tr_date(iso: str | date) -> str:
    d = iso if isinstance(iso, date) else date.fromisoformat(str(iso))
    return d.strftime("%d.%m.%Y")


def value_label(v) -> str:
    return ("Evet" if v else "Hayır") if isinstance(v, bool) else str(v)


def describe_filter(f: dict, label: str, decimals: int | None = None, percent: bool = False, labels: dict[str, str] | None = None) -> str:
    """labels: listenin alan etiketleri (veri sözlüğünden, K-218); sabit filtrenin cümlesi ve ilişkili yolun alanı bunlarla yazılır."""
    op = f.get("op")
    name = (lambda field: (labels or {}).get(field, field))
    if op == "groups":   # sekmenin sabit filtresi (K-223): koşul editörünün cümlesi, sözlük etiketleriyle (ekrandaki kilitli çip gibi)
        groups = f.get("groups") or []
        text = " veya ".join(" ve ".join(
            f"{name(c.get('field'))} {c.get('operator')}"
            + ("" if c.get("operator") in ("Boş", "Boş değil") else f" {name(c['compare_field']) if c.get('compare_field') else c.get('value')}")
            for c in g) for g in groups if g)
        return f"Sekmenin sabit filtresi: {text or 'yok'}"
    if op == "via":   # detay sekmesinin bağı (K-223) ve panonun ortak filtresi (K-224)
        values = f.get("values") or []
        if f.get("path") and f.get("field", "Id") != "Id":
            return f"{name(f['field'])}: içinde ({len(values)} değer; ilişkili yolla)"
        return f"Detay bağı: {len(values)} üst kayıt" if f.get("path") else f"{label}: içinde ({len(values)} değer)"
    num = tr_percent if percent else tr_number
    if op == "empty":
        text = "boş"
    elif op in TEXT_OPS:
        text = f"{TEXT_OPS[op]} '{f.get('value')}'"
    elif op == "in":
        labels = [value_label(v) for v in f.get("values") or []] + (["boş"] if f.get("empty") else [])
        text = ", ".join(labels)
    elif op in ("eq", "gt", "lt"):
        text = {"eq": "=", "gt": ">", "lt": "<"}[op] + " " + num(f["value"], decimals)
    elif op == "relative":
        text = RELATIVE.get(f.get("value"), str(f.get("value")))
    elif op == "between" and ("from" in f or "to" in f):
        a, b = f.get("from"), f.get("to")
        text = f"{tr_date(a)}–{tr_date(b)}" if a and b else (f"{tr_date(a)} ve sonrası" if a else f"{tr_date(b)} ve öncesi")
    elif op == "between":
        lo, hi = f.get("min"), f.get("max")
        text = (f"{num(lo, decimals)}–{num(hi, decimals)}" if lo is not None and hi is not None
                else f"≥ {num(lo, decimals)}" if lo is not None else f"≤ {num(hi, decimals)}")
    else:
        text = str(op)
    return f"{label}: {text}"


CMP = {"gt": ">", "lt": "<", "eq": "="}
RULE_TEXT_OPS = {"equals": "eşittir", "contains": "içerir", "starts_with": "ile başlar"}
ICON_NAMES = {"arrow_up": "yukarı ok", "arrow_down": "aşağı ok", "dot": "nokta", "warning": "uyarı", "check": "onay",
              "cross": "çarpı", "flag": "bayrak", "star": "yıldız"}


def describe_rule(rule: dict, label: str, labels: dict[str, str], decimals: int | None = None, percent: bool = False) -> str:
    """Koşullu biçim kuralı (K-95): "Güvenlik stoğu: < Maksimum stok → zemin #f4cfc4, kalın". Koşul alanı (K-219): "Durum: Geciken > 0 → …";
    satır kuralında "bütün satır". decimals, percent: koşul alanının."""
    c = rule["condition"]
    on = rule.get("condition_field")
    op = c["op"]
    if op == "always":
        cond = "kolon biçimi"
    elif c.get("field_ref"):
        cond = f"{CMP[op]} {labels.get(c['field_ref'], c['field_ref'])}"
    elif op in CMP:
        v = c.get("value")
        cond = f"{CMP[op]} " + ((tr_percent if percent else tr_number)(v, decimals) if isinstance(v, (int, float)) and not isinstance(v, bool)
                                else tr_date(v))
    elif op in RULE_TEXT_OPS:
        cond = f"{RULE_TEXT_OPS[op]} '{c.get('value')}'"
    else:
        cond = describe_filter({**c, "field": on or rule["field"]}, label, decimals, percent).split(": ", 1)[1]
    if on and op != "always":
        cond = f"{labels.get(on, on)} {cond}"
    f = rule["format"]
    parts = ([f"zemin {f['fill']}"] if f.get("fill") else []) + ([f"yazı {f['color']}"] if f.get("color") else [])         + (["kalın"] if f.get("bold") else []) + ([f"ikon {ICON_NAMES[f['icon']]}"] if f.get("icon") else [])         + (["rozet → hücre"] if f.get("paint") == "badge" else []) + (["tüm satır"] if rule.get("target") == "row" else [])  # Excel'de rozet hücre boyamasıdır (K-211)
    return f"{label}: {cond} → {', '.join(parts)}"


def describe_sort(sort: list[dict], labels: dict[str, str]) -> str:
    return ", ".join(f"{labels.get(s['field'], s['field'])} ({'azalan' if s.get('dir') == 'desc' else 'artan'})" for s in sort)


def describe_aggregates(specs: dict[str, dict], labels: dict[str, str]) -> str:
    parts = []
    for f, s in specs.items():
        kind = AGG.get(s["fn"], s["fn"])
        if s["fn"] == "wavg":
            kind += f" (ağırlık: {labels.get(s.get('weight'), s.get('weight'))})"
        parts.append(f"{labels.get(f, f)}: {kind}")
    return ", ".join(parts)


CARD_FNS = {"sum": "Toplam", "avg": "Ortalama", "wavg": "Ağırlıklı ortalama", "min": "En küçük", "max": "En büyük", "count": "Sayı"}   # K-222


def card_value(v: float | None, fn: str, col: dict, unit_decimals: int | None = None) -> str:
    """Özet kartın değeri ekrandaki biçimle (K-222): kolonun ondalığı (miktarda birimin), ortalamalarda bir fazla, Sayı ondalıksız; yüzde kolonda yüzde."""
    if v is None:
        return "—"
    if fn == "count":
        return tr_number(v, 0)
    base = (2 if unit_decimals is None else unit_decimals) if col.get("decimals_from_unit") else (col.get("decimals") or 0)
    digits = base + 1 if fn in ("avg", "wavg") else base
    return tr_percent(v, digits) if col.get("percent") else tr_number(v, digits)


def describe_card(card: dict, value: float | None, col: dict, unit_decimals: int | None = None) -> tuple[str, str]:
    """Bilgi sayfasının kart satırı: ("Özet kartı · <başlık>", "<yöntem> · <değer>[ · Hedef <hedef>]")."""
    text = f"{CARD_FNS[card['fn']]} · {card_value(value, card['fn'], col, unit_decimals)}"
    if card.get("target") is not None:
        text += f" · Hedef {card_value(card['target'], card['fn'] if card['fn'] == 'count' else 'sum', col, unit_decimals)}"
    return f"Özet kartı · {card.get('title') or col.get('label') or card['field']}", text
