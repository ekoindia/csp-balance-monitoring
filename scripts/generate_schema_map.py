"""Generate a standalone, searchable database map from the current Django models."""

# Embedded HTML, CSS, and JavaScript intentionally exceed Python's line-length limit.
# ruff: noqa: E501

from __future__ import annotations

import html
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")

import django  # noqa: E402

django.setup()

from django.apps import apps  # noqa: E402

APP_LABELS = ("csp", "api", "bankflow", "learning", "autopilot")
APP_TITLES = {
    "csp": "CSP core",
    "api": "API access",
    "bankflow": "Bankflow",
    "learning": "Learning loop",
    "autopilot": "Agent harness",
}


def field_type(field) -> str:
    """Return a readable DB-style type without connecting to the database."""
    kind = field.get_internal_type()
    if field.is_relation and field.related_model:
        target = field.target_field
        return field_type(target)
    if kind in {"AutoField", "BigAutoField", "SmallAutoField"}:
        return "bigint" if kind == "BigAutoField" else "integer"
    if kind == "CharField":
        return f"varchar({field.max_length})"
    if kind == "DecimalField":
        return f"numeric({field.max_digits},{field.decimal_places})"
    return {
        "BigIntegerField": "bigint",
        "PositiveBigIntegerField": "bigint",
        "SmallIntegerField": "smallint",
        "PositiveIntegerField": "integer",
        "PositiveSmallIntegerField": "smallint",
        "IntegerField": "integer",
        "TextField": "text",
        "BooleanField": "boolean",
        "DateField": "date",
        "DateTimeField": "timestamptz",
        "TimeField": "time",
        "JSONField": "jsonb",
        "FloatField": "double precision",
        "UUIDField": "uuid",
        "BinaryField": "bytea",
        "EmailField": f"varchar({field.max_length})",
        "URLField": f"varchar({field.max_length})",
    }.get(kind, kind)


def build_schema() -> list[dict]:
    models = [
        model
        for label in APP_LABELS
        for model in apps.get_app_config(label).get_models(include_auto_created=True)
    ]
    tables = []
    for model in models:
        fields = []
        for field in model._meta.local_fields:
            relation = None
            if field.is_relation and field.related_model:
                relation = {
                    "table": field.related_model._meta.db_table,
                    "column": field.target_field.column,
                    "on_delete": getattr(field.remote_field.on_delete, "__name__", ""),
                }
            fields.append(
                {
                    "name": field.column,
                    "type": field_type(field),
                    "primary_key": field.primary_key,
                    "nullable": field.null,
                    "unique": field.unique,
                    "relation": relation,
                }
            )
        constraints = [
            {
                "name": constraint.name,
                "fields": list(constraint.fields),
                "kind": type(constraint).__name__.replace("Constraint", ""),
            }
            for constraint in model._meta.constraints
        ]
        indexes = [
            {"name": index.name, "fields": list(index.fields)}
            for index in model._meta.indexes
        ]
        tables.append(
            {
                "app": model._meta.app_label,
                "model": model.__name__,
                "table": model._meta.db_table,
                "fields": fields,
                "constraints": constraints,
                "indexes": indexes,
            }
        )
    return tables


def render(tables: list[dict]) -> str:
    incoming: dict[str, list[str]] = {table["table"]: [] for table in tables}
    for table in tables:
        for field in table["fields"]:
            relation = field["relation"]
            if relation and relation["table"] in incoming:
                incoming[relation["table"]].append(f"{table['table']}.{field['name']}")
    for table in tables:
        table["incoming"] = incoming[table["table"]]

    schema_json = json.dumps(tables, ensure_ascii=False).replace("</", "<\\/")
    groups = []
    for label in APP_LABELS:
        members = [table for table in tables if table["app"] == label]
        cards = "".join(
            f'<button class="table-card" data-table="{html.escape(t["table"], quote=True)}" '
            f'data-app="{label}" type="button"><strong>{html.escape(t["table"])}</strong>'
            f'<span>{len(t["fields"])} fields · '
            f'{sum(bool(f["relation"]) for f in t["fields"])} links</span></button>'
            for t in members
        )
        groups.append(
            f'<section class="domain" data-domain="{label}"><h2>{APP_TITLES[label]}'
            f'<small>{len(members)} tables</small></h2><div class="cards">{cards}</div></section>'
        )
    return PAGE.replace("__COUNT__", str(len(tables))).replace(
        "__GROUPS__", "".join(groups)
    ).replace("__SCHEMA__", schema_json).replace(
        "51 models across 5 apps", f"{len(tables)} tables across {len(APP_LABELS)} apps"
    )


def render_markdown(tables: list[dict]) -> str:
    lines = [
        "# Database schema",
        "",
        f"Generated from current Django model definitions: **{len(tables)} project tables** "
        f"across {len(APP_LABELS)} apps, including auto-created many-to-many join tables.",
        "Regenerate with `uv run python scripts/generate_schema_map.py`.",
        "This describes the code schema; the live database reflects only migrations that have been applied.",
        "Django built-ins and dbt-created reporting tables are outside this model list.",
        "Use [the interactive map](database-map.html) to search tables and follow foreign keys.",
        "",
        "Money fields use fixed-precision numeric types. Foreign-key arrows point from the local "
        "column to the referenced table/column. Nullable reflects the Django model definition.",
        "",
    ]
    for label in APP_LABELS:
        members = [table for table in tables if table["app"] == label]
        lines.extend([f"## {APP_TITLES[label]} ({len(members)} tables)", ""])
        for table in members:
            lines.extend(
                [
                    f"### `{table['table']}` — {table['model']}",
                    "",
                    "| Column | Type | Rules / relationship |",
                    "|---|---|---|",
                ]
            )
            for field in table["fields"]:
                rules = []
                if field["primary_key"]:
                    rules.append("PK")
                if field["relation"]:
                    rel = field["relation"]
                    rules.append(f"FK → `{rel['table']}.{rel['column']}` ({rel['on_delete']})")
                if field["unique"] and not field["primary_key"]:
                    rules.append("unique")
                if field["nullable"]:
                    rules.append("nullable")
                lines.append(
                    f"| `{field['name']}` | `{field['type']}` | "
                    f"{'; '.join(rules) if rules else '—'} |"
                )
            if table["constraints"]:
                lines.extend(["", "**Constraints**"])
                for constraint in table["constraints"]:
                    columns = ", ".join(f"`{col}`" for col in constraint["fields"])
                    lines.append(f"- {constraint['kind']}: {columns} (`{constraint['name']}`)")
            if table["indexes"]:
                lines.extend(["", "**Indexes**"])
                for index in table["indexes"]:
                    columns = ", ".join(f"`{col}`" for col in index["fields"])
                    lines.append(f"- {columns} (`{index['name']}`)")
            lines.append("")
    return "\n".join(lines)


PAGE = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Database map · Average Balance Tracker</title>
<style>
:root{color-scheme:light dark;--bg:#f5f7fb;--panel:#fff;--ink:#17243b;--muted:#60708a;--line:#dce4ef;--blue:#2563eb;--soft:#eaf1ff;--green:#14804a;--amber:#a35c00}
@media(prefers-color-scheme:dark){:root{--bg:#101827;--panel:#172235;--ink:#edf3ff;--muted:#9baac2;--line:#2c3c55;--blue:#86aaff;--soft:#203452;--green:#67d99b;--amber:#ffc56b}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,Segoe UI,sans-serif}
header{padding:28px clamp(16px,4vw,56px) 18px;background:linear-gradient(120deg,var(--soft),transparent 70%)}h1{margin:0;font-size:clamp(24px,3vw,36px)}header p{max-width:850px;color:var(--muted);margin:8px 0}
.summary{display:flex;gap:10px;flex-wrap:wrap;margin-top:16px}.chip{border:1px solid var(--line);border-radius:99px;padding:5px 12px;background:var(--panel);font-size:13px}
main{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(330px,.85fr);gap:18px;padding:18px clamp(12px,3vw,40px) 40px;align-items:start}.browser,.detail{background:var(--panel);border:1px solid var(--line);border-radius:18px;box-shadow:0 10px 28px #1020400b}.browser{padding:16px}.toolbar{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:16px}input,select{font:inherit;border:1px solid var(--line);border-radius:10px;padding:10px 12px;background:var(--panel);color:var(--ink)}input{flex:1;min-width:180px}.domain{border-top:1px solid var(--line);padding:15px 0}.domain h2{font-size:16px;margin:0 0 10px;display:flex;justify-content:space-between}.domain small{color:var(--muted);font-weight:400}.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:8px}.table-card{text-align:left;border:1px solid var(--line);border-radius:11px;background:var(--panel);color:var(--ink);padding:10px 12px;cursor:pointer;min-width:0}.table-card:hover,.table-card.active{border-color:var(--blue);background:var(--soft)}.table-card strong{display:block;font:600 12px/1.4 ui-monospace,Consolas,monospace;overflow-wrap:anywhere}.table-card span{display:block;color:var(--muted);font-size:12px;margin-top:4px}.detail{position:sticky;top:12px;padding:18px;max-height:calc(100vh - 24px);overflow:auto}.detail h2{font:700 18px ui-monospace,Consolas,monospace;margin:0 0 4px;overflow-wrap:anywhere}.sub{color:var(--muted);font-size:13px}.detail h3{font-size:14px;margin:20px 0 7px}.field{display:grid;grid-template-columns:minmax(105px,1fr) auto;gap:4px 12px;padding:8px 0;border-bottom:1px solid var(--line);font:12px/1.4 ui-monospace,Consolas,monospace}.fname{overflow-wrap:anywhere}.type{color:var(--muted);text-align:right}.tag{font:600 10px system-ui;padding:2px 6px;border-radius:5px;margin-left:5px}.pk{color:var(--amber);background:#a35c0016}.fk{color:var(--blue);background:#2563eb18}.nullable{color:var(--muted)}.relation{display:block;text-align:left;border:1px solid var(--line);border-radius:8px;padding:7px 9px;margin:5px 0;background:var(--panel);color:var(--blue);font:12px ui-monospace,Consolas,monospace;cursor:pointer;overflow-wrap:anywhere}.empty{color:var(--muted);padding:25px 4px}.note{margin:14px 0 0;color:var(--muted);font-size:12px}
@media(max-width:900px){main{grid-template-columns:1fr}.detail{position:static;max-height:none;grid-row:1}}
</style></head><body>
<header><h1>Database map</h1><p>Browse the project’s Django schema by domain. Select a table to see its columns, primary key, foreign keys, indexes, unique constraints, and related tables.</p><div class="summary"><span class="chip"><b>__COUNT__</b> project tables</span><span class="chip">Columns, relationships, constraints, and indexes</span><span class="chip">Generated from Django model definitions</span></div></header>
<main><section class="browser"><div class="toolbar"><input id="search" type="search" placeholder="Search tables, columns, or models…" aria-label="Search schema"><select id="domain" aria-label="Filter by domain"><option value="">All domains</option><option value="csp">CSP core</option><option value="api">API access</option><option value="bankflow">Bankflow</option><option value="learning">Learning loop</option><option value="autopilot">Agent harness</option></select></div>__GROUPS__</section><aside class="detail" id="detail" aria-live="polite"><div class="empty">Choose a table to inspect its columns and relationships.</div></aside></main>
<script>
const schema=__SCHEMA__;
const byName=new Map(schema.map(t=>[t.table,t]));
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function show(name){const t=byName.get(name);if(!t)return;document.querySelectorAll('.table-card').forEach(b=>b.classList.toggle('active',b.dataset.table===name));
 const fields=t.fields.map(f=>`<div class="field"><span class="fname">${esc(f.name)}${f.primary_key?'<i class="tag pk">PK</i>':''}${f.relation?'<i class="tag fk">FK</i>':''}${f.nullable?'<i class="tag nullable">NULL</i>':''}</span><span class="type">${esc(f.type)}</span></div>`).join('');
 const outgoing=t.fields.filter(f=>f.relation).map(f=>`<button class="relation" data-go="${esc(f.relation.table)}">${esc(f.name)} → ${esc(f.relation.table)}.${esc(f.relation.column)} <span class="nullable">(${esc(f.relation.on_delete)})</span></button>`).join('')||'<p class="sub">No foreign keys.</p>';
 const incoming=t.incoming.map(ref=>{const target=ref.split('.')[0];return `<button class="relation" data-go="${esc(target)}">← ${esc(ref)}</button>`}).join('')||'<p class="sub">No project tables reference this table.</p>';
 const constraints=t.constraints.map(c=>`<div class="field"><span>${esc(c.kind)}: ${esc(c.fields.join(', '))}</span><span class="type">${esc(c.name)}</span></div>`).join('')||'<p class="sub">No explicit model constraints.</p>';
 const indexes=t.indexes.map(i=>`<div class="field"><span>${esc(i.fields.join(', '))}</span><span class="type">${esc(i.name)}</span></div>`).join('')||'<p class="sub">No explicit model indexes.</p>';
 document.getElementById('detail').innerHTML=`<h2>${esc(t.table)}</h2><div class="sub">${esc(t.app)} · ${esc(t.model)} · ${t.fields.length} columns</div><h3>Columns</h3>${fields}<h3>Foreign keys out</h3>${outgoing}<h3>Referenced by</h3>${incoming}<h3>Unique constraints</h3>${constraints}<h3>Indexes</h3>${indexes}<p class="note">“on delete” shows the Django relationship behavior. Actual database state depends on migrations applied to the target database.</p>`;
 document.querySelectorAll('[data-go]').forEach(b=>b.addEventListener('click',()=>show(b.dataset.go)));
}
function filter(){const q=document.getElementById('search').value.toLowerCase(),app=document.getElementById('domain').value;document.querySelectorAll('.table-card').forEach(b=>{const t=byName.get(b.dataset.table), hay=[t.table,t.model,...t.fields.map(f=>f.name)].join(' ').toLowerCase();b.hidden=!!(app&&t.app!==app)||!!(q&&!hay.includes(q));});document.querySelectorAll('.domain').forEach(d=>d.hidden=!!(app&&d.dataset.domain!==app)||!d.querySelector('.table-card:not([hidden])'));}
document.getElementById('search').addEventListener('input',filter);document.getElementById('domain').addEventListener('change',filter);
document.querySelectorAll('.table-card').forEach(b=>b.addEventListener('click',()=>show(b.dataset.table)));
</script></body></html>'''


if __name__ == "__main__":
    schema = build_schema()
    html_output = ROOT / "docs" / "database-map.html"
    markdown_output = ROOT / "docs" / "DATABASE-SCHEMA.md"
    html_output.write_text(render(schema), encoding="utf-8")
    markdown_output.write_text(render_markdown(schema), encoding="utf-8")
    print(f"Generated {html_output} and {markdown_output} with {len(schema)} model tables.")
