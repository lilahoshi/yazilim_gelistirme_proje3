# Varsayımsal Akademik Kurallar ve Sentetik Test Veri Seti (P3-03)

**İş Paketi:** P3-03 — Alan Kuralları (1. Hafta)  
**Sorumlu:** İsmail Korkmaz (`@ismailkorkmaz6806`) — Analist / Geliştirici  
**Hizalama:** P3-04 ER Diyagramı ve Veri Sözlüğü (`@hilalakca`) & P3-10 Deterministik Kural Motoru (`app/rules/validator.py`)  
**İlgili Issue:** `#4`

> **ÖNEMLİ UYARI (VARSAYIMSAL KAPSAM):**  
> Bu dokümanda tanımlanan tüm akademik kurallar, AKTS sınırları, ön koşul zincirleri ve ders kataloğu **tamamen örnek ve varsayımsaldır**. Gerçek bir üniversitenin veya kurumun resmi eğitim-öğretim yönetmeliğini temsil etmez. Ayrıca veri setinde **hiçbir gerçek öğrenci kişisel verisi yer almaz**; tüm kayıtlar sentetik ve anonimdir.

---

## 1. Varsayımsal Akademik Kurallar (Deterministik Kural Seti)

Aşağıdaki kurallar `app/rules/validator.py` içindeki deterministik kural motoru tarafından **yapay zekâ kullanılmadan** değerlendirilir (`FR-05`, `NFR-04`).

| Kural ID | Kural Adı | Varsayımsal Tanım | Koşul / Formül | İhlal Türü | Örnek Uyarı Mesajı |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **K-01** | Geçerli Ders Kodu | Seçilen her ders kodu sistemdeki `Ders` kataloğunda tanımlı olmalıdır (AI halüsinasyon derslerini engellemek için zorunlu). | `kod in ders_katalogu` | Hata (`valid = False`) | `"Bilinmeyen ders kodu: BIL999"` |
| **K-02** | Ön Koşul Doğrulaması | Bir dersin `onkosul` alanı boş değilse, öğrenci bu ön koşul dersini daha önce başarıyla tamamlamış olmalıdır (`durum = "tamamlandi"` ve `sonuc = "gecti"`). | `onkosul is None or onkosul in tamamlanan_ders_kodlari` | Hata (`valid = False`) | `"BIL201 için ön koşul tamamlanmamış: BIL101"` |
| **K-03** | Maksimum Dönem AKTS Yükü | Bir dönem planında seçilen geçerli derslerin toplam AKTS değeri, yapılandırılan üst sınırı aşamaz (varsayılan: `MAX_ECTS_PER_TERM = 30`). | `sum(ders.akts) <= max_ects` | Hata (`valid = False`) | `"Dönem AKTS sınırı aşıldı: 34/30 AKTS"` |
| **K-04** | Ders Saati Çakışması | Aynı dönem planında yer alan iki farklı ders aynı varsayımsal zaman dilimine (`zaman_dilimi`, ör. `SAL-13:00`) sahip olamaz. | `len(zaman_dilimleri) == len(set(zaman_dilimleri))` | Hata (`valid = False`) | `"Ders saati çakışması: BIL202 ve SEC201 (SAL-13:00)"` |
| **K-05** | Mükerrer Ders Seçimi | Aynı ders kodu tek bir dönem planında birden fazla kez seçilemez. | `len(secilen_kodlar) == len(set(secilen_kodlar))` | Hata (`valid = False`) | `"Mükerrer ders seçimi: BIL201"` |
| **K-06** | Tamamlanmış Ders Tekrarı | Öğrencinin daha önce başarıyla geçtiği (`sonuc = "gecti"`) bir ders tekrar planlandığında sistem uyarı verir. | `kod not in tamamlanan_ders_kodlari` | Hata / Uyarı (`valid = False`) | `"Ders daha önce başarıyla tamamlanmış: BIL101"` |

### Kural Motoru Çalışma İlkeleri
1. **AI'dan Bağımsızlık:** Kural motoru hem manuel ders planlamada hem de AI önerilerinin son kontrolünde birebir aynı fonksiyonu çalıştırır.
2. **Tüm İhlalleri Raporlama:** İlk hatada durmak yerine plandaki tüm ihlaller (`warnings` listesi) tek seferde toplanır ve kullanıcıya anlaşılır Türkçe mesajlarla döner.
3. **Parametrik AKTS Sınırı:** `max_ects` değeri varsayılan olarak `30` olup `app/config.py` (`MAX_ECTS_PER_TERM`) üzerinden yapılandırılabilir.

---

## 2. P3-04 (ER Diyagramı) ile Alan Adı Hizalama Tablosu (`@hilalakca` Senkronu)

`app/db/models.py` taslağı ile uyumlu varlık ve alan adları aşağıda sabitlenmiştir:

| Varlık (Tablo) | Temel Alanlar | Kural Motoru / Seed Kullanımı | Hizalama Notu (`P3-04` / `P3-07`) |
| :--- | :--- | :--- | :--- |
| **`Ogrenci`** | `id`, `takma_ad`, `hedef`, `seviye` | Sentetik öğrenci profili (`ogrenci_01` vb.); AI'ye yalnızca `hedef` ve `seviye` gönderilir. | Kişisel veri alanı (`ad_soyad`, `tc_no`, `eposta`) **bulunmaz**. |
| **`Ders`** | `id`, `kod`, `ad`, `akts`, `onkosul`, `zaman_dilimi` | `kod` tekil (UNIQUE); `akts` pozitif tam sayı; `onkosul` nullable ders kodu; `zaman_dilimi` çakışma kuralı (`K-04`) için nullable metin (ör. `PZT-09:00`). | `zaman_dilimi` alanı `K-04` çakışma kontrolü için `P3-04` ER şemasına önerilmektedir. |
| **`Donem`** | `id`, `yil`, `ad` | Ör. `yil = "2026-2027"`, `ad = "Güz"`. | `DonemPlani` ile `1-N` ilişki. |
| **`DersKaydi`** | `id`, `ogrenci_id`, `ders_id`, `donem_id`, `durum`, `sonuc` | `durum`: `tamamlandi` / `devam_ediyor` / `basarisiz`; `sonuc`: `gecti` / `kaldi` / `beklemede`. | Kural motoru yalnızca `durum="tamamlandi"` ve `sonuc="gecti"` kayıtlarını tamamlanmış sayar. Sentetik seed verisinde her kayıt geçerli `donem_id` içerir; DB/API şemasında dönemsiz manuel kayıtlar için `donem_id` nullable korunur (`#22`). |
| **`DonemPlani`** | `id`, `ogrenci_id`, `donem_id`, `durum` | `durum`: `taslak` / `kaydedildi`. | Öğrencinin dönem bazlı plan başlığı. |
| **`DonemPlaniDetay`** | `id`, `plan_id`, `ders_id` | Plana eklenen derslerin bağlantı tablosu (3NF). | `(plan_id, ders_id)` benzersiz kısıtı (`K-05` veri tabanı desteği). |
| **`AI_Oneri`** | `id`, `ogrenci_id`, `plan_id`, `ozet`, `gerekce`, `durum` | `durum`: `beklemede` / `kabul` / `reddedildi` / `duzenlendi`. | 3. haftada (`P3-15`) sürüm/model alanı (`model_surumu`, `olusturma_zamani`) ile genişletilebilir. |

---

## 3. Sentetik / Anonim Test Veri Seti Özeti

Makine tarafından okunabilir tam test veri seti [`docs/data/sentetik_test_verisi.json`](data/sentetik_test_verisi.json) dosyasında yer almaktadır (`P3-07` seed ve `P3-10` birim testleri bu dosyayı doğrudan kullanabilir).

### 3.1. Sentetik Öğrenci Profilleri (`Ogrenci`)

| ID | `takma_ad` | `seviye` | `hedef` | Akademik Durum Özeti |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `ogrenci_01` | 2. Sınıf | Veri Bilimi ve Yapay Zekâ | `BIL101`, `BIL102`, `MAT101` tamamlandı (`gecti`). |
| 2 | `ogrenci_02` | 1. Sınıf | Web ve Yazılım Mühendisliği | Henüz tamamlanan ders yok (`BIL101` alınmadı). |
| 3 | `ogrenci_03` | 3. Sınıf | Siber Güvenlik ve Ağ Sistemleri | `BIL101`, `BIL102`, `MAT101`, `BIL201`, `BIL202` tamamlandı (`gecti`). |
| 4 | `ogrenci_04` | 2. Sınıf | Mobil Uygulama Geliştirme | `BIL101` tamamlandı (`gecti`), `MAT101` başarısız (`kaldi`). |

### 3.2. Varsayımsal Ders Kataloğu (`Ders`)

| `kod` | `ad` | `akts` | `onkosul` | `zaman_dilimi` |
| :--- | :--- | :---: | :---: | :--- |
| `BIL101` | Programlamaya Giriş | 6 | `null` | `PZT-09:00` |
| `MAT101` | Matematik I | 6 | `null` | `SAL-09:00` |
| `BIL102` | Nesne Yönelimli Programlama | 6 | `BIL101` | `CAR-09:00` |
| `BIL201` | Veri Yapıları | 6 | `BIL101` | `PZT-13:00` |
| `BIL202` | Veri Tabanı Yönetim Sistemleri | 6 | `BIL102` | `SAL-13:00` |
| `BIL204` | Ayrık Matematik | 5 | `MAT101` | `PER-09:00` |
| `BIL301` | Algoritmalar | 6 | `BIL201` | `CAR-13:00` |
| `BIL302` | Yazılım Mühendisliği | 6 | `BIL202` | `PER-13:00` |
| `BIL305` | Makine Öğrenmesine Giriş | 6 | `BIL201` | `CUM-09:00` |
| `BIL308` | Bilgisayar Ağları ve Güvenlik | 6 | `BIL201` | `CUM-13:00` |
| `BIL401` | Bitirme Projesi Tasarımı | 10 | `BIL302` | `PZT-15:00` |
| `SEC201` | Teknik İletişim ve Etik (Seçmeli) | 4 | `null` | `SAL-13:00` *(BIL202 ile çakışır)* |

### 3.3. Hazır Kural Doğrulama Test Vakaları

| Test ID | Öğrenci | Seçilen Dersler | Beklenen `valid` | Tetiklenen Kural(lar) |
| :--- | :--- | :--- | :---: | :--- |
| **T-01** | `ogrenci_01` | `BIL201`, `BIL202`, `BIL204` (`17 AKTS`) | `True` | Yok (geçerli plan) |
| **T-02** | `ogrenci_02` | `BIL201` | `False` | `K-02` (Ön koşul `BIL101` eksik — `AC-02`) |
| **T-03** | `ogrenci_03` | `BIL301`, `BIL302`, `BIL305`, `BIL308`, `BIL204`, `SEC201` (`33 AKTS`) | `False` | `K-03` (`33/30 AKTS` sınırı aşıldı — `AC-03`) |
| **T-04** | `ogrenci_01` | `BIL202`, `SEC201` | `False` | `K-04` (`SAL-13:00` saat çakışması) |
| **T-05** | `ogrenci_01` | `BIL201`, `BIL999` | `False` | `K-01` (Bilinmeyen ders kodu — `AC-05`) |
| **T-06** | `ogrenci_01` | `BIL201`, `BIL201` | `False` | `K-05` (Mükerrer ders seçimi) |
| **T-07** | `ogrenci_01` | `BIL101`, `BIL201` | `False` | `K-06` (`BIL101` daha önce tamamlanmış) |
| **T-08** | `ogrenci_04` | `BIL204` | `False` | `K-02` (`MAT101` `kaldi` olduğu için ön koşul sağlanmamış) |
