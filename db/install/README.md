# Canonical OmagMES install package

`omagmes_schema.sql` is generated from SELECT-only metadata in the deployed `OMAG.omagmes` schema. The generated DDL contains no application rows, credentials, protected legacy `dbo`/PIS/historian/linked-server objects, or live data inserts. It refuses to run when the target `omagmes` schema is non-empty.

The live catalog export includes 39 tables, 410 columns, 39 primary keys, 31 unique constraints, 80 checks, 57 foreign keys, 40 standalone indexes, 5 views and 13 triggers. Static object-count and lifecycle-definition comparisons pass. Execution validation against a new isolated disposable database remains pending. No live DDL or DML was performed for this export. Re-export and compare if the deployed schema changes.

Do not derive the canonical package by concatenating historical migrations: the deployed schema is the authority. Review the package and run it only against a new isolated disposable database. Never execute it against operational OMAG. Static comparison is not a substitute for isolated SQL Server execution validation.
