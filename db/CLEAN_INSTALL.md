# Canonical schema package status

The requested schema-only clean-install package is tracked at [db/install/omagmes_schema.sql](install/omagmes_schema.sql). It was generated from SELECT-only live catalog metadata and its object counts statically compared. It has not been executed or validated on an isolated database, and must never be run against operational OMAG. Do not infer the deployed schema from historical migrations. No live DDL or DML was performed for the export. See [db/install/README.md](install/README.md) for scope and validation status.

# OmagMES clean-install SQL path

This planning document is for a **new, empty OmagMES database only**. It is not itself executable SQL or a migration runner. The canonical schema-only package exists at [db/install/omagmes_schema.sql](install/omagmes_schema.sql), generated from deployed live metadata and count-checked. It still requires owner/DBA review and isolated empty-database execution validation before use. Do not apply this guide or any stitched set of historical scripts to operational OMAG.

## Target schema

The production/AutoLot identity base is the already selected 003/004 design. For clean installation, use the canonical source files below in order, and consolidate their final definitions into the Mould/Product/Drawing schema step rather than replaying each historical Mould migration:

The listed sources below are provenance for future reconciliation only; they are not an order of execution. The deployed catalog is authoritative. The generated installer is schema-only and its static comparison validates counts, not exact object definitions or SQL Server execution. Do not create an alternate installer by concatenating, repairing, or replaying old migrations.

## Mould/Product/Drawing target model

- `omagmes.Product` remains an independent master with source-review provenance.
- `omagmes.Mould` has no ProductID; it may optionally reference `DrawingID`. Preserve lifecycle uncertainty and nullable age counters.
- `omagmes.Drawing` is independent; a Drawing is not required for Mould activation or production assignment.
- `omagmes.MouldProductCapability` is the explicit many-to-many Product/Mould relationship. Install no inferred capability rows.
- `omagmes.Mould.SourceFirstUseDate` retains workbook date text as source evidence; `SourceRetirementEvidenceRaw` retains raw retirement evidence, including blank values. Neither blank retirement evidence nor absent usage proves retirement. Keep both fields as source evidence and never derive `StatusCode='RETIRED'` from them automatically.
- `omagmes.Mould.SourceValuesJson` retains the raw source snapshot.
- `omagmes.MouldStandardRevision` is the operational owner of Pieces/Drop, Weight/Piece, Pieces/sqm, computed persisted Weight/sqm, Sand Formula, Cycle Time, effective period, status, and source provenance. PENDING revisions may have partial physical fields and null Cycle Time, formula, and effective dates. Complete approved/effective revisions are required for production eligibility; incomplete maintenance saves do not activate a Mould.
- Production Lots and Entries reference Mould-owned standard/use records as defined by the canonical production schema. AutoLot, PlanIdentity, AutoLotAssignment and their existing identities must be preserved; do not generate or seed production rows during clean schema provisioning.

## Historical files excluded from a fresh consolidated schema step

- [Migration 014](migrations/014_mould_capability_drawing.sql), [Migration 015](migrations/015_optional_mould_history_reason.sql), [Migration 016](migrations/016_mould_source_values.sql), and [Migration 017](migrations/017_mould_owned_standards.sql) document already-deployed historical transitions. Do not execute them on operational OMAG, and do not mutate them to represent a future clean install.
- [The superseded 007 draft](migrations/007_operator_production_audit.sql) is explicitly marked “DO NOT EXECUTE”; it is not an install source.
- [The incompatible 001 foundation](review-only/001_omagmes_foundation.sql) is obsolete. Do not include it.
- Any `review-only` deployment, validation, or rollback draft is excluded unless its README explicitly identifies the intended source and an owner/DBA authorizes it.
