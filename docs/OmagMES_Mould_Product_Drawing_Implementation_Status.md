# Workbook duplicate review

The `No.Mould` worksheet has 39 code-bearing source rows, 37 distinct MouldCodes, and 35 unique-code records eligible for import. All four duplicate-code rows were excluded as a group rather than selecting one source row. Exact duplicate comparison (Pieces/Drop, Weight/Piece, Pieces/sqm, commissioning evidence, retirement evidence):

| MouldCode | Excel row | MouldName | Pieces/Drop | Weight/Piece | Pieces/sqm | Commissioning evidence (F) | Retirement evidence (G) |
|---|---:|---|---:|---:|---:|---|---|
| NKFL01101 | 19 | ศิลาเหลี่ยม 20X20X6 | 30 | 5.76 | 25 | 3-5-56 | blank |
| NKFL01101 | 41 | ศิลาเหลี่ยม 20X20X6 | 30 | 5.76 | 25 | 3-5-56 | blank |
| NKFL25001 | 30 | 50X50X6 CM | 4 | 33.75 | 4 | 3-5-56 | blank |
| NKFL25001 | 34 | ศิลาเหลี่ยม50X50X6 CM | 4 | 33.3 | 4 | 3-5-56 | blank |

NKFL01101 rows 19/41 match across all reviewed fields; both remain excluded pending a deliberate source-row decision. NKFL25001 rows 30/34 differ in MouldName and Weight/Piece (33.75 versus 33.3); neither is chosen. The `3-5-56` text is retained as raw commissioning evidence, not normalized to a date here. Retirement evidence is blank on all four rows and is not evidence that a Mould is retired. No duplicate record was merged, renamed, or silently selected.

# Mould, Product Capability, and Drawing Implementation Status

**Updated:** 2026-12-07 (Master Data software phase complete)
**Scope:** Phases 2–5 implementation for independent Mould/Drawing masters, explicit capabilities, Settings workflows, and AutoLot production validation.
**Authoritative design/evidence:** [OmagMES_Mould_Product_Drawing_Discovery.md](OmagMES_Mould_Product_Drawing_Discovery.md). Its Phase 1 boundary describes the state at discovery time; this status records the later implementation authorization and work.

> **Architecture and status correction:** This report's earlier Product-owned-standard, `RETIRED` import, 825-Product count, and pre-implementation statements are superseded. Current standards are Mould-owned. Source Moulds are `UNCONFIRMED`, inactive, with nullable age counters. Migration 017 and Product/Mould/Drawing import transactions have been applied. Product imports added 26 unambiguous workbook-only records inactive; 13 ambiguous codes were withheld. Do not treat blank retirement/usage cells as retired. The latest status below supersedes any earlier dated lifecycle/schema statements in this historical report.

**Continuation update (2026-12-07):** Workbook C/D/E specifications are stored in `omagmes.MouldStandardRevision` with computed Weight/sqm and source workbook/row provenance. Raw commissioning and retirement cells are preserved as source evidence (`SourceFirstUseDate`, `SourceRetirementEvidenceRaw`); lifecycle/status is unchanged. Current source values are described in the live validation section below. Routine spec saves no longer require a reason or approver label: partial rows remain PENDING, while complete values with Piece/Drop, Cycle Time and effective start are system-approved on save. The historical migrations remain historical and must not be rerun. [The canonical clean-install package](../db/install/omagmes_schema.sql) is schema-only and still requires execution validation on an isolated database; it is not a live repair plan.

## Implemented — current state

- Applied [Migration 017](../db/migrations/017_mould_owned_standards.sql) transactionally to the live OMAG database. It replaces the Product-owned standard path with `MouldStandardRevision`, Mould/standard snapshots on Lot and Entry, and `MouldUseEvent` intervals. Legacy Product-owned standard/Mould relationship columns and dependent constraints were handled by the migration. All existing Mould ages were reset to unknown (NULL) and lifecycle set to `UNCONFIRMED`, inactive. This is a material/destructive historical migration; never execute it again or treat it as a clean-install source.
- Product import committed 26 unambiguous workbook-only Product identities with source provenance and inactive status. Existing Product records are not overwritten. Thirteen ambiguous Product identities remain withheld. No standards, capabilities, or Mould/Product/Drawing links were inferred.
- Mould reconciliation committed for 35 existing Moulds; no new Mould IDs. All remain `UNCONFIRMED`, inactive, and age-unknown. Drawing reconciliation committed for 131 existing Drawings, using the reviewed source manifest.
- Settings supports Product review/activation, Mould/Drawing editing, explicit Product capabilities, and Mould-owned standard revisions. Production candidate lookup uses active explicit capabilities. New official Lot creation and its Mould-use continuation are implemented in code, but official SAVE remains fail-closed while `OFFICIAL_LOT_NUMBERING_READY=False`.
- Settings allows partial verified physical Mould specifications before capability mappings exist. No reason, approver, operator identity, or explicit approval action is required to save. Partial specifications remain PENDING; complete standards with Pieces/Drop, Cycle Time, and effective start are system-approved on save. Mould lifecycle activation remains separate. SQL datetimeoffset reads are converted to ISO text to support the installed ODBC driver.
- ProductionEntry stores the Mould-use interval, approved effective standard revision, and exact values applicable at its event timestamp. Lot Mould changes update use intervals and do not create a new Lot.

## Earlier discovery-era implementation notes (superseded)

- Applied live SQL migrations 014 and 015 on the verified `OMAG` database as `OMAG_MES`; both used explicit transactions. Migration 014 makes legacy `Mould.ProductID` nullable while preserving the column and FK, adds optional Drawing/source locators, and creates ID-first Drawing and MouldProductCapability tables. Migration 015 makes MouldHistory.ChangeReason optional and removes only its nonblank constraint; existing history is preserved.
- Added read-only schema validation scripts: [014_validate.sql](../db/migrations/014_validate.sql), [015_validate.sql](../db/migrations/015_validate.sql), and [016_validate.sql](../db/migrations/016_validate.sql).
- Added backend Settings endpoints and transactional persistence for Mould register/edit, optional Drawing selection, Drawing register/edit, capability replacement/deactivation, linked Mould summary, and Mould history. Routine Mould operations require neither operator identity nor a reason. History records the application actor `OmagMES Settings` with before/after state.
- Added a searchable/filterable Settings Mould register, explicit multi-Product capability editor with selections retained across filters, select-filtered/clear actions, status/lifecycle controls, counter display, and history. Added independent Drawing Master search/Product Type filter/register/edit/list with source locators, description-review indicator, and linked Moulds.
- Changed production candidate lookup and assignment revalidation to require an active Mould, active Product, and active explicit MouldProductCapability. Assignment persistence remains in existing AutoLotAssignment/PlanIdentity. Existing assignment rows are not recreated or changed. Drawing is not a production prerequisite.
- Added the exact no-compatible message to Production: “No compatible Mould configured for this Product. Configure Product Capability in Settings > Mould.”
- Added dry-run-first, idempotent source-import code at [import_mould_drawing_masters.py](../scripts/import_mould_drawing_masters.py). Mould, Drawing and Product imports use separate selectors and transactions. They do not create capability links or standards; ambiguous Product/Mould identities are withheld, source provenance is retained, and uncertain Drawing descriptions/revisions remain reviewable.
- Added [drawing_master_manifest.json](../scripts/drawing_master_manifest.json), a row-addressable transcription of the six-page scanned register. It preserves all 131 visible descriptions, Product Types, source page/row locators, blank per-entry Revision values, and the printed date converted from BE 2565 to ISO 2022-07-20. Twenty-four scan-derived descriptions are flagged for factory review; no relationship links are included.
- Applied additive Migration 016 to retain Mould workbook columns A–H as raw JSON source snapshots. This preserves opaque C/D/E values without assigning unverified technical meanings; source first-use values remain unparsed source text where applicable.
- Revalidated and reconciled **35 existing Moulds** transactionally. Duplicate-code groups `NKFL01101` rows 19/41 and `NKFL25001` rows 30/34 were excluded, incomplete row 43 was withheld. They remain `UNCONFIRMED`/inactive with age NULL; no operational availability is inferred.
- Revalidated and imported **131 Drawings** transactionally, `MN-DWG-001` through `MN-DWG-131`, with source descriptions/types/date and blank per-entry revisions. No Mould, Product, or capability links were created.
- Re-ran the importer with `--apply`: it reported **0/35** Mould rows inserted (35 existing) and **0/131** Drawing rows inserted (131 existing), confirming import idempotency without overwriting master edits.
- Generated [product_workbook_only_codes.csv](reports/product_workbook_only_codes.csv), revised to identify 26 unambiguous inactive inserts and 13 ambiguous withheld codes; Product ID preservation is under final fingerprint verification.

## Live validation

Verified after both migrations on `SCGLS-NK\SQLEXPRESS`, database `OMAG`, login/user `OMAG_MES` (not sysadmin):

| Entity | Before imports | After imports / idempotency check |
|---|---:|---:|
| Product | 825 | 851 (26 inserted, inactive) |
| Mould | 35 | 35 (reconciled, not newly inserted) |
| Drawing | 131 | 131 (refreshed from manifest) |
| MouldProductCapability | 0 | 0 (no inferred links) |
| MouldStandardRevision | 0 | 0 (no standard values inferred) |
| AutoLot | 16 baseline | 16 current; ID/data fingerprint comparison pending |
| AutoLotAssignment | 16 baseline | 16 current; ID/data fingerprint comparison pending |

Migrations 014–017 were applied to the live `OMAG` database through the configured `OMAG_MES` connection. Migration 017 health checks confirmed the new schema is ready. Migration 017 intentionally changes master metadata and Mould lifecycle/age values; therefore full-row equality is not a valid preservation check. Complete ID-set and AutoLot/assignment fingerprint rechecks remain pending. No legacy `dbo`, historian, PIS, or linked-server objects were changed.

Fresh read-only verification through `OMAG_MES` confirmed OMAG counts: 851 Products, 35 Moulds, 131 Drawings, 0 capabilities, 0 Mould standards, 0 Mould-use events, 16 AutoLots, and 16 AutoLotAssignments. All 35 Moulds are `UNCONFIRMED`, inactive, with both age values NULL. Product import was insert-only (26 source-attributed inactive inserts; existing identities were not updated). AutoLot/assignment counts match the pre-migration counts; a saved pre-change row fingerprint was not available, so exact ID/data fingerprint comparison remains unverified.

### Workbook specification import and current recheck

The Mould workbook contains 39 code-bearing source rows, 37 distinct codes, two duplicate-code groups (`NKFL01101` rows 19/41 and `NKFL25001` rows 30/34), and an incomplete row 43. The 35 unambiguous codes exactly match the existing 35 Mould identities. C/D/E were populated on all 39 code rows; F commissioning evidence was `3-5-56` for the four checked codes and G retirement evidence was blank. Duplicate groups remain excluded. The import updated provenance on the 35 existing Mould rows and created one source-attributed PENDING revision each; it created no Mould IDs, capability links, approvals, or effective dates.

| Mould code | Workbook row | Pieces/Drop | Weight/Piece | Pieces/sqm | Derived Weight/sqm | Cycle Time | Sand Formula | Revision |
|---|---:|---:|---:|---:|---:|---|---|---|
| NKFL01103 | 4 | 6 | 106 | 6.6 | 699.6 | NULL | NULL | PENDING |
| NKFL00806 | 7 | 45 | 3.3 | 40 | 132 | NULL | NULL | PENDING |
| NKFL01300 | 8 | 45 | 3.3 | 40 | 132 | NULL | NULL | PENDING |
| NKFL70410 | 33 | 168 | 0.85 | 156.25 | 132.8125 | NULL | NULL | PENDING |

Live SQL counts from `omagmes.MouldStandardRevision`: 35 rows; Pieces/Drop 35 non-NULL; Weight/Piece 35; Pieces/sqm 35; computed Weight/sqm 35; Sand Formula 0; Cycle Time 0. `omagmes.Mould.SourceFirstUseDate` holds the raw commissioning value; `omagmes.Mould.SourceRetirementEvidenceRaw` is NULL for the imported rows. All Moulds remain `UNCONFIRMED`/inactive with both age values NULL. Capabilities remain 0; AutoLot and AutoLotAssignment remain 16 each.

The live selected-date Production Plan query returned zero source rows for 2026-12-07, so there was no live Plan to select. An automated fixture verified exact Plan MaterialCode→ProductCode resolution to ProductID, followed by active Mould eligibility through MouldProductCapability only. The Production Plan source filter remains `CAST(StartTime AS DATE) = ?`; no PlanWeek filter was introduced. The live compatible-Mould list is correctly empty because no capability is configured and all imported tools are inactive. No live assignment SAVE was attempted.

The stale backend was confirmed to lack the current Product route in OpenAPI. Only the verified OmagMES Uvicorn process on port 8000 was restarted; Vite on port 3001 remained running. Current Product, Mould, Drawing, standards, and history GET routes return HTTP 200; Vite-proxied Product/Mould/Drawing routes return HTTP 200. The React Settings Mould editor displayed the imported PENDING values for NKFL01103 with the calculated Weight/sqm. Product, Mould, and Drawing Settings screens were reviewed in the actual React UI at port 3001. No browser edits were saved.

## Test/build results

- Backend: **238 passed, 7 skipped** after the standard workflow simplification. Skips are opt-in disposable SQL integration tests.
- Frontend tests: **6 passed**.
- Frontend TypeScript/Vite production build: **passed**.
- `git diff --check`: passed; Git emitted only an LF-to-CRLF notice for the pre-existing modified `OmagMES_Factory_Confirmed_Requirements.md`.
- Browser checked Product Master with a ZCC search, Mould Master, NKFL01103's pending specification form/calculated Weight/sqm, Product capability selection filtered by ZCC, and Drawing Master in React. No browser edits were saved.
- At this report's implementation checkpoint, no commit or push had been made. A subsequent focused Git-baseline task stages only reviewed Master Data software, schema provenance and handoff documentation; unrelated worktree changes remain excluded. This sentence records task scope, not commit completion; verify repository history for the final commit state.

## Remaining factory review / safe next action

1. Review the 24 flagged scan-derived Drawing descriptions and correct any transcription uncertainty in Settings against the controlled source register.
2. Factory owners must explicitly configure approved Mould↔Product capabilities and optional Mould↔Drawing links in Settings. Until then, Production must continue to show no compatible Moulds; do not create test/dummy mappings.
3. Decide which imported physical tools should be activated and their lifecycle states. They currently remain `UNCONFIRMED`/inactive; no retirement is inferred.
4. Factory owners must verify workbook-sourced physical values and provide the missing production Cycle Time/effective dates before a standard becomes production-eligible. Existing workbook imports remain partial/PENDING; no Mould was activated.
5. Factory owners must decide which Moulds to activate and configure explicit capabilities only after physical identity and intended Product compatibility are verified.
6. Official Lot SAVE remains blocked. The outstanding basis is policy/readiness—not a Settings authentication or manual approval requirement: the 06:00–08:00 shift assignment and official ShiftCode compatibility, color authority, final production-write enablement, and factory acceptance remain unresolved. Keep the existing `dbo.vw_PRESS_LotAuto` and AutoLot/assignment path unchanged.
7. Recheck Product ID preservation, AutoLot/assignment counts and fingerprints, then complete backend/frontend/type/diff checks. Do not modify protected legacy systems or begin additional Production implementation without owner direction.

> **Master Data software phase COMPLETE (2026-12-07):** The existing FastAPI backend was restarted and live read-only Product (851), Mould (35), Drawing (131), standards/history and capability endpoints were verified. The actual React UI at `http://10.28.255.98:3001` was checked for Product Master, Mould Master, Drawing Master, register/edit controls and explicit Product Capability maintenance; no API error remained and no form was submitted. Mould API/list now exposes lifecycle/age fields plus both the latest revision (values/status) and the currently effective approved production-standard summary. Live source Mould standards are PENDING, ages and lifecycle dates are unknown/null, and Moulds remain `UNCONFIRMED`/inactive; these are factory maintenance states, not software blockers.
>
> Product/Mould/Drawing are independent masters with immutable IDs, editable business codes and duplicate checks; standard ownership remains Mould-level and capability mappings remain explicit many-to-many, with no inferred links. Source review does not block routine edits; incomplete, duplicate, or inaccurate factory source data and physical verification are factory responsibilities. **Factory personnel own completing/correcting initial master values and links through the application Settings UI.** The later lifecycle-schema completion update supersedes earlier statements in this report that Migration 018 was unapplied. Color is not in the live Product schema and is not invented.
>
> The installer at [canonical schema package](../db/install/omagmes_schema.sql) was generated from SELECT-only live catalog metadata: 39 tables, 410 columns, 39 PKs, 31 unique constraints, 80 checks, 57 FKs, 40 standalone indexes, 5 views and 13 triggers. Static object-count and lifecycle-definition comparisons pass. The installer has not been executed; isolated database execution validation remains pending. It contains schema only and is restricted by a non-empty-schema guard to new empty OmagMES targets. See the [export manifest](../db/install/export_manifest.md) and [export scripts](../scripts/export_omagmes_schema.py).
>
> **Current lifecycle-schema completion update (2026-12-07):** Owner-authorized Migration 018 was applied transactionally to the verified live `OMAG.omagmes.Mould` schema. Nullable `date` columns `CommissioningDate` and `RetirementDate` and the trusted/enabled `CK_Mould_LifecycleDateOrder` constraint are deployed. Before/after Mould counts and ID fingerprint matched (35 rows, IDs 1–35); all new lifecycle values remain NULL. No factory master record was edited for testing. The live Mould GET API returns 35 rows with lifecycle values, and the React Mould form exposes editable date controls with Save enabled; no form was submitted. The canonical schema package contains 410 columns and 80 checks (39 tables, 39 PKs, 31 unique constraints, 57 FKs, 40 standalone indexes, 5 views, 13 triggers); static comparison passes. The installer remains unexecuted and isolated disposable-database validation remains pending. Earlier statements below that Migration 018 is unapplied or lifecycle columns are absent are superseded.
>
> **Pending deployment/acceptance validation:** (1) execute the canonical schema-only installer against a new isolated disposable SQL Server database and verify the resulting schema; (2) perform an owner-approved live master-maintenance persistence acceptance test through the application UI, including save/reload verification using factory-approved records/values. Never execute the installer against operational OMAG, and development must not simulate persistence by changing live factory masters. No factory master values were changed during final UI checks. Factory personnel own initial master-data completion/correction through Settings. Earlier historical sections below must not restart source reconciliation or block routine software maintenance. No additional Production implementation is authorized until the owner confirms the next step; AutoLot IDs/assignments and official Lot SAVE readiness remain unchanged.
