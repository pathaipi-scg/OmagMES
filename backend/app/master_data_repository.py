from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from .production_repository import BANGKOK, SQLServerProductionRepository
from .sql_source import SourceUnavailable


class SQLServerMasterDataRepository:
    """SQL-backed Mould, Drawing, and explicit capability maintenance."""

    def __init__(self, production_repository: SQLServerProductionRepository) -> None:
        self.production_repository = production_repository

    @staticmethod
    def _json(value: Any) -> str:
        return json.dumps(value, ensure_ascii=False, default=str, sort_keys=True)

    @staticmethod
    def _mould_state(cursor: Any, mould_id: int) -> dict[str, Any] | None:
        cursor.execute("SELECT CASE WHEN COL_LENGTH('omagmes.Mould','CommissioningDate') IS NULL OR COL_LENGTH('omagmes.Mould','RetirementDate') IS NULL THEN 0 ELSE 1 END")
        lifecycle_dates_available = bool(cursor.fetchone()[0])
        lifecycle_select = ",CONVERT(nvarchar(10),CommissioningDate,23),CONVERT(nvarchar(10),RetirementDate,23)" if lifecycle_dates_available else ",CAST(NULL AS nvarchar(10)),CAST(NULL AS nvarchar(10))"
        cursor.execute(
            "SELECT id,MouldCode,MouldName,DrawingID,CurrentAgeDrops,LifetimeAgeDrops,StatusCode,IsActive,"
            + lifecycle_select + " FROM omagmes.Mould WHERE id=?",
            (mould_id,),
        )
        row = cursor.fetchone()
        if row is None:
            return None
        return {"id": int(row[0]), "code": str(row[1]), "name": row[2], "drawing_id": int(row[3]) if row[3] is not None else None,
                "current_age_drops": int(row[4]) if row[4] is not None else None,
                "lifetime_age_drops": int(row[5]) if row[5] is not None else None,
                "status": str(row[6]), "is_active": bool(row[7]),
                "commissioning_date": row[8], "retirement_date": row[9]}

    @classmethod
    def _write_history(cls, cursor: Any, mould_id: int, action: str, previous: dict[str, Any] | None,
                       current: dict[str, Any] | None) -> None:
        cursor.execute(
            "INSERT INTO omagmes.MouldHistory (MouldID,ActionCode,ChangedBy,ChangedAt,ChangeReason,PreviousStateJson,NewStateJson) "
            "VALUES (?,?,'OmagMES Settings',SYSDATETIMEOFFSET(),NULL,?,?)",
            (mould_id, action, cls._json(previous) if previous is not None else None,
             cls._json(current) if current is not None else None),
        )

    def list_moulds(self) -> list[dict[str, Any]]:
        with self.production_repository._connection() as (_, cursor):
            cursor.execute("SELECT CASE WHEN COL_LENGTH('omagmes.Mould','CommissioningDate') IS NULL OR COL_LENGTH('omagmes.Mould','RetirementDate') IS NULL THEN 0 ELSE 1 END")
            lifecycle_dates_available = bool(cursor.fetchone()[0])
            lifecycle_select = ",CONVERT(nvarchar(10),m.CommissioningDate,23),CONVERT(nvarchar(10),m.RetirementDate,23)" if lifecycle_dates_available else ",CAST(NULL AS nvarchar(10)),CAST(NULL AS nvarchar(10))"
            cursor.execute(
                "SELECT m.id,m.MouldCode,m.MouldName,m.DrawingID,d.DrawingNo,m.CurrentAgeDrops,m.LifetimeAgeDrops,m.StatusCode,m.IsActive,"
                "m.SourceWorkbook,m.SourceSheet,m.SourceRow,m.SourceFirstUseDate,m.SourceRetirementEvidenceRaw"
                + lifecycle_select + ",a.StandardPiecesPerDrop,a.WeightPerPiece,a.PiecesPerSqm,a.WeightPerSqm,"
                "l.RevisionNo,l.StatusCode AS LatestStandardStatus,l.StandardPiecesPerDrop AS LatestStandardPiecesPerDrop,"
                "l.WeightPerPiece AS LatestWeightPerPiece,l.PiecesPerSqm AS LatestPiecesPerSqm,l.WeightPerSqm AS LatestWeightPerSqm "
                "FROM omagmes.Mould m LEFT JOIN omagmes.Drawing d ON d.id=m.DrawingID "
                "OUTER APPLY (SELECT TOP (1) r.StandardPiecesPerDrop,r.WeightPerPiece,r.PiecesPerSqm,r.WeightPerSqm "
                "FROM omagmes.MouldStandardRevision r WHERE r.MouldID=m.id AND r.StatusCode='APPROVED' "
                "AND r.EffectiveFrom<=SYSDATETIMEOFFSET() AND (r.EffectiveTo IS NULL OR r.EffectiveTo>SYSDATETIMEOFFSET()) "
                "ORDER BY r.EffectiveFrom DESC,r.RevisionNo DESC) a "
                "OUTER APPLY (SELECT TOP (1) r.RevisionNo,r.StatusCode,r.StandardPiecesPerDrop,r.WeightPerPiece,r.PiecesPerSqm,r.WeightPerSqm "
                "FROM omagmes.MouldStandardRevision r WHERE r.MouldID=m.id "
                "ORDER BY r.RevisionNo DESC) l ORDER BY m.MouldCode,m.id"
            )
            mould_rows = cursor.fetchall()
            cursor.execute(
                "SELECT c.MouldID,p.id,p.ProductCode,p.ProductName,p.ProductFamily,p.IsActive,c.IsActive "
                "FROM omagmes.MouldProductCapability c JOIN omagmes.Product p ON p.id=c.ProductID "
                "ORDER BY c.MouldID,p.ProductCode,p.id"
            )
            capability_rows = cursor.fetchall()
        by_mould: dict[int, list[dict[str, Any]]] = {}
        for row in capability_rows:
            by_mould.setdefault(int(row[0]), []).append({
                "id": int(row[1]), "code": str(row[2]), "name": str(row[3]), "family": row[4] or "",
                "product_active": bool(row[5]), "capability_active": bool(row[6]),
            })
        return [{
            "id": int(row[0]), "code": str(row[1]), "name": str(row[2] or ""),
            "drawing_id": int(row[3]) if row[3] is not None else None, "drawing_no": row[4],
            "current_age_drops": int(row[5]) if row[5] is not None else None,
            "lifetime_age_drops": int(row[6]) if row[6] is not None else None,
            "status": str(row[7]), "is_active": bool(row[8]), "product_id": None,
            "capabilities": by_mould.get(int(row[0]), []),
            "source_workbook": row[9], "source_sheet": row[10], "source_row": row[11],
            "source_commissioning_date_raw": row[12], "source_retirement_evidence_raw": row[13],
            "commissioning_date": row[14], "retirement_date": row[15],
            "standard_pieces_per_drop": int(row[16]) if row[16] is not None else None,
            "weight_per_piece": float(row[17]) if row[17] is not None else None,
            "pieces_per_sqm": float(row[18]) if row[18] is not None else None,
            "weight_per_sqm": float(row[19]) if row[19] is not None else None,
            "latest_standard_revision_no": int(row[20]) if row[20] is not None else None,
            "latest_standard_status": str(row[21]) if row[21] is not None else None,
            "latest_standard_pieces_per_drop": int(row[22]) if row[22] is not None else None,
            "latest_weight_per_piece": float(row[23]) if row[23] is not None else None,
            "latest_pieces_per_sqm": float(row[24]) if row[24] is not None else None,
            "latest_weight_per_sqm": float(row[25]) if row[25] is not None else None,
        } for row in mould_rows]

    def list_drawings(self) -> list[dict[str, Any]]:
        with self.production_repository._connection() as (_, cursor):
            cursor.execute(
                "SELECT d.id,d.DrawingNo,d.Description,d.Revision,d.DrawingDate,d.ProductType,d.IsActive,d.SourceDocument,d.SourcePage,d.SourceRow,d.DescriptionNeedsReview,"
                "COUNT(m.id) AS LinkedMouldCount "
                "FROM omagmes.Drawing d LEFT JOIN omagmes.Mould m ON m.DrawingID=d.id "
                "GROUP BY d.id,d.DrawingNo,d.Description,d.Revision,d.DrawingDate,d.ProductType,d.IsActive,d.SourceDocument,d.SourcePage,d.SourceRow,d.DescriptionNeedsReview "
                "ORDER BY d.DrawingNo,d.id"
            )
            rows = cursor.fetchall()
        return [{"id": int(r[0]), "drawing_no": str(r[1]), "description": r[2], "revision": r[3],
                 "drawing_date": r[4].isoformat() if r[4] else None, "product_type": r[5], "is_active": bool(r[6]),
                 "source_document": r[7], "source_page": r[8], "source_row": r[9],
                 "description_needs_review": bool(r[10]), "linked_mould_count": int(r[11])} for r in rows]

    def mould_history(self, mould_id: int) -> list[dict[str, Any]]:
        with self.production_repository._connection() as (_, cursor):
            cursor.execute(
                "SELECT id,ActionCode,ChangedBy,ChangedAt,ChangeReason,PreviousStateJson,NewStateJson "
                "FROM omagmes.MouldHistory WHERE MouldID=? ORDER BY ChangedAt DESC,id DESC", (mould_id,),
            )
            rows = cursor.fetchall()
        result = []
        for row in rows:
            result.append({"id": int(row[0]), "action": str(row[1]), "changed_by": str(row[2]),
                           "changed_at": row[3].isoformat() if row[3] else None, "reason": row[4],
                           "previous_state": self._decode_json(row[5]), "new_state": self._decode_json(row[6])})
        return result

    @staticmethod
    def _decode_json(value: Any) -> Any:
        if value is None:
            return None
        try:
            return json.loads(value)
        except (TypeError, ValueError):
            return value

    @staticmethod
    def _validate_mould(payload: dict[str, Any]) -> dict[str, Any]:
        code = str(payload.get("code") or "").strip()
        name = str(payload.get("name") or "").strip()
        if not code or len(code) > 100:
            raise ValueError("Mould code is required and must be 100 characters or fewer.")
        if not name or len(name) > 200:
            raise ValueError("Mould name is required and must be 200 characters or fewer.")
        status = str(payload.get("status") or "").strip().upper()
        if status not in {"UNCONFIRMED", "ACTIVE", "RECONDITION", "RETIRED"}:
            raise ValueError("Status must be UNCONFIRMED, ACTIVE, RECONDITION, or RETIRED.")
        raw_current, raw_lifetime = payload.get("current_age_drops"), payload.get("lifetime_age_drops")
        current_age = int(raw_current) if raw_current is not None else None
        lifetime_age = int(raw_lifetime) if raw_lifetime is not None else None
        if (current_age is None) != (lifetime_age is None):
            raise ValueError("Current and lifetime age must both be unknown or both be known.")
        if current_age is not None and (current_age < 0 or lifetime_age is None or lifetime_age < current_age):
            raise ValueError("Lifetime age must be greater than or equal to current age; both must be non-negative.")
        drawing_id = payload.get("drawing_id")
        normalized_dates: dict[str, date | None] = {}
        for field, label in (("commissioning_date", "Commissioning date"), ("retirement_date", "Retirement date")):
            raw_date = str(payload.get(field) or "").strip()
            if not raw_date:
                normalized_dates[field] = None
                continue
            try:
                parsed_date = date.fromisoformat(raw_date)
            except ValueError:
                raise ValueError(f"{label} must use YYYY-MM-DD or be blank.") from None
            if parsed_date.isoformat() != raw_date:
                raise ValueError(f"{label} must use YYYY-MM-DD or be blank.")
            normalized_dates[field] = parsed_date
        commissioning_date = normalized_dates["commissioning_date"]
        retirement_date = normalized_dates["retirement_date"]
        if commissioning_date is not None and retirement_date is not None and retirement_date < commissioning_date:
            raise ValueError("Retirement date cannot precede commissioning date.")
        return {"code": code, "name": name, "status": status, "is_active": bool(payload.get("is_active", True)),
                "current_age_drops": current_age, "lifetime_age_drops": lifetime_age,
                "drawing_id": int(drawing_id) if drawing_id is not None else None,
                "commissioning_date": commissioning_date.isoformat() if commissioning_date else None,
                "retirement_date": retirement_date.isoformat() if retirement_date else None}

    def save_mould(self, mould_id: int | None, payload: dict[str, Any]) -> dict[str, Any]:
        values = self._validate_mould(payload)
        with self.production_repository._connection(write=True) as (_, cursor):
            cursor.execute("SELECT CASE WHEN COL_LENGTH('omagmes.Mould','CommissioningDate') IS NULL OR COL_LENGTH('omagmes.Mould','RetirementDate') IS NULL THEN 0 ELSE 1 END")
            lifecycle_dates_available = bool(cursor.fetchone()[0])
            if not lifecycle_dates_available and (values["commissioning_date"] is not None or values["retirement_date"] is not None):
                raise ValueError("Editable lifecycle dates are unavailable until database migration 018 is applied.")
            cursor.execute("SELECT id FROM omagmes.Mould WITH (UPDLOCK,HOLDLOCK) WHERE MouldCode=? AND (? IS NULL OR id<>?)", (values["code"], mould_id, mould_id))
            if cursor.fetchone() is not None:
                raise ValueError(f"Mould code '{values['code']}' is already in use.")
            if values["drawing_id"] is not None:
                cursor.execute("SELECT 1 FROM omagmes.Drawing WHERE id=?", (values["drawing_id"],))
                if cursor.fetchone() is None:
                    raise ValueError("Selected Drawing was not found; no Mould change was saved.")
            if mould_id is None:
                columns = "MouldCode,MouldName,CurrentAgeDrops,LifetimeAgeDrops,StatusCode,IsActive,DrawingID"
                params = (values["code"], values["name"], values["current_age_drops"], values["lifetime_age_drops"], values["status"], values["is_active"], values["drawing_id"])
                if lifecycle_dates_available:
                    columns += ",CommissioningDate,RetirementDate"
                    params += (values["commissioning_date"], values["retirement_date"])
                cursor.execute(f"INSERT INTO omagmes.Mould ({columns}) OUTPUT INSERTED.id VALUES ({','.join('?' for _ in params)})", params)
                row = cursor.fetchone()
                if row is None:
                    raise SourceUnavailable("Mould insert returned no identity; transaction rolled back.")
                saved_id = int(row[0])
                current = self._mould_state(cursor, saved_id)
                self._write_history(cursor, saved_id, "REGISTERED", None, current)
            else:
                previous = self._mould_state(cursor, mould_id)
                if previous is None:
                    raise ValueError("Mould was not found; reload the register.")
                assignments = "MouldCode=?,MouldName=?,CurrentAgeDrops=?,LifetimeAgeDrops=?,StatusCode=?,IsActive=?,DrawingID=?"
                params = (values["code"], values["name"], values["current_age_drops"], values["lifetime_age_drops"], values["status"], values["is_active"], values["drawing_id"])
                if lifecycle_dates_available:
                    assignments += ",CommissioningDate=?,RetirementDate=?"
                    params += (values["commissioning_date"], values["retirement_date"])
                cursor.execute(f"UPDATE omagmes.Mould SET {assignments} WHERE id=?", params + (mould_id,))
                saved_id = mould_id
                current = self._mould_state(cursor, saved_id)
                action = "STATUS_CHANGED" if (previous["status"], previous["is_active"]) != (current["status"], current["is_active"]) else "UPDATED"
                self._write_history(cursor, saved_id, action, previous, current)
        return next((row for row in self.list_moulds() if row["id"] == saved_id), {"id": saved_id})

    def list_products(self) -> list[dict[str, Any]]:
        with self.production_repository._connection() as (_, cursor):
            cursor.execute(
                "SELECT id,ProductCode,ProductName,ProductNameThai,ProductFamily,IsActive,"
                "SourceWorkbook,SourceSheet,SourceRow,SourceNeedsReview FROM omagmes.Product ORDER BY ProductCode,id"
            )
            rows = cursor.fetchall()
            cursor.execute(
                "SELECT c.ProductID,m.MouldCode FROM omagmes.MouldProductCapability c "
                "JOIN omagmes.Mould m ON m.id=c.MouldID WHERE c.IsActive=1 ORDER BY c.ProductID,m.MouldCode"
            )
            compatibility_rows = cursor.fetchall()
        compatible_moulds: dict[int, list[str]] = {}
        for product_id, mould_code in compatibility_rows:
            compatible_moulds.setdefault(int(product_id), []).append(str(mould_code))
        return [{"id": int(r[0]), "code": str(r[1]), "name": str(r[2]), "name_thai": r[3],
                 "family": r[4] or "", "active": bool(r[5]), "source_workbook": r[6],
                 "source_sheet": r[7], "source_row": r[8], "source_needs_review": bool(r[9]),
                 "compatible_moulds": compatible_moulds.get(int(r[0]), [])} for r in rows]

    @staticmethod
    def _validate_product(payload: dict[str, Any]) -> dict[str, Any]:
        code = str(payload.get("code") or "").strip()
        name = str(payload.get("name") or "").strip()
        name_thai = str(payload.get("name_thai") or "").strip() or None
        family = str(payload.get("family") or "").strip() or None
        if not code or len(code) > 100:
            raise ValueError("Product code is required and must be 100 characters or fewer.")
        if not name or len(name) > 400 or (name_thai is not None and len(name_thai) > 400):
            raise ValueError("English Product name is required and Product names must be 400 characters or fewer.")
        if family is not None and len(family) > 200:
            raise ValueError("Product family must be 200 characters or fewer.")
        return {"code": code, "name": name, "name_thai": name_thai, "family": family,
                "active": bool(payload.get("active", False))}

    def save_product(self, product_id: int | None, payload: dict[str, Any]) -> dict[str, Any]:
        values = self._validate_product(payload)
        with self.production_repository._connection(write=True) as (_, cursor):
            cursor.execute("SELECT id FROM omagmes.Product WITH (UPDLOCK,HOLDLOCK) WHERE ProductCode=? AND (? IS NULL OR id<>?)", (values["code"], product_id, product_id))
            if cursor.fetchone() is not None:
                raise ValueError(f"Product code '{values['code']}' is already in use.")
            if product_id is None:
                cursor.execute(
                    "INSERT INTO omagmes.Product (ProductCode,ProductName,ProductNameThai,ProductFamily,IsActive) "
                    "OUTPUT INSERTED.id VALUES (?,?,?,?,?)",
                    (values["code"], values["name"], values["name_thai"], values["family"], values["active"]),
                )
                row = cursor.fetchone()
                if row is None:
                    raise SourceUnavailable("Product insert returned no identity; transaction rolled back.")
                saved_id = int(row[0])
            else:
                cursor.execute("SELECT id FROM omagmes.Product WITH (UPDLOCK,HOLDLOCK) WHERE id=?", (product_id,))
                if cursor.fetchone() is None:
                    raise ValueError("Product was not found; reload the Product register.")
                cursor.execute(
                    "UPDATE omagmes.Product SET ProductCode=?,ProductName=?,ProductNameThai=?,ProductFamily=?,IsActive=? WHERE id=?",
                    (values["code"], values["name"], values["name_thai"], values["family"], values["active"], product_id),
                )
                saved_id = product_id
        return next((row for row in self.list_products() if row["id"] == saved_id), {"id": saved_id})

    def list_mould_standards(self, mould_id: int) -> list[dict[str, Any]]:
        with self.production_repository._connection() as (_, cursor):
            cursor.execute("SELECT id FROM omagmes.Mould WHERE id=?", (mould_id,))
            if cursor.fetchone() is None:
                raise ValueError("Mould was not found; reload the Mould register.")
            cursor.execute(
                "SELECT id,RevisionNo,StandardPiecesPerDrop,WeightPerPiece,PiecesPerSqm,WeightPerSqm,SandFormulaCode,"
                "StandardCycleTimeSec,CONVERT(nvarchar(40),EffectiveFrom,127),CONVERT(nvarchar(40),EffectiveTo,127),"
                "StatusCode,ApprovedBy,CONVERT(nvarchar(40),ApprovedAt,127),ChangeReason,SourceDocument,SourceRow "
                "FROM omagmes.MouldStandardRevision WHERE MouldID=? ORDER BY RevisionNo DESC,id DESC", (mould_id,),
            )
            rows = cursor.fetchall()
        return [{"id": int(r[0]), "revision_no": int(r[1]),
                 "standard_pieces_per_drop": int(r[2]) if r[2] is not None else None,
                 "weight_per_piece": float(r[3]) if r[3] is not None else None,
                 "pieces_per_sqm": float(r[4]) if r[4] is not None else None,
                 "weight_per_sqm": float(r[5]) if r[5] is not None else None,
                 "sand_formula_code": r[6],
                 "standard_cycle_time_sec": float(r[7]) if r[7] is not None else None,
                 "effective_from": str(r[8]) if r[8] else None,
                 "effective_to": str(r[9]) if r[9] else None, "status": str(r[10]),
                 "approved_by": r[11], "approved_at": str(r[12]) if r[12] else None,
                 "change_reason": str(r[13]), "source_document": r[14], "source_row": r[15]} for r in rows]

    @staticmethod
    def _effective_moment(value: Any) -> datetime | None:
        if value is None:
            return None
        moment = value if isinstance(value, datetime) else datetime.fromisoformat(str(value))
        return moment.replace(tzinfo=BANGKOK) if moment.tzinfo is None else moment

    @classmethod
    def _standard_values(cls, payload: dict[str, Any]) -> tuple[int | None, Decimal | None, Decimal | None, str | None, Decimal | None, datetime | None, datetime | None, str]:
        raw_pieces = payload.get("standard_pieces_per_drop")
        pieces = int(raw_pieces) if raw_pieces is not None else None
        decimals: list[Decimal | None] = []
        for key in ("weight_per_piece", "pieces_per_sqm", "standard_cycle_time_sec"):
            raw = payload.get(key)
            if raw is None or raw == "":
                decimals.append(None)
                continue
            try:
                value = Decimal(str(raw))
            except (InvalidOperation, ValueError):
                raise ValueError(f"{key.replace('_', ' ')} must be numeric.") from None
            if not value.is_finite() or value <= 0:
                raise ValueError(f"{key.replace('_', ' ')} must be a positive finite value.")
            decimals.append(value)
        weight_per_piece, pieces_per_sqm, cycle = decimals
        formula = str(payload.get("sand_formula_code") or "").strip() or None
        if formula is not None and len(formula) > 100:
            raise ValueError("Sand Formula must be 100 characters or fewer.")
        if pieces is not None and pieces <= 0:
            raise ValueError("Pieces/Drop must be a positive whole number.")
        if pieces is None and weight_per_piece is None and pieces_per_sqm is None and formula is None and cycle is None:
            raise ValueError("Enter at least one verified Mould specification before saving.")
        effective_from = cls._effective_moment(payload.get("effective_from"))
        effective_to = cls._effective_moment(payload.get("effective_to"))
        reason = str(payload.get("change_reason") or "").strip()
        if effective_to is not None and (effective_from is None or effective_to <= effective_from):
            raise ValueError("Effective end timestamp must be later than its start.")
        if len(reason) > 500:
            raise ValueError("Source/change note must be 500 characters or fewer.")
        return pieces, weight_per_piece, pieces_per_sqm, formula, cycle, effective_from, effective_to, reason

    def create_mould_standard(self, mould_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        pieces, weight_per_piece, pieces_per_sqm, formula, cycle, effective_from, effective_to, reason = self._standard_values(payload)
        reason = reason or "Maintained in OmagMES Mould Settings"
        with self.production_repository._connection(write=True) as (_, cursor):
            cursor.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
            cursor.execute("SELECT id FROM omagmes.Mould WITH (UPDLOCK,HOLDLOCK) WHERE id=?", (mould_id,))
            if cursor.fetchone() is None:
                raise ValueError("Mould was not found; reload the Mould register.")
            cursor.execute("SELECT ISNULL(MAX(RevisionNo),0)+1 FROM omagmes.MouldStandardRevision WITH (UPDLOCK,HOLDLOCK) WHERE MouldID=?", (mould_id,))
            revision = int(cursor.fetchone()[0])
            cursor.execute(
                "INSERT INTO omagmes.MouldStandardRevision (MouldID,RevisionNo,StandardPiecesPerDrop,WeightPerPiece,PiecesPerSqm,SandFormulaCode,StandardCycleTimeSec,EffectiveFrom,EffectiveTo,StatusCode,ApprovedBy,ApprovedAt,ChangeReason,SourceDocument,SourceRow) "
                "OUTPUT INSERTED.id VALUES (?,?,?,?,?,?,?,?,?,'PENDING',NULL,NULL,?,?,?)",
                (mould_id, revision, pieces, weight_per_piece, pieces_per_sqm, formula, cycle, effective_from, effective_to, reason,
                 payload.get("source_document"), payload.get("source_row")),
            )
            row = cursor.fetchone()
            revision_id = int(row[0])
            self._write_history(
                cursor, mould_id, "STANDARD_CREATED", None,
                {"id": revision_id, "revision_no": revision, "pieces_per_drop": pieces,
                 "weight_per_piece": str(weight_per_piece) if weight_per_piece is not None else None,
                 "pieces_per_sqm": str(pieces_per_sqm) if pieces_per_sqm is not None else None,
                 "sand_formula_code": formula, "cycle_time_sec": str(cycle) if cycle is not None else None,
                 "effective_from": effective_from.isoformat() if effective_from else None,
                 "effective_to": effective_to.isoformat() if effective_to else None, "status": "PENDING"},
            )
            if pieces is not None and cycle is not None and effective_from is not None:
                self._approve_mould_standard(cursor, mould_id, revision_id, "OmagMES Settings")
        return next((item for item in self.list_mould_standards(mould_id) if item["id"] == revision_id), {"id": revision_id})

    def update_pending_mould_standard(self, mould_id: int, revision_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        pieces, weight_per_piece, pieces_per_sqm, formula, cycle, effective_from, effective_to, reason = self._standard_values(payload)
        with self.production_repository._connection(write=True) as (_, cursor):
            cursor.execute(
                "SELECT id,StandardPiecesPerDrop,WeightPerPiece,PiecesPerSqm,SandFormulaCode,StandardCycleTimeSec,"
                "CONVERT(nvarchar(40),EffectiveFrom,127),CONVERT(nvarchar(40),EffectiveTo,127),ChangeReason "
                "FROM omagmes.MouldStandardRevision WITH (UPDLOCK,HOLDLOCK) WHERE id=? AND MouldID=? AND StatusCode='PENDING'",
                (revision_id, mould_id),
            )
            row = cursor.fetchone()
            if row is None:
                raise ValueError("Only a pending revision belonging to this Mould can be edited.")
            reason = reason or str(row[8] or "Maintained in OmagMES Mould Settings")
            previous = {"id": int(row[0]), "pieces_per_drop": row[1], "weight_per_piece": str(row[2]) if row[2] is not None else None,
                        "pieces_per_sqm": str(row[3]) if row[3] is not None else None, "sand_formula_code": row[4],
                        "cycle_time_sec": str(row[5]) if row[5] is not None else None,
                        "effective_from": str(row[6]) if row[6] else None,
                        "effective_to": str(row[7]) if row[7] else None, "change_reason": row[8]}
            cursor.execute(
                "UPDATE omagmes.MouldStandardRevision SET StandardPiecesPerDrop=?,WeightPerPiece=?,PiecesPerSqm=?,"
                "SandFormulaCode=?,StandardCycleTimeSec=?,EffectiveFrom=?,EffectiveTo=?,ChangeReason=? WHERE id=? AND MouldID=? AND StatusCode='PENDING'",
                (pieces, weight_per_piece, pieces_per_sqm, formula, cycle, effective_from, effective_to, reason, revision_id, mould_id),
            )
            cursor.execute(
                "SELECT StandardPiecesPerDrop,WeightPerPiece,PiecesPerSqm,SandFormulaCode,StandardCycleTimeSec,"
                "CONVERT(nvarchar(40),EffectiveFrom,127),CONVERT(nvarchar(40),EffectiveTo,127),ChangeReason "
                "FROM omagmes.MouldStandardRevision WHERE id=? AND MouldID=?",
                (revision_id, mould_id),
            )
            saved = cursor.fetchone()
            current = {"id": revision_id, "pieces_per_drop": saved[0], "weight_per_piece": str(saved[1]) if saved[1] is not None else None,
                       "pieces_per_sqm": str(saved[2]) if saved[2] is not None else None, "sand_formula_code": saved[3],
                       "cycle_time_sec": str(saved[4]) if saved[4] is not None else None,
                       "effective_from": str(saved[5]) if saved[5] else None,
                       "effective_to": str(saved[6]) if saved[6] else None, "change_reason": saved[7]}
            self._write_history(cursor, mould_id, "STANDARD_PENDING_UPDATED", previous, current)
            if pieces is not None and cycle is not None and effective_from is not None:
                self._approve_mould_standard(cursor, mould_id, revision_id, "OmagMES Settings")
        return next((item for item in self.list_mould_standards(mould_id) if item["id"] == revision_id), {"id": revision_id})

    @classmethod
    def _approve_mould_standard(cls, cursor: Any, mould_id: int, revision_id: int, approved_by: str) -> None:
        cursor.execute(
            "SELECT CONVERT(nvarchar(40),EffectiveFrom,127),CONVERT(nvarchar(40),EffectiveTo,127),StatusCode,StandardPiecesPerDrop,StandardCycleTimeSec FROM omagmes.MouldStandardRevision WITH (UPDLOCK,HOLDLOCK) WHERE id=? AND MouldID=?",
            (revision_id, mould_id),
        )
        raw_target = cursor.fetchone()
        target = None if raw_target is None else (
            cls._effective_moment(raw_target[0]), cls._effective_moment(raw_target[1]),
            raw_target[2], raw_target[3], raw_target[4],
        )
        if target is None or str(target[2]) != "PENDING":
            raise ValueError("Only a pending standard revision for this Mould can be approved.")
        if target[0] is None or target[3] is None or target[4] is None:
            raise ValueError("Approval requires Pieces/Drop, Cycle Time, and an effective start; other verified fields may remain blank.")
        cursor.execute(
            "SELECT id,CONVERT(nvarchar(40),EffectiveFrom,127),CONVERT(nvarchar(40),EffectiveTo,127) FROM omagmes.MouldStandardRevision WITH (UPDLOCK,HOLDLOCK) "
            "WHERE MouldID=? AND StatusCode='APPROVED' AND EffectiveFrom < COALESCE(?,CONVERT(datetimeoffset,'9999-12-31')) "
            "AND COALESCE(EffectiveTo,CONVERT(datetimeoffset,'9999-12-31')) > ?",
            (mould_id, target[1], target[0]),
        )
        overlapping = cursor.fetchall()
        for existing in overlapping:
            existing_start = cls._effective_moment(existing[1])
            if existing[2] is None and existing_start is not None and existing_start < target[0]:
                cursor.execute(
                    "UPDATE omagmes.MouldStandardRevision SET EffectiveTo=? WHERE id=? AND EffectiveTo IS NULL",
                    (target[0], int(existing[0])),
                )
            else:
                raise ValueError("Approved Mould standard effective periods cannot overlap; reschedule the pending revision.")
        cursor.execute(
            "UPDATE omagmes.MouldStandardRevision SET StatusCode='APPROVED',ApprovedBy=?,ApprovedAt=SYSDATETIMEOFFSET() WHERE id=? AND MouldID=?",
            (approved_by, revision_id, mould_id),
        )
        cls._write_history(
            cursor, mould_id, "STANDARD_AUTO_APPROVED",
            {"revision_id": revision_id, "status": "PENDING"},
            {"revision_id": revision_id, "status": "APPROVED", "approved_by": approved_by},
        )

    def approve_mould_standard(self, mould_id: int, revision_id: int, approved_by: str) -> dict[str, Any]:
        actor = str(approved_by or "OmagMES Settings").strip() or "OmagMES Settings"
        if len(actor) > 200:
            raise ValueError("Approval label must be 200 characters or fewer.")
        with self.production_repository._connection(write=True) as (_, cursor):
            cursor.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
            self._approve_mould_standard(cursor, mould_id, revision_id, actor)
        return next((item for item in self.list_mould_standards(mould_id) if item["id"] == revision_id), {"id": revision_id})

    def save_capabilities(self, mould_id: int, product_ids: list[int]) -> dict[str, Any]:
        selected = sorted(set(int(value) for value in product_ids))
        if any(value <= 0 for value in selected):
            raise ValueError("Product IDs must be positive.")
        with self.production_repository._connection() as (_, cursor):
            cursor.execute("SELECT id FROM omagmes.Mould WITH (UPDLOCK,HOLDLOCK) WHERE id=?", (mould_id,))
            if cursor.fetchone() is None:
                raise ValueError("Mould was not found; reload the register.")
            cursor.execute(
                "SELECT ProductID FROM omagmes.MouldProductCapability WITH (UPDLOCK,HOLDLOCK) "
                "WHERE MouldID=? AND IsActive=1 ORDER BY ProductID",
                (mould_id,),
            )
            previous_product_ids = [int(row[0]) for row in cursor.fetchall()]
            if selected:
                cursor.execute("SELECT id FROM omagmes.Product WHERE IsActive=1 AND id IN (" + ",".join("?" for _ in selected) + ")", selected)
                found = {int(row[0]) for row in cursor.fetchall()}
                if found != set(selected):
                    raise ValueError("Every selected Product must exist and be active; capability changes were not saved.")
            cursor.execute("UPDATE omagmes.MouldProductCapability SET IsActive=0 WHERE MouldID=? AND IsActive=1", (mould_id,))
            for product_id in selected:
                cursor.execute(
                    "UPDATE omagmes.MouldProductCapability SET IsActive=1 WHERE MouldID=? AND ProductID=?",
                    (mould_id, product_id),
                )
                if cursor.rowcount == 0:
                    cursor.execute("INSERT INTO omagmes.MouldProductCapability (MouldID,ProductID,IsActive) VALUES (?,?,1)", (mould_id, product_id))
            if previous_product_ids != selected:
                self._write_history(
                    cursor, mould_id, "CAPABILITIES_CHANGED",
                    {"active_product_ids": previous_product_ids},
                    {"active_product_ids": selected},
                )
        return next((row for row in self.list_moulds() if row["id"] == mould_id), {"id": mould_id})

    @staticmethod
    def _validate_drawing(payload: dict[str, Any]) -> dict[str, Any]:
        drawing_no = str(payload.get("drawing_no") or "").strip()
        if not drawing_no or len(drawing_no) > 50:
            raise ValueError("Drawing number is required and must be 50 characters or fewer.")
        description = str(payload["description"]).strip() if payload.get("description") is not None else None
        revision = str(payload["revision"]).strip() if payload.get("revision") is not None else None
        product_type = str(payload["product_type"]).strip() if payload.get("product_type") is not None else None
        drawing_date = payload.get("drawing_date")
        if drawing_date:
            try:
                date.fromisoformat(str(drawing_date))
            except ValueError:
                raise ValueError("Drawing date must use YYYY-MM-DD or be blank.") from None
        return {"drawing_no": drawing_no, "description": description or None, "revision": revision or None,
                "drawing_date": drawing_date or None, "product_type": product_type or None,
                "is_active": bool(payload.get("is_active", True)),
                "description_needs_review": bool(payload.get("description_needs_review", False))}

    def save_drawing(self, drawing_id: int | None, payload: dict[str, Any]) -> dict[str, Any]:
        values = self._validate_drawing(payload)
        with self.production_repository._connection(write=True) as (_, cursor):
            cursor.execute("SELECT id FROM omagmes.Drawing WITH (UPDLOCK,HOLDLOCK) WHERE DrawingNo=? AND (? IS NULL OR id<>?)", (values["drawing_no"], drawing_id, drawing_id))
            if cursor.fetchone() is not None:
                raise ValueError(f"Drawing number '{values['drawing_no']}' is already in use.")
            if drawing_id is None:
                cursor.execute(
                    "INSERT INTO omagmes.Drawing (DrawingNo,Description,Revision,DrawingDate,ProductType,IsActive,DescriptionNeedsReview) "
                    "OUTPUT INSERTED.id VALUES (?,?,?,?,?,?,?)",
                    (values["drawing_no"], values["description"], values["revision"], values["drawing_date"],
                     values["product_type"], values["is_active"], values["description_needs_review"]),
                )
                row = cursor.fetchone()
                if row is None:
                    raise SourceUnavailable("Drawing insert returned no identity; transaction rolled back.")
                saved_id = int(row[0])
            else:
                cursor.execute("SELECT 1 FROM omagmes.Drawing WHERE id=?", (drawing_id,))
                if cursor.fetchone() is None:
                    raise ValueError("Drawing was not found; reload the register.")
                cursor.execute(
                    "UPDATE omagmes.Drawing SET DrawingNo=?,Description=?,Revision=?,DrawingDate=?,ProductType=?,IsActive=?,DescriptionNeedsReview=? WHERE id=?",
                    (values["drawing_no"], values["description"], values["revision"], values["drawing_date"],
                     values["product_type"], values["is_active"], values["description_needs_review"], drawing_id),
                )
                saved_id = drawing_id
        return next((row for row in self.list_drawings() if row["id"] == saved_id), {"id": saved_id})
