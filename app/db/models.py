"""
P3-04 / P3-07 — İlişkisel Veri Modeli (Hilal)

Teknik şartnamedeki önerilen 3NF varlık taslağı:
- Ogrenci (id, takma_ad, hedef, seviye)
- Ders (id, kod, ad, akts, onkosul)
- Donem (id, yil, ad)
- DersKaydi (id, ogrenci_id, ders_id, durum, sonuc)
- DonemPlani (id, ogrenci_id, donem_id, durum)
- DonemPlaniDetay (id, plan_id, ders_id)
- AI_Oneri (id, ogrenci_id, plan_id, ozet, gerekce, durum)

Not: Gerçek öğrenci kişisel verileri yerine yalnızca sentetik/anonim alanlar kullanılır.
"""

from app.db.database import Base  # noqa: F401

# TODO (P3-07): SQLAlchemy model sınıfları ve FK kısıtları burada tanımlanacak.
