"""
P3-07 — Sentetik veri yükleyici
Sorumlu: Hilal Akça
"""

import json
from pathlib import Path

from sqlalchemy import select

from app.db.database import Base, engine, SessionLocal
from app.db.models import (
    Ogrenci,
    Hedef,
    Ders,
    DersOnkosul,
    Donem,
    DersKaydi
)


DATA_PATH = (
    Path(__file__).resolve().parents[2]
    / "docs"
    / "data"
    / "sentetik_test_verisi.json"
)


def init_db():
    Base.metadata.create_all(bind=engine)


# Kayıt varsa getir, yoksa oluştur
def get_or_create(db, model, defaults=None, **fields):
    record = db.scalar(
        select(model).filter_by(**fields)
    )

    if record is None:
        record = model(**fields, **(defaults or {}))
        db.add(record)
        db.flush()

    return record


def run_seed():
    init_db()

    with DATA_PATH.open(encoding="utf-8") as file:
        data = json.load(file)

    with SessionLocal.begin() as db:

        # Öğrenciler ve hedefler
        ogrenciler = {}

        for item in data["ogrenciler"]:

            ogrenci = get_or_create(
                db,
                Ogrenci,
                takma_ad=item["takma_ad"],
                defaults={
                    "seviye": int(item["seviye"].split(".")[0])
                }
            )

            ogrenciler[item["takma_ad"]] = ogrenci.id

            get_or_create(
                db,
                Hedef,
                ogrenci_id=ogrenci.id,
                aciklama=item["hedef"],
                defaults={"aktif": True}
            )

        # Dersler
        dersler = {}

        for item in data["dersler"]:

            ders = get_or_create(
                db,
                Ders,
                kod=item["kod"],
                defaults={
                    "ad": item["ad"],
                    "akts": item["akts"],
                    "zaman_dilimi": item["zaman_dilimi"]
                }
            )

            dersler[item["kod"]] = ders.id

        # Ön koşullar
        for item in data["dersler"]:

            if item["onkosul"]:
                get_or_create(
                    db,
                    DersOnkosul,
                    ders_id=dersler[item["kod"]],
                    onkosul_ders_id=dersler[item["onkosul"]]
                )

        # Dönemler
        donemler = {}

        for item in data["donemler"]:

            donem_adi = item["ad"].lower().replace("ü", "u")

            donem = get_or_create(
                db,
                Donem,
                yil=int(item["yil"].split("-")[0]),
                ad=donem_adi,
                defaults={
                    "max_akts": data["varsayilan_kurallar"][
                        "max_akts_donem"
                    ]
                }
            )

            donemler[item["id"]] = donem.id

        # Ders kayıtları
        for item in data["ders_kayitlari"]:

            donem_id = donemler.get(item.get("donem_id"))

            get_or_create(
                db,
                DersKaydi,
                ogrenci_id=ogrenciler[item["ogrenci_takma_ad"]],
                ders_id=dersler[item["ders_kodu"]],
                donem_id=donem_id,
                defaults={
                    "durum": item["durum"],
                    "sonuc": item["sonuc"]
                }
            )

    print("Sentetik seed verileri başarıyla yüklendi.")


if __name__ == "__main__":
    run_seed()