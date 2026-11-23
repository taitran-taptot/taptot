"""Đọc pg_dump schema-only và trả về cấu trúc bảng/cột/khóa/index đang có hiệu lực."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCHEMA_DUMP = ROOT / "tmp" / "taptot-schema-only.sql"

# Đối tượng còn trong dump nhưng đã bị migration 054/059 xóa.
DROPPED_TABLES = {"shop_finance_settings"}
DROPPED_COLUMNS = {
    ("shop_products", "cost_vnd"),
    ("shop_products", "marketing_vnd"),
    ("knowledge_articles", "published_at"),
}

TYPE_SHORT = [
    ("character varying", "varchar"),
    ("timestamp with time zone", "timestamptz"),
    ("timestamp without time zone", "timestamp"),
    ("double precision", "double"),
    ("character(", "char("),
]


@dataclass
class Column:
    name: str
    type: str
    nullable: bool
    default: str = ""
    pk: bool = False
    unique: bool = False
    fk: str = ""
    checks: list[str] = field(default_factory=list)


@dataclass
class Table:
    name: str
    columns: dict[str, Column] = field(default_factory=dict)
    pk: list[str] = field(default_factory=list)
    uniques: list[list[str]] = field(default_factory=list)
    fks: list[dict] = field(default_factory=list)
    checks: list[str] = field(default_factory=list)
    indexes: list[str] = field(default_factory=list)


def _short_type(t: str) -> str:
    for long, short in TYPE_SHORT:
        t = t.replace(long, short)
    return t


def _clean_default(d: str) -> str:
    d = re.sub(r"::[a-z ]+(\[\])?(\([0-9,]+\))?", "", d)
    if d.startswith("nextval("):
        return "serial (tự tăng)"
    return d


def _split_cols(s: str) -> list[str]:
    return [c.strip().strip('"') for c in s.split(",") if c.strip()]


def parse(path: Path = SCHEMA_DUMP) -> dict[str, Table]:
    sql = path.read_text(encoding="utf-8")
    tables: dict[str, Table] = {}

    for m in re.finditer(r"CREATE TABLE public\.(\w+) \((.*?)\n\);", sql, re.S):
        tname = m.group(1)
        if tname in DROPPED_TABLES:
            continue
        t = Table(tname)
        for raw in m.group(2).split("\n"):
            line = raw.strip().rstrip(",")
            if not line:
                continue
            if line.startswith("CONSTRAINT"):
                cm = re.match(r"CONSTRAINT \w+ CHECK \((.*)\)$", line)
                if cm:
                    t.checks.append(_pretty_check(cm.group(1)))
                continue
            cm = re.match(r"(\w+) (.+?)( DEFAULT (.+?))?( NOT NULL)?$", line)
            if not cm:
                continue
            cname = cm.group(1)
            if (tname, cname) in DROPPED_COLUMNS:
                continue
            t.columns[cname] = Column(
                name=cname,
                type=_short_type(cm.group(2)),
                nullable=not cm.group(5),
                default=_clean_default(cm.group(4) or ""),
            )
        tables[tname] = t

    for m in re.finditer(
        r"ALTER TABLE ONLY public\.(\w+) ALTER COLUMN (\w+) SET DEFAULT (.+?);", sql
    ):
        t = tables.get(m.group(1))
        if t and m.group(2) in t.columns:
            t.columns[m.group(2)].default = _clean_default(m.group(3))

    for m in re.finditer(
        r"ALTER TABLE ONLY public\.(\w+)\s+ADD CONSTRAINT (\w+) (.+?);", sql, re.S
    ):
        t = tables.get(m.group(1))
        if not t:
            continue
        body = " ".join(m.group(3).split())
        if body.startswith("PRIMARY KEY"):
            t.pk = _split_cols(re.search(r"\((.*?)\)", body).group(1))
        elif body.startswith("UNIQUE"):
            t.uniques.append(_split_cols(re.search(r"\((.*?)\)", body).group(1)))
        elif body.startswith("FOREIGN KEY"):
            fm = re.match(
                r"FOREIGN KEY \((.*?)\) REFERENCES public\.(\w+)\((.*?)\)(.*)", body
            )
            if fm:
                on_delete = re.search(r"ON DELETE (SET NULL|CASCADE|RESTRICT|NO ACTION)", fm.group(4))
                t.fks.append(
                    {
                        "cols": _split_cols(fm.group(1)),
                        "ref_table": fm.group(2),
                        "ref_cols": _split_cols(fm.group(3)),
                        "on_delete": on_delete.group(1) if on_delete else "NO ACTION",
                    }
                )
        elif body.startswith("CHECK"):
            t.checks.append(_pretty_check(body[len("CHECK ("):-1]))

    for m in re.finditer(
        r"CREATE (UNIQUE )?INDEX (\w+) ON public\.(\w+) USING \w+ \((.*?)\)( WHERE .+?)?;",
        sql,
    ):
        t = tables.get(m.group(3))
        if not t:
            continue
        cols = m.group(4)
        if any(c in cols for (tb, c) in DROPPED_COLUMNS if tb == t.name):
            continue
        kind = "UNIQUE INDEX" if m.group(1) else "INDEX"
        where = _clean_default((m.group(5) or "").strip())
        t.indexes.append(f"{kind} {m.group(2)} ({cols}) {where}".strip())
        if m.group(1) and "," not in cols and not where:
            col = cols.strip()
            if col in t.columns:
                t.columns[col].unique = True

    for t in tables.values():
        for c in t.pk:
            if c in t.columns:
                t.columns[c].pk = True
        for u in t.uniques:
            if len(u) == 1 and u[0] in t.columns:
                t.columns[u[0]].unique = True
        for fk in t.fks:
            if len(fk["cols"]) == 1 and fk["cols"][0] in t.columns:
                t.columns[fk["cols"][0]].fk = (
                    f"{fk['ref_table']}.{fk['ref_cols'][0]} (ON DELETE {fk['on_delete']})"
                )
        for chk in t.checks:
            for cname, col in t.columns.items():
                if re.search(rf"\b{cname}\b", chk):
                    col.checks.append(chk)

    return dict(sorted(tables.items()))


def _pretty_check(expr: str) -> str:
    expr = re.sub(r"::(text|character varying)(\[\])?", "", expr)
    any_match = re.search(r"\((\w+)\) = ANY", expr)
    if any_match:
        values = ", ".join(re.findall(r"'[^']*'", expr))
        return f"{any_match.group(1)} IN ({values})"
    return expr.replace("(", "").replace(")", "").strip()


if __name__ == "__main__":
    tabs = parse()
    print(len(tabs), "bảng,", sum(len(t.columns) for t in tabs.values()), "cột")
    for t in tabs.values():
        print(f"- {t.name}: {len(t.columns)} cột, FK={len(t.fks)}, idx={len(t.indexes)}, check={t.checks}")
