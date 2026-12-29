import pytest

from sqlalchemy import create_engine, event, insert, text
from sqlalchemy.exc import IntegrityError

from app.db.database import Base, enable_foreign_keys
from app.db.models import (
    Ogrenci,
    Hedef,
    Ders,
    Donem,
    DersOnkosul
)


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:")

    event.listen(engine, "connect", enable_foreign_keys)

    Base.metadata.create_all(engine)

    try:
        with engine.begin() as connection:
            yield connection
    finally:
        engine.dispose()


# TEST 1: Tablo sayısı
def test_table_count(db):
    assert len(Base.metadata.tables) == 10


# TEST 2: Yabancı anahtar kontrolü
def test_foreign_key_enabled(db):
    result = db.execute(
        text("PRAGMA foreign_keys")
    ).scalar()

    assert result == 1


# TEST 3: Tekrarlanan takma ad
def test_unique_student(db):
    db.execute(insert(Ogrenci).values(
        takma_ad="test_01",
        seviye=2
    ))

    with pytest.raises(IntegrityError):
        db.execute(insert(Ogrenci).values(
            takma_ad="test_01",
            seviye=3
        ))


# TEST 4: Var olmayan öğrenciye hedef ekleme
def test_invalid_foreign_key(db):
    with pytest.raises(IntegrityError):
        db.execute(insert(Hedef).values(
            ogrenci_id=99999,
            aciklama="Test hedefi",
            aktif=True
        ))


# TEST 5: Geçersiz AKTS
def test_invalid_akts(db):
    with pytest.raises(IntegrityError):
        db.execute(insert(Ders).values(
            kod="TEST101",
            ad="Test dersi",
            akts=-5
        ))


# TEST 6: Tekrarlanan dönem
def test_unique_term(db):
    db.execute(insert(Donem).values(
        yil=2026,
        ad="guz",
        max_akts=30
    ))

    with pytest.raises(IntegrityError):
        db.execute(insert(Donem).values(
            yil=2026,
            ad="guz",
            max_akts=30
        ))


# TEST 7: Dersin kendi ön koşulu olması
def test_self_prerequisite(db):
    result = db.execute(insert(Ders).values(
        kod="TEST102",
        ad="Test dersi",
        akts=6
    ))

    ders_id = result.inserted_primary_key[0]

    with pytest.raises(IntegrityError):
        db.execute(insert(DersOnkosul).values(
            ders_id=ders_id,
            onkosul_ders_id=ders_id
        ))


# TEST 8: Geçersiz öğrenci seviyesi
def test_invalid_student_level(db):
    with pytest.raises(IntegrityError):
        db.execute(insert(Ogrenci).values(
            takma_ad="test_02",
            seviye=0
        ))