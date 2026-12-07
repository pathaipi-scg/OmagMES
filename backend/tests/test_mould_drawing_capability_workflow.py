from __future__ import annotations

import json
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import backend.app.main as main_module
from backend.app.autolot_repository import SQLServerAutoLotRepository
from backend.app.master_data_repository import SQLServerMasterDataRepository
from backend.app.models import MouldStandardRevisionSave
from scripts.import_mould_drawing_masters import build_drawing_records, read_mould_records, read_product_records

ROOT = Path(__file__).resolve().parents[2]


def test_source_mould_import_excludes_ambiguous_duplicates_and_keeps_provenance() -> None:
    moulds, duplicates, incomplete = read_mould_records()

    assert len(moulds) == 35
    assert duplicates == {"NKFL01101": [19, 41], "NKFL25001": [30, 34]}
    assert 43 in incomplete
    assert all(row.code and row.name and row.source_row > 0 for row in moulds)
    assert len({row.code for row in moulds}) == len(moulds)
    source_values = json.loads(moulds[0].source_values_json)
    assert set(source_values) == set("ABCDEFGH")
    assert source_values["H"] == moulds[0].code

    by_code = {row.code: row for row in moulds}
    assert (by_code["NKFL01103"].source_row, by_code["NKFL01103"].pieces_per_drop,
            by_code["NKFL01103"].weight_per_piece, by_code["NKFL01103"].pieces_per_sqm) == (4, 6, Decimal("106"), Decimal("6.6"))
    assert (by_code["NKFL00806"].source_row, by_code["NKFL00806"].pieces_per_drop,
            by_code["NKFL00806"].weight_per_piece, by_code["NKFL00806"].pieces_per_sqm) == (7, 45, Decimal("3.3"), Decimal("40"))
    assert (by_code["NKFL01300"].source_row, by_code["NKFL01300"].pieces_per_drop,
            by_code["NKFL01300"].weight_per_piece, by_code["NKFL01300"].pieces_per_sqm) == (8, 45, Decimal("3.3"), Decimal("40"))
    assert (by_code["NKFL70410"].source_row, by_code["NKFL70410"].pieces_per_drop,
            by_code["NKFL70410"].weight_per_piece, by_code["NKFL70410"].pieces_per_sqm) == (33, 168, Decimal("0.85"), Decimal("156.25"))
    assert all(row.commissioning_date_raw == "3-5-56" and row.retirement_evidence_raw is None for row in by_code.values() if row.code in {"NKFL01103", "NKFL00806", "NKFL01300", "NKFL70410"})


def test_drawing_import_manifest_is_independent_and_has_explicit_source_locators() -> None:
    drawings = build_drawing_records()

    assert len(drawings) == 131
    assert drawings[0].drawing_no == "MN-DWG-001"
    assert drawings[-1].drawing_no == "MN-DWG-131"
    assert all(1 <= row.source_page <= 6 and 1 <= row.source_row <= 25 for row in drawings)
    assert [row.product_type for row in drawings] == (
        ["Curb"] * 19 + ["Block"] * 76 + ["Fence"] * 23 + ["Wet cast"] * 13
    )
    assert all(row.description and row.drawing_date.isoformat() == "2022-07-20" for row in drawings)
    assert all(row.revision is None for row in drawings)
    assert drawings[0].description == "ขอบคันหินใหญ่ทรงมน 15x100x30 CM."
    assert drawings[0].source_page == 1 and drawings[0].source_row == 1
    assert any(row.description_needs_review for row in drawings)


def test_product_import_reader_withholds_conflicting_identities_without_standards() -> None:
    products, duplicates, ambiguous = read_product_records()

    assert products
    assert len({row.code for row in products}) == len(products)
    assert duplicates
    assert ambiguous
    assert all(row.code and row.name and row.source_row > 0 for row in products)
    assert not hasattr(products[0], "standard_pieces_per_drop")
    assert not hasattr(products[0], "standard_cycle_time_sec")


def test_product_master_code_validation_does_not_require_source_review() -> None:
    repository = SQLServerMasterDataRepository(SimpleNamespace())  # type: ignore[arg-type]
    base_payload = {"code": "P-NEW", "name": "Reviewed name", "name_thai": None, "family": "Block", "active": True}
    values = repository._validate_product(base_payload)
    assert values == {"code": "P-NEW", "name": "Reviewed name", "name_thai": None, "family": "Block", "active": True}

    with pytest.raises(ValueError, match="Product code is required"):
        repository._validate_product({**base_payload, "code": "  "})


def test_mould_business_code_and_lifecycle_date_validation() -> None:
    valid = SQLServerMasterDataRepository._validate_mould({
        "code": "M-1", "name": "Tool", "status": "ACTIVE", "is_active": True,
        "current_age_drops": 100, "lifetime_age_drops": 1000,
        "commissioning_date": "2020-01-01", "retirement_date": None,
    })
    assert valid["code"] == "M-1"
    assert valid["commissioning_date"] == "2020-01-01"
    with pytest.raises(ValueError, match="Retirement date cannot precede commissioning date"):
        SQLServerMasterDataRepository._validate_mould({
            "code": "M-1", "name": "Tool", "status": "ACTIVE",
            "commissioning_date": "2022-01-01", "retirement_date": "2021-12-31",
        })
    with pytest.raises(ValueError, match="Commissioning date must use YYYY-MM-DD"):
        SQLServerMasterDataRepository._validate_mould({
            "code": "M-1", "name": "Tool", "status": "ACTIVE", "commissioning_date": "2020-1-1",
        })
    with pytest.raises(ValueError, match="100 characters or fewer"):
        SQLServerMasterDataRepository._validate_mould({"code": "x" * 101, "name": "Tool", "status": "ACTIVE"})


def test_drawing_duplicate_business_key_is_checked_before_insert(monkeypatch) -> None:
    class FixtureCursor:
        def __init__(self) -> None:
            self.rows = [(7,)]
            self.statements: list[tuple[str, tuple]] = []

        def execute(self, query: str, params: tuple = ()) -> None:
            self.statements.append((" ".join(query.split()), params))

        def fetchone(self):
            return self.rows.pop(0) if self.rows else None

    cursor = FixtureCursor()

    @contextmanager
    def fixture_connection(*, write: bool = False):
        assert write is True
        yield object(), cursor

    repository = SQLServerMasterDataRepository(SimpleNamespace(_connection=fixture_connection))  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="Drawing number 'D-1' is already in use"):
        repository.save_drawing(None, {"drawing_no": "D-1", "is_active": True})
    assert len(cursor.statements) == 1
    assert "UPDLOCK,HOLDLOCK" in cursor.statements[0][0]


def test_capability_production_validation_does_not_use_legacy_mould_product_id() -> None:
    source = (ROOT / "backend" / "app" / "autolot_repository.py").read_text(encoding="utf-8")
    start = source.index("    def active_moulds_for_product(")
    end = source.index("    def product_id_for(", start)
    active_lookup = source[start:end]
    save_start = source.index("    def save_assignment(", end)
    save_end = source.index("    def production_date_for(", save_start)
    assignment_save = source[save_start:save_end]

    assert "MouldProductCapability" in active_lookup
    assert "MouldProductCapability" in assignment_save
    assert "m.ProductID" not in active_lookup
    assert "ProductID=? AND IsActive=1 AND StatusCode='ACTIVE'" not in assignment_save


def test_importer_never_writes_products_or_capabilities_and_defaults_to_dry_run() -> None:
    source = (ROOT / "scripts" / "import_mould_drawing_masters.py").read_text(encoding="utf-8")

    assert "dry-run-first" in source.casefold()
    assert "parser.add_argument(\"--apply\"" in source
    assert "def apply_mould_import(" in source and "def apply_drawing_import(" in source
    assert 'choices=("product", "mould", "drawing", "all")' in source
    assert "def apply_product_import(" in source
    assert "INSERT INTO omagmes.Product (ProductCode,ProductName,ProductNameThai,ProductFamily,IsActive,SourceWorkbook,SourceSheet,SourceRow,SourceNeedsReview)" in source
    assert "INSERT INTO omagmes.MouldProductCapability" not in source
    assert "VALUES (?,?,NULL,NULL,'UNCONFIRMED',0,?,?,?,?,?,?)" in source
    assert "SourceFirstUseDate" in source and "SourceRetirementEvidenceRaw" in source
    assert "MouldStandardRevision" in source and "WeightPerSqm" not in source
    assert "NULL,NULL,NULL,NULL,'PENDING',NULL,NULL" in source


def test_partial_pending_mould_standard_values_do_not_require_cycle_or_formula() -> None:
    values = SQLServerMasterDataRepository._standard_values({
        "standard_pieces_per_drop": 6,
        "weight_per_piece": Decimal("106"),
        "pieces_per_sqm": Decimal("6.6"),
        "standard_cycle_time_sec": None,
        "sand_formula_code": None,
        "effective_from": None,
        "effective_to": None,
        "change_reason": "Workbook source row 4",
    })

    assert values[:5] == (6, Decimal("106"), Decimal("6.6"), None, None)
    assert values[5:7] == (None, None)


def test_partial_mould_standard_can_be_saved_without_reason_or_approval(monkeypatch) -> None:
    class FixtureCursor:
        def __init__(self) -> None:
            self.rows = []
            self.statements: list[tuple[str, tuple]] = []

        def execute(self, query: str, params: tuple = ()) -> None:
            normalized = " ".join(query.split())
            self.statements.append((normalized, params))
            if normalized.startswith("SELECT id FROM omagmes.Mould WITH"):
                self.rows = [(77,)]
            elif normalized.startswith("SELECT ISNULL(MAX(RevisionNo)"):
                self.rows = [(0,)]
            elif normalized.startswith("INSERT INTO omagmes.MouldStandardRevision"):
                self.rows = [(901,)]
            else:
                self.rows = []

        def fetchone(self):
            return self.rows.pop(0) if self.rows else None

    cursor = FixtureCursor()

    @contextmanager
    def fixture_connection(*, write: bool = False):
        assert write is True
        yield object(), cursor

    repository = SQLServerMasterDataRepository(SimpleNamespace(_connection=fixture_connection))  # type: ignore[arg-type]
    monkeypatch.setattr(repository, "list_mould_standards", lambda mould_id: [])
    payload = MouldStandardRevisionSave(standard_pieces_per_drop=6)

    result = repository.create_mould_standard(77, payload.model_dump())

    assert result == {"id": 901}
    insert = next(params for sql, params in cursor.statements if sql.startswith("INSERT INTO omagmes.MouldStandardRevision"))
    assert insert[9] == "Maintained in OmagMES Mould Settings"
    assert not any("StatusCode='APPROVED'" in sql for sql, _ in cursor.statements)
    history = next(params for sql, params in cursor.statements if sql.startswith("INSERT INTO omagmes.MouldHistory"))
    assert history[1] == "STANDARD_CREATED"
    assert json.loads(history[3])["status"] == "PENDING"


def test_complete_mould_standard_is_eligible_on_save_without_approver_input(monkeypatch) -> None:
    class FixtureCursor:
        def __init__(self) -> None:
            self.rows = []
            self.statements: list[tuple[str, tuple]] = []

        def execute(self, query: str, params: tuple = ()) -> None:
            normalized = " ".join(query.split())
            self.statements.append((normalized, params))
            if normalized.startswith("SELECT id FROM omagmes.Mould WITH"):
                self.rows = [(77,)]
            elif normalized.startswith("SELECT ISNULL(MAX(RevisionNo)"):
                self.rows = [(0,)]
            elif normalized.startswith("INSERT INTO omagmes.MouldStandardRevision"):
                self.rows = [(902,)]
            elif normalized.startswith("SELECT CONVERT(nvarchar(40),EffectiveFrom,127)"):
                self.rows = [("2027-01-01T00:00:00+07:00", None, "PENDING", 6, Decimal("2.5"))]
            elif normalized.startswith("SELECT id,CONVERT(nvarchar(40),EffectiveFrom,127)"):
                self.rows = []
            else:
                self.rows = []

        def fetchone(self):
            return self.rows.pop(0) if self.rows else None

        def fetchall(self):
            rows, self.rows = self.rows, []
            return rows

    cursor = FixtureCursor()

    @contextmanager
    def fixture_connection(*, write: bool = False):
        assert write is True
        yield object(), cursor

    repository = SQLServerMasterDataRepository(SimpleNamespace(_connection=fixture_connection))  # type: ignore[arg-type]
    monkeypatch.setattr(repository, "list_mould_standards", lambda mould_id: [{"id": 902, "status": "APPROVED"}])
    payload = MouldStandardRevisionSave(
        standard_pieces_per_drop=6,
        standard_cycle_time_sec=Decimal("2.5"),
        effective_from=datetime(2027, 1, 1, tzinfo=timezone(timedelta(hours=7))),
    )

    result = repository.create_mould_standard(77, payload.model_dump())

    assert result["status"] == "APPROVED"
    approval = next(params for sql, params in cursor.statements if sql.startswith("UPDATE omagmes.MouldStandardRevision SET StatusCode='APPROVED'"))
    assert approval == ("OmagMES Settings", 902, 77)
    assert any(sql.startswith("INSERT INTO omagmes.MouldHistory") and params[1] == "STANDARD_AUTO_APPROVED" for sql, params in cursor.statements)




def test_mould_capability_and_drawing_migrations_are_id_first_and_non_destructive() -> None:
    migration = (ROOT / "db" / "migrations" / "014_mould_capability_drawing.sql").read_text(encoding="utf-8")
    optional_reason = (ROOT / "db" / "migrations" / "015_optional_mould_history_reason.sql").read_text(encoding="utf-8")

    assert "ALTER COLUMN ProductID bigint NULL" in migration
    assert "CREATE TABLE omagmes.Drawing" in migration
    assert "CREATE TABLE omagmes.MouldProductCapability" in migration
    assert "id bigint IDENTITY(1,1) NOT NULL" in migration
    assert "Rectime datetime NOT NULL" in migration and "DEFAULT (GETDATE())" in migration
    assert "CREATE TABLE omagmes.MouldDrawing" not in migration
    assert "INSERT INTO omagmes.MouldProductCapability" not in migration
    assert "DROP CONSTRAINT CK_MouldHistory_Reason" in optional_reason
    assert "ALTER COLUMN ChangeReason nvarchar(500) NULL" in optional_reason
    assert "DELETE" not in optional_reason.upper()

    source_snapshot = (ROOT / "db" / "migrations" / "016_mould_source_values.sql").read_text(encoding="utf-8")
    assert "ALTER TABLE omagmes.Mould ADD SourceValuesJson nvarchar(max) NULL" in source_snapshot
    assert "DROP TABLE" not in source_snapshot.upper()


def test_mould_owned_standard_migration_replaces_product_path_without_duplicate_fk_drops() -> None:
    migration = (ROOT / "db" / "migrations" / "017_mould_owned_standards.sql").read_text(encoding="utf-8")

    assert "CREATE TABLE omagmes.MouldStandardRevision" in migration
    assert "CREATE TABLE omagmes.MouldUseEvent" in migration
    assert "DROP TABLE omagmes.ProductStandardRevision" in migration
    assert "DROP COLUMN ProductID" in migration
    assert "StatusCode='UNCONFIRMED',IsActive=0" in migration
    assert "CurrentAgeDrops=NULL,LifetimeAgeDrops=NULL" in migration
    assert "DROP CONSTRAINT FK_ProductionLot_StandardRevision" not in migration
    assert "DROP CONSTRAINT FK_ProductionEntry_LotStandard" not in migration
    assert "MouldUseEventID,ProductionLotID,MouldID,MouldStandardRevisionID" in migration


def test_settings_mould_and_drawing_routes_do_not_require_operator_or_reason(monkeypatch) -> None:
    saved_mould: list[dict] = []
    saved_drawing: list[dict] = []
    saved_capabilities: list[tuple[int, list[int]]] = []
    existing_mould = {"id": 71, "code": "M-1", "capabilities": [
        {"id": 4, "code": "P-4", "name": "Product 4", "family": "", "product_active": True, "capability_active": True},
        {"id": 5, "code": "P-5", "name": "Product 5", "family": "", "product_active": True, "capability_active": False},
    ]}
    monkeypatch.setattr(main_module.master_data_repository, "list_moulds", lambda: [existing_mould])
    monkeypatch.setattr(main_module.master_data_repository, "list_drawings", lambda: [])
    monkeypatch.setattr(main_module.master_data_repository, "save_mould", lambda mould_id, payload: saved_mould.append(payload) or {"id": 71})
    monkeypatch.setattr(main_module.master_data_repository, "save_drawing", lambda drawing_id, payload: saved_drawing.append(payload) or {"id": 91})
    monkeypatch.setattr(main_module.master_data_repository, "save_capabilities", lambda mould_id, product_ids: saved_capabilities.append((mould_id, product_ids)) or existing_mould)
    client = TestClient(main_module.app)

    assert client.get("/api/settings/moulds").json() == {"moulds": [existing_mould]}
    assert client.get("/api/settings/drawings").json() == {"drawings": []}
    mould = client.post("/api/settings/moulds", json={"code": "M-1", "name": "Mould one"})
    drawing = client.post("/api/settings/drawings", json={"drawing_no": "MN-DWG-001"})
    edit = client.put("/api/settings/moulds/71", json={"code": "M-1", "name": "Mould one", "drawing_id": 1})
    capabilities = client.put("/api/settings/moulds/71/capabilities", json={"product_ids": [4, 5]})

    assert mould.status_code == 201 and mould.json() == {"id": 71}
    assert drawing.status_code == 201 and drawing.json() == {"id": 91}
    assert edit.status_code == 200 and saved_mould[-1]["drawing_id"] == 1
    assert capabilities.status_code == 200 and saved_capabilities == [(71, [4, 5])]
    assert saved_mould[0]["status"] == "UNCONFIRMED" and saved_mould[0]["is_active"] is False
    assert saved_drawing[0]["drawing_no"] == "MN-DWG-001"
    assert "operator_id" not in saved_mould[0] and "reason" not in saved_mould[0]


def test_capability_fixture_saves_multiple_product_ids_and_audits_changes(monkeypatch) -> None:
    class FixtureCursor:
        def __init__(self) -> None:
            self.rows = []
            self.rowcount = -1
            self.statements: list[tuple[str, tuple]] = []

        def execute(self, query: str, params: tuple = ()) -> None:
            normalized = " ".join(query.split())
            self.statements.append((normalized, params))
            self.rows = []
            self.rowcount = -1
            if normalized.startswith("SELECT id FROM omagmes.Mould WITH"):
                self.rows = [(55,)]
            elif normalized.startswith("SELECT ProductID FROM omagmes.MouldProductCapability"):
                self.rows = [(10,)]
            elif normalized.startswith("SELECT id FROM omagmes.Product WHERE IsActive=1"):
                self.rows = [(product_id,) for product_id in params]
            elif normalized.startswith("UPDATE omagmes.MouldProductCapability SET IsActive=0"):
                self.rowcount = 1
            elif normalized.startswith("UPDATE omagmes.MouldProductCapability SET IsActive=1"):
                self.rowcount = 1 if params == (55, 10) else 0
            elif normalized.startswith("INSERT INTO omagmes.MouldProductCapability"):
                self.rowcount = 1

        def fetchone(self):
            return self.rows[0] if self.rows else None

        def fetchall(self):
            return list(self.rows)

    cursor = FixtureCursor()

    @contextmanager
    def fixture_connection(*, write: bool = False):
        assert write is False
        yield object(), cursor

    production_repository = SimpleNamespace(_connection=fixture_connection)
    repository = SQLServerMasterDataRepository(production_repository)  # type: ignore[arg-type]
    monkeypatch.setattr(repository, "list_moulds", lambda: [{"id": 55, "capabilities": []}])

    result = repository.save_capabilities(55, [20, 10, 20])

    assert result["id"] == 55
    assert ("INSERT INTO omagmes.MouldProductCapability (MouldID,ProductID,IsActive) VALUES (?,?,1)", (55, 20)) in cursor.statements
    history = next(params for query, params in cursor.statements if query.startswith("INSERT INTO omagmes.MouldHistory"))
    assert history[1] == "CAPABILITIES_CHANGED"
    assert json.loads(history[2]) == {"active_product_ids": [10]}
    assert json.loads(history[3]) == {"active_product_ids": [10, 20]}


def test_plan_match_resolves_exact_product_id_then_reads_explicit_capabilities() -> None:
    class FixtureCursor:
        def __init__(self) -> None:
            self.rows = []
            self.statements: list[tuple[str, tuple]] = []

        def execute(self, query: str, params: tuple = ()) -> None:
            normalized = " ".join(query.split())
            self.statements.append((normalized, params))
            if normalized.startswith("SELECT id,ProductCode,ProductName,ProductNameThai,IsActive"):
                self.rows = [(825, "ZCC-EXACT", "Existing Product", None, True),
                             (826, "ZCC-EXACT-OTHER", "Different Product", None, True)]
            elif "FROM omagmes.MouldProductCapability c" in normalized:
                assert params == (825,)
                self.rows = [(77, 825, "M-77", "Physical Mould", "ACTIVE", 12, 8, 3.75)]
            else:
                raise AssertionError(f"Unexpected fixture SQL: {normalized}")

        def fetchall(self):
            return list(self.rows)

    cursor = FixtureCursor()

    @contextmanager
    def fixture_connection(*, write: bool = False):
        assert write is False
        yield object(), cursor

    repository = SQLServerAutoLotRepository(SimpleNamespace(_connection=fixture_connection))  # type: ignore[arg-type]
    plans = repository.plans_with_product_matches([{"material_code": "ZCC-EXACT"}])
    product_id = plans[0]["product_match"]["product_id"]
    eligible = repository.active_moulds_for_product(product_id)

    assert product_id == 825
    assert plans[0]["product_match"]["product_code"] == "ZCC-EXACT"
    assert eligible == [{"id": 77, "product_id": 825, "code": "M-77", "name": "Physical Mould", "status": "ACTIVE",
                         "standard_revision_id": 12, "standard_pieces_per_drop": 8, "standard_cycle_time_sec": 3.75}]
    capability_sql = next(query for query, _ in cursor.statements if "FROM omagmes.MouldProductCapability c" in query)
    assert "FROM omagmes.MouldProductCapability c" in capability_sql
    assert "JOIN omagmes.Mould m" in capability_sql
    assert "m.ProductID" not in capability_sql
    assert "MouldStandardRevision" in capability_sql and "StatusCode='APPROVED'" in capability_sql


def test_approving_future_mould_standard_closes_prior_open_revision() -> None:
    class Cursor:
        def __init__(self) -> None:
            self.rows = []
            self.current = None
            self.statements: list[tuple[str, tuple]] = []

        def execute(self, query: str, params: tuple = ()) -> None:
            normalized = " ".join(query.split())
            self.statements.append((normalized, params))
            if normalized.startswith("SELECT CONVERT(nvarchar(40),EffectiveFrom,127)"):
                self.current = ("2027-01-01T00:00:00+07:00", None, "PENDING", 6, 2.5)
            elif normalized.startswith("SELECT id,CONVERT(nvarchar(40),EffectiveFrom,127)"):
                self.rows = [(15, datetime(2026, 1, 1), None)]
            else:
                self.current = None
                self.rows = []

        def fetchone(self):
            value, self.current = self.current, None
            return value

        def fetchall(self):
            value, self.rows = self.rows, []
            return value

    cursor = Cursor()
    SQLServerMasterDataRepository._approve_mould_standard(cursor, 7, 19, "reviewer")

    close = next(params for sql, params in cursor.statements if sql.startswith("UPDATE omagmes.MouldStandardRevision SET EffectiveTo"))
    approve = next(params for sql, params in cursor.statements if sql.startswith("UPDATE omagmes.MouldStandardRevision SET StatusCode='APPROVED'"))
    assert close == (datetime(2027, 1, 1, tzinfo=timezone(timedelta(hours=7))), 15)
    assert approve == ("reviewer", 19, 7)


def test_naive_mould_standard_timestamp_is_interpreted_as_bangkok_time() -> None:
    from backend.app.production_repository import BANGKOK

    normalized = SQLServerMasterDataRepository._effective_moment(datetime(2026, 12, 1, 8, 0))

    assert normalized is not None and normalized.tzinfo == BANGKOK
