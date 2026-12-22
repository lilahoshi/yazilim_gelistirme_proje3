"""
P3-07 — Sentetik / Anonim Örnek Veri Yükleyici (Hilal)
Gerçek öğrenci verisi içermez.
"""

from app.db.database import Base, engine


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


def run_seed() -> None:
    init_db()
    # TODO (P3-07): Örnek öğrenciler, ders kataloğu, dönemler ve ön koşul ilişkileri eklenecek.
    print("Seed iskeleti hazır (henüz tablo verisi tanımlanmadı).")


if __name__ == "__main__":
    run_seed()
