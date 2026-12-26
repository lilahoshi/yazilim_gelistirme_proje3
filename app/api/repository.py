"""
P3-08 — İzole 3NF CRUD Veri Erişim Katmanı (Leyla Kurt)

Hilal'in P3-07 görevi (app/db/models.py, app/db/seed.py) henüz birleştirilmediği
için merge çakışmasını önlemek amacıyla kendi izole SQLAlchemy Core MetaData()
tanımını kullanır. Tablolar docs/er-diyagrami.md (P3-04) ve 2. hafta şema
hizalama kararlarıyla birebir uyumludur.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    UniqueConstraint,
    delete,
    insert,
    select,
    text,
    update,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session


# ---------------------------------------------------------------------------
# Alan Hataları (HTTP katmanında 404 / 409 / 422 olarak eşlenir)
# ---------------------------------------------------------------------------


class NotFoundError(Exception):
    """İstenen kayıt bulunamadı."""


class ConflictError(Exception):
    """Benzersizlik veya referans bütünlüğü çakışması."""


class ValidationDomainError(Exception):
    """İş kuralı veya deterministik akademik kural doğrulama hatası."""

    def __init__(self, message: str, validation: dict[str, Any] | None = None):
        super().__init__(message)
        self.message = message
        self.validation = validation


# ---------------------------------------------------------------------------
# İzole 3NF Tablo Şeması (P3-04 hizalı)
# ---------------------------------------------------------------------------

api_metadata = MetaData()

ogrenci_tbl = Table(
    "ogrenci",
    api_metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("takma_ad", String(50), nullable=False, unique=True),
    Column("seviye", Integer, nullable=False),
    Column("olusturma_tarihi", DateTime(timezone=True), nullable=False),
)

hedef_tbl = Table(
    "hedef",
    api_metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("ogrenci_id", Integer, ForeignKey("ogrenci.id", ondelete="CASCADE"), nullable=False),
    Column("aciklama", String(255), nullable=False),
    Column("aktif", Boolean, nullable=False, default=True),
)

ders_tbl = Table(
    "ders",
    api_metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("kod", String(20), nullable=False, unique=True),
    Column("ad", String(100), nullable=False),
    Column("akts", Integer, nullable=False),
    Column("zaman_dilimi", String(30), nullable=True),
    CheckConstraint("akts > 0", name="ck_ders_akts_positive"),
)

ders_onkosul_tbl = Table(
    "ders_onkosul",
    api_metadata,
    Column("ders_id", Integer, ForeignKey("ders.id", ondelete="CASCADE"), primary_key=True),
    Column("onkosul_ders_id", Integer, ForeignKey("ders.id", ondelete="RESTRICT"), primary_key=True),
    CheckConstraint("ders_id <> onkosul_ders_id", name="ck_onkosul_not_self"),
)

donem_tbl = Table(
    "donem",
    api_metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("yil", Integer, nullable=False),
    Column("ad", String(20), nullable=False),
    Column("max_akts", Integer, nullable=False),
    UniqueConstraint("yil", "ad", name="uq_donem_yil_ad"),
    CheckConstraint("max_akts > 0", name="ck_donem_max_akts_positive"),
)

ders_kaydi_tbl = Table(
    "ders_kaydi",
    api_metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("ogrenci_id", Integer, ForeignKey("ogrenci.id", ondelete="CASCADE"), nullable=False),
    Column("ders_id", Integer, ForeignKey("ders.id", ondelete="RESTRICT"), nullable=False),
    Column("donem_id", Integer, ForeignKey("donem.id", ondelete="RESTRICT"), nullable=True),
    Column("durum", String(20), nullable=False),
    Column("sonuc", String(20), nullable=True),
    UniqueConstraint("ogrenci_id", "ders_id", "donem_id", name="uq_ders_kaydi_ogrenci_ders_donem"),
)

donem_plani_tbl = Table(
    "donem_plani",
    api_metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("ogrenci_id", Integer, ForeignKey("ogrenci.id", ondelete="CASCADE"), nullable=False),
    Column("donem_id", Integer, ForeignKey("donem.id", ondelete="RESTRICT"), nullable=False),
    Column("durum", String(20), nullable=False),
    Column("olusturma_tarihi", DateTime(timezone=True), nullable=False),
    UniqueConstraint("ogrenci_id", "donem_id", name="uq_donem_plani_ogrenci_donem"),
)

donem_plani_detay_tbl = Table(
    "donem_plani_detay",
    api_metadata,
    Column("plan_id", Integer, ForeignKey("donem_plani.id", ondelete="CASCADE"), primary_key=True),
    Column("ders_id", Integer, ForeignKey("ders.id", ondelete="RESTRICT"), primary_key=True),
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def ensure_api_schema(db: Session) -> None:
    """API tablolarını idempotent olarak oluşturur ve SQLite FK kontrolünü açar."""
    bind = db.get_bind()
    api_metadata.create_all(bind=bind)
    if bind.dialect.name == "sqlite":
        db.execute(text("PRAGMA foreign_keys = ON"))


class AcademicRepository:
    """Öğrenci, ders, dönem, akademik geçmiş ve dönem planı CRUD deposu."""

    def __init__(self, db: Session):
        self.db = db
        ensure_api_schema(db)

    # -----------------------------------------------------------------------
    # Öğrenciler & Hedefler
    # -----------------------------------------------------------------------

    def _serialize_student(self, row: Any) -> dict[str, Any]:
        goals = (
            self.db.execute(
                select(hedef_tbl)
                .where(hedef_tbl.c.ogrenci_id == row.id)
                .order_by(hedef_tbl.c.aktif.desc(), hedef_tbl.c.id.desc())
            )
            .mappings()
            .all()
        )
        goal_list = [
            {"id": g["id"], "aciklama": g["aciklama"], "aktif": bool(g["aktif"])}
            for g in goals
        ]
        active_goal = next((g["aciklama"] for g in goal_list if g["aktif"]), None)
        return {
            "id": row.id,
            "takma_ad": row.takma_ad,
            "seviye": row.seviye,
            "hedef": active_goal,
            "hedefler": goal_list,
            "olusturma_tarihi": row.olusturma_tarihi,
        }

    def list_students(self) -> list[dict[str, Any]]:
        rows = self.db.execute(select(ogrenci_tbl).order_by(ogrenci_tbl.c.id)).all()
        return [self._serialize_student(r) for r in rows]

    def get_student(self, student_id: int) -> dict[str, Any]:
        row = self.db.execute(
            select(ogrenci_tbl).where(ogrenci_tbl.c.id == student_id)
        ).first()
        if not row:
            raise NotFoundError(f"Öğrenci bulunamadı: id={student_id}")
        return self._serialize_student(row)

    def create_student(self, takma_ad: str, seviye: int, hedef: str | None) -> dict[str, Any]:
        try:
            res = self.db.execute(
                insert(ogrenci_tbl).values(
                    takma_ad=takma_ad,
                    seviye=seviye,
                    olusturma_tarihi=_utc_now(),
                )
            )
            student_id = int(res.inserted_primary_key[0])
            if hedef:
                self.db.execute(
                    insert(hedef_tbl).values(
                        ogrenci_id=student_id,
                        aciklama=hedef,
                        aktif=True,
                    )
                )
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(f"Bu takma_ad zaten kayıtlı: {takma_ad}") from exc
        return self.get_student(student_id)

    def update_student(
        self,
        student_id: int,
        updates: dict[str, Any],
    ) -> dict[str, Any]:
        self.get_student(student_id)
        student_fields = {k: v for k, v in updates.items() if k in {"takma_ad", "seviye"}}
        try:
            if student_fields:
                self.db.execute(
                    update(ogrenci_tbl)
                    .where(ogrenci_tbl.c.id == student_id)
                    .values(**student_fields)
                )
            if "hedef" in updates:
                new_goal = updates["hedef"]
                self.db.execute(
                    update(hedef_tbl)
                    .where(hedef_tbl.c.ogrenci_id == student_id, hedef_tbl.c.aktif.is_(True))
                    .values(aktif=False)
                )
                if new_goal:
                    self.db.execute(
                        insert(hedef_tbl).values(
                            ogrenci_id=student_id,
                            aciklama=new_goal,
                            aktif=True,
                        )
                    )
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError("Öğrenci güncellemesi benzersizlik kısıtıyla çakıştı.") from exc
        return self.get_student(student_id)

    def delete_student(self, student_id: int) -> None:
        self.get_student(student_id)
        self.db.execute(delete(ogrenci_tbl).where(ogrenci_tbl.c.id == student_id))
        self.db.commit()

    # -----------------------------------------------------------------------
    # Ders Kataloğu & Ön Koşullar (DersOnkosul)
    # -----------------------------------------------------------------------

    def _get_prereq_map(self) -> dict[int, list[str]]:
        stmt = (
            select(ders_onkosul_tbl.c.ders_id, ders_tbl.c.kod)
            .join(ders_tbl, ders_tbl.c.id == ders_onkosul_tbl.c.onkosul_ders_id)
            .order_by(ders_tbl.c.kod)
        )
        mapping: dict[int, list[str]] = {}
        for row in self.db.execute(stmt).all():
            mapping.setdefault(row.ders_id, []).append(row.kod)
        return mapping

    def _serialize_course(self, row: Any, prereq_map: dict[int, list[str]]) -> dict[str, Any]:
        prereqs = prereq_map.get(row.id, [])
        return {
            "id": row.id,
            "kod": row.kod,
            "ad": row.ad,
            "akts": row.akts,
            "zaman_dilimi": row.zaman_dilimi,
            "onkosul": prereqs[0] if prereqs else None,
            "onkosullar": prereqs,
        }

    def list_courses(self) -> list[dict[str, Any]]:
        prereq_map = self._get_prereq_map()
        rows = self.db.execute(select(ders_tbl).order_by(ders_tbl.c.kod)).all()
        return [self._serialize_course(r, prereq_map) for r in rows]

    def get_course_catalog(self) -> dict[str, dict[str, Any]]:
        return {c["kod"]: c for c in self.list_courses()}

    def get_course(self, course_id: int) -> dict[str, Any]:
        row = self.db.execute(select(ders_tbl).where(ders_tbl.c.id == course_id)).first()
        if not row:
            raise NotFoundError(f"Ders bulunamadı: id={course_id}")
        return self._serialize_course(row, self._get_prereq_map())

    def get_course_by_code(self, kod: str) -> dict[str, Any] | None:
        row = self.db.execute(select(ders_tbl).where(ders_tbl.c.kod == kod.upper())).first()
        if not row:
            return None
        return self._serialize_course(row, self._get_prereq_map())

    def _resolve_prereq_ids(self, course_id: int, prereq_codes: list[str]) -> list[int]:
        if not prereq_codes:
            return []
        rows = (
            self.db.execute(select(ders_tbl.c.id, ders_tbl.c.kod).where(ders_tbl.c.kod.in_(prereq_codes)))
            .all()
        )
        code_to_id = {r.kod: r.id for r in rows}
        missing = [c for c in prereq_codes if c not in code_to_id]
        if missing:
            raise ValidationDomainError(f"Ön koşul dersi katalogda bulunamadı: {', '.join(missing)}")
        prereq_ids = [code_to_id[c] for c in prereq_codes]
        if course_id in prereq_ids:
            raise ValidationDomainError("Bir ders kendisini ön koşul olarak alamaz.")
        return prereq_ids

    def create_course(
        self,
        kod: str,
        ad: str,
        akts: int,
        zaman_dilimi: str | None,
        onkosullar: list[str],
    ) -> dict[str, Any]:
        try:
            res = self.db.execute(
                insert(ders_tbl).values(
                    kod=kod,
                    ad=ad,
                    akts=akts,
                    zaman_dilimi=zaman_dilimi,
                )
            )
            course_id = int(res.inserted_primary_key[0])
            prereq_ids = self._resolve_prereq_ids(course_id, onkosullar)
            for pid in prereq_ids:
                self.db.execute(
                    insert(ders_onkosul_tbl).values(ders_id=course_id, onkosul_ders_id=pid)
                )
            self.db.commit()
        except ValidationDomainError:
            self.db.rollback()
            raise
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(f"Bu ders kodu zaten kayıtlı: {kod}") from exc
        return self.get_course(course_id)

    def update_course(self, course_id: int, updates: dict[str, Any]) -> dict[str, Any]:
        existing = self.get_course(course_id)
        course_fields = {
            k: v for k, v in updates.items() if k in {"kod", "ad", "akts", "zaman_dilimi"}
        }
        try:
            if course_fields:
                self.db.execute(
                    update(ders_tbl).where(ders_tbl.c.id == course_id).values(**course_fields)
                )
            if "onkosullar" in updates:
                new_codes = updates["onkosullar"]
                effective_kod = course_fields.get("kod", existing["kod"])
                if effective_kod in new_codes:
                    raise ValidationDomainError("Bir ders kendisini ön koşul olarak alamaz.")
                prereq_ids = self._resolve_prereq_ids(course_id, new_codes)
                self.db.execute(delete(ders_onkosul_tbl).where(ders_onkosul_tbl.c.ders_id == course_id))
                for pid in prereq_ids:
                    self.db.execute(
                        insert(ders_onkosul_tbl).values(ders_id=course_id, onkosul_ders_id=pid)
                    )
            self.db.commit()
        except ValidationDomainError:
            self.db.rollback()
            raise
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError("Ders güncellemesi benzersizlik kısıtıyla çakıştı.") from exc
        return self.get_course(course_id)

    def delete_course(self, course_id: int) -> None:
        self.get_course(course_id)
        try:
            self.db.execute(delete(ders_tbl).where(ders_tbl.c.id == course_id))
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(
                "Bu ders başka kayıtlar (ön koşul, ders kaydı veya dönem planı) tarafından kullanıldığı için silinemez."
            ) from exc

    # -----------------------------------------------------------------------
    # Dönemler
    # -----------------------------------------------------------------------

    def _serialize_term(self, row: Any) -> dict[str, Any]:
        return {
            "id": row.id,
            "yil": row.yil,
            "ad": row.ad,
            "max_akts": row.max_akts,
        }

    def list_terms(self) -> list[dict[str, Any]]:
        rows = self.db.execute(
            select(donem_tbl).order_by(donem_tbl.c.yil, donem_tbl.c.ad)
        ).all()
        return [self._serialize_term(r) for r in rows]

    def get_term(self, term_id: int) -> dict[str, Any]:
        row = self.db.execute(select(donem_tbl).where(donem_tbl.c.id == term_id)).first()
        if not row:
            raise NotFoundError(f"Dönem bulunamadı: id={term_id}")
        return self._serialize_term(row)

    def create_term(self, yil: int, ad: str, max_akts: int) -> dict[str, Any]:
        try:
            res = self.db.execute(
                insert(donem_tbl).values(yil=yil, ad=ad, max_akts=max_akts)
            )
            term_id = int(res.inserted_primary_key[0])
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(f"Bu dönem zaten kayıtlı: {yil} {ad}") from exc
        return self.get_term(term_id)

    def update_term(self, term_id: int, updates: dict[str, Any]) -> dict[str, Any]:
        self.get_term(term_id)
        try:
            if updates:
                self.db.execute(
                    update(donem_tbl).where(donem_tbl.c.id == term_id).values(**updates)
                )
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError("Dönem güncellemesi benzersizlik kısıtıyla çakıştı.") from exc
        return self.get_term(term_id)

    def delete_term(self, term_id: int) -> None:
        self.get_term(term_id)
        try:
            self.db.execute(delete(donem_tbl).where(donem_tbl.c.id == term_id))
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(
                "Bu dönem ders kayıtları veya dönem planları tarafından kullanıldığı için silinemez."
            ) from exc

    # -----------------------------------------------------------------------
    # Akademik Geçmiş (DersKaydi)
    # -----------------------------------------------------------------------

    def _serialize_enrollment_row(self, row: Any) -> dict[str, Any]:
        return {
            "id": row.id,
            "ogrenci_id": row.ogrenci_id,
            "ders_id": row.ders_id,
            "ders_kodu": row.kod,
            "ders_adi": row.ad,
            "akts": row.akts,
            "donem_id": row.donem_id,
            "durum": row.durum,
            "sonuc": row.sonuc,
        }

    def list_enrollments(self, student_id: int) -> list[dict[str, Any]]:
        self.get_student(student_id)
        stmt = (
            select(
                ders_kaydi_tbl.c.id,
                ders_kaydi_tbl.c.ogrenci_id,
                ders_kaydi_tbl.c.ders_id,
                ders_tbl.c.kod,
                ders_tbl.c.ad,
                ders_tbl.c.akts,
                ders_kaydi_tbl.c.donem_id,
                ders_kaydi_tbl.c.durum,
                ders_kaydi_tbl.c.sonuc,
            )
            .join(ders_tbl, ders_tbl.c.id == ders_kaydi_tbl.c.ders_id)
            .where(ders_kaydi_tbl.c.ogrenci_id == student_id)
            .order_by(ders_kaydi_tbl.c.id)
        )
        rows = self.db.execute(stmt).all()
        return [self._serialize_enrollment_row(r) for r in rows]

    def get_enrollment(self, student_id: int, record_id: int) -> dict[str, Any]:
        stmt = (
            select(
                ders_kaydi_tbl.c.id,
                ders_kaydi_tbl.c.ogrenci_id,
                ders_kaydi_tbl.c.ders_id,
                ders_tbl.c.kod,
                ders_tbl.c.ad,
                ders_tbl.c.akts,
                ders_kaydi_tbl.c.donem_id,
                ders_kaydi_tbl.c.durum,
                ders_kaydi_tbl.c.sonuc,
            )
            .join(ders_tbl, ders_tbl.c.id == ders_kaydi_tbl.c.ders_id)
            .where(
                ders_kaydi_tbl.c.id == record_id,
                ders_kaydi_tbl.c.ogrenci_id == student_id,
            )
        )
        row = self.db.execute(stmt).first()
        if not row:
            raise NotFoundError(f"Ders kaydı bulunamadı: student_id={student_id}, record_id={record_id}")
        return self._serialize_enrollment_row(row)

    def _check_duplicate_enrollment(
        self,
        student_id: int,
        course_id: int,
        term_id: int | None,
        exclude_record_id: int | None = None,
    ) -> None:
        # SQLite UNIQUE kısıtı NULL donem_id değerlerini ayrı saydığı için açık kontrol yapılır.
        conds = [
            ders_kaydi_tbl.c.ogrenci_id == student_id,
            ders_kaydi_tbl.c.ders_id == course_id,
            ders_kaydi_tbl.c.donem_id.is_(None) if term_id is None else ders_kaydi_tbl.c.donem_id == term_id,
        ]
        if exclude_record_id is not None:
            conds.append(ders_kaydi_tbl.c.id != exclude_record_id)
        existing = self.db.execute(select(ders_kaydi_tbl.c.id).where(*conds)).first()
        if existing:
            raise ConflictError("Bu öğrenci için aynı ders ve dönem kaydı zaten mevcut.")

    def create_enrollment(
        self,
        student_id: int,
        course_id: int | None,
        course_code: str | None,
        term_id: int | None,
        durum: str,
        sonuc: str | None,
    ) -> dict[str, Any]:
        self.get_student(student_id)
        if term_id is not None:
            self.get_term(term_id)
        if course_id is not None:
            course = self.get_course(course_id)
        else:
            course = self.get_course_by_code(course_code or "")
            if not course:
                raise NotFoundError(f"Ders bulunamadı: kod={course_code}")
        self._check_duplicate_enrollment(student_id, course["id"], term_id)
        try:
            res = self.db.execute(
                insert(ders_kaydi_tbl).values(
                    ogrenci_id=student_id,
                    ders_id=course["id"],
                    donem_id=term_id,
                    durum=durum,
                    sonuc=sonuc,
                )
            )
            record_id = int(res.inserted_primary_key[0])
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError("Bu öğrenci için aynı ders ve dönem kaydı zaten mevcut.") from exc
        return self.get_enrollment(student_id, record_id)

    def update_enrollment(
        self,
        student_id: int,
        record_id: int,
        updates: dict[str, Any],
    ) -> dict[str, Any]:
        existing = self.get_enrollment(student_id, record_id)
        if "donem_id" in updates and updates["donem_id"] is not None:
            self.get_term(updates["donem_id"])
        target_term_id = updates.get("donem_id", existing["donem_id"])
        self._check_duplicate_enrollment(
            student_id,
            existing["ders_id"],
            target_term_id,
            exclude_record_id=record_id,
        )
        try:
            if updates:
                self.db.execute(
                    update(ders_kaydi_tbl)
                    .where(
                        ders_kaydi_tbl.c.id == record_id,
                        ders_kaydi_tbl.c.ogrenci_id == student_id,
                    )
                    .values(**updates)
                )
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError("Ders kaydı güncellemesi benzersizlik kısıtıyla çakıştı.") from exc
        return self.get_enrollment(student_id, record_id)

    def delete_enrollment(self, student_id: int, record_id: int) -> None:
        self.get_enrollment(student_id, record_id)
        self.db.execute(
            delete(ders_kaydi_tbl).where(
                ders_kaydi_tbl.c.id == record_id,
                ders_kaydi_tbl.c.ogrenci_id == student_id,
            )
        )
        self.db.commit()

    # -----------------------------------------------------------------------
    # Dönem Planları (DonemPlani + DonemPlaniDetay)
    # -----------------------------------------------------------------------

    def _serialize_plan_row(self, row: Any) -> dict[str, Any]:
        prereq_map = self._get_prereq_map()
        course_rows = self.db.execute(
            select(ders_tbl)
            .join(donem_plani_detay_tbl, donem_plani_detay_tbl.c.ders_id == ders_tbl.c.id)
            .where(donem_plani_detay_tbl.c.plan_id == row.id)
            .order_by(ders_tbl.c.kod)
        ).all()
        courses = [self._serialize_course(c, prereq_map) for c in course_rows]
        return {
            "id": row.id,
            "ogrenci_id": row.ogrenci_id,
            "donem_id": row.donem_id,
            "durum": row.durum,
            "olusturma_tarihi": row.olusturma_tarihi,
            "ders_kodlari": [c["kod"] for c in courses],
            "dersler": courses,
            "toplam_akts": sum(c["akts"] for c in courses),
        }

    def list_plans(
        self,
        student_id: int | None = None,
        term_id: int | None = None,
    ) -> list[dict[str, Any]]:
        stmt = select(donem_plani_tbl)
        if student_id is not None:
            stmt = stmt.where(donem_plani_tbl.c.ogrenci_id == student_id)
        if term_id is not None:
            stmt = stmt.where(donem_plani_tbl.c.donem_id == term_id)
        rows = self.db.execute(stmt.order_by(donem_plani_tbl.c.id)).all()
        return [self._serialize_plan_row(r) for r in rows]

    def get_plan(self, plan_id: int) -> dict[str, Any]:
        row = self.db.execute(
            select(donem_plani_tbl).where(donem_plani_tbl.c.id == plan_id)
        ).first()
        if not row:
            raise NotFoundError(f"Dönem planı bulunamadı: id={plan_id}")
        return self._serialize_plan_row(row)

    def create_plan(
        self,
        student_id: int,
        term_id: int,
        durum: str,
        course_ids: list[int],
    ) -> dict[str, Any]:
        try:
            res = self.db.execute(
                insert(donem_plani_tbl).values(
                    ogrenci_id=student_id,
                    donem_id=term_id,
                    durum=durum,
                    olusturma_tarihi=_utc_now(),
                )
            )
            plan_id = int(res.inserted_primary_key[0])
            for cid in course_ids:
                self.db.execute(
                    insert(donem_plani_detay_tbl).values(plan_id=plan_id, ders_id=cid)
                )
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError("Bu öğrenci ve dönem için zaten bir dönem planı mevcut.") from exc
        return self.get_plan(plan_id)

    def update_plan(
        self,
        plan_id: int,
        durum: str | None = None,
        course_ids: list[int] | None = None,
    ) -> dict[str, Any]:
        self.get_plan(plan_id)
        try:
            if durum is not None:
                self.db.execute(
                    update(donem_plani_tbl)
                    .where(donem_plani_tbl.c.id == plan_id)
                    .values(durum=durum)
                )
            if course_ids is not None:
                self.db.execute(
                    delete(donem_plani_detay_tbl).where(donem_plani_detay_tbl.c.plan_id == plan_id)
                )
                for cid in course_ids:
                    self.db.execute(
                        insert(donem_plani_detay_tbl).values(plan_id=plan_id, ders_id=cid)
                    )
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError("Dönem planı güncellemesi bütünlük kısıtıyla çakıştı.") from exc
        return self.get_plan(plan_id)

    def delete_plan(self, plan_id: int) -> None:
        self.get_plan(plan_id)
        self.db.execute(delete(donem_plani_tbl).where(donem_plani_tbl.c.id == plan_id))
        self.db.commit()
