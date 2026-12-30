"""
P3-08 — P3-07 ORM Modelleri Üzerinde 3NF CRUD Veri Erişim Katmanı (Leyla Kurt)

`app/db/models.py` (P3-07 — Hilal Akça) içindeki tek ortak SQLAlchemy ORM
şemasını (`Base.metadata`) kullanır; böylece seed, API uçları ve veri tabanı
testleri birebir aynı 10 tablolu 3NF şeması üzerinde çalışır.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, insert, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai.advisor import ADVISORY_NOTICE
from app.db.database import Base
from app.db.models import (
    AI_Oneri,
    Ders,
    DersKaydi,
    DersOnkosul,
    Donem,
    DonemPlani,
    DonemPlaniDetay,
    Hedef,
    Ogrenci,
    OneriDers,
)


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


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def ensure_api_schema(db: Session) -> None:
    """P3-07 ORM tablolarını idempotent olarak oluşturur ve SQLite FK kontrolünü açar."""
    bind = db.get_bind()
    Base.metadata.create_all(bind=bind)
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

    def _serialize_student(self, student: Ogrenci) -> dict[str, Any]:
        goals = self.db.scalars(
            select(Hedef)
            .where(Hedef.ogrenci_id == student.id)
            .order_by(Hedef.aktif.desc(), Hedef.id.desc())
        ).all()
        goal_list = [
            {"id": g.id, "aciklama": g.aciklama, "aktif": bool(g.aktif)}
            for g in goals
        ]
        active_goal = next((g["aciklama"] for g in goal_list if g["aktif"]), None)
        return {
            "id": student.id,
            "takma_ad": student.takma_ad,
            "seviye": student.seviye,
            "hedef": active_goal,
            "hedefler": goal_list,
            "olusturma_tarihi": student.olusturma_tarihi,
        }

    def list_students(self) -> list[dict[str, Any]]:
        rows = self.db.scalars(select(Ogrenci).order_by(Ogrenci.id)).all()
        return [self._serialize_student(r) for r in rows]

    def get_student(self, student_id: int) -> dict[str, Any]:
        student = self.db.scalar(select(Ogrenci).where(Ogrenci.id == student_id))
        if not student:
            raise NotFoundError(f"Öğrenci bulunamadı: id={student_id}")
        return self._serialize_student(student)

    def create_student(self, takma_ad: str, seviye: int, hedef: str | None) -> dict[str, Any]:
        try:
            student = Ogrenci(
                takma_ad=takma_ad,
                seviye=seviye,
                olusturma_tarihi=_utc_now(),
            )
            self.db.add(student)
            self.db.flush()
            if hedef:
                self.db.add(
                    Hedef(
                        ogrenci_id=student.id,
                        aciklama=hedef,
                        aktif=True,
                    )
                )
            student_id = int(student.id)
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
                    update(Ogrenci)
                    .where(Ogrenci.id == student_id)
                    .values(**student_fields)
                )
            if "hedef" in updates:
                new_goal = updates["hedef"]
                self.db.execute(
                    update(Hedef)
                    .where(Hedef.ogrenci_id == student_id, Hedef.aktif.is_(True))
                    .values(aktif=False)
                )
                if new_goal:
                    self.db.add(
                        Hedef(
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
        self.db.execute(delete(Ogrenci).where(Ogrenci.id == student_id))
        self.db.commit()

    # -----------------------------------------------------------------------
    # Ders Kataloğu & Ön Koşullar (DersOnkosul)
    # -----------------------------------------------------------------------

    def _get_prereq_map(self) -> dict[int, list[str]]:
        stmt = (
            select(DersOnkosul.ders_id, Ders.kod)
            .join(Ders, Ders.id == DersOnkosul.onkosul_ders_id)
            .order_by(Ders.kod)
        )
        mapping: dict[int, list[str]] = {}
        for ders_id, kod in self.db.execute(stmt).all():
            mapping.setdefault(ders_id, []).append(kod)
        return mapping

    def _serialize_course(self, course: Ders, prereq_map: dict[int, list[str]]) -> dict[str, Any]:
        prereqs = prereq_map.get(course.id, [])
        return {
            "id": course.id,
            "kod": course.kod,
            "ad": course.ad,
            "akts": course.akts,
            "zaman_dilimi": course.zaman_dilimi,
            "onkosul": prereqs[0] if prereqs else None,
            "onkosullar": prereqs,
        }

    def list_courses(self) -> list[dict[str, Any]]:
        prereq_map = self._get_prereq_map()
        rows = self.db.scalars(select(Ders).order_by(Ders.kod)).all()
        return [self._serialize_course(r, prereq_map) for r in rows]

    def get_course_catalog(self) -> dict[str, dict[str, Any]]:
        return {c["kod"]: c for c in self.list_courses()}

    def get_course(self, course_id: int) -> dict[str, Any]:
        course = self.db.scalar(select(Ders).where(Ders.id == course_id))
        if not course:
            raise NotFoundError(f"Ders bulunamadı: id={course_id}")
        return self._serialize_course(course, self._get_prereq_map())

    def get_course_by_code(self, kod: str) -> dict[str, Any] | None:
        course = self.db.scalar(select(Ders).where(Ders.kod == kod.upper()))
        if not course:
            return None
        return self._serialize_course(course, self._get_prereq_map())

    def _resolve_prereq_ids(self, course_id: int, prereq_codes: list[str]) -> list[int]:
        if not prereq_codes:
            return []
        rows = self.db.execute(
            select(Ders.id, Ders.kod).where(Ders.kod.in_(prereq_codes))
        ).all()
        code_to_id = {kod: cid for cid, kod in rows}
        missing = [c for c in prereq_codes if c not in code_to_id]
        if missing:
            raise ValidationDomainError(f"Ön koşul dersi katalogda bulunamadı: {', '.join(missing)}")
        prereq_ids = [code_to_id[c] for c in prereq_codes]
        if course_id in prereq_ids:
            raise ValidationDomainError("Bir ders kendisini ön koşul olarak alamaz.")

        # H-05: Döngüsel ön koşul kontrolü (ör. A -> B ve B -> A)
        edges: dict[int, set[int]] = {}
        for d_id, pre_id in self.db.execute(
            select(DersOnkosul.ders_id, DersOnkosul.onkosul_ders_id)
        ).all():
            if d_id != course_id:
                edges.setdefault(d_id, set()).add(pre_id)
        edges[course_id] = set(prereq_ids)

        stack = list(prereq_ids)
        visited: set[int] = set()
        while stack:
            current = stack.pop()
            if current == course_id:
                raise ValidationDomainError("Döngüsel ön koşul ilişkisi oluşturulamaz.")
            if current in visited:
                continue
            visited.add(current)
            stack.extend(edges.get(current, ()))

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
            course = Ders(
                kod=kod,
                ad=ad,
                akts=akts,
                zaman_dilimi=zaman_dilimi,
            )
            self.db.add(course)
            self.db.flush()
            course_id = int(course.id)
            prereq_ids = self._resolve_prereq_ids(course_id, onkosullar)
            for pid in prereq_ids:
                self.db.add(DersOnkosul(ders_id=course_id, onkosul_ders_id=pid))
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
                    update(Ders).where(Ders.id == course_id).values(**course_fields)
                )
            if "onkosullar" in updates:
                new_codes = updates["onkosullar"]
                effective_kod = course_fields.get("kod", existing["kod"])
                if effective_kod in new_codes:
                    raise ValidationDomainError("Bir ders kendisini ön koşul olarak alamaz.")
                prereq_ids = self._resolve_prereq_ids(course_id, new_codes)
                self.db.execute(delete(DersOnkosul).where(DersOnkosul.ders_id == course_id))
                for pid in prereq_ids:
                    self.db.add(DersOnkosul(ders_id=course_id, onkosul_ders_id=pid))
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
            self.db.execute(delete(Ders).where(Ders.id == course_id))
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(
                "Bu ders başka kayıtlar (ön koşul, ders kaydı veya dönem planı) tarafından kullanıldığı için silinemez."
            ) from exc

    # -----------------------------------------------------------------------
    # Dönemler
    # -----------------------------------------------------------------------

    def _serialize_term(self, term: Donem) -> dict[str, Any]:
        return {
            "id": term.id,
            "yil": term.yil,
            "ad": term.ad,
            "max_akts": term.max_akts,
        }

    def list_terms(self) -> list[dict[str, Any]]:
        rows = self.db.scalars(select(Donem).order_by(Donem.yil, Donem.ad)).all()
        return [self._serialize_term(r) for r in rows]

    def get_term(self, term_id: int) -> dict[str, Any]:
        term = self.db.scalar(select(Donem).where(Donem.id == term_id))
        if not term:
            raise NotFoundError(f"Dönem bulunamadı: id={term_id}")
        return self._serialize_term(term)

    def create_term(self, yil: int, ad: str, max_akts: int) -> dict[str, Any]:
        try:
            term = Donem(yil=yil, ad=ad, max_akts=max_akts)
            self.db.add(term)
            self.db.flush()
            term_id = int(term.id)
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(f"Bu dönem zaten kayıtlı: {yil} {ad}") from exc
        return self.get_term(term_id)

    def update_term(self, term_id: int, updates: dict[str, Any]) -> dict[str, Any]:
        self.get_term(term_id)
        try:
            if updates:
                self.db.execute(update(Donem).where(Donem.id == term_id).values(**updates))
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError("Dönem güncellemesi benzersizlik kısıtıyla çakıştı.") from exc
        return self.get_term(term_id)

    def delete_term(self, term_id: int) -> None:
        self.get_term(term_id)
        try:
            self.db.execute(delete(Donem).where(Donem.id == term_id))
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
                DersKaydi.id,
                DersKaydi.ogrenci_id,
                DersKaydi.ders_id,
                Ders.kod,
                Ders.ad,
                Ders.akts,
                DersKaydi.donem_id,
                DersKaydi.durum,
                DersKaydi.sonuc,
            )
            .join(Ders, Ders.id == DersKaydi.ders_id)
            .where(DersKaydi.ogrenci_id == student_id)
            .order_by(DersKaydi.id)
        )
        rows = self.db.execute(stmt).all()
        return [self._serialize_enrollment_row(r) for r in rows]

    def get_enrollment(self, student_id: int, record_id: int) -> dict[str, Any]:
        stmt = (
            select(
                DersKaydi.id,
                DersKaydi.ogrenci_id,
                DersKaydi.ders_id,
                Ders.kod,
                Ders.ad,
                Ders.akts,
                DersKaydi.donem_id,
                DersKaydi.durum,
                DersKaydi.sonuc,
            )
            .join(Ders, Ders.id == DersKaydi.ders_id)
            .where(
                DersKaydi.id == record_id,
                DersKaydi.ogrenci_id == student_id,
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
            DersKaydi.ogrenci_id == student_id,
            DersKaydi.ders_id == course_id,
            DersKaydi.donem_id.is_(None) if term_id is None else DersKaydi.donem_id == term_id,
        ]
        if exclude_record_id is not None:
            conds.append(DersKaydi.id != exclude_record_id)
        existing = self.db.scalar(select(DersKaydi.id).where(*conds))
        if existing is not None:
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
                insert(DersKaydi).values(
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
                    update(DersKaydi)
                    .where(
                        DersKaydi.id == record_id,
                        DersKaydi.ogrenci_id == student_id,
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
            delete(DersKaydi).where(
                DersKaydi.id == record_id,
                DersKaydi.ogrenci_id == student_id,
            )
        )
        self.db.commit()

    # -----------------------------------------------------------------------
    # Dönem Planları (DonemPlani + DonemPlaniDetay)
    # -----------------------------------------------------------------------

    def _serialize_plan_row(self, plan: DonemPlani) -> dict[str, Any]:
        prereq_map = self._get_prereq_map()
        course_rows = self.db.scalars(
            select(Ders)
            .join(DonemPlaniDetay, DonemPlaniDetay.ders_id == Ders.id)
            .where(DonemPlaniDetay.plan_id == plan.id)
            .order_by(Ders.kod)
        ).all()
        courses = [self._serialize_course(c, prereq_map) for c in course_rows]
        return {
            "id": plan.id,
            "ogrenci_id": plan.ogrenci_id,
            "donem_id": plan.donem_id,
            "durum": plan.durum,
            "olusturma_tarihi": plan.olusturma_tarihi,
            "ders_kodlari": [c["kod"] for c in courses],
            "dersler": courses,
            "toplam_akts": sum(c["akts"] for c in courses),
        }

    def list_plans(
        self,
        student_id: int | None = None,
        term_id: int | None = None,
    ) -> list[dict[str, Any]]:
        stmt = select(DonemPlani)
        if student_id is not None:
            stmt = stmt.where(DonemPlani.ogrenci_id == student_id)
        if term_id is not None:
            stmt = stmt.where(DonemPlani.donem_id == term_id)
        rows = self.db.scalars(stmt.order_by(DonemPlani.id)).all()
        return [self._serialize_plan_row(r) for r in rows]

    def get_plan(self, plan_id: int) -> dict[str, Any]:
        plan = self.db.scalar(select(DonemPlani).where(DonemPlani.id == plan_id))
        if not plan:
            raise NotFoundError(f"Dönem planı bulunamadı: id={plan_id}")
        return self._serialize_plan_row(plan)

    def create_plan(
        self,
        student_id: int,
        term_id: int,
        durum: str,
        course_ids: list[int],
    ) -> dict[str, Any]:
        try:
            plan = DonemPlani(
                ogrenci_id=student_id,
                donem_id=term_id,
                durum=durum,
                olusturma_tarihi=_utc_now(),
            )
            self.db.add(plan)
            self.db.flush()
            plan_id = int(plan.id)
            for cid in course_ids:
                self.db.add(DonemPlaniDetay(plan_id=plan_id, ders_id=cid))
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
                    update(DonemPlani)
                    .where(DonemPlani.id == plan_id)
                    .values(durum=durum)
                )
            if course_ids is not None:
                self.db.execute(
                    delete(DonemPlaniDetay).where(DonemPlaniDetay.plan_id == plan_id)
                )
                for cid in course_ids:
                    self.db.add(DonemPlaniDetay(plan_id=plan_id, ders_id=cid))
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError("Dönem planı güncellemesi bütünlük kısıtıyla çakıştı.") from exc
        return self.get_plan(plan_id)

    def delete_plan(self, plan_id: int) -> None:
        self.get_plan(plan_id)
        self.db.execute(delete(DonemPlani).where(DonemPlani.id == plan_id))
        self.db.commit()

    # -----------------------------------------------------------------------
    # AI Öneri Geçmişi ve Kullanıcı Kararı (P3-15 — AI_Oneri + OneriDers)
    # -----------------------------------------------------------------------

    def get_active_goal_id(self, student_id: int) -> int | None:
        goal = self.db.scalar(
            select(Hedef)
            .where(Hedef.ogrenci_id == student_id, Hedef.aktif.is_(True))
            .order_by(Hedef.id.desc())
        )
        return int(goal.id) if goal else None

    def get_latest_term(self) -> dict[str, Any] | None:
        """Ekranlarla aynı akademik takvim sırasını kullanır: guz < bahar < yaz (H-04)."""
        term_order = {"guz": 0, "bahar": 1, "yaz": 2}
        terms = self.db.scalars(select(Donem)).all()
        if not terms:
            return None
        latest = max(
            terms,
            key=lambda t: (int(t.yil), term_order.get(str(t.ad).strip().lower(), -1), int(t.id)),
        )
        return self._serialize_term(latest)

    def get_or_create_draft_plan(self, student_id: int, term_id: int) -> dict[str, Any]:
        existing = self.db.scalar(
            select(DonemPlani).where(
                DonemPlani.ogrenci_id == student_id,
                DonemPlani.donem_id == term_id,
            )
        )
        if existing:
            return self._serialize_plan_row(existing)
        return self.create_plan(
            student_id=student_id,
            term_id=term_id,
            durum="taslak",
            course_ids=[],
        )

    def _serialize_ai_recommendation(
        self,
        rec: AI_Oneri,
        plan: DonemPlani,
    ) -> dict[str, Any]:
        rows = self.db.execute(
            select(
                OneriDers.ders_id,
                Ders.kod,
                Ders.ad,
                Ders.akts,
                OneriDers.onkosul_uygun,
            )
            .join(Ders, Ders.id == OneriDers.ders_id)
            .where(OneriDers.oneri_id == rec.id)
            .order_by(Ders.kod)
        ).all()
        dersler = [
            {
                "ders_id": int(r.ders_id),
                "kod": r.kod,
                "ad": r.ad,
                "akts": int(r.akts),
                "onkosul_uygun": bool(r.onkosul_uygun),
            }
            for r in rows
        ]
        return {
            "id": int(rec.id),
            "ogrenci_id": int(plan.ogrenci_id),
            "plan_id": int(rec.plan_id),
            "donem_id": int(plan.donem_id),
            "hedef_id": int(rec.hedef_id) if rec.hedef_id is not None else None,
            "ozet": rec.ozet,
            "gerekce": rec.gerekce,
            "uyari": rec.uyari,
            "durum": rec.durum,
            "akts_uygun": bool(rec.akts_uygun),
            "model_surumu": rec.model_surumu,
            "olusturma_tarihi": rec.olusturma_tarihi,
            "karar_tarihi": rec.karar_tarihi,
            "dersler": dersler,
            "toplam_akts": sum(d["akts"] for d in dersler),
            "notice": ADVISORY_NOTICE,
        }

    def create_ai_recommendation(
        self,
        *,
        plan_id: int,
        hedef_id: int | None,
        ozet: str,
        gerekce: str,
        uyari: str | None,
        akts_uygun: bool,
        model_surumu: str,
        course_items: list[tuple[int, bool]],
    ) -> dict[str, Any]:
        try:
            rec = AI_Oneri(
                plan_id=plan_id,
                hedef_id=hedef_id,
                ozet=ozet,
                gerekce=gerekce,
                uyari=uyari,
                durum="beklemede",
                akts_uygun=bool(akts_uygun),
                model_surumu=model_surumu,
                olusturma_tarihi=_utc_now(),
                karar_tarihi=None,
            )
            self.db.add(rec)
            self.db.flush()
            rec_id = int(rec.id)
            seen_course_ids: set[int] = set()
            for ders_id, onkosul_uygun in course_items:
                if ders_id in seen_course_ids:
                    continue
                seen_course_ids.add(ders_id)
                self.db.add(
                    OneriDers(
                        oneri_id=rec_id,
                        ders_id=int(ders_id),
                        onkosul_uygun=bool(onkosul_uygun),
                    )
                )
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError("AI öneri kaydı bütünlük kısıtıyla çakıştı.") from exc
        return self.get_ai_recommendation(rec_id)

    def get_ai_recommendation(self, oneri_id: int) -> dict[str, Any]:
        row = self.db.execute(
            select(AI_Oneri, DonemPlani)
            .join(DonemPlani, DonemPlani.id == AI_Oneri.plan_id)
            .where(AI_Oneri.id == oneri_id)
        ).first()
        if not row:
            raise NotFoundError(f"AI öneri kaydı bulunamadı: id={oneri_id}")
        rec, plan = row
        return self._serialize_ai_recommendation(rec, plan)

    def list_ai_recommendations(
        self,
        *,
        student_id: int | None = None,
        plan_id: int | None = None,
        term_id: int | None = None,
        durum: str | None = None,
    ) -> list[dict[str, Any]]:
        stmt = select(AI_Oneri, DonemPlani).join(
            DonemPlani, DonemPlani.id == AI_Oneri.plan_id
        )
        if student_id is not None:
            stmt = stmt.where(DonemPlani.ogrenci_id == student_id)
        if plan_id is not None:
            stmt = stmt.where(AI_Oneri.plan_id == plan_id)
        if term_id is not None:
            stmt = stmt.where(DonemPlani.donem_id == term_id)
        if durum is not None:
            stmt = stmt.where(AI_Oneri.durum == durum)
        rows = self.db.execute(
            stmt.order_by(AI_Oneri.olusturma_tarihi.desc(), AI_Oneri.id.desc())
        ).all()
        return [self._serialize_ai_recommendation(rec, plan) for rec, plan in rows]

    def update_ai_recommendation_decision(
        self,
        oneri_id: int,
        durum: str,
    ) -> dict[str, Any]:
        self.get_ai_recommendation(oneri_id)
        self.db.execute(
            update(AI_Oneri)
            .where(AI_Oneri.id == oneri_id)
            .values(durum=durum, karar_tarihi=_utc_now())
        )
        self.db.commit()
        return self.get_ai_recommendation(oneri_id)
