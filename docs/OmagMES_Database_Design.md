# OmagMES Logical Database Design — Consolidated Manufacturing Rules

**Prepared:** 2026-11-04  
**Status:** Living design reference. The focused Product-standard design below is historical/superseded for standards ownership; Migration 017 is deployed in `omagmes`. This document remains logical guidance for areas not implemented and is not executable DDL.
**Target:** Future SQL Server implementation in an isolated `omagmes` namespace, subject to a fresh authorized pre-deployment assessment.  
**Scope:** Manufacturing identity, production, curing, depallet, equipment/mould, downtime, quality foundations, and future dispatch traceability. Unrelated legacy tables are excluded.

> **Current implementation (2026-12-07):** Independent Product/Mould/Drawing masters and explicit many-to-many capability are implemented. Migration 017 replaces the old Product-owned standard path with Mould-owned effective revisions, Lot Mould/standard snapshots, and `MouldUseEvent`. Routine master edits and editable business codes are permitted while internal IDs remain immutable; duplicates are rejected. Factory source-data reconciliation is a factory responsibility. The live Product schema has no color attribute; do not infer one from historical design notes. Owner-authorized Migration 018 is deployed with nullable Mould commissioning/retirement dates and an ordering check. The canonical install script reflects the deployed catalog (39 tables, 410 columns, 80 checks), passed static object-count comparison, and has not been validated by execution on an isolated database. See [Implementation Status](OmagMES_Mould_Product_Drawing_Implementation_Status.md). Historical sections that assign standards to Product, require `Mould.ProductID`, or block CRUD pending source reconciliation are superseded.

## 1. Design basis and labels

Use [OmagMES_Confirmed_Business_Rules.md](OmagMES_Confirmed_Business_Rules.md) as the consolidated rule source and [OmagMES_Manufacturing_Process_Analysis_Jan_Oct_2026.md](OmagMES_Manufacturing_Process_Analysis_Jan_Oct_2026.md) for historical evidence and qualifications.
The companion [OmagMES_Proposed_Database_DDL_Review.md](OmagMES_Proposed_Database_DDL_Review.md) is documentation-only, must not be executed, and remains subject to owner approval and fresh database assessment.
The focused [Product Production Standard Master design](OmagMES_Product_Production_Standard_Master_Design.md) is historical for standard ownership; current standards belong to Mould. Retain it as evidence only, not as the governing schema design.

- **CONFIRMED** requirements are directly specified by the plant owner and govern future behavior.
- **OBSERVED** workbook patterns are historical evidence only. They are not automatically correct or authoritative.
- **PROPOSED** entity/constraint choices below require design review but must honor confirmed rules.
- **UNRESOLVED** items are not implemented as hidden assumptions; obtain decisions before executable DDL.

The applicable standard was verified at [skill/DATABASE_ID_FIRST_DESIGN_SKILL.md](../skill/DATABASE_ID_FIRST_DESIGN_SKILL.md) (`D:\AI\OmagMES\skill\DATABASE_ID_FIRST_DESIGN_SKILL.md`). For **every** eventual table, including all masters, history, events, and staging tables, include:

- `id bigint IDENTITY(1,1) NOT NULL PRIMARY KEY`
- `Rectime datetime NOT NULL DEFAULT (GETDATE())`, record creation time, supplied by the database
- ID-based foreign keys to authoritative rows where available

No name, Product Code, LotName, external reference, or numeric ID's implied meaning substitutes for an ID. The types below are logical field suggestions only; SQL syntax and deployment artifacts are deliberately omitted.

## 2. Core design decisions

### 2.1 One physical ProductionLine; separate ProductFamily

`ProductionLine` represents the actual physical line at a Plant. `ProductFamily` represents a product classification, including Block/Fence. Product references ProductFamily; ProductionRun and line-associated Equipment reference ProductionLine. Never create Block and Fence physical lines. OEE/downtime attach to the actual line/equipment.

### 2.2 Product and exact Product Code

`Product.id` is immutable product identity. `ProductCodeAssignment` separately holds the authoritative code value and effective period. Exact Product Code lookup must follow a reviewed case-sensitive comparison/collation policy; do not uppercase, trim, suffix-strip or merge. Each code assignment is master-data controlled and audited. An observed new code does not become an alias or the same Product without authoritative approval.

### 2.2a Color and Mould Product assignment

Historical proposals treat Product as shape and Color as a coating variation; they do not establish Product color semantics in the deployed schema. No Product color field or separate Color master is assumed without confirmed authority. A physical Mould is registered independently of Product and Drawing. Product capability is a many-to-many relationship established explicitly in Settings; do not infer it from names, sizes, colors, descriptions or code patterns. Drawing linkage is optional. Production eligibility validates an explicit active capability, not a direct `Mould.ProductID` equality. Migration 017 is deployed; see current status above. Routine business-code edits are allowed, while internal IDs and historical production snapshots remain stable.

### 2.2b Mould standards, Mould age, and Wet OEE boundary

**CURRENT IMPLEMENTATION:** Mould owns positive `StandardPiecesPerDrop` and `StandardCycleTimeSec` values in effective-dated approved revisions. Product/Mould compatibility is a separate explicit many-to-many capability and does not determine standard ownership. ProductionLot and ProductionEntry snapshot the chosen Mould and values. The deployed schema and review workflow are authoritative for this implementation. Historical `Std Data` scans and conflict registers are evidence only and were not imported as standards. Derived rates are calculations, not stored standards by implication.

**SUPERSEDED:** The prior proposal described Product-owned revisions. Current implementation uses Mould-owned approved effective-dated revisions; production resolves the Mould and revision at event time and stores immutable snapshots on Lot/Entry. See the current implementation summary above. Historical workbook conflicts remain evidence only and were not imported.

**CONFIRMED:** 07:00 Asia/Bangkok is the Production Date cutoff, not a PLC reset rule. ProductCnt/DropCnt decreases may occur at any time and are evidence of possible new Product runs; a decrease alone never proves Product or Color changed and never creates a Lot. A decrease establishes a new raw-counter baseline; do not apply a negative delta. One stroke equals one Drop. MouldID remains physical identity; Current and Lifetime Mould Age are measured in Drops, with Current Age reset only after approved Return from Recondition and Lifetime Age never reset. The counter/age model is separate from finished-product quantity.

**CONFIRMED:** OMAG Press and Wet Line are one coupled Wet production unit, with one Wet Run Log and one Wet OEE. Dry Line/Depallet is independent and its stoppages do not affect Wet OEE. Actual Drops use approved Press-counter evidence from the distinct source feed selected for the feature; new Auto Lot Detection uses exact DropCnt only, while ProductCnt remains historical reference. Never merge/sum alias histories. Wet Good Pieces come from IP Camera `product_count` records where `line='wet'`; HMI Wet Rejects may not capture all losses.

**CONFIRMED formula proposal:** `Performance = ActualDrops × StandardCycleTimeSec / OperatingSeconds`; `Quality = IPCameraWetGoodPieces / (ActualDrops × StandardPiecesPerDrop)`; `OEE = Availability × Performance × Quality`, with Availability sourced from the Wet Run Log. Same-window alignment, mixed-Product aggregation, missing/zero-denominator eligibility, counter-boundary uncertainty, and above-100% policy require explicit owner review. Do not silently clamp ratios or impute missing inputs. The historical Excel formula is not adopted.

### 2.3 Run and Lot are separate; a Run may contain multiple Lots

**PROPOSED relationship:** one ProductionRun represents a continuous line assignment to one Product and may contain one or more sequential ProductionLots. A Product change closes the current Run and creates a new Run and Lot. A Color change creates a new Lot within the same Run. ProductionRun and ProductionLot are created transactionally for the first Lot. ProductionRun stores `ProductID`; ProductionLot stores its own `ProductID`, `ColorID`, and `ProductionRunID` so lifecycle rows identify both shape and coating without depending on display text. Enforce that the Lot Product matches its Run using a composite FK to a unique `(ProductionRun.id, ProductID)` key. Run does not duplicate Lot timestamps; Lot does not duplicate line identity.

A different Product always means a new Run and new Lot. A Color change means a new Lot but not necessarily a new Run. A pause/repair/resumption on the same Product, shift change, date change, or mould change does not automatically end the Run/Lot. Specifically, same Product + same Color continues the original Lot across shifts and the 07:00 Production Date cutoff; preserve its immutable ID, official SCG number, Lot-start date/shift, and start time. A mould change is represented separately as a MouldUseEvent within the existing Run. A composite FK or equivalent database constraint prevents a Run/Lot Product mismatch.

### 2.4 Lot identity, LotName and UI

`ProductionLot.id` is database-generated, opaque and never edited/reused. `LotName` is editable display/business text; duplicates are allowed and there is no unique constraint. It is not a PK/FK and is never the sole request/import/query key. Every dependent lifecycle row references `ProductionLot.id`.

Lot selectors show Lot.id, LotName, exact Product Code, Product Name and production start/status context. Search can match name, but the user must select one row and the submitted value is the selected Lot.id. Multiple matches require a deliberate selection; no silent first result. LotName changes append old/new name, user ID, timestamp and reason to the audit table; updates leave all IDs/relationships unchanged.

### 2.5 Lifecycle and history

Production output, CuringEntry, DepalletEvent and future DispatchLine reference the same original Lot.id. Each production quantity fact stores the actual occurrence timestamp, Production Date, Shift identity and applicable schedule version; these may differ from the Lot's immutable start context. Record/save time is separate. A Lot can have multiple output, curing, depallet and dispatch records as process requires. Do not copy LotName into a FK or generate another Lot during a shift/date boundary or curing/depal.

Historical import is staged and row-addressable. Preserve source file/version, sheet and row/cell locator, raw LotName, raw Product Code, raw date, and any source event reference. Only explicit, reviewed mappings assign source records to immutable internal Product/Lot IDs. Ambiguous code/date/Lot conflicts remain exceptions; a repeated label never triggers an automatic merge. Source corrections remain traceable.

### 2.6 Shared Press-stroke accumulator

**CONFIRMED:** One shared accumulator processes Kepware DataLogger observations expected at approximately five-minute intervals. It processes ordered raw samples and adds supported positive stroke deltas across PLC counter resets. A decrease/restart creates a new raw-counter baseline; it never creates a negative delta and never resets Mould Age. Long gaps, bad-quality samples, ambiguous resets, and Mould changes not bracketed by readings remain explicitly uncertain. Reprocessing the same source observations must be idempotent.

The earlier bounded `OMAG.dbo.PRESS` evidence showed variable cadence, longer gaps and decreases. A later bounded seven-day DropCnt-only analysis observed 27 decreases at varying times; ProductCnt samples did not bracket these events. SQL timestamp writer/timezone semantics remain unconfirmed. The 07:00 cutoff does not dictate a counter reset. Press strokes are not finished-product quantities and must not be used as ProductionOutput, Curing quantity, reject quantity, or OEE counts. Current Mould Age resets only after approved Return from Recondition; Lifetime Age never resets.

## 3. ER relationship overview

```mermaid
erDiagram
    Plant ||--o{ ProductionLine : has
    ProductionLine ||--o{ Equipment : assigns_where_applicable
    EquipmentGroup o|--o{ Equipment : classifies
    ProductFamily ||--o{ Product : classifies
    Product ||--o{ ProductCodeAssignment : has_codes
    Product ||--o{ ProductProductionStandard : has_approved_standard_revisions
    UnitOfMeasure ||--o{ ProductionOutput : measures
    ProductionLine ||--o{ ProductionRun : runs_on
    Product ||--o{ ProductionRun : assigned_product
    ProductionRun ||--|{ ProductionLot : contains_sequential_lots
    Product ||--o{ ProductionLot : identifies_shape
    Color o|--o{ ProductionLot : identifies_coating
    ProductionLot ||--o{ ProductionOutput : produces
    ProductionOutputType ||--o{ ProductionOutput : classifies
    Shift ||--o{ ProductionOutput : groups
    ProductionLot ||--o{ CuringEntry : cures
    CuringRoom o|--o{ CuringEntry : locates
    ProductionLot ||--o{ DepalletEvent : depalletizes
    Mould ||--o{ MouldProductCapability : has_explicit_capability
    Product ||--o{ MouldProductCapability : explicitly_compatible_with
    Mould ||--o{ MouldUseEvent : used
    ProductionRun ||--o{ MouldUseEvent : records_periods
    PressCounterObservation ||--o{ PressCounterStep : starts_or_ends
    MouldUseEvent o|--o{ PressCounterStep : attributed_when_known
    ProductionLine ||--o{ StoppageEvent : has
    StoppageCategory ||--o{ StoppageReason : classifies
    StoppageReason ||--o{ StoppageEvent : explains
    Equipment o|--o{ StoppageEvent : may_experience
    ProductionRun o|--o{ StoppageEvent : may_be_interrupted
    AppUser ||--o{ LotNameChangeHistory : changes
    ProductionLot ||--o{ LotNameChangeHistory : renamed
    QualityInspection o|--o{ ProductionLot : may_inspect
    QualityInspection ||--|{ QualityMeasurement : contains
    Product ||--o{ ProductSpecification : specifies
    QualityCharacteristic ||--o{ ProductSpecification : limits
    QualityInspection ||--o{ QualityMeasurement : measures
    UnitOfMeasure o|--o{ QualityMeasurement : measures_in
    Dispatch ||--|{ DispatchLine : contains_future
    ProductionLot ||--o{ DispatchLine : traced_in_future
    UnitOfMeasure ||--o{ DispatchLine : quantifies
```

All edges are ID foreign-key relationships. Product name/code and LotName are display/business fields only. Some optionality and event grain are proposed pending owner review.

## 4. Common rules applying to every proposed table

| Concern | Rule |
|---|---|
| Primary key | `id bigint IDENTITY(1,1) NOT NULL PRIMARY KEY`; immutable opaque identity. |
| Creation time | `Rectime datetime NOT NULL DEFAULT (GETDATE())`; do not overload it as an event time or update timestamp. |
| Foreign keys | Store authoritative IDs, never mutable names or labels. If ProductID appears on both Run and Lot to support direct lifecycle queries, enforce equality with a composite foreign key. |
| Mutable master data | Prefer deactivation/effective dates and append-only change records where history matters; do not delete referenced rows. |
| Event time | Store a distinct event timestamp/date when the event requires it; do not infer event time from Rectime or a workbook folder. |
| Audit actor | Use an OmagMES user ID FK when an authenticated actor is in scope. Never store a user's display name as relational identity. |
| Exact codes | Preserve original code text. Configure exact comparison deliberately; don't assume database default collation is case-sensitive. |
| Constraints | Add only stated, reviewable constraints. No LotName uniqueness. No workbook-driven merging or inferred Product/Mould compatibility. |

## 5. Proposed core and operational table catalog

In every row below, the PK includes the common `id` and `Rectime` columns above. “Audit” notes additional audit/history needs beyond Rectime. Cardinalities are logical expectations; unusual optional relationships are marked.

### 5.1 Reference and product identity

| Table / purpose | Required FKs and important columns | Cardinality, validation and uniqueness | Audit / rationale / evidence status |
|---|---|---|---|
| `Plant` — plant/factory identity. | None. `PlantCode`, `PlantName`, active/effective status. | One Plant has many ProductionLines. Unique authoritative PlantCode; validate active status. | Master changes audited/deactivated. **PROPOSED**; workbook factory labels are observed, not authoritative. |
| `ProductionLine` — actual physical line. | `PlantID`; `LineCode`, `LineName`, active status. | Plant 1:M line conceptually; for the current OMAG scope enforce one physical line for its Plant (e.g. unique `PlantID`), not one line per family. Unique `(PlantID, LineCode)` also documents the business code. Current operation is one shared OMAG line, not Block/Fence lines. | Changes audited; assignments to equipment reviewed. **CONFIRMED** one physical line shared by both families. Supporting other plants/multiple lines later requires explicit scope review. |
| `ProductFamily` — product grouping. | `FamilyCode`, `FamilyName`, active status. | Family 1:M Product; unique authoritative code. Values Block/Fence are separate from physical ProductionLine. | Master-data audit. **CONFIRMED** concept; codes/authoritative master remain to verify. |
| `Color` — coating variation independent of shape/Product identity. | `ColorCode`, `ColorName`, active status. | Lot references one approved Color when applicable; Product/Color change creates a Lot. No Mould-to-Color relationship. Any Product/Color validity mapping is outside scope pending owner confirmation. | Master-data audit. Whether uncolored output uses nullable ColorID or an explicit master row is **UNRESOLVED**. |
| `Product` — immutable product master identity. | `ProductFamilyID`; display name, active status. | Family 1:M Product. Product has own generated id; no Product Code as PK. | Audit master-data edits; preserve effective identity. **CONFIRMED** immutable Product.id. |
| `ProductCodeAssignment` — controlled exact code values for Products. | `ProductID`; `ProductCode`, `ValidFrom`, nullable `ValidTo`, primary/current indicator only if approved, optional `CreatedByUserID` FK when identity is available, change reason. | Product 1:M historical assignments. Exact code globally identifies at most one assignment under approved exact comparison; prohibit overlapping/current ambiguity. Never auto-assign a similar spelling to an existing Product. | Append-only assignment changes or audited retirement; preserve old values. **CONFIRMED** codes controlled separately; effective dating/alias rules **UNRESOLVED**. |
| `MouldStandardRevision` — Mould-owned approved standard revision (current implementation). | `MouldID`; effective interval, approval/source/reason fields; positive Pieces/Drop and seconds/Drop values. | Mould 1:M revisions. Approved revisions require both values; a production timestamp must resolve to one applicable revision. Missing standards remain unavailable, never inferred. | Implemented by Migration 017 and Settings workflow. Historical workbook values remain unapproved and were not imported. See [Implementation Status](OmagMES_Mould_Product_Drawing_Implementation_Status.md). |
| `Shift` — shift identity used for output/event reporting. | `ShiftCode`, `ShiftName`, active status. | Unique authoritative ShiftCode. Do not use shift boundaries to create Runs/Lots. | Audit schedule changes. **CONFIRMED** shift boundary is not a Lot boundary; actual schedule **UNRESOLVED**. |
| `UnitOfMeasure` — explicit units for quantity/measurement values. | `UnitCode`, `UnitName`, optional `DimensionCode`, active status. | Unique approved UnitCode. Do not sum/convert unlike units without an approved conversion definition. | Audit code/definition changes; unit abbreviations in workbooks are observed, not authoritative. **PROPOSED**. |
| `ProductionOutputType` — configurable output quantity classification. | `OutputTypeCode`, `OutputTypeName`, active status. | Unique authoritative code; `ProductionOutput` references its ID. Do not seed gross/good/waste/reject values until their meanings are approved. | Master changes audited; populate only from approved definitions. **PROPOSED** because output categories are unresolved. |
| `EquipmentGroup` — optional classification drawn from owner-approved vocabulary. | `GroupCode`, `GroupName`, active status. | Group 1:M Equipment; unique GroupCode if retained. | Audit classifications; don't encode OEE scope in labels. **OBSERVED** workbook group vocabulary; master status **UNRESOLVED**. |
| `Equipment` — independently identified physical equipment. | Optional `ProductionLineID` where actually line-associated; optional `EquipmentGroupID`; `EquipmentCode`, `EquipmentName`, status. | ProductionLine 1:M assigned Equipment; equipment may be unassigned/shared until owner assigns. Unique code globally or per line only after code scope is approved. | Audit equipment identity/assignment; use effective assignment history if movement matters. **CONFIRMED** associate actual equipment where applicable; inventory/code scope **UNRESOLVED**. |
| `Mould` — independently identified physical tooling. | `MouldCode`, `MouldName`, approved physical attributes and lifecycle status; no required ProductID or DrawingID. | Mould M:N Product through an explicit capability entity. Product and Drawing links are optional at registration. Mould 1:M MouldUseEvent. No Color-based eligibility or inferred links. | Audit physical identity and lifecycle. Capability entity, Drawing cardinality, duplicate source codes and lifecycle details require owner/design review. **CONFIRMED** independent Mould and configurable M:N Product capability. |
| `MouldProductCapability` — explicit compatibility between a physical Mould and Product. | `MouldID`, `ProductID`; approved active/status and effective/audit fields only after policy is decided. | Each row links immutable IDs. Unique pair/effective-period constraints require decision. Production eligibility requires an explicit active row; no inferred compatibility. | Capability enable/disable and changes must be auditable; keep historical assignment evidence. **CONFIRMED** configurable many-to-many; lifecycle, approval and effective dates **UNRESOLVED**. |
| `Drawing` and optional link entities — controlled Drawing register and later Mould/Product associations. | Drawing business number/title/revision only after source semantics are verified; optional ID-based link tables as approved. | No Drawing required for Mould registration. Whether links are Mould↔Drawing, Product↔Drawing or both is **UNRESOLVED**. | Scanned register is evidence only; per-Drawing revisions blank in inspected copy. See discovery report. |

### 5.2 Production Run, Lot, output, mould and stoppage

| Table / purpose | Required FKs and important columns | Cardinality, validation and uniqueness | Audit / rationale / evidence status |
|---|---|---|---|
| `ProductionRun` — continuous assignment to one Product on the real line. | `ProductionLineID`, `ProductID`; `StartAt`, nullable `EndAt`, approved status/closure fields; standard revision ID and immutable standard snapshot where the Run is the selected snapshot boundary. | Run 1:M sequential Lots when Color changes. Validate end >= start and no overlapping active Product assignments if plant policy requires. Product switch closes current Run and creates a new Run/Lot transactionally. A later standard master edit cannot update an existing snapshot. | Preserve lifecycle and controlled correction/reopen audit. **CONFIRMED** boundary semantics; exact start/close and mid-Run standard-change behavior **UNRESOLVED**. |
| `ProductionLot` — immutable production and lifecycle identity for one Product/Color combination. | `ProductionRunID`, `ProductID`, optional/required `ColorID` per approved colorless-product policy; `LotName`; immutable start timestamp/Production Date/Shift Code and official SCG number; standard revision ID and frozen values or FK to an immutable snapshot. | Run 1:M Lots; each Lot belongs to exactly one Product and one Color variation when applicable. Enforce Lot.ProductID = Run.ProductID. A Product or Color change creates a new Lot; shift/date boundary does not. Generated `id` never changed/reused. **LotName explicitly non-unique** and not FK/key. | Rename only through controlled update plus `LotNameChangeHistory`; preserve Product, Color, Lot-start context, number, standard snapshot and lifecycle links. **CONFIRMED**. Run-vs-Lot snapshot cardinality and a standard change inside an open Lot need owner approval. |
| `ProductionOutput` — production quantity facts or approved shift summaries. | `ProductionLotID`, `ShiftID`, `ProductionDate`, schedule-version ID, actual `ProductionAt`, quantity, `ProductionOutputTypeID`, `UnitOfMeasureID`, optional source. | Lot 1:M output facts. Group by Lot/Shift/ProductionDate for shift summaries; these occurrence dimensions do not define Run/Lot. Quantity type and unit must be explicit; no mixing units. Avoid a uniqueness rule until record grain/corrections are agreed. | Corrections/reversals retain source/actor history. **CONFIRMED** lot/shift/date rules; output categories/grain **UNRESOLVED**. |
| `MouldUseEvent` — explicit mould use/change interval within production. | `ProductionRunID`, `MouldID`, start/end, optional verified operator/source. | Run 1:M mould-use periods; Mould can be used in many periods. Validate an active explicit capability exists between the Mould and Run Product, and enforce interval/overlap policy. Mould change does not create another Lot; intervals need not be keyed to Color. | Corrected intervals audited. **CONFIRMED** capability-based eligibility and boundary rule; event capture source **UNRESOLVED**. |
| `PressCounterObservation` — immutable imported DataLogger sample. | Source-system/source-row identity where available, tag, source timestamp, raw value, parsed nonnegative value when valid, quality, ingest status. | Unique source identity makes re-ingestion idempotent. Preserve raw timestamp/value/quality; a sample is not one stroke or production quantity. | Read-only ingestion from the approved DataLogger source; exact source identity/timezone/quality semantics **UNRESOLVED**. |
| `PressCounterAccumulator` — shared processing state for the Press counter. | Unique counter/tag identity, last processed observation ID, cumulative confirmed strokes, last processing time and uncertainty status. | One logical accumulator is shared by Lots and Mould intervals. Update transactionally; a PLC reset changes raw counter baseline but never decreases accumulated strokes or resets Mould age. | State is rebuildable from observation/step history; not an independently editable source of truth. **PROPOSED**. |
| `PressCounterStep` — idempotent decision for an ordered adjacent observation pair or new baseline. | Previous/current observation IDs, nullable nonnegative stroke delta, processing outcome, gap/reset/quality uncertainty, optional `MouldUseEventID` only when attribution is supported. | Unique source-pair key prevents duplicate deltas. A decrease records a reset/restart and establishes the new sample as baseline; never store/apply a negative delta. Long gaps and ambiguous resets remain uncertain. | Append-only processing/correction trace. Press strokes remain distinct from finished pieces, ProductionOutput, Curing quantity and OEE. **PROPOSED**. |
| `StoppageCategory` — configurable classification for reason records. | `CategoryCode`, `CategoryName`, active/effective status. | Category 1:M StoppageReason; unique authoritative code. Planned/unplanned/OEE treatment must be explicit approved configuration, not inferred from code. | Do not seed mappings until maintenance/OEE owners approve. **PROPOSED**; categories remain **UNRESOLVED**. |
| `StoppageReason` — owner-configurable event reason master. | `StoppageCategoryID`, `ReasonCode`, name, effective status. | Category 1:M reasons; unique authoritative code. Planned/unplanned and applicability are explicit data, not code-range logic. | Effective-date/audit mapping. **OBSERVED** reason lists; category assignments **UNRESOLVED**. |
| `StoppageEvent` — interruption/downtime on actual line/equipment; optional Run linkage preserves context. | `ProductionLineID`, optional `EquipmentID`, optional `ProductionRunID`, optional `ShiftID`, `StoppageReasonID`, start/end, captured duration if needed. | Line 1:M events; optional equipment/run. Validate equipment belongs to line where applicable, end >= start, and duration/time-source policy. A stoppage/resumption on same Product remains the same Run/Lot. | Corrections and reason changes audited. **CONFIRMED** pauses don't force Lot split; workbook supports stoppage vocabulary only, not full Lot attribution. |

**Run/Lot integrity note:** `ProductionLot.ProductionRunID` is not unique. A Run may contain multiple sequential Lots for Color changes, but every Lot must match the Run's Product. Use a composite `(ProductionRunID, ProductID)` FK to a unique matching Run key, or an equivalent database-enforced constraint. The first Lot and Run are created in one transaction; a Run without any Lot is not a production assignment.

### 5.3 Lifecycle, Lot rename audit and user identity

| Table / purpose | Required FKs and important columns | Cardinality, validation and uniqueness | Audit / rationale / evidence status |
|---|---|---|---|
| `AppUser` — actor identity for audit. | Approved user/account key, display name, active status; external login identifier is not the PK. | One user may author many history/audit rows. Unique login/external key only if identity provider guarantees it. | Do not put credentials here. User source and lifecycle **UNRESOLVED**; needed for accountable rename history. |
| `LotNameChangeHistory` — append-only audit of a LotName change. | `ProductionLotID`, `OldLotName`, `NewLotName`, `ChangedByUserID`, `ChangedAt`, `Reason`. | Lot 1:M changes; reject no-op changes if policy says so. No uniqueness on either name. One history row per accepted change. | Append-only and tamper-controlled; `ChangedAt` is event time distinct from Rectime. **CONFIRMED** fields and audit obligation. |
| `CuringRoom` — optional room/curing location master if selection/configuration is needed. | `RoomCode`, name, active status. | One room has many CuringEntries; unique approved RoomCode. May be omitted if validated process needs only external location text, but do not use name as FK. | Master audit. Workbook has room labels; canonical room inventory **UNRESOLVED**. |
| `CuringEntry` — one curing record/cycle that preserves original Lot. | `ProductionLotID`, optional `CuringRoomID`, observed/recorded cycle fields (e.g. entered/closed/opened times only after event meaning is agreed), operator/source IDs as available. | Lot 1:M curing entries; no new Lot ID. Do not assume one entry equals one pallet/load or infer a quantity. Exact cycle grain and required fields are to be approved. | Preserve source reference and correction history. **CONFIRMED** Lot link/multiplicity; historical quantity transfer unresolved. |
| `DepalletEvent` — an individual depallet operation referencing original Lot. | `ProductionLotID`, event time, quantity/unit/status only as owner-defined, optional operator/source. | Lot 1:M events; support multiple operations. Do not generate replacement Lot IDs or infer transaction from summary rows. Reversal/duplicate policy remains open. | Event corrections/reversals auditable; source reference retained. **CONFIRMED** Lot link/multiplicity; actual workbook dry-output is not a verified event ledger. |
| `DepalletReject` — optional reject detail for an actual DepalletEvent. | `DepalletEventID`, reason ID, quantity/unit, disposition only if defined. | DepalletEvent 1:M reject details only if process requires. Ensure reject quantity does not exceed relevant output only if unit/grain and rule are approved. | Excluded from initial core pending actual requirement. Reject/return workflow **UNRESOLVED**; do not infer from inspection anomalies. |

### 5.4 Quality tables (proposed module; event traceability to Lot when established)

| Table / purpose | Required FKs and important columns | Cardinality, validation and uniqueness | Audit / rationale / evidence status |
|---|---|---|---|
| `QualityCharacteristic` — characteristic vocabulary. | Code/name, value type, default unit if relevant. | Unique approved code; numeric/categorical rules configured rather than hardcoded where owners can change them. | Master/effective-date audit. Workbook measurements include dimensions, weight, moisture and shade; authority/rules **UNRESOLVED**. |
| `ProductSpecification` — effective Product/characteristic limits. | `ProductID`, `QualityCharacteristicID`, optional unit ID, lower/upper/categorical limits, effective dates, approved revision. | Product 1:M specifications; prevent conflicting effective intervals for same product/characteristic after revision policy is defined. Validate limit order and units. | Preserve revision/approval history and which spec applied to inspection. **PROPOSED**; workbook standards not verified authoritative. |
| `QualityInspection` — inspection occasion/sample. | Optional `ProductionLotID` when actual association is known, `InspectedAt`, optional ShiftID, inspector user ID, source/sample reference. No duplicate ProductID if Lot is supplied. | Lot 1:M inspections when linked; inspection may remain unlinked only if capture process allows. Don't infer Lot from Product Code alone. | Preserve captured values/spec revision/source. Sampling, dispositions and trace scope **UNRESOLVED**. |
| `QualityMeasurement` — one measured characteristic result. | `QualityInspectionID`, `QualityCharacteristicID`, unit ID as relevant, numeric/text value, applicable `ProductSpecificationID` if resolved. | Inspection 1:M measurements. Enforce value type/unit/limit checks only under approved characteristic model. | Preserve original measurement and spec used; abnormal flag may be snapshot/result with explicit rule. Reject transaction remains separate. |

## 6. Future Sale/Dispatch and historical reconciliation

### 6.1 Future dispatch (not first-release implementation scope)

| Table / purpose | Required FKs and important columns | Cardinality, validation and uniqueness | Audit / rationale |
|---|---|---|---|
| `Dispatch` — outbound transaction header, if future workflow requires it. | Plant/customer/order/document IDs from approved masters, dispatch time/status/reference. | Header 1:M lines; unique document business reference only in its confirmed scope. | Full order/customer and reversal semantics unresolved. |
| `DispatchLine` — Lot-traced quantity leaving in one dispatch. | `DispatchID`, `ProductionLotID`, quantity/unit and any required status. | A Lot may occur in multiple lines and multiple Dispatches. Each line references original Lot.id. Do not store LotName as relationship; optional historical display snapshot is never a join key. | Corrections/reversals auditable. **CONFIRMED** future trace and multiple dispatches per Lot; other fields unresolved. |

### 6.2 Controlled historical source mapping (proposed, before any import)

| Table / purpose | Required FKs and important columns | Controls |
|---|---|---|
| `HistoricalImportBatch` — identifies a reviewed source/import attempt. | Source/file version/hash, captured time, import status, initiating user ID. | Unique batch/source version rule reviewed; source files remain read-only. |
| `HistoricalSourceRecord` — immutable row-addressable raw source. | `HistoricalImportBatchID`, workbook path/name, sheet, row/cell range, raw LotName, raw Product Code, raw date text/value, source event fields. | Preserve raw values exactly; one source locator within batch; no inferred corrected date/code. |
| `HistoricalLotReconciliation` — reviewer decision mapping one source occurrence. | `HistoricalSourceRecordID`, nullable `ProductionLotID` until resolved, validated ProductID/source code resolution as applicable, status, reviewer user ID, review time, reason/evidence. | No automatic mapping by LotName alone; ambiguous/conflicting rows remain exception status. Approved mapping references immutable internal ID and can never silently merge existing Lots. Maintain decision history. |

These staging/reconciliation entities are design recommendations, not approved import scope. The historical examples `01161`, `02162`, `C300926201B`, cross-month repetitions, and June production/curing date differences require explicit exception review. Preserve all original workbook data and source coordinates; do not correct or merge source workbooks.

## 7. Relationship cardinality and integrity summary

- Plant 1:M ProductionLine.
- ProductionLine 1:M ProductionRun; Equipment has an optional actual-line association.
- ProductFamily 1:M Product; Product 1:M ProductCodeAssignment history.
- Product 1:M ProductProductionStandard approved revisions; both standards and their explicit units remain independent, and effective periods/change audit are proposed for owner approval.
- ProductionRun/ProductionLot carry or reference immutable snapshots of the applicable Product standard revision and both values. Historical OEE never resolves standards by joining only to a current mutable master row. Mid-Run/Lot effective-change handling remains unresolved.
- Product 1:M ProductionRun and Product 1:M ProductionLot; ProductionRun 1:M sequential ProductionLots. A composite FK enforces that a Lot's Product matches its Run.
- One PressCounterAccumulator processes the selected Press tag; observations and pair decisions have stable uniqueness keys to prevent duplicate accumulation.
- Confirmed PressCounterStep deltas may be attributed to a MouldUseEvent only when samples bracket the interval; otherwise retain unallocated/uncertain strokes.
- ProductionLot 1:M ProductionOutput, CuringEntry, DepalletEvent, LotNameChangeHistory, QualityInspection (when traceable), Historical reconciliation mappings, and future DispatchLine.
- ProductionRun 1:M MouldUseEvent and optional linked StoppageEvent. Mould changes do not split Run/Lot.
- ProductionLine 1:M StoppageEvent, optionally linked to actual equipment and active Run.
- The confirmed Wet Run Log/OEE scope is the coupled Press + Wet Line production unit. Dry Line/Depallet stoppages are not included in Wet OEE. Proposed formulas are `Performance = ActualDrops × StandardCycleTimeSec / OperatingSeconds`, `Quality = IPCameraWetGoodPieces / (ActualDrops × StandardPiecesPerDrop)`, and `OEE = Availability × Performance × Quality`; Availability comes from the Wet Run Log. Time alignment, mixed-Product segments, denominator/missing-data policy and >100% handling require owner approval. Do not silently clamp or impute. This is not approval of a particular OEE persistence schema; the legacy Excel formula is not adopted.
- Dispatch 1:M DispatchLine; many DispatchLines over time can reference one Lot.

All PK/FK references use `id bigint`. ProductCode and LotName remain business text and never appear as relational FKs. `Rectime` exists on every table; business event times are separate columns.

## 8. Uniqueness, validation and audit policy

### Must hold from confirmed rules

- Generated surrogate IDs are immutable and never reused.
- Exactly one Product per ProductionLot and one Color variation when applicable.
- A Product change creates a new Run and Lot; a Color change creates a new Lot within the same Product Run.
- **SUPERSEDED:** Each Mould has exactly one ProductID. The confirmed target uses physical Mould identity independently and explicit many-to-many Mould/Product capability; no auto-inferred links. Drawing is optional initially.
- Product switch creates a new Run and Lot. Pause, date/shift boundary, and mould change alone do not.
- LotName is mutable and duplicate by design. No unique key/index and no API FK based on it.
- Every lifecycle record references the original `ProductionLot.id`; multiple curing/depal/dispatch rows per Lot are permitted.
- Product Code checks resolve against authoritative Product Master; never infer code equivalence.

### Constraints requiring design/owner approval

- ProductCodeAssignment exact uniqueness/collation, one-current-code rule, date overlap, code reuse and alias handling.
- Run active-overlap constraints and allowed close/reopen semantics.
- ProductionOutput grain, corrections, type/category and quantity/unit validation.
- Curing/depal event required time/quantity fields and reversal rules.
- Equipment-code uniqueness scope and equipment-line assignment history.
- Capability activation/revocation/effective-date policy, cycle validation and use-event overlap.
- Shift schedule, overnight reporting date and OEE/downtime overlap classification.
- Quality measurement type/specification enforcement and Lot linkage requirements.
- Dispatch document uniqueness, partial shipment/return, and transaction reversal.

### Audit

- `Rectime` is creation time only and cannot substitute for `ChangedAt`, event time, or an update audit.
- LotName history is append-only with old/new name, user ID, timestamp, and reason.
- Product code assignments and master-data corrections retain prior values/effective periods and actor/reason where approved.
- Operational event corrections must preserve source/original and correction actor/time; do not overwrite historical source evidence invisibly.
- User identity uses an authoritative user ID if the authentication/user model is approved; no password/credential design is included.

## 9. Explicitly excluded / unresolved module decisions

No first-release table set is authorized yet. `DepalletReject` remains optional. Inventory receipts, Silo balances, material movements/returns, logger integrations, material standards, yield/OEE persistence, detailed route/work centers, pallet issues, recycled concrete, and mould drop-life accounting need owner-confirmed transaction grain and definitions before design. Quality tables above are a candidate module, not proof that the workbook's formula/spec records are current or authoritative.

The workbook analysis observed Lot recurrence, code/date conflicts, curing entries without reconcilable quantities, and dry-output summary overlap. It did **not** establish correct historical dates, authoritative Product Code identity, individual Depallet transactions, or an approved OEE/yield/reject calculation. Keep these as `OBSERVED`/`UNRESOLVED`, not schema defaults.

## 10. Plant-owner review checklist before implementation

1. Approve the single physical line and ProductFamily separation; identify authoritative plant/line/equipment masters.
2. Identify authoritative Product Master and code comparison/effective-date/identity-change policy.
3. Approve the Run-to-many-Lots model (including Color-change behavior), Run start/end/interruption capture, and correction workflow.
4. Approve LotName permissions, duplicate-name UI disambiguators, audit actor source and rename reason requirements.
5. Define shift schedule, WorkDate, output grain, quantity classes, units and corrections.
6. Define curing and depallet event semantics without backfilling unverified historical transfer quantities/times.
7. Approve Product master authority and resolve the 25 BA/BC numeric conflict codes in the [conflict review](OmagMES_Product_Standard_Conflict_Review.md); explain the historical BA header mismatch; establish numeric source/approver, decimal scale, and effective-date/revision policy. BA Pieces/Drop and BC seconds/Drop are owner-confirmed. Never select a standard silently.
8. Approve Run/Lot standard snapshot structure and the handling of an effective standard change during an open Run/Lot; ensure a later master edit cannot alter historical OEE.
9. Define Wet Run Log planned/operating-time rules and same-window alignment for Product snapshots, actual Press Drops and IP Camera good Pieces. Approve mixed-Product aggregation, missing/zero-denominator eligibility, counter-boundary uncertainty, and above-100% review policy. Explicitly exclude independent Dry Line/Depallet downtime.
9. Define mould and equipment assignment/compatibility evidence; confirm mould changes remain within existing Lot when Product is unchanged, and reconcile Mould-drop ACT with MouldID/reconditioning and Current/Lifetime Age.
10. Confirm downtime/OEE, quality/reject and dispatch module scopes and authoritative rules.
11. Approve historical import locators, raw evidence retention, exception queue, reviewer authority and explicit mapping/reversal process.
12. Only after approval, prepare separate reviewed SQL Server DDL, rollback and tests; recheck the authorized OmagMES namespace and authoritative IDs then. No unrelated legacy redesign or database implementation is included here.

## 11. Shared Production Date, Production Day Cutoff, and Shift Schedule entities

**PROPOSED — logical documentation only; not DDL, migration, or authorization.** The current requirements add an effective-dated schedule that can contain any number of shifts. Model identity separately from versioned attributes:

| Proposed entity | ID-based relationships and logical facts | Integrity / history intent |
|---|---|---|
| `Shift` | Stable `id`; immutable identity independent of Shift Name or Shift Code. | Do not infer identity from display text or numeric code. Whether shifts removed from the current schedule remain globally selectable is controlled by version membership/active state. |
| `ShiftScheduleVersion` | Stable `id`; effective Production Date from which this immutable version applies; creation audit. | Effective ranges are derived from the next version's effective date; one applicable version per Production Date; versions are append-only and forward-effective. Initial effective date still requires owner confirmation. |
| `ShiftScheduleShift` | Stable row `id`; `ShiftScheduleVersionID` and `ShiftID`; versioned `ShiftName`, `ShiftCode`, `StartTime`, `EndTime`, `DisplayOrder`, and `IsActive`. | Unique shift membership and display order per version; duplicate names/codes rejected per version. Active intervals must not overlap. Keep prior version rows unchanged. |
| `ProductionDayCutoffVersion` | Stable `id`; `EffectiveFromProductionDate`; Bangkok-local `CutoffTime`; creation actor/time and change reason. | Independent immutable version stream; unique effective date; one applicable cutoff by Production Date. Initial 07:00 time is required; effective date and bootstrap approval remain owner decisions. |
| Production context / confirmed production fact | Reference `ProductionDate`, `ShiftScheduleVersionID`, and versioned shift row ID; optional immutable snapshots of name/code/time if required for display/audit. | Keep event timestamp and `Rectime` distinct. New schedule versions do not change confirmed historical facts or their applicable version. |
| `AutoLotDraft` | Draft ID; Production Date; schedule-version/shift-row IDs; source evidence references; detected and operator-confirmed fields; review status. | Provisional only; no official Lot FK/number until a separate explicit confirmation workflow is approved. A newer effective version marks a stale draft for explicit review. |
| `AutoLotDraftHistory` | Draft ID plus old/new review facts, action, actor ID when authenticated, reason and event timestamp. | Append-only correction/dismissal audit; raw historian observations remain separate and immutable. |
| `LotNumberSequence` | Stable `id`; unique Plant/Production Date/Shift Code scope; last consumed sequence. | Allocate under a serialized transaction and update with Lot insertion; 01–99 only, never wrap/reuse. A display proposal is not a reservation. Validate ShiftCode compatibility and define escalation when a scope exhausts sequence 99; the sequence reflects each new Lot's start context, not a continuation boundary. |
| `AutoLotResetReview` | Stable `id`; candidate/source references and before/decrease/restart samples; lower-bound Drops; ProductionLot/Production Date/Shift/version IDs; actor, reason, review time. | Persist only when an operator explicitly links evidence to a separately confirmed Lot, in the same transaction. A counter decrease is evidence only and never itself defines Product/Color change. Candidate/source evidence still needs durable identity and retention policy. |

For every eventual table, apply both project skills: `id bigint IDENTITY(1,1) NOT NULL PRIMARY KEY`, `Rectime datetime NOT NULL DEFAULT (GETDATE())`, and ID-based foreign keys. Review-only migration proposal 002 includes cutoff and Shift tables; review-only proposal 003 now contains Lot numbering and reset-review audit structures plus validator/rollback parity. Both remain subject to SQL Server parsing, DBA review, approval, and deployment; proposal 003 has not been executed. No seed rows are present. Before deployment, audit authoritative Shift IDs/schema, approved initial effective dates, permissions, authenticated actor/audit design, retention, constraints, and rollback. Production Date resolution uses `Asia/Bangkok`; adjacent cutoff windows use half-open `[start,end)` and must remain contiguous. Actual production Lot persistence and restart survival remain unverified.
