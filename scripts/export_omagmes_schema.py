from __future__ import annotations

"""Export the deployed omagmes schema as schema-only SQL using SELECT catalog reads.

Uses the application's already verified SQL connection and explicitly requests a
read-only transaction. Writes only the generated install script and object-count
manifest; never reads or exports application table rows.
"""

from collections import defaultdict, deque
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.production_repository import SQLServerProductionRepository

INSTALL_DIR = ROOT / "db" / "install"
SCHEMA = "omagmes"


def q(name: str) -> str:
    return "[" + name.replace("]", "]]" ) + "]"


def rows(cursor: Any, query: str, params: tuple[Any, ...] = ()) -> list[Any]:
    cursor.execute(query, params)
    return list(cursor.fetchall())


def type_sql(row: Any) -> str:
    type_name, max_length, precision, scale, type_schema = row
    name = str(type_name)
    if type_schema and str(type_schema) != "sys":
        return f"{q(str(type_schema))}.{q(name)}"
    if name in {"varchar", "char", "varbinary", "binary"}:
        length = "max" if int(max_length) == -1 else str(int(max_length))
        return f"{name}({length})"
    if name in {"nvarchar", "nchar"}:
        length = "max" if int(max_length) == -1 else str(int(max_length) // 2)
        return f"{name}({length})"
    if name in {"decimal", "numeric"}:
        return f"{name}({int(precision)},{int(scale)})"
    if name in {"datetime2", "datetimeoffset", "time"}:
        return f"{name}({int(scale)})"
    return name


def ordered_modules(modules: list[Any], dependencies: list[Any]) -> list[Any]:
    by_id = {int(item[0]): item for item in modules}
    edges: dict[int, set[int]] = defaultdict(set)
    indegree = {key: 0 for key in by_id}
    for referencing_id, referenced_id in dependencies:
        a, b = int(referencing_id), int(referenced_id)
        if a in by_id and b in by_id and a != b and a not in edges[b]:
            edges[b].add(a)
            indegree[a] += 1
    queue = deque(sorted(key for key, degree in indegree.items() if degree == 0))
    result = []
    while queue:
        key = queue.popleft()
        result.append(by_id[key])
        for child in sorted(edges[key]):
            indegree[child] -= 1
            if indegree[child] == 0:
                queue.append(child)
    if len(result) != len(modules):
        raise RuntimeError("Module dependency cycle detected; review required before generating installer.")
    return result


def main() -> None:
    repo = SQLServerProductionRepository()
    with repo._connection() as (_, cursor):
        lifecycle_columns = rows(cursor, """
            SELECT c.name,ty.name,c.is_nullable
            FROM sys.columns c
            JOIN sys.types ty ON ty.user_type_id=c.user_type_id
            JOIN sys.tables t ON t.object_id=c.object_id
            JOIN sys.schemas s ON s.schema_id=t.schema_id
            WHERE s.name=N'omagmes' AND t.name=N'Mould'
              AND c.name IN (N'CommissioningDate',N'RetirementDate')
        """)
        lifecycle_by_name = {str(item[0]): (str(item[1]), bool(item[2])) for item in lifecycle_columns}
        lifecycle_constraint_name = "CK_Mould_LifecycleDateOrder"
        if lifecycle_by_name and lifecycle_by_name != {
            "CommissioningDate": ("date", True),
            "RetirementDate": ("date", True),
        }:
            raise RuntimeError("Partial or incompatible Mould lifecycle columns; inspect migration state before exporting.")
        lifecycle_check = rows(cursor, """
            SELECT definition,is_disabled,is_not_trusted
            FROM sys.check_constraints
            WHERE parent_object_id IN (
                SELECT t.object_id FROM sys.tables t JOIN sys.schemas s ON s.schema_id=t.schema_id
                WHERE s.name=N'omagmes' AND t.name=N'Mould'
            )
              AND name=N'CK_Mould_LifecycleDateOrder'
        """)
        if bool(lifecycle_by_name) != bool(lifecycle_check):
            raise RuntimeError("Mould lifecycle columns and ordering constraint are out of sync; export stopped.")
        if lifecycle_check and (
            bool(lifecycle_check[0][1])
            or bool(lifecycle_check[0][2])
            or not all(term in str(lifecycle_check[0][0]) for term in ("CommissioningDate", "RetirementDate", ">="))
        ):
            raise RuntimeError("Mould lifecycle ordering constraint is disabled, untrusted, or incompatible; export stopped.")
        tables = rows(cursor, """
            SELECT t.object_id,t.name FROM sys.tables t JOIN sys.schemas s ON s.schema_id=t.schema_id
            WHERE s.name=? AND t.is_ms_shipped=0 ORDER BY t.name
        """, (SCHEMA,))
        table_ids = {int(item[0]): str(item[1]) for item in tables}
        cols = rows(cursor, """
            SELECT c.object_id,c.column_id,c.name,ty.name,c.max_length,c.precision,c.scale,ty_schema.name,
                   c.is_nullable,c.is_identity,CONVERT(nvarchar(100),ic.seed_value),CONVERT(nvarchar(100),ic.increment_value),
                   c.is_computed,cc.definition,cc.is_persisted,c.collation_name,dc.name,dc.definition,
                   c.is_rowguidcol,c.is_sparse,c.is_filestream
            FROM sys.columns c JOIN sys.tables t ON t.object_id=c.object_id
            JOIN sys.schemas s ON s.schema_id=t.schema_id
            JOIN sys.types ty ON ty.user_type_id=c.user_type_id
            JOIN sys.schemas ty_schema ON ty_schema.schema_id=ty.schema_id
            LEFT JOIN sys.identity_columns ic ON ic.object_id=c.object_id AND ic.column_id=c.column_id
            LEFT JOIN sys.computed_columns cc ON cc.object_id=c.object_id AND cc.column_id=c.column_id
            LEFT JOIN sys.default_constraints dc ON dc.parent_object_id=c.object_id AND dc.parent_column_id=c.column_id
            WHERE s.name=? ORDER BY t.name,c.column_id
        """, (SCHEMA,))
        pk_uq = rows(cursor, """
            SELECT kc.parent_object_id,kc.name,kc.type,i.index_id,i.type_desc,
                   STRING_AGG(QUOTENAME(c.name)+CASE WHEN ic.is_descending_key=1 THEN ' DESC' ELSE ' ASC' END,',')
                       WITHIN GROUP (ORDER BY ic.key_ordinal),i.is_padded,i.fill_factor,i.ignore_dup_key,
                   i.allow_row_locks,i.allow_page_locks,i.optimize_for_sequential_key
            FROM sys.key_constraints kc JOIN sys.indexes i ON i.object_id=kc.parent_object_id AND i.index_id=kc.unique_index_id
            JOIN sys.index_columns ic ON ic.object_id=i.object_id AND ic.index_id=i.index_id AND ic.key_ordinal>0
            JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
            JOIN sys.tables t ON t.object_id=kc.parent_object_id
            JOIN sys.schemas s ON s.schema_id=t.schema_id
            WHERE s.name=? GROUP BY kc.parent_object_id,kc.name,kc.type,i.index_id,i.type_desc,i.is_padded,
                i.fill_factor,i.ignore_dup_key,i.allow_row_locks,i.allow_page_locks,i.optimize_for_sequential_key
            ORDER BY kc.name
        """, (SCHEMA,))
        checks = rows(cursor, """
            SELECT cc.parent_object_id,cc.name,cc.definition,cc.is_disabled,cc.is_not_trusted
            FROM sys.check_constraints cc JOIN sys.tables t ON t.object_id=cc.parent_object_id
            JOIN sys.schemas s ON s.schema_id=t.schema_id WHERE s.name=? ORDER BY t.name,cc.name
        """, (SCHEMA,))
        exported_lifecycle_check = any(str(item[1]) == lifecycle_constraint_name for item in checks)
        if exported_lifecycle_check != bool(lifecycle_by_name):
            raise RuntimeError("Lifecycle ordering constraint was not captured in the schema catalog; export stopped.")
        fks = rows(cursor, """
            SELECT fk.object_id,fk.name,fk.parent_object_id,fk.referenced_object_id,fk.delete_referential_action_desc,
                   fk.update_referential_action_desc,fk.is_not_for_replication,fk.is_disabled,fk.is_not_trusted,
                   STRING_AGG(QUOTENAME(pc.name),',') WITHIN GROUP (ORDER BY fkc.constraint_column_id),
                   STRING_AGG(QUOTENAME(rc.name),',') WITHIN GROUP (ORDER BY fkc.constraint_column_id)
            FROM sys.foreign_keys fk JOIN sys.foreign_key_columns fkc ON fkc.constraint_object_id=fk.object_id
            JOIN sys.columns pc ON pc.object_id=fkc.parent_object_id AND pc.column_id=fkc.parent_column_id
            JOIN sys.columns rc ON rc.object_id=fkc.referenced_object_id AND rc.column_id=fkc.referenced_column_id
            JOIN sys.tables pt ON pt.object_id=fk.parent_object_id JOIN sys.schemas s ON s.schema_id=pt.schema_id
            WHERE s.name=? GROUP BY fk.object_id,fk.name,fk.parent_object_id,fk.referenced_object_id,
                fk.delete_referential_action_desc,fk.update_referential_action_desc,fk.is_not_for_replication,
                fk.is_disabled,fk.is_not_trusted ORDER BY fk.name
        """, (SCHEMA,))
        indexes = rows(cursor, """
            SELECT i.object_id,i.name,i.is_unique,i.type_desc,i.filter_definition,i.is_disabled,i.is_padded,
                   i.fill_factor,i.ignore_dup_key,i.allow_row_locks,i.allow_page_locks,i.optimize_for_sequential_key,
                   ds.name,(SELECT STRING_AGG(QUOTENAME(kc.name)+CASE WHEN kic.is_descending_key=1 THEN ' DESC' ELSE ' ASC' END,',')
                       WITHIN GROUP (ORDER BY kic.key_ordinal)
                    FROM sys.index_columns kic JOIN sys.columns kc ON kc.object_id=kic.object_id AND kc.column_id=kic.column_id
                    WHERE kic.object_id=i.object_id AND kic.index_id=i.index_id AND kic.is_included_column=0),
                   (SELECT STRING_AGG(QUOTENAME(ic2.name),',') WITHIN GROUP (ORDER BY iic.index_column_id)
                    FROM sys.index_columns iic JOIN sys.columns ic2 ON ic2.object_id=iic.object_id AND ic2.column_id=iic.column_id
                    WHERE iic.object_id=i.object_id AND iic.index_id=i.index_id AND iic.is_included_column=1)
            FROM sys.indexes i JOIN sys.tables t ON t.object_id=i.object_id JOIN sys.schemas s ON s.schema_id=t.schema_id
            JOIN sys.data_spaces ds ON ds.data_space_id=i.data_space_id
            JOIN sys.index_columns ic ON ic.object_id=i.object_id AND ic.index_id=i.index_id
            JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
            WHERE s.name=? AND i.index_id>0 AND i.is_primary_key=0 AND i.is_unique_constraint=0 AND i.type IN (1,2)
            GROUP BY i.object_id,i.index_id,i.name,i.is_unique,i.type_desc,i.filter_definition,i.is_disabled,i.is_padded,
                     i.fill_factor,i.ignore_dup_key,i.allow_row_locks,i.allow_page_locks,i.optimize_for_sequential_key,ds.name
            ORDER BY i.object_id,i.name
        """, (SCHEMA,))
        modules = rows(cursor, """
                     SELECT o.object_id,o.name,o.type,o.type_desc,m.definition,m.uses_ansi_nulls,m.uses_quoted_identifier,
                         CONVERT(int,OBJECTPROPERTYEX(o.object_id,'ExecIsInsteadOfTrigger')),
                         CONVERT(int,OBJECTPROPERTYEX(o.object_id,'ExecIsTriggerDisabled'))
                     FROM sys.objects o JOIN sys.schemas s ON s.schema_id=o.schema_id
                     JOIN sys.sql_modules m ON m.object_id=o.object_id
                    WHERE s.name=? AND RTRIM(o.type) IN ('V','TR','P','FN','IF','TF','FS','FT') AND o.is_ms_shipped=0
            ORDER BY o.type_desc,o.name
        """, (SCHEMA,))
        dependencies = rows(cursor, """
            SELECT sed.referencing_id,sed.referenced_id FROM sys.sql_expression_dependencies sed
            JOIN sys.objects o ON o.object_id=sed.referencing_id JOIN sys.schemas s ON s.schema_id=o.schema_id
            WHERE s.name=? AND sed.referenced_id IS NOT NULL
        """, (SCHEMA,))
        other_objects = rows(cursor, """
            SELECT o.type_desc,COUNT(*) FROM sys.objects o JOIN sys.schemas s ON s.schema_id=o.schema_id
            WHERE s.name=? AND o.is_ms_shipped=0 AND o.type NOT IN ('U','V','TR','P','FN','IF','TF','FS','FT','C','D','F','PK','UQ')
            GROUP BY o.type_desc
        """, (SCHEMA,))
        unsupported_indexes = rows(cursor, """
            SELECT i.name,i.type_desc FROM sys.indexes i JOIN sys.tables t ON t.object_id=i.object_id
            JOIN sys.schemas s ON s.schema_id=t.schema_id WHERE s.name=? AND i.index_id>0 AND i.type NOT IN (1,2)
        """, (SCHEMA,))
        if other_objects or unsupported_indexes:
            raise RuntimeError(f"Unsupported schema objects require manual scripting: other={other_objects}, indexes={unsupported_indexes}")
        sequences = rows(cursor, "SELECT COUNT(*) FROM sys.sequences q JOIN sys.schemas s ON s.schema_id=q.schema_id WHERE s.name=?", (SCHEMA,))[0][0]
        if sequences:
            raise RuntimeError("Schema-scoped sequences exist; extend exporter before generating the installer.")

    by_table: dict[int, list[Any]] = defaultdict(list)
    for item in cols:
        by_table[int(item[0])].append(item)
    lines = [
        "/* Canonical schema-only export from the deployed OMAG.omagmes catalog.",
        "   Generated by scripts/export_omagmes_schema.py using SELECT catalog reads.",
        "   Contains no operational rows, credentials, or protected dbo/PIS/historian objects. */",
        "SET NOCOUNT ON;", "SET XACT_ABORT ON;", "GO", "",
        "IF SCHEMA_ID(N'omagmes') IS NULL EXEC(N'CREATE SCHEMA [omagmes] AUTHORIZATION [dbo]');", "GO", "",
        "IF EXISTS (SELECT 1 FROM sys.objects WHERE schema_id=SCHEMA_ID(N'omagmes') AND is_ms_shipped=0)",
        "    THROW 51990, 'Target omagmes schema is not empty; use a new isolated database.', 1;", "GO", "",
        "/* Tables and columns */",
    ]
    for object_id, table_name in tables:
        definitions = []
        for c in by_table[int(object_id)]:
            (_, _, col_name, type_name, max_length, precision, scale, type_schema, nullable, identity,
             seed, increment, computed, computed_definition, persisted, collation, default_name,
             default_definition, rowguid, sparse, filestream) = c
            if sparse or filestream or rowguid:
                raise RuntimeError(f"Unsupported column property on {table_name}.{col_name}; manual review required.")
            if computed:
                definition = f"    {q(str(col_name))} AS {computed_definition}"
                if persisted:
                    definition += " PERSISTED"
            else:
                definition = f"    {q(str(col_name))} {type_sql((type_name,max_length,precision,scale,type_schema))}"
                if collation:
                    definition += f" COLLATE {collation}"
                definition += " NULL" if nullable else " NOT NULL"
                if identity:
                    definition += f" IDENTITY({seed},{increment})"
                if default_name:
                    definition += f" CONSTRAINT {q(str(default_name))} DEFAULT {default_definition}"
            definitions.append(definition)
        lines.extend([f"CREATE TABLE [omagmes].{q(str(table_name))} (", ",\n".join(definitions), ");", "GO", ""])
    lines.append("/* Primary keys and unique constraints */")
    for object_id, name, kind, _, index_type, keys, padded, fill, ignore_dup, row_locks, page_locks, sequential in pk_uq:
        table = table_ids[int(object_id)]
        clause = "PRIMARY KEY" if kind == "PK" else "UNIQUE"
        clustered = "CLUSTERED" if "CLUSTERED" in str(index_type) else "NONCLUSTERED"
        options = [f"PAD_INDEX = {'ON' if padded else 'OFF'}",f"FILLFACTOR = {int(fill)}",
               f"IGNORE_DUP_KEY = {'ON' if ignore_dup else 'OFF'}",f"ALLOW_ROW_LOCKS = {'ON' if row_locks else 'OFF'}",
               f"ALLOW_PAGE_LOCKS = {'ON' if page_locks else 'OFF'}",f"OPTIMIZE_FOR_SEQUENTIAL_KEY = {'ON' if sequential else 'OFF'}"]
        lines.extend([f"ALTER TABLE [omagmes].{q(table)} ADD CONSTRAINT {q(str(name))} {clause} {clustered} ({keys}) WITH ({', '.join(options)});", "GO"])
    for object_id, name, definition, disabled, untrusted in checks:
        table = table_ids[int(object_id)]
        lines.extend([f"ALTER TABLE [omagmes].{q(table)} WITH {'NOCHECK' if untrusted else 'CHECK'} ADD CONSTRAINT {q(str(name))} CHECK {definition};", "GO"])
        if disabled:
            lines.extend([f"ALTER TABLE [omagmes].{q(table)} NOCHECK CONSTRAINT {q(str(name))};", "GO"])
    lines.extend(["", "/* Non-constraint indexes */"])
    for (object_id,name,unique,type_desc,filter_definition,disabled,padded,fill,ignore_dup,row_locks,page_locks,sequential,data_space,keys,includes) in indexes:
        table = table_ids[int(object_id)]
        options = [f"PAD_INDEX = {'ON' if padded else 'OFF'}",f"FILLFACTOR = {int(fill)}",
                   f"IGNORE_DUP_KEY = {'ON' if ignore_dup else 'OFF'}",f"ALLOW_ROW_LOCKS = {'ON' if row_locks else 'OFF'}",
                   f"ALLOW_PAGE_LOCKS = {'ON' if page_locks else 'OFF'}",f"OPTIMIZE_FOR_SEQUENTIAL_KEY = {'ON' if sequential else 'OFF'}"]
        statement = f"CREATE {'UNIQUE ' if unique else ''}{'CLUSTERED' if 'CLUSTERED' in str(type_desc) else 'NONCLUSTERED'} INDEX {q(str(name))} ON [omagmes].{q(table)} ({keys})"
        if includes:
            statement += f" INCLUDE ({includes})"
        if filter_definition:
            statement += f" WHERE {filter_definition}"
        if str(data_space).casefold() != "primary":
            raise RuntimeError(f"Index {name} resides on non-primary filegroup {data_space}; manual review required.")
        statement += " WITH (" + ", ".join(options) + ") ON [PRIMARY];"
        lines.extend([statement,"GO"])
        if disabled:
            lines.extend([f"ALTER INDEX {q(str(name))} ON [omagmes].{q(table)} DISABLE;", "GO"])
    lines.extend(["", "/* Foreign keys */"])
    for (_,name,parent_id,referenced_id,on_delete,on_update,nfr,disabled,untrusted,parent_cols,referenced_cols) in fks:
        parent=table_ids[int(parent_id)]; referenced=table_ids[int(referenced_id)]
        actions=[]
        if on_delete != "NO_ACTION": actions.append(f"ON DELETE {str(on_delete).replace('_',' ')}")
        if on_update != "NO_ACTION": actions.append(f"ON UPDATE {str(on_update).replace('_',' ')}")
        if nfr: actions.append("NOT FOR REPLICATION")
        clause = f"ALTER TABLE [omagmes].{q(parent)} WITH {'NOCHECK' if untrusted else 'CHECK'} ADD CONSTRAINT {q(str(name))} FOREIGN KEY ({parent_cols}) REFERENCES [omagmes].{q(referenced)} ({referenced_cols})"
        if actions:
            clause += " " + " ".join(actions)
        lines.extend([clause + ";", "GO"])
        if disabled:
            lines.extend([f"ALTER TABLE [omagmes].{q(parent)} NOCHECK CONSTRAINT {q(str(name))};", "GO"])
    ordered = ordered_modules(modules, dependencies)
    views = [m for m in ordered if str(m[2]).strip() == "V"]
    triggers = [m for m in ordered if str(m[2]).strip() == "TR"]
    other = [m for m in ordered if str(m[2]).strip() not in {"V","TR"}]
    lines.extend(["", "/* Views, functions, procedures, and triggers */"])
    for module in views + other + triggers:
        object_id,name,kind,type_desc,definition,ansi,quoted,instead,disabled=module
        if not definition:
            raise RuntimeError(f"Module definition unavailable for {name}.")
        lines.extend([f"SET ANSI_NULLS {'ON' if ansi else 'OFF'};", "GO",
                      f"SET QUOTED_IDENTIFIER {'ON' if quoted else 'OFF'};", "GO",
                      normalize_module_definition(str(definition)), "GO"])
        if str(kind).strip() == "TR" and disabled:
            lines.extend([f"DISABLE TRIGGER {q(str(name))} ON [omagmes].{q(table_ids.get(int(object_id),''))};", "GO"])
    lines.extend(["", "/* Export complete. No table data is included. */", ""])
    INSTALL_DIR.mkdir(parents=True, exist_ok=True)
    (INSTALL_DIR / "omagmes_schema.sql").write_text("\n".join(lines), encoding="utf-8")
    manifest = ["# Live schema export manifest", "", "SELECT-only catalog extraction; no operational rows exported.", "",
                f"Tables: {len(tables)}", f"Columns: {len(cols)}", f"PK constraints: {sum(1 for item in pk_uq if item[2] == 'PK')}",
                f"Unique constraints: {sum(1 for item in pk_uq if item[2] == 'UQ')}",
                f"Check constraints: {len(checks)}", f"Foreign keys: {len(fks)}", f"Standalone indexes: {len(indexes)}",
                f"Modules: {len(modules)}", f"Views: {len(views)}", f"Triggers: {len(triggers)}", "",
                "Generated installer must be statically compared to live catalog and tested only on an isolated database.", ""]
    (INSTALL_DIR / "export_manifest.md").write_text("\n".join(manifest), encoding="utf-8")
    print("Schema export generated; object counts:", len(tables), len(cols), len(pk_uq), len(checks), len(fks), len(indexes), len(modules))


def normalize_module_definition(definition: str) -> str:
    import re

    # CREATE VIEW/TRIGGER statements require the module keyword to begin its batch.
    return re.sub(r"\bCREATE\s+(VIEW|TRIGGER)\b", lambda match: "CREATE " + match.group(1), definition.strip(), flags=re.IGNORECASE)


if __name__ == "__main__":
    main()
