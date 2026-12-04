"""Hesaplanan alanın formül dili (K-221; docs/08 "Hesaplanan alan"): güvenli ayrıştırıcı (eval yok) ve SQLAlchemy ifadesine derleme.

Dil: alan `[Etiket]`, `[AlanAdı]` ya da `[Yol/Alan]`; sayı (`0,5` ya da `0.5`); metin `"…"`; `boş`; `+ − × ÷` (`- * /`), parantez, tekli eksi;
karşılaştırma `= ≠ < > ≤ ≥` (`<> <= >=`); fonksiyonlar Eğer, En küçük, En büyük, Yuvarla, Tarih farkı (ayıraç `;`). Metin değerleri SQL'e
parametreyle, sayılar ayrıştırıcının ürettiği sayıdan girer; alan adları yalnız çözülmüş kolonlara dönüşür (beyaz liste). Hatalar Türkçe ve
konumludur (1'den başlayan karakter sırası). Sıfıra bölme boştur; boş değerle işlem boştur; En küçük ve En büyük boşları atlar.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

import sqlalchemy as sa

MAX_LENGTH = 4000
MAX_DEPTH = 20
MAX_ARGS = 10
MAX_ROUND = 10

NUMBER, DATE, TEXT, BOOL, NULL = "number", "date", "text", "bool", "null"
RESULT_KINDS = {NUMBER: "Sayı", DATE: "Tarih", TEXT: "Metin", BOOL: "Evet/Hayır"}   # adm.CalculatedField.ResultKind
KIND_OF_RESULT = {v: k for k, v in RESULT_KINDS.items()}
KIND_TITLE = {NUMBER: "sayı", DATE: "tarih", TEXT: "metin", BOOL: "evet/hayır", NULL: "boş"}
FUNCTIONS = {"eger": "if", "enkucuk": "min", "enbuyuk": "max", "yuvarla": "round", "tarihfarki": "datediff"}
FUNCTION_TITLE = {"if": "Eğer", "min": "En küçük", "max": "En büyük", "round": "Yuvarla", "datediff": "Tarih farkı"}
NULL_WORD = "bos"
TWO_CHAR_OPS = {"<>": "<>", "<=": "<=", ">=": ">="}
ONE_CHAR_OPS = {"+": "+", "-": "-", "−": "-", "*": "*", "×": "*", "/": "/", "÷": "/", "=": "=", "≠": "<>", "<": "<", ">": ">", "≤": "<=",
                "≥": ">=", "(": "(", ")": ")", ";": ";"}
CMP = ("=", "<>", "<", ">", "<=", ">=")
VERB = {"+": "toplanamaz", "-": "çıkarılamaz", "*": "çarpılamaz", "/": "bölünemez"}
TURKISH = "Turkish_100_CI_AS"
_FOLD = str.maketrans({"ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u", "â": "a", "î": "i", "û": "u"})
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
_NAME = re.compile(r"[^\W\d_]\w*(?:[ \t]+[^\W\d_]\w*)*")


def fold(text: str) -> str:
    """Büyük/küçük harf, Türkçe harf ve boşluk duyarsız karşılaştırma anahtarı (fonksiyon adları ve etiketler)."""
    return text.replace("I", "ı").replace("İ", "i").lower().translate(_FOLD).replace(" ", "").replace("\t", "")


class FormulaError(ValueError):
    """Geçersiz formül: Türkçe neden ve konum (1'den başlayan karakter sırası)."""

    def __init__(self, message: str, position: int):
        super().__init__(f"{position}. karakterde: {message}")
        self.message = message
        self.position = position


# --- sözcükler ------------------------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Token:
    kind: str        # num · str · field · name · op · end
    value: object
    pos: int         # 1'den başlar
    start: int       # metindeki başlangıç (0'dan)
    end: int         # metindeki bitiş (dahil değil)
    raw: str = ""


def tokenize(text: str) -> list[Token]:
    out: list[Token] = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        if ch == "[":
            j = text.find("]", i + 1)
            inner = text[i + 1:j] if j >= 0 else ""
            if j < 0 or "[" in inner:
                raise FormulaError("Köşeli parantez kapanmamış", i + 1)
            if not inner.strip():
                raise FormulaError("Alan adı boş", i + 1)
            out.append(Token("field", inner.strip(), i + 1, i, j + 1, text[i:j + 1]))
            i = j + 1
            continue
        if ch in "\"“":
            close = "\"" if ch == "\"" else "”"
            j, buf = i + 1, []
            while True:
                if j >= n:
                    raise FormulaError("Tırnak kapanmamış", i + 1)
                if text[j] == close:
                    if close == "\"" and j + 1 < n and text[j + 1] == "\"":  # "" metnin içinde tırnak
                        buf.append("\"")
                        j += 2
                        continue
                    break
                buf.append(text[j])
                j += 1
            out.append(Token("str", "".join(buf), i + 1, i, j + 1, text[i:j + 1]))
            i = j + 1
            continue
        m = _NUMBER.match(text, i)
        if m:
            try:
                value = Decimal(m.group(0).replace(",", "."))
            except InvalidOperation:  # pragma: no cover - desen yalnız rakam ve tek ayıraç alır
                raise FormulaError("Geçersiz sayı", i + 1) from None
            out.append(Token("num", value, i + 1, i, m.end(), m.group(0)))
            i = m.end()
            continue
        m = _NAME.match(text, i)
        if m:
            out.append(Token("name", m.group(0).strip(), i + 1, i, m.end(), m.group(0)))
            i = m.end()
            continue
        two = text[i:i + 2]
        if two in TWO_CHAR_OPS:
            out.append(Token("op", TWO_CHAR_OPS[two], i + 1, i, i + 2, two))
            i += 2
            continue
        if ch in ONE_CHAR_OPS:
            out.append(Token("op", ONE_CHAR_OPS[ch], i + 1, i, i + 1, ch))
            i += 1
            continue
        raise FormulaError(f"Beklenmeyen karakter '{ch}'", i + 1)
    out.append(Token("end", None, n + 1, n, n))
    return out


# --- ağaç -----------------------------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Ref:
    """Çözülmüş alan: kanonik ad (kolonun adı, ilişkili yol ya da Calculated_nn), tür ve görünen etiket."""
    name: str
    kind: str
    label: str = ""
    calc: bool = False


@dataclass
class Node:
    pos: int
    kind: str = field(default="", init=False)


@dataclass
class Num(Node):
    value: Decimal = Decimal(0)


@dataclass
class Str(Node):
    value: str = ""


@dataclass
class Null(Node):
    pass


@dataclass
class Field(Node):
    raw: str = ""
    start: int = 0
    end: int = 0
    ref: Ref | None = None


@dataclass
class Neg(Node):
    x: Node | None = None


@dataclass
class Bin(Node):
    op: str = "+"
    a: Node | None = None
    b: Node | None = None


@dataclass
class Cmp(Node):
    op: str = "="
    a: Node | None = None
    b: Node | None = None


@dataclass
class Call(Node):
    fn: str = ""
    args: list[Node] = field(default_factory=list)


def _describe(tok: Token) -> str:
    if tok.kind == "end":
        return "bitiş"
    return f"'{tok.raw}'"


class _Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.i = 0
        self.depth = 0

    def peek(self) -> Token:
        return self.tokens[self.i]

    def take(self) -> Token:
        tok = self.tokens[self.i]
        self.i += 1
        return tok

    def is_op(self, *ops: str) -> bool:
        tok = self.peek()
        return tok.kind == "op" and tok.value in ops

    def enter(self, pos: int) -> None:
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise FormulaError(f"İç içe en çok {MAX_DEPTH} düzey yazılabilir", pos)

    def parse(self) -> Node:
        if self.peek().kind == "end":
            raise FormulaError("Formül boş", 1)
        node = self.comparison()
        tok = self.peek()
        if tok.kind != "end":
            raise FormulaError(f"Beklenmeyen {_describe(tok)}", tok.pos)
        return node

    def comparison(self) -> Node:
        a = self.additive()
        if self.peek().kind == "op" and self.peek().value in CMP:
            op = self.take()
            b = self.additive()
            if self.peek().kind == "op" and self.peek().value in CMP:
                raise FormulaError("Karşılaştırmalar zincirlenemez; Eğer kullanın", self.peek().pos)
            return Cmp(op.pos, op.value, a, b)
        return a

    def additive(self) -> Node:
        node = self.multiplicative()
        while self.is_op("+", "-"):
            op = self.take()
            node = Bin(op.pos, op.value, node, self.multiplicative())
        return node

    def multiplicative(self) -> Node:
        node = self.unary()
        while self.is_op("*", "/"):
            op = self.take()
            node = Bin(op.pos, op.value, node, self.unary())
        return node

    def unary(self) -> Node:
        if self.is_op("-", "+"):
            op = self.take()
            self.enter(op.pos)
            x = self.unary()
            self.depth -= 1
            return Neg(op.pos, x) if op.value == "-" else x
        return self.primary()

    def _close(self, opened: Token) -> None:
        if self.is_op(")"):
            self.take()
            self.depth -= 1
            return
        tok = self.peek()
        if tok.kind == "end":
            raise FormulaError("Parantez kapanmamış", opened.pos)
        raise FormulaError(f"Beklenmeyen {_describe(tok)}", tok.pos)

    def primary(self) -> Node:
        tok = self.peek()
        if tok.kind == "num":
            self.take()
            return Num(tok.pos, tok.value)
        if tok.kind == "str":
            self.take()
            return Str(tok.pos, tok.value)
        if tok.kind == "field":
            self.take()
            return Field(tok.pos, tok.value, tok.start, tok.end)
        if tok.kind == "name":
            self.take()
            key = fold(tok.value)
            if self.is_op("("):
                fn = FUNCTIONS.get(key)
                if fn is None:
                    raise FormulaError(f"Bilinmeyen fonksiyon {tok.value}", tok.pos)
                opened = self.take()
                self.enter(opened.pos)
                args: list[Node] = []
                if not self.is_op(")"):
                    args.append(self.comparison())
                    while self.is_op(";"):
                        self.take()
                        args.append(self.comparison())
                self._close(opened)
                return Call(tok.pos, fn, args)
            if key == NULL_WORD:
                return Null(tok.pos)
            if key in FUNCTIONS:
                raise FormulaError(f"{FUNCTION_TITLE[FUNCTIONS[key]]} parantezle yazılır", tok.pos)
            raise FormulaError(f"Bilinmeyen ad {tok.value}; alan köşeli parantezle yazılır: [{tok.value}]", tok.pos)
        if self.is_op("("):
            opened = self.take()
            self.enter(opened.pos)
            node = self.comparison()
            self._close(opened)
            return node
        if tok.kind == "end":
            raise FormulaError("Formül eksik bitti", tok.pos)
        raise FormulaError(f"Beklenmeyen {_describe(tok)}", tok.pos)


def parse(text: str) -> Node:
    if len(text) > MAX_LENGTH:
        raise FormulaError(f"Formül en çok {MAX_LENGTH} karakter olabilir", MAX_LENGTH + 1)
    return _Parser(tokenize(text)).parse()


def walk(node: Node):
    yield node
    for child in (getattr(node, "x", None), getattr(node, "a", None), getattr(node, "b", None), *getattr(node, "args", ())):
        if child is not None:
            yield from walk(child)


def fields(node: Node) -> list[Field]:
    return [n for n in walk(node) if isinstance(n, Field)]


# --- tür denetimi ---------------------------------------------------------------------------------------------------------------------------
def _title(kind: str) -> str:
    return KIND_TITLE[kind]


def _check(node: Node) -> str:
    node.kind = _kind(node)
    return node.kind


def _kind(node: Node) -> str:
    if isinstance(node, Num):
        return NUMBER
    if isinstance(node, Str):
        return TEXT
    if isinstance(node, Null):
        return NULL
    if isinstance(node, Field):
        return node.ref.kind
    if isinstance(node, Neg):
        k = _check(node.x)
        if k not in (NUMBER, NULL):
            raise FormulaError(f"Eksi yalnız sayıda kullanılır ({_title(k)})", node.pos)
        return k
    if isinstance(node, Bin):
        ka, kb = _check(node.a), _check(node.b)
        if NULL in (ka, kb):
            other = kb if ka == NULL else ka
            if other in (TEXT, BOOL):
                raise FormulaError(f"{_title(other).capitalize()} ile işlem yapılamaz", node.pos)
            return NUMBER if other == NULL else other
        if ka == kb == NUMBER:
            return NUMBER
        if node.op in ("+", "-") and ka == DATE and kb == NUMBER:
            return DATE
        if node.op == "+" and ka == NUMBER and kb == DATE:
            return DATE
        if node.op == "-" and ka == kb == DATE:
            return NUMBER  # gün farkı
        raise FormulaError(f"{_title(ka).capitalize()} ile {_title(kb)} {VERB[node.op]}", node.pos)
    if isinstance(node, Cmp):
        ka, kb = _check(node.a), _check(node.b)
        if NULL in (ka, kb):
            if node.op not in ("=", "<>"):
                raise FormulaError("Boş yalnız = ve ≠ ile karşılaştırılır", node.pos)
            if ka == kb == NULL:
                raise FormulaError("Boş boşla karşılaştırılamaz", node.pos)
            return BOOL
        if ka != kb:
            raise FormulaError(f"{_title(ka).capitalize()} ile {_title(kb)} karşılaştırılamaz", node.pos)
        if ka == BOOL and node.op not in ("=", "<>"):
            raise FormulaError("Evet/hayır yalnız = ve ≠ ile karşılaştırılır", node.pos)
        return BOOL
    if isinstance(node, Call):
        return _call_kind(node)
    raise FormulaError("Geçersiz ifade", node.pos)  # pragma: no cover


def _count(node: Call, n: int, word: str) -> None:
    if len(node.args) != n:
        raise FormulaError(f"{FUNCTION_TITLE[node.fn]} {word} değer alır", node.pos)


def _call_kind(node: Call) -> str:
    title = FUNCTION_TITLE[node.fn]
    if node.fn == "if":
        _count(node, 3, "üç")
        kc, ka, kb = (_check(a) for a in node.args)
        if kc != BOOL:
            raise FormulaError(f"{title}'in koşulu karşılaştırma ya da evet/hayır alanı olmalı", node.args[0].pos)
        if ka == kb == NULL:
            raise FormulaError(f"{title}'in iki değeri de boş olamaz", node.pos)
        if NULL not in (ka, kb) and ka != kb:
            raise FormulaError(f"{title}'in iki değeri aynı türde olmalı ({_title(ka)} ve {_title(kb)})", node.args[2].pos)
        return kb if ka == NULL else ka
    if node.fn in ("min", "max"):
        if len(node.args) < 2:
            raise FormulaError(f"{title} en az iki değer alır", node.pos)
        if len(node.args) > MAX_ARGS:
            raise FormulaError(f"{title} en çok {MAX_ARGS} değer alır", node.pos)
        kinds = {_check(a) for a in node.args} - {NULL}
        if not kinds:
            raise FormulaError(f"{title}'ün değerleri boş olamaz", node.pos)
        if len(kinds) > 1 or kinds - {NUMBER, DATE}:
            raise FormulaError(f"{title} yalnız sayı ya da yalnız tarih alır", node.pos)
        return kinds.pop()
    if node.fn == "round":
        _count(node, 2, "iki")
        k = _check(node.args[0])
        digits = node.args[1]
        _check(digits)
        if k not in (NUMBER, NULL):
            raise FormulaError(f"{title} yalnız sayı yuvarlar ({_title(k)})", node.args[0].pos)
        if not isinstance(digits, Num) or digits.value != digits.value.to_integral_value() or digits.value > MAX_ROUND:
            raise FormulaError(f"{title}'nın basamağı 0–{MAX_ROUND} arası tam sayı olmalı", digits.pos)
        return NUMBER
    if node.fn == "datediff":
        _count(node, 2, "iki")
        kinds = [_check(a) for a in node.args]
        if any(k not in (DATE, NULL) for k in kinds):
            raise FormulaError(f"{title} iki tarih alır", node.pos)
        return NUMBER
    raise FormulaError(f"Bilinmeyen fonksiyon {node.fn}", node.pos)  # pragma: no cover


# --- formül ---------------------------------------------------------------------------------------------------------------------------------
Lookup = Callable[[str], "Ref | None"]


@dataclass
class Formula:
    text: str
    tree: Node
    kind: str
    refs: list[Ref]

    @property
    def result_kind(self) -> str:
        return RESULT_KINDS[self.kind]

    def rewrite(self, render: Callable[[Ref], str]) -> str:
        """Metin, alan yazımları değiştirilerek (kanonik: alan adı; gösterim: güncel etiket); öteki yazım aynen kalır."""
        out, last = [], 0
        for f in sorted(fields(self.tree), key=lambda x: x.start):
            out += [self.text[last:f.start], f"[{render(f.ref)}]"]
            last = f.end
        out.append(self.text[last:])
        return "".join(out)

    def canonical(self) -> str:
        return self.rewrite(lambda r: r.name)

    def display(self) -> str:
        return self.rewrite(lambda r: r.label or r.name)


def analyze(text: str, lookup: Lookup) -> Formula:
    """Ayrıştırır, alanları çözer ve türü bulur; hatada FormulaError."""
    tree = parse(text)
    refs: dict[str, Ref] = {}
    for f in fields(tree):
        ref = lookup(f.raw)
        if ref is None:
            raise FormulaError(f"Bilinmeyen alan [{f.raw}]", f.pos)
        f.ref = ref
        refs.setdefault(ref.name, ref)
    kind = _check(tree)
    if kind == NULL:
        raise FormulaError("Formülün sonucu yalnız boş olamaz", 1)
    return Formula(text, tree, kind, list(refs.values()))


# --- SQL'e derleme --------------------------------------------------------------------------------------------------------------------------
# Sonucun SQLAlchemy türü (yalnız tür bilgisi; SQL'de değer FLOAT hesaplanır). Sayı Numeric: sorgu kurucunun tür eşlemesi Numeric'e bakar
# (SQLAlchemy 2.1'de Float, Numeric'ten türemez).
SA_TYPES = {NUMBER: lambda: sa.Numeric(38, 10, asdecimal=False), DATE: sa.Date, TEXT: sa.Unicode, BOOL: sa.Boolean}
_SQL_CMP = {"=": lambda a, b: a == b, "<>": lambda a, b: a != b, "<": lambda a, b: a < b, ">": lambda a, b: a > b,
            "<=": lambda a, b: a <= b, ">=": lambda a, b: a >= b}
_DAY = sa.literal_column("day")


class Compiler:
    """Ağacı SQL ifadesine çevirir. column(ref): alanın SQL ifadesi (kolon, ilişkili kolon ya da başka hesaplanan alanın ifadesi)."""

    def __init__(self, column: Callable[[Ref], sa.ColumnElement]):
        self.column = column

    def expression(self, formula: Formula) -> sa.ColumnElement:
        expr = self.value(formula.tree)
        if formula.kind == BOOL:
            return expr  # zaten BIT
        return sa.type_coerce(expr, SA_TYPES[formula.kind]())

    # değer ------------------------------------------------------------------
    def value(self, node: Node) -> sa.ColumnElement:
        if isinstance(node, Num):
            return sa.literal(float(node.value), sa.Float())
        if isinstance(node, Str):
            return sa.literal(node.value, sa.Unicode())
        if isinstance(node, Null):
            return sa.null()
        if isinstance(node, Field):
            expr = self.column(node.ref)
            if node.kind == NUMBER:
                return sa.cast(expr, sa.Float())
            if node.kind == DATE:
                return sa.cast(expr, sa.Date())
            return expr
        if isinstance(node, Neg):
            return sa.null() if node.kind == NULL else -self.value(node.x)
        if isinstance(node, Bin):
            return self._bin(node)
        if isinstance(node, Cmp):
            p = self.predicate(node)
            return sa.cast(sa.case((p, sa.literal_column("1")), (sa.not_(p), sa.literal_column("0"))), sa.Boolean())
        if isinstance(node, Call):
            return self._call(node)
        raise FormulaError("Geçersiz ifade", node.pos)  # pragma: no cover

    def _bin(self, node: Bin) -> sa.ColumnElement:
        if NULL in (node.a.kind, node.b.kind):
            return sa.null()
        a, b = self.value(node.a), self.value(node.b)
        ka, kb = node.a.kind, node.b.kind
        if DATE in (ka, kb) and node.kind == DATE:
            day, days = (a, b) if ka == DATE else (b, a)
            n = sa.cast(days, sa.Integer())
            return sa.func.dateadd(_DAY, -n if node.op == "-" else n, day)
        if ka == kb == DATE:
            return sa.cast(sa.func.datediff(_DAY, b, a), sa.Float())
        if node.op == "+":
            return a + b
        if node.op == "-":
            return a - b
        if node.op == "*":
            return a * b
        return a / sa.func.nullif(b, 0)  # sıfıra bölme boş

    def _call(self, node: Call) -> sa.ColumnElement:
        if node.fn == "if":
            cond, yes, no = node.args
            return sa.case((self.predicate(cond), self.value(yes)), else_=self.value(no))
        if node.fn in ("min", "max"):
            items = [self.value(a) for a in node.args if a.kind != NULL]
            return self._fold(items, node.fn)
        if node.fn == "round":
            x, digits = node.args
            if x.kind == NULL:
                return sa.null()
            return sa.func.round(self.value(x), sa.literal_column(str(int(digits.value))))
        if node.fn == "datediff":
            if NULL in (node.args[0].kind, node.args[1].kind):
                return sa.null()
            a, b = (self.value(x) for x in node.args)
            return sa.cast(sa.func.datediff(_DAY, a, b), sa.Float())
        raise FormulaError(f"Bilinmeyen fonksiyon {node.fn}", node.pos)  # pragma: no cover

    def _fold(self, items: list[sa.ColumnElement], fn: str) -> sa.ColumnElement:
        """En küçük / en büyük: dengeli ikili CASE ağacı; boş değer atlanır (ikisi de boşsa boş)."""
        if len(items) == 1:
            return items[0]
        mid = len(items) // 2
        a, b = self._fold(items[:mid], fn), self._fold(items[mid:], fn)
        better = a <= b if fn == "min" else a >= b
        return sa.case((sa.or_(b.is_(None), better), a), else_=b)

    # koşul ------------------------------------------------------------------
    def predicate(self, node: Node) -> sa.ColumnElement:
        if isinstance(node, Cmp):
            if NULL in (node.a.kind, node.b.kind):
                other = self.value(node.b if node.a.kind == NULL else node.a)
                return other.is_(None) if node.op == "=" else other.is_not(None)
            a, b = self.value(node.a), self.value(node.b)
            if node.a.kind == TEXT:
                a = a.collate(TURKISH)
            return _SQL_CMP[node.op](a, b)
        return self.value(node) == sa.literal_column("1")
