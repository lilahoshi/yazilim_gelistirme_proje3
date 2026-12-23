# P3-06 — Wireframe ve Ekran Akışı

**Sorumlu:** Sümeyye Erbay (Dokümantasyon / Sunum)
**Hafta:** 1 — Analiz ve Kavramsal Tasarım
**İlgili belgeler:** [P3-01 Kullanıcı Hikâyeleri](P3-01_PAYDAS_VE_KULLANICI_HIKAYELERI.md) · [P3-02 Gereksinimler](P3-02_GEREKSINIMLER_VE_KABUL_KRITERLERI.md) · [P3-03 Kurallar ve Sentetik Veri](P3-03_AKADEMIK_KURALLAR_VE_SENTETIK_VERI.md)

## 1. Yaklaşım

Wireframe'ler statik bir çizim yerine **uygulamanın içinde, tarayıcıda açılabilen HTML prototipleri** olarak hazırlanmıştır:

- Adres: `http://127.0.0.1:8000/wireframe/` (uygulama `uvicorn app.main:app --reload` ile çalıştırıldıktan sonra)
- Kod: `app/ui/wireframes.py` (rotalar), `app/templates/wireframes/*.html` (ekranlar), `app/static/wireframe.css` (stil)
- Veri: `docs/data/sentetik_test_verisi.json` dosyasındaki sentetik `ogrenci_01` — gerçek öğrenci verisi yoktur (NFR-03).
- Kural uyarıları, İsmail'in kural motoru (`app/rules/validator.py`, P3-10) çağrılarak üretilir; **AI kullanılmaz** (FR-05). Zaman çakışması (K-04) kural motoruna eklenene kadar wireframe içinde basitçe işaretlenmektedir.
- AI önerisi içeriği şimdilik **örnektir**; gerçek servis P3-13'te bağlanacaktır.

Bu prototipler 2. haftada (P3-09) ve 3. haftada (P3-14) veri tabanı ve API ile bağlanarak gerçek ekranlara dönüştürülecektir.

## 2. Ekran Akışı

```mermaid
flowchart LR
    A["Öğrenci Panosu"] --> B["Akademik Geçmiş"]
    A --> C["Dönem Planı"]
    B --> C
    C -->|"Kural kontrolü (AI yok)"| C
    C -->|"AI önerisi al"| D["AI Önerisi"]
    D -->|"Kabul et"| C
    D -->|"Düzenle"| C
    D -->|"Reddet"| D
    D -->|"Servis kapalı"| E["Fallback: Manuel planlamaya dön"]
    E --> C
    F["Danışman Görünümü"] -->|"Öğrenci seç"| G["Geçmiş + Plan + AI öneri geçmişi (salt okunur)"]
```

## 3. Ekranlar

| # | Ekran | Adres | Amaç | Hikâye / Gereksinim |
|---|---|---|---|---|
| 1 | Öğrenci Panosu | `/wireframe/pano` | Hedef, tamamlanan AKTS, taslak plan durumu, son AI önerisi özeti | US-01 · FR-01, FR-03 |
| 2 | Akademik Geçmiş | `/wireframe/gecmis` | Tamamlanan / başarısız / planlanan dersler, filtreler | US-01 · FR-03 |
| 3 | Dönem Planı | `/wireframe/plan` | Katalogdan ders seçimi, AKTS sayacı, kural uyarıları, kaydet | US-01, US-02 · FR-04, FR-05 |
| 4 | AI Önerisi | `/wireframe/oneri` | Önerilen dersler, gerekçe, kural kontrolü, tavsiye uyarısı, kabul / düzenle / reddet, geri bildirim, öneri geçmişi | US-03 · FR-06, FR-07, FR-08, NFR-06 |
| 5 | AI Fallback | `/wireframe/oneri?durum=kapali` | AI servisine ulaşılamadığında manuel planlamaya devam | US-04 · FR-09, AC-06 |
| 6 | Danışman Görünümü | `/wireframe/danisman` | Öğrenci listesi, seçili öğrencinin planı, uyarıları ve AI öneri geçmişi | US-05 · FR-10 |

### Tasarım kararları

- **AI ve kural ayrımı görünür:** Kural uyarıları kırmızı kutuda “Kural Kontrolü (AI kullanılmaz)” başlığıyla; AI çıktısı ise sarı tavsiye uyarısıyla birlikte gösterilir (FR-07, NFR-04).
- **Kullanıcı kararı zorunlu:** AI önerisi otomatik uygulanmaz; kullanıcı kabul eder, düzenler veya reddeder (AC-07).
- **Açıklanabilirlik:** Her öneride gerekçe, AI'ye giden girdi (hedef + tamamlanan dersler) ve kural kontrol sonucu yer alır (NFR-06).
- **Gizlilik:** Ekranlarda yalnızca takma ad (`ogrenci_01`) kullanılır (NFR-03).
- **Duyarlı tasarım:** 640px altında tüm iki sütunlu yerleşimler tek sütuna iner, butonlar tam genişlik olur, menü yatay kaydırılır (NFR-01).

## 4. Ekran Görüntüleri

| Ekran | Masaüstü (1280px) | Mobil (390px) |
|---|---|---|
| Akış | ![](wireframes/00_akis_masaustu.png) | ![](wireframes/00_akis_mobil.png) |
| Öğrenci Panosu | ![](wireframes/01_pano_masaustu.png) | ![](wireframes/01_pano_mobil.png) |
| Akademik Geçmiş | ![](wireframes/02_gecmis_masaustu.png) | ![](wireframes/02_gecmis_mobil.png) |
| Dönem Planı | ![](wireframes/03_plan_masaustu.png) | ![](wireframes/03_plan_mobil.png) |
| AI Önerisi | ![](wireframes/04_oneri_masaustu.png) | ![](wireframes/04_oneri_mobil.png) |
| AI Fallback | ![](wireframes/05_oneri_fallback_masaustu.png) | ![](wireframes/05_oneri_fallback_mobil.png) |
| Danışman Görünümü | ![](wireframes/06_danisman_masaustu.png) | ![](wireframes/06_danisman_mobil.png) |

## 5. Doğrulama

- `tests/test_wireframes.py`: tüm ekranların açıldığı, plan ekranında AI olmadan kural uyarısı gösterildiği, öneri ekranında tavsiye uyarısı ile kabul/ret butonlarının bulunduğu ve AI kapalıyken fallback mesajının çıktığı test edilir.
- Doğrulama ölçütü (TIMELINE): *“Ders seçimi ve AI öneri ekranı bulunuyor”* → Ekran 3 ve Ekran 4 ✔

## 6. Sonraki Adımlar

| Görev | Hafta | Bu wireframe'den devralınan |
|---|---|---|
| P3-09 Akademik geçmiş ve dönem planlama ekranı | 2 | Ekran 1–3; sabit veri yerine P3-07 veri tabanı ve P3-08 API |
| P3-14 AI öneri, gerekçe ve geri bildirim arayüzü | 3 | Ekran 4–5; örnek içerik yerine P3-13 AI servisi, kararların P3-15 ile kaydı |
| P3-18 AI teknik ve UX dokümantasyonu | 3 | Bu belgedeki ekran görüntüleri ve akış |
