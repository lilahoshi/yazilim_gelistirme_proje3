"""
P3-07 — İlişkisel Veri Modeli
Sorumlu: Hilal Akça

3NF uyumlu SQLAlchemy modelleri.
Yalnızca sentetik ve anonim öğrenci verileri kullanılır.
"""

from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    DateTime,
    ForeignKey,
    CheckConstraint,
    UniqueConstraint,
    Text
)

from app.db.database import Base


# Öğrenci tablosu
class Ogrenci(Base):
    __tablename__ = "ogrenci"

    id = Column(Integer, primary_key=True, autoincrement=True)
    takma_ad = Column(String(50), unique=True, nullable=False)
    seviye = Column(Integer, nullable=False)
    olusturma_tarihi = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    __table_args__ = (
        CheckConstraint("seviye BETWEEN 1 AND 6"),
    )


# Akademik hedef tablosu
class Hedef(Base):
    __tablename__ = "hedef"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ogrenci_id = Column(
        Integer,
        ForeignKey("ogrenci.id", ondelete="CASCADE"),
        nullable=False
    )
    aciklama = Column(String(255), nullable=False)
    aktif = Column(Boolean, default=True, nullable=False)


# Ders tablosu
class Ders(Base):
    __tablename__ = "ders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    kod = Column(String(20), unique=True, nullable=False)
    ad = Column(String(100), nullable=False)
    akts = Column(Integer, nullable=False)
    zaman_dilimi = Column(String(30), nullable=True)

    __table_args__ = (
        CheckConstraint("akts > 0", name="ck_ders_akts_positive"),
    )
    
    # Ders ön koşul tablosu
class DersOnkosul(Base):
    __tablename__ = "ders_onkosul"

    ders_id = Column(
        Integer,
        ForeignKey("ders.id", ondelete="CASCADE"),
        primary_key=True
    )

    onkosul_ders_id = Column(
        Integer,
        ForeignKey("ders.id", ondelete="RESTRICT"),
        primary_key=True
    )

    __table_args__ = (
        CheckConstraint(
            "ders_id <> onkosul_ders_id",
            name="ck_onkosul_not_self"
        ),
    )


# Dönem tablosu
class Donem(Base):
    __tablename__ = "donem"

    id = Column(Integer, primary_key=True, autoincrement=True)
    yil = Column(Integer, nullable=False)
    ad = Column(String(20), nullable=False)
    max_akts = Column(Integer, nullable=False, default=30)

    __table_args__ = (
        UniqueConstraint("yil", "ad", name="uq_donem_yil_ad"),
        CheckConstraint(
            "max_akts > 0",
            name="ck_donem_max_akts_positive"
        ),
    )

    # Ders kayıt tablosu
class DersKaydi(Base):
    __tablename__ = "ders_kaydi"

    id = Column(Integer, primary_key=True, autoincrement=True)

    ogrenci_id = Column(
        Integer,
        ForeignKey("ogrenci.id", ondelete="CASCADE"),
        nullable=False
    )

    ders_id = Column(
        Integer,
        ForeignKey("ders.id", ondelete="RESTRICT"),
        nullable=False
    )

    donem_id = Column(
        Integer,
        ForeignKey("donem.id", ondelete="RESTRICT"),
        nullable=True
    )

    durum = Column(String(20), nullable=False)
    sonuc = Column(String(20), nullable=True)

    __table_args__ = (
        UniqueConstraint(
            "ogrenci_id", "ders_id", "donem_id",
            name="uq_ders_kaydi_ogrenci_ders_donem"
        ),
        CheckConstraint(
            "durum IN ('tamamlandi', 'devam_ediyor', 'basarisiz')"
        ),
    )


# Dönem planı tablosu
class DonemPlani(Base):
    __tablename__ = "donem_plani"

    id = Column(Integer, primary_key=True, autoincrement=True)

    ogrenci_id = Column(
        Integer,
        ForeignKey("ogrenci.id", ondelete="CASCADE"),
        nullable=False
    )

    donem_id = Column(
        Integer,
        ForeignKey("donem.id", ondelete="RESTRICT"),
        nullable=False
    )

    durum = Column(String(20), default="taslak", nullable=False)

    olusturma_tarihi = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "ogrenci_id", "donem_id",
            name="uq_donem_plani_ogrenci_donem"
        ),
        CheckConstraint(
            "durum IN ('taslak', 'kaydedildi')"
        ),
    )


# Dönem planı detay tablosu
class DonemPlaniDetay(Base):
    __tablename__ = "donem_plani_detay"

    plan_id = Column(
        Integer,
        ForeignKey("donem_plani.id", ondelete="CASCADE"),
        primary_key=True
    )

    ders_id = Column(
        Integer,
        ForeignKey("ders.id", ondelete="RESTRICT"),
        primary_key=True
    )

    # Yapay zekâ öneri tablosu
class AI_Oneri(Base):
    __tablename__ = "ai_oneri"

    id = Column(Integer, primary_key=True, autoincrement=True)

    plan_id = Column(
        Integer,
        ForeignKey("donem_plani.id", ondelete="CASCADE"),
        nullable=False
    )

    hedef_id = Column(
        Integer,
        ForeignKey("hedef.id", ondelete="SET NULL"),
        nullable=True
    )

    ozet = Column(Text, nullable=False)
    gerekce = Column(Text, nullable=False)
    uyari = Column(Text, nullable=True)

    durum = Column(
        String(20),
        default="beklemede",
        nullable=False
    )

    akts_uygun = Column(Boolean, nullable=False)
    model_surumu = Column(String(50), nullable=False)

    olusturma_tarihi = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    karar_tarihi = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "durum IN ('beklemede', 'kabul', 'reddedildi', 'duzenlendi')"
        ),
    )


# Yapay zekâ tarafından önerilen dersler
class OneriDers(Base):
    __tablename__ = "oneri_ders"

    oneri_id = Column(
        Integer,
        ForeignKey("ai_oneri.id", ondelete="CASCADE"),
        primary_key=True
    )

    ders_id = Column(
        Integer,
        ForeignKey("ders.id", ondelete="RESTRICT"),
        primary_key=True
    )

    onkosul_uygun = Column(Boolean, nullable=False)