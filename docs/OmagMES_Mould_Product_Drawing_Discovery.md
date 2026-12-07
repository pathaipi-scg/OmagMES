# OmagMES Mould, Product Capability, and Drawing Discovery

**Prepared:** 2026-11-24
**Phase:** 1 — Discovery and design
**Status:** Findings and proposal for owner review. No database or application changes authorized.
**Scope:** Physical Mould master, configurable Product compatibility, optional Drawing linkage, source review, current application/schema gaps, and a safe implementation sequence.

> **Phase boundary:** This is documentation only. No migration, import, master-data write, application behavior change, commit, or deployment was performed. Do not proceed to implementation until the owner reviews this report and explicitly approves the next phase.

> **Later phase note (2026-12-07):** The owner subsequently authorized implementation of Phases 2–5 and actual independent Mould/Drawing Master imports. The 35 eligible Moulds and 131 Drawing records are now imported without inferred relationships; explicit Product Capability and optional Drawing mappings remain a separate factory Settings action. The original boundary above records the state when Phase 1 was completed; current live counts and verification are tracked in [OmagMES_Mould_Product_Drawing_Implementation_Status.md](OmagMES_Mould_Product_Drawing_Implementation_Status.md).

## 1. Executive summary

The requested design is a physical Mould master whose identity does not depend on a Product or Drawing. Product capability is an explicit, configurable many-to-many relationship: one Mould may support multiple Products and one Product may be made with multiple Moulds. Drawing linkage is optional at initial registration. The system must not auto-create or activate compatibility links from similar names, sizes, colors, descriptions, Product Codes, Mould Codes, or historical candidate matches. Web Settings is intended to be the primary place to establish capabilities. A blank ZCC field in the supplied workbook is expected and does not block Mould registration or a reviewed Mould import.

Discovery-time snapshot (2026-11-24): the then-live schema enforced one Product per Mould, and the Mould table had zero rows. Later owner-authorized migrations replaced that relationship; current schema and data status are in the implementation report. At discovery time, `AutoLotAssignment` had 15 rows with null Plan, Product and Mould IDs. These historical counts are not current. Preserve existing immutable Product/AutoLot/Plan identities.

The supplied scanned Drawing register provides 131 document numbers, MN-DWG-001 through MN-DWG-131, but does not establish a Product↔Drawing assignment. Every visible per-drawing Revision cell is blank. The form header revision `R01-20/07/65` is not a Drawing revision. The supplied Mould workbook has 39 code-bearing rows, 37 distinct Mould Codes, two duplicate-code groups, and one incomplete additional row. The owner clarified that the workbook's DD is not a required ZCC mapping field for this version; inspection confirms DD lies in historical usage/month columns and contains no per-Mould Product code values. A blank DD/ZCC value therefore is not an import blocker.

The Product workbook is a noisy source, not a database seed instruction. Its sheet contains 918 rows with at least one A–C field, 911 code-bearing rows and 864 distinct exact code strings; 47 extra rows repeat codes across 37 duplicate groups, and seven rows have no code. Live Product comparison found that all 825 existing Product Codes exactly occur in the workbook, with no live-only Product Codes and no nonblank English/Thai name differences for the exact-code matches. The workbook contains 39 distinct codes not found in the live Product table. Preserve all 825 existing Product IDs and do not import/merge the 39 extras or duplicate workbook rows without owner review.

## 2. Confirmed requirements and decisions

### Owner-confirmed requirements

1. A Mould represents a physical tool and can be registered independently of Product and Drawing.
2. Product compatibility is configurable many-to-many. It is not inferred from code/name similarity, dimensions, color, product family, or a candidate mapping list.
3. Drawing linkage is optional initially. A missing Drawing does not prevent registering a Mould.
4. Blank ZCC/Product Code values in the Mould workbook are expected and do not prevent registering or importing a Mould.
5. Web Settings is the primary workflow for owners/operators to explicitly establish Mould↔Product capabilities.
6. Candidate links are review evidence only. They are never automatically active or used for production eligibility.
7. Preserve the existing Product master and production workflow; do not rebuild or overwrite Product identities.
8. Import the Mould Master and Drawing Master independently. Do not import or activate their relationships from workbook/PDF clues; the factory will configure approved relationships through OmagMES Settings.

### Still unresolved

- Whether a Drawing can be linked to many Products, many Moulds, or both; which Drawing identifier/version fields are authoritative; and whether Drawing needs a revision/effective-date history. Independent Master imports are required; relationship creation remains a separate Settings action.
- Whether Mould code is globally unique, case-sensitive, immutable, or may be corrected/reused; how duplicate workbook Mould Codes correspond to physical tools.
- Which Mould attributes are mandatory and which lifecycle/status vocabulary, validation and audit rules are approved.
- Capability effective dates, status vocabulary, approval workflow, allowed duplicates, and whether a link may be temporarily disabled without deleting history.
- Whether a capability is valid for a specific Product revision or generally for the Product identity.
- Any capability-specific constraints such as product family, machine/press, cavity count, or tooling variant. None should be assumed.
- Approved workbook version and exact identification of the workbook's ZCC column in any later version.

## 3. Evidence and source findings

### 3.1 Mould workbook

Source inspected read-only: [Master/Omag_Mould_Master.xlsx](../Master/Omag_Mould_Master.xlsx), sheet `No.Mould`, 69 rows × 140 columns, 56 merged ranges, no embedded images. Hidden columns include J, K, L, DC, DP, DQ and EC. Data are in rows 4–43.

| Finding | Observed value | Qualification |
|---|---:|---|
| Rows with content in A–H, data area | 40 | Includes incomplete row 43. |
| Rows with Mould Code in column H | 39 | Candidate records only. |
| Distinct exact Mould Codes | 37 | No safe physical-key conclusion. |
| Repeated codes | 2 groups | `NKFL01101` rows 19/41; `NKFL25001` rows 30/34. The latter rows have different descriptions and kg/piece values. |
| Row lacking Mould Code | 1 | Row 43 has sequence No. 36, a first-use date, but no description or Mould Code. |
| Discontinued date in G for code-bearing rows | 0 populated | Blank does not prove active. |
| DD values in rows 4–43 | 0 non-whitespace values | One cell (DD15) contains a single space; the other 39 data cells are empty. DD1 is “OMAG”, DD2 “month 2559”, DD3 is 1, and DD45 is Thai text for maximum drops. DD is part of historical monthly/drop-use data, not a row-level ZCC Product Code field in this workbook. |

Column B contains Thai/mixed descriptions; C is labeled `ก้อน/ไม้`, D `กก./ก้อน`, E `ก้อน/ตรม.`, F first-use date, G discontinued date, H Mould number/code, and I a calculated usage value. Preserve source values and locators; units/translation should be confirmed before transformation. The first-use cells are text values such as `3-5-56`, `18-8-58`, `21-3-62`; do not parse Buddhist/Gregorian year or day/month order without owner confirmation. Column I formulas use `SUMIF(Lr:CZr,">0",Lr:CZr)` and summarize the period grid, not verified lifetime usage. The workbook contains 3,774 formulas, many with external references; cached values may be stale or errors. No formula recalculation was performed.

The workbook's sequence No. is not unique, Mould Code repeats, descriptions are not stable database keys, and no ZCC Product Code exists in the inspected data rows. Therefore no Mould ID, capability, lifecycle status or lifetime age may be derived by direct import. A reviewed import may still register verified physical Moulds with blank Product and Drawing links.

#### Non-executable Mould import preview (source rows only)

This is a display preview, not a staged import or a claim that the source rows have been approved as physical identities. Preserve source locators and exact values; internal IDs would be generated only by a separately authorized import. Product capability and Drawing links remain empty.

| Excel row | Sequence | Source description (verbatim) | C / D / E source values | First use / discontinued | Mould Code | Preview note |
|---:|---:|---|---|---|---|---|
| 4 | 1 | `ขอบคันหินใหญ่ทรงมน  Large curb ` | 6 / 106 / 6.6 | `3-5-56` / blank | `NKFL01103` | Example candidate row; preserve date as source text pending date convention. |
| 19 | 16 | `ศิลาเหลี่ยม 20X20X6` | 30 / 5.76 / 25 | `3-5-56` / blank | `NKFL01101` | Duplicate-code group; matches row 41 on the reported fields. |
| 30 | 24 | `50X50X6 CM ` | 4 / 33.75 / 4 | `3-5-56` / blank | `NKFL25001` | Conflicts with row 34 description and D value. |
| 34 | 28 | `ศิลาเหลี่ยม50X50X6 CM ` | 4 / 33.3 / 4 | `3-5-56` / blank | `NKFL25001` | Same code as row 30; do not merge without physical-tool review. |
| 43 | 36 | blank | blank / 3.15 / 43 | `3-5-56` / blank | blank | Incomplete source row; exclude from Mould records unless owner identifies it. |

### 3.2 Product workbook and live Product comparison

Source inspected read-only: [Master/Omag_Product_Master.xlsx](../Master/Omag_Product_Master.xlsx), sheet `Std Data`, 939 × 125. Relevant visible columns are A Product Code, B English name, C Thai name; other standard fields include AZ weight, BA with conflicting stacked header text (`ก้อน/Drop` in row 2 and `pcs./pallet` in row 3), BB mix formula, BC Cycle Time/Second, BD pieces per square metre and BE weight per square metre. Column D is hidden; the sheet contains 12 formula cells with saved cached results. Unit meaning and numeric values are not approved merely because they occur in this workbook.

| Comparison | Count |
|---|---:|
| Rows with any A–C value, rows 4–930 | 918 |
| Code-bearing rows | 911 |
| Distinct exact nonblank Product Codes | 864 |
| Extra rows in duplicate-code groups | 47 |
| Duplicate groups | 37 |
| Rows with A–C content but blank Product Code | 7 |
| Exact workbook Product Codes present in live `omagmes.Product` | 825 / 825 |
| Distinct workbook codes absent from live Product | 39 |
| Live Product codes absent from workbook | 0 |
| Nonblank English/Thai name disagreements for exact-code matches | 0 observed |

The workbook has 5 rows missing English name and 2 missing Thai name among rows with A–C content; standard fields AZ/BA/BB/BC/BD/BE have respectively 58/58/58/64/60/63 blanks over that row set. These are source completeness indicators, not permission to fill database fields. Suffix variants and packaged/unpackaged entries remain distinct codes unless the Product owner explicitly approves identity resolution.

Live `omagmes.Product` had 825 rows, all active at the inspected time, each with a unique ProductCode. Exact matching yielded 825 intersecting codes, zero live-only codes and 39 workbook-only distinct exact codes. For the matched codes, no nonblank English or Thai names differed in the comparison. Do not replace names or update existing rows based on this finding; preserve all Product IDs and use the database as the relationship authority.

### 3.3 Drawing register PDF

The supplied [MASTER LIST MOULD&PRODUCT.pdf](../Master/MASTER%20LIST%20MOULD%26PRODUCT.pdf) is six pages and image-only: text extraction returned no text, so each page was rendered and visually inspected. It is a Drawing register form headed `QF-MN-014`, form revision `R01-20/07/65`. It contains 131 filled register entries, document numbers `MN-DWG-001` through `MN-DWG-131`; visible page ranges are 1–25, 26–50, 51–75, 76–100, 101–125, and 126–131. Product type ranges shown are Curb 1–19, Block 20–95, Fence 96–118, Wet cast 119–131. The printed entry date is `20/7/2565` throughout the visible rows. The visible per-entry Drawing Revision cells are blank. Some cells are scan-derived visual readings and should be confirmed against the original register before data entry.

The form revision identifies the register form, not the revision of each drawing. The register gives candidate document identities and product-type classifications; it does not explicitly map its Drawing rows to live Product IDs or physical Mould IDs. No automatic association should be created from product-type labels or text descriptions.

| PDF page | Printed row numbers | Document number range | Printed Product Type | Rows |
|---:|---:|---|---|---:|
| 1 of 6 | 1–25 | MN-DWG-001–025 | Curb (1–19), Block (20–25) | 25 |
| 2 of 6 | 26–50 | MN-DWG-026–050 | Block | 25 |
| 3 of 6 | 51–75 | MN-DWG-051–075 | Block | 25 |
| 4 of 6 | 76–100 | MN-DWG-076–100 | Block (76–95), Fence (96–100) | 25 |
| 5 of 6 | 101–125 | MN-DWG-101–125 | Fence (101–118), Wet cast (119–125) | 25 |
| 6 of 6 | 126–131; blank 132–150 | MN-DWG-126–131 | Wet cast | 6 |

This is a row-addressable register index, not a transcription of geometry or a confirmed Product crosswalk. The printed No. and Doc. No. sequences align consecutively in the inspected scan. Before any master entry, verify exact descriptions/document numbers against the original controlled register; do not treat scan-derived descriptions as normalized Product names.

#### Non-executable Drawing import preview (register identifiers only)

The inspected scan supports the following sample identifiers/classifications; it does not support a Product or Mould link. Import the Drawing Master separately, retain the PDF page/printed row as source locator, and leave all relationship records absent until explicitly configured in Settings.

| PDF page / printed row | Drawing No. | Printed Product Type | Printed date | Per-Drawing Revision |
|---|---|---|---|---|
| 1 / 1 | `MN-DWG-001` | Curb | `20/7/2565` | blank |
| 1 / 20 | `MN-DWG-020` | Block | `20/7/2565` | blank |
| 4 / 96 | `MN-DWG-096` | Fence | `20/7/2565` | blank |
| 5 / 119 | `MN-DWG-119` | Wet cast | `20/7/2565` | blank |

Descriptions and drawing geometry are intentionally omitted from this preview because the source is a scan and those readings require confirmation against the controlled original.

### 3.4 Source mismatch / DD clarification

Owner described a ZCC Product Code field in column DD, but the inspected workbook version/layout has historical month/drop data at DD and no non-whitespace DD value in its Mould data rows (one row contains only a space). This is a source-version/layout discrepancy, not an import blocker under the confirmed rules: blanks are expected and Mould registration/import does not require ZCC. If a later import should consume a ZCC source, owner must supply the exact file/version, sheet, column and locator before that separate mapping is designed.

## 4. Discovery-time live database and application snapshot (2026-11-24)

> This section records the Phase 1 observation only and is superseded by the 2026-12-07 implementation status linked above. Do not treat its schema/counts or described application gaps as current.

### Live schema (SELECT/catalog inspection only)

Connection identity was OMAG_MES on database OMAG / server SCGLS-NK\SQLEXPRESS. The principal is a `db_owner` member and has broad privileges; the session issued SELECT statements only, but the connection is **not technically read-only**. Do not use it for any writes. No migration, DML or import was run.

- `omagmes.Product`: 825 rows, ProductCode uniqueness, immutable bigint identity IDs; all 825 active at the query time.
- `omagmes.Mould`: zero rows; bigint identity primary key; `ProductID bigint NOT NULL` FK to Product; unique MouldCode; name, age counters, `StatusCode` and `IsActive` fields. The NOT NULL Product FK is incompatible with initial independent registration and must be addressed in a separately approved migration.
- `omagmes.MouldHistory`: present, zero rows, FK to Mould.
- No Drawing, MouldDrawing, MouldProductCapability, or equivalent capability master/link table was found in the `omagmes` schema.
- `omagmes.AutoLotAssignment`: 15 rows, all with PlanIdentityID, ProductID and MouldID null. Current check requires those assignment IDs to be all null or all supplied. It has separate Product and Mould FKs; no populated assignment currently depends on a Mould/Product match.
- AutoLot 15 rows and PlanIdentity 0 rows at the inspected point. Preserve these rows, IDs, constraints and assignment history; any later schema change needs an explicit compatibility plan.

Relevant live columns and constraints recorded for this discovery (not a catalog of every OMAG table):

| Table | Relevant columns | Observed keys / constraints |
|---|---|---|
| `Product` | `id`, `ProductCode`, `ProductName`, `ProductNameThai`, `ProductFamily`, `IsActive` | Identity `id`; unique `ProductCode`; referenced by Mould and AutoLotAssignment. |
| `Mould` | `id`, `Rectime`, `ProductID`, `MouldCode`, `MouldName`, `CurrentAgeDrops`, `LifetimeAgeDrops`, `StatusCode`, `IsActive` | Identity PK; `ProductID NOT NULL` FK to Product; unique `MouldCode`; nonnegative/ordered age check; status check (`ACTIVE`, `RECONDITION`, `RETIRED`); Product/status index. |
| `MouldHistory` | `id`, `Rectime`, `MouldID`, `ActionCode`, `ChangedBy`, `ChangedAt`, `ChangeReason`, `PreviousStateJson`, `NewStateJson` | Identity PK; FK to Mould; nonblank reason check; Mould/change-time index. |
| `AutoLotAssignment` | `id`, `Rectime`, `AutoLotID`, `PlanIdentityID`, `ProductID`, `MouldID`, `UpdatedTime` | Identity PK; one row per AutoLot; FKs to AutoLot, PlanIdentity, Product and Mould; check requires assignment identifiers to be null together or supplied together. |

No live Drawing, MouldDrawing, ProductDrawing, or MouldProductCapability table was found. The query-time counts above are point-in-time findings, not a guarantee of current counts; recheck through an approved read-only identity before any later implementation.

### Application behavior and gaps

Current Settings Product and Mould pages are live read-only tables. Product schema/type includes names and standard fields but no Drawing; Mould has one `product_id` field. The Mould register/lifecycle screen elsewhere is simulated and its LIVE transition endpoint rejects persistence. Production requests active moulds by Product and server save validation requires the Mould's ProductID to equal the selected ProductID. No Drawing API/UI or capability editor exists.

The current one-Mould-per-Product behavior is enforced both by live schema and code paths, not just stale prose. The existing AutoLot assignment check references Product and Mould independently; application validation enforces pair equality. Once the capability model is approved, production eligibility must use an active explicit capability link and approved Mould lifecycle status—not a direct Mould.ProductID equality. Existing logical-design docs also propose Run-linked Mould-use intervals; reconcile that historical proposal with the factory's Lot-linked Mould interval/Drop attribution requirement before any schema change.

## 5. Proposed ID-first logical model for review

This proposal does not assert final table names or approve executable DDL.

```mermaid
erDiagram
    Product ||--o{ MouldProductCapability : explicitly_enables
    Mould ||--o{ MouldProductCapability : has_capabilities
    Mould o|--o{ MouldDrawing : may_document
    Drawing o|--o{ MouldDrawing : may_document
    Product o|--o{ ProductDrawing : may_reference
    Drawing o|--o{ ProductDrawing : may_reference
    Mould ||--o{ MouldHistory : has_audit
    Product ||--o{ AutoLotAssignment : selected_product
    Mould ||--o{ AutoLotAssignment : selected_tool
```

### Candidate entities

| Entity | Conceptual fields and controls | Required owner decisions |
|---|---|---|
| `Mould` | `id bigint IDENTITY`; `Rectime datetime NOT NULL DEFAULT (GETDATE())`; physical MouldCode, display name/description, status, IsActive and only approved attributes. No mandatory ProductID or DrawingID. Code is a business attribute, not the PK. | Code uniqueness/case, physical duplicate resolution, required attributes and lifecycle vocabulary. |
| `MouldProductCapability` | ID/Rectime; `MouldID`, `ProductID` immutable FKs; explicit enabled/status, effective dates if approved, source/reason/actor text or approved actor ID, created/changed audit. Unique active pair or effective period only after rules are decided. | Approval, dates, status, revocation/history and capability scope. |
| `Drawing` | ID/Rectime; exact DrawingNo/document number, title/description, optional revision and lifecycle fields. DrawingNo is not the PK. | Authoritative numbering, revision semantics, uniqueness/collation and register ownership. |
| `MouldDrawing` (optional module) | ID/Rectime; MouldID and DrawingID, optional relationship role/effective period if needed. No required Mould-to-Drawing link at registration. | Whether many-to-many, role, revision and historical behavior are needed. |
| `ProductDrawing` (optional module) | ID/Rectime; ProductID and DrawingID if owner confirms direct Product relationship. | Whether Product itself links to Drawing, or only Mould does. |
| `MouldHistory` | Existing historical/audit role retained; future history may record reviewed physical master and capability changes with before/after, reason and timestamp. | Compatibility of existing structure and audit policy. |

All new tables must meet the project ID-first convention. Existing Product IDs and assignment IDs are immutable; no relationships should use ProductCode, MouldCode, DrawingNo, names, descriptions, or workbook row numbers as FKs. Capability additions/removals are deliberate auditable Settings actions. Candidate proposals or imported source rows remain in preview/staging with inactive/unconfirmed status until reviewed; they are not production eligibility links.

### Registration and eligibility rules proposed for approval

- Register a physical Mould without Product capability and without Drawing. Keep those links empty until explicitly established in Settings.
- Creating a capability requires an explicit Product selection by Product ID and an explicit Mould selection by Mould ID; show both exact business codes/names and status before save.
- No implicit link from Product family, color, dimensions, description similarity, Mould Code pattern, historical usage, Drawing type, or a prior candidate review.
- For production assignment, require an active Mould, active Product, and one explicitly active MouldProductCapability pair. A Drawing association is not a production prerequisite unless owners later approve that rule.
- Capability removal/disable must not erase prior assignment or history. New assignments should fail closed if no active capability exists. How existing assignments display after capability retirement is an owner decision; retain historical snapshots/IDs.
- Do not silently translate old `Mould.ProductID` values to capability rows as an implementation shortcut. Live Mould is empty now, but future preflight must recheck actual rows and assignments. If old rows exist then, require reviewed ID-preserving backfill and exception report before changing constraints.

## 6. Safe migration and application sequence (future phase, not performed)

1. Owner confirms the logical entities, Drawing cardinalities, code/status/audit rules, capability activation flow, and history policy.
2. Re-audit live schema, row counts, constraints, FKs, and permissions with a purpose-provisioned least-privilege read-only identity. Confirm whether the live Mould table or assignments changed since this discovery. The current login has broad permissions despite SELECT-only use.
3. Prepare a new forward migration plus validation and guarded rollback for DBA review. Preserve Product, AutoLot, PlanIdentity, AutoLotAssignment, MouldHistory identities and all existing rows. Avoid destructive table recreation.
4. Add explicit capability master/link and optional Drawing entities; then remove Mould's registration dependency on one Product using a reviewed sequence (for example nullable legacy ProductID retained for compatibility, or a carefully reviewed replacement after all dependent constraints/callers are accounted for). Do not drop the FK/column based only on this report.
5. If any existing Moulds are present at implementation time, produce a dry-run mapping preview. Backfill only manually approved exact MouldID/ProductID pairs, preserve original IDs and source locators, and leave all unresolved cases unlinked. Never activate name/size/color-based candidates automatically.
6. Update backend queries and validation so production eligibility reads explicit capability links and status. Update Settings with Mould registration/edit, Product capability selection and optional Drawing selection; show pending/unlinked status and confirm all association changes. Keep an audit record and fail closed on missing/ambiguous links.
7. Add migration tests, repository/API tests, Settings UI tests, active/inactive/unknown capability cases, duplicate Mould-code exceptions, no-Drawing registration, Mould with no Product link, capability disable/history, existing assignment preservation, and foreign-key validation. Only after owner/DBA approval, execute the migration through the approved deployment route and validate live state.

## 7. Owner review checklist

- [ ] Confirm this many-to-many capability model supersedes every one-Product-per-Mould rule in the current OmagMES docs and implementation.
- [ ] Confirm Settings is the only/primary UI to create, activate, disable and audit compatibility links.
- [ ] Confirm registration and import are allowed with no Product capability and no Drawing.
- [ ] Confirm exact Mould identity rules and how the two duplicate source code groups represent physical tools.
- [ ] Confirm Drawing entity, revision model, and whether links are Mould↔Drawing, Product↔Drawing, both, or neither in the first release.
- [ ] Confirm active/status/effective-date/approval policy for capabilities.
- [ ] Confirm treatment of existing assignment history when a capability is disabled.
- [ ] Confirm source workbook version and DD/ZCC mismatch; confirm no blank-ZCC exception is required for importing physical Moulds.
- [ ] Approve a separate implementation phase and authorized database/security gate.

**Disposition:** Phase 1 discovery is complete. Await owner review; do not proceed to migrations, imports, or application changes until explicitly authorized.