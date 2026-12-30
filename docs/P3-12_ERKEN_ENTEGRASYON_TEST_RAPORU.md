# P3-12 — Erken Entegrasyon Testi Raporu

**Sorumlu:** Hilal Akça (Test / Kalite)
**Hafta:** 2 — Veri Tabanı ve Ana İş Akışı
**Tarih:** 30 Aralık 2026 · **Test edilen sürüm:** `main` @ `dc9ad39`
**Ortam:** Windows 11, Python 3.12.10, FastAPI 0.168.4, SQLAlchemy 2.1.10, pytest 9.2.0
**İlgili belgeler:** [P3-02 Kabul Kriterleri](P3-02_GEREKSINIMLER_VE_KABUL_KRITERLERI.md) · [P3-03 Kurallar ve Sentetik Veri](P3-03_AKADEMIK_KURALLAR_VE_SENTETIK_VERI.md)

## 1. Özet

Veri tabanı, seed, API, ekranlar ve kural motoru birlikte çalışıyor; CRUD ve kural doğrulama akışlarının hepsi geçti. Modüllerin birleştiği yerlerde **6 hata** bulundu. Hatalar bu işte düzeltilmedi, yalnızca kaydedildi (bölüm 4).

| Test grubu | Geçen | Bilinen hata (`xfail`) |
| :--- | :---: | :---: |
| Entegrasyon (`tests/test_integration_week2.py`) | 18 | 8 (6 hata) |
| Diğer testler | 74 | 0 |
| **Toplam** | **92** | **8** |

Testler geçici bir SQLite dosyasında çalışır, `data_local.db` dosyasına dokunmaz ve yalnızca sentetik veri kullanır:

```bash
.venv/bin/pytest tests/test_integration_week2.py -v -rx
```

## 2. Otomatik test sonuçları

| No | Kontrol | Kabul kriteri | Sonuç |
| :--- | :--- | :--- | :---: |
| E-01 | Seed verisi API'de ve panoda aynı | AC-01 | Geçti |
| E-02 | Seed ikinci kez çalışınca kayıt çoğalmıyor, değişiklik ezilmiyor | — | Geçti |
| E-03 | Kaydedilen plan, veri tabanı bağlantısı kapatılıp yeniden açılınca API, plan ve geçmiş ekranında eksiksiz | AC-01 | Geçti |
| E-04 | Öğrenci silinince planı da siliniyor; kullanımdaki ders silinemiyor (409) | — | Geçti |
| E-05 | Öğrenci ekleme/güncelleme/silme panoya yansıyor | AC-01 | Geçti |
| E-06 | Ders ekleme/güncelleme/silme plan ekranına yansıyor | AC-01 | Geçti |
| E-07 | Dönem ekleme/güncelleme/silme plan ekranına yansıyor | AC-01 | Geçti |
| E-08 | Ders kaydı değişince ön koşul sonucu ve geçmiş ekranı değişiyor | AC-02 | Geçti |
| E-09 | T-01–T-08: API, ekran özeti ve kaydetme aynı kararı veriyor; geçersiz plan kaydedilmiyor (8 test) | AC-02, AC-03 | Geçti |
| E-10 | AKTS uyarısı toplamı ve sınırı gösteriyor (33/30) | AC-03 | Geçti |
| E-11 | Dönem sınırı sonradan düşünce kayıtlı plan yeniden denetleniyor | AC-03 | Geçti |

## 3. Tarayıcıda elle kontrol

Geçici veri tabanıyla çalışan sunucuda, `ogrenci_01` ve 2026-2027 Güz dönemi için:

| Adım | Görülen sonuç |
| :--- | :--- |
| BIL202 + SEC201 seç | "Ders saati çakışması: BIL202 ve SEC201 (SAL-13:00)"; **Planı kaydet** kapalı |
| SEC201'i kaldır, BIL201 ve BIL204 ekle | 17/30 AKTS, plan geçerli, **Planı kaydet** açık |
| Kaydet | "Plan kaydedildi.", etiket **Kaydedildi** |
| Sayfayı yenile | Üç ders ve **Kaydedildi** etiketi geri geldi |
| Panoyu aç | Aynı plan, 17/30 AKTS; konsolda hata yok |

Mobil görünüm bu turda denenmedi.

## 4. Hata issue listesi

Her hata için `strict` bir `xfail` testi var. Hata düzelince test "XPASS" ile kırılır; düzelten kişi testteki `@_known_bug` satırını silmelidir.

| Kod | Önem | Hata | Yer | Önerilen sorumlu | Issue |
| :--- | :--- | :--- | :--- | :--- | :--- |
| H-01 | Yüksek | Türkçe yazılan başarısız sonuç "geçti" sayılıyor | `app/rules/validator.py` | İsmail | [#36](https://github.com/lilahoshi/yazilim_gelistirme_proje3/issues/36) |
| H-02 | Orta | Çok büyük kimlik HTTP 500 üretiyor | `app/api/routes.py`, `app/ui/screens.py` | Leyla, Sümeyye | [#37](https://github.com/lilahoshi/yazilim_gelistirme_proje3/issues/37) |
| H-03 | Orta | Farklı yazılan aynı ders saatinde çakışma kaçıyor | `app/api/schemas.py` | Leyla | [#38](https://github.com/lilahoshi/yazilim_gelistirme_proje3/issues/38) |
| H-04 | Orta | AI servisi ile ekranlar farklı "son dönem" seçebiliyor | `app/api/repository.py` | İsmail | [#39](https://github.com/lilahoshi/yazilim_gelistirme_proje3/issues/39) |
| H-05 | Orta | Döngüsel ön koşul kabul ediliyor | `app/api/repository.py` | Leyla | [#40](https://github.com/lilahoshi/yazilim_gelistirme_proje3/issues/40) |
| H-06 | Düşük | Zorunlu alana `null` gönderilince yanıltıcı 409 dönüyor | `app/api/schemas.py` | Leyla | [#41](https://github.com/lilahoshi/yazilim_gelistirme_proje3/issues/41) |

### H-01 — Türkçe yazılan başarısız sonuç "geçti" sayılıyor
- **Adımlar:** `ogrenci_02` için BIL101 kaydı ekle: `durum="tamamlandi"`, `sonuc="kaldı"` (veya `"Başarısız"`). Sonra BIL201'i doğrula.
- **Beklenen:** K-02 ihlali. **Gerçekleşen:** Plan geçerli; öğrenci kaldığı dersin devamını alabiliyor.
- **Neden:** `get_completed_course_codes` sonucu yalnızca `kaldi`, `basarisiz` gibi Türkçe karaktersiz değerlerle karşılaştırıyor.
- **Öneri:** `durum` alanındaki Türkçe karakter dönüşümünü `sonuc` için de uygulamak. `F` gibi listede olmayan notlar da geçti sayılıyor; geçerli sonuç listesi netleştirilmeli.

### H-02 — Çok büyük kimlik HTTP 500 üretiyor
- **Adımlar:** `GET /api/students/99999999999999999999` veya `GET /pano?ogrenci_id=99999999999999999999`.
- **Beklenen:** 404 veya 422. **Gerçekleşen:** 500 (`OverflowError`).
- **Öneri:** Kimlik parametrelerine üst sınır (`le=2**63 - 1`) koymak.

### H-03 — Farklı yazılan aynı ders saatinde çakışma kaçıyor
- **Adımlar:** `zaman_dilimi="pzt-13:00"` olan ders ekle, BIL201 (`PZT-13:00`) ile birlikte doğrula.
- **Beklenen:** K-04 ihlali veya ders eklenirken 422. **Gerçekleşen:** Plan geçerli.
- **Öneri:** `zaman_dilimi` biçimini şemada doğrulayıp büyük harfe çevirmek.

### H-04 — AI servisi ile ekranlar farklı "son dönem" seçebiliyor
- **Adımlar:** Önce 2027 yaz, sonra 2027 güz dönemini ekle; `donem_id` vermeden AI önerisi iste.
- **Beklenen:** İkisi de 2027-2028 Yaz. **Gerçekleşen:** Pano yazı gösteriyor, AI önerisi ve taslak plan güze yazılıyor.
- **Neden:** `get_latest_term` aynı yılda son eklenen dönemi alıyor; ekranlar güz → bahar → yaz sırasını kullanıyor.

### H-05 — Döngüsel ön koşul kabul ediliyor
- **Adımlar:** BIL201'in ön koşulu BIL101 iken BIL101'e BIL201'i ön koşul yap.
- **Beklenen:** 409 veya 422. **Gerçekleşen:** 200; iki dersi de henüz geçmemiş öğrenci ikisini de alamaz.

### H-06 — Zorunlu alana `null` gönderilince yanıltıcı 409 dönüyor
- **Adımlar:** `PUT /api/courses/{id}` ile `{"akts": null}` gönder (`takma_ad`, `max_akts`, ders kaydı `durum` alanlarında da aynı).
- **Beklenen:** 422. **Gerçekleşen:** 409, "benzersizlik kısıtıyla çakıştı". Veri bozulmuyor, yalnızca mesaj yanlış.

## 5. Ekipçe karar verilecek noktalar

Gereksinimlerde açık bir kural olmadığı için hata sayılmadı:

- Boş plan API'den `kaydedildi` olarak kaydedilebiliyor; ekran buna izin vermiyor.
- Devam eden ders "alınabilecekler" listesinde çıkmıyor, ama kural motoru aynı dersin planlanmasına izin veriyor.

## 6. pytest çıktısı

```text
test_seed_is_visible_through_api_and_dashboard PASSED
test_reseeding_does_not_duplicate_or_overwrite PASSED
test_ac01_saved_plan_survives_restart PASSED
test_deleting_student_removes_their_data_but_not_used_course PASSED
test_student_crud_reaches_dashboard PASSED
test_course_crud_reaches_plan_page PASSED
test_term_crud_reaches_plan_page PASSED
test_record_crud_changes_history_and_prerequisite_result PASSED
test_rule_scenarios_agree_in_api_screen_and_save[T-01] PASSED
test_rule_scenarios_agree_in_api_screen_and_save[T-02] PASSED
test_rule_scenarios_agree_in_api_screen_and_save[T-03] PASSED
test_rule_scenarios_agree_in_api_screen_and_save[T-04] PASSED
test_rule_scenarios_agree_in_api_screen_and_save[T-05] PASSED
test_rule_scenarios_agree_in_api_screen_and_save[T-06] PASSED
test_rule_scenarios_agree_in_api_screen_and_save[T-07] PASSED
test_rule_scenarios_agree_in_api_screen_and_save[T-08] PASSED
test_ac03_message_has_total_and_limit PASSED
test_saved_plan_is_rechecked_when_term_limit_drops PASSED
test_h01_turkish_failing_result_does_not_unlock_prerequisite[kald\u0131] XFAIL
test_h01_turkish_failing_result_does_not_unlock_prerequisite[Ba\u015far\u0131s\u0131z] XFAIL
test_h02_huge_id_is_client_error[/api/students/{id}] XFAIL
test_h02_huge_id_is_client_error[/pano?ogrenci_id={id}] XFAIL
test_h03_same_slot_in_other_spelling_conflicts XFAIL
test_h04_ai_and_screens_use_same_latest_term XFAIL
test_h05_circular_prerequisite_is_rejected XFAIL
test_h06_null_required_field_is_validation_error XFAIL
================== 18 passed, 8 xfailed, 1 warning in 15.63s ==================
```
