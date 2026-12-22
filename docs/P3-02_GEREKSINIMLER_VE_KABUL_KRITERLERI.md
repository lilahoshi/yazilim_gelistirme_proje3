# Fonksiyonel / Fonksiyonel Olmayan Gereksinimler ve Kabul Kriterleri (P3-02)

**İş Paketi:** P3-02 — Gereksinim Analizi (1. Hafta)  
**Sorumlu:** İsmail Korkmaz (`@ismailkorkmaz6806`) — Analist / Geliştirici  
**İlgili Issue:** `#3`  
**Hizalama:** `docs/MVP_VE_RISK_PLANI.md` ve `docs/TIMELINE_AND_TASKS.md` (FR-01 – FR-10, NFR-01 – NFR-06, AC-01 – AC-08).

---

## 1. Mimari Sınır: Deterministik Kural Denetimi vs. AI Öneri Katmanı

Sistemin temel tasarım ilkesi **akademik kuralların doğrulanması ile yapay zekâ önerisinin kesin biçimde ayrılmasıdır**:

| Boyut | Deterministik Kural Motoru (`app/rules/validator.py`) | AI Öneri Katmanı (`app/ai/advisor.py`) |
| :--- | :--- | :--- |
| **Görev** | Ön koşul, dönem AKTS sınırı, ders çakışması, mükerrer/geçersiz ders kodu kontrolü | Öğrenci hedefi ve geçmişine göre kişiselleştirilmiş, gerekçeli ders/öğrenme önerisi üretme |
| **Çalışma Biçimi** | Tamamen kural tabanlı, tekrarlanabilir, sıfır ağ/LLM bağımlılığı | Yerel LLM (Ollama) veya geliştirme/test modunda `mock` sağlayıcı |
| **Yetki Sınırı** | **Bağlayıcı doğrulama:** Geçersiz planı veya hatalı AI önerisini kesin olarak tespit eder ve uyarır/engeller | **Yalnızca tavsiye:** Resmi akademik karar yerine geçmez; kullanıcı kabul/ret/düzenleme yapabilir |
| **Hata Durumu** | Her zaman çevrimdışı ve anlık çalışır | Ulaşılamaz/zaman aşımı durumunda sistem çökmez, güvenli fallback uyarısı döner |

**Zorunlu Doğrulama Hattı:**  
`Öğrenci Profili + Katalog -> AI Öneri Üretimi -> Deterministik Kural Motoru Doğrulaması -> Kullanıcı Onayı (Kabul / Düzenle / Ret) -> Veri Tabanı Kaydı`

---

## 2. Fonksiyonel Gereksinimler (FR-01 – FR-10)

| Kod | Gereksinim Başlığı | Açıklama | Öncelik | İlgili AC |
| :--- | :--- | :--- | :--- | :--- |
| **FR-01** | Sentetik Öğrenci Profili Yönetimi | Kullanıcı, gerçek kişisel veri içermeyen sentetik/anonim öğrenci profili (`takma_ad`, `hedef`, `seviye`) oluşturabilmeli, görüntüleyebilmeli ve güncelleyebilmelidir. | Zorunlu (MVP) | AC-01, AC-08 |
| **FR-02** | Ders Kataloğu ve Dönem Yönetimi | Sistem; ders kodu, ders adı, AKTS değeri, varsayımsal ön koşul ilişkisi, zaman dilimi ve akademik dönem kayıtlarını ilişkisel veri tabanında (3NF) saklamalı ve CRUD/listeleme işlemlerini desteklemelidir. | Zorunlu (MVP) | AC-01, AC-02 |
| **FR-03** | Akademik Geçmiş Görüntüleme | Öğrenci ve danışman; öğrencinin tamamladığı, devam ettiği ve planladığı ders kayıtlarını durum/sonuç bilgileriyle birlikte görüntüleyebilmelidir. | Zorunlu (MVP) | AC-01 |
| **FR-04** | Dönem Planı Oluşturma ve Kalıcılık | Öğrenci bir hedef dönem için ders seçerek dönem planı oluşturabilmeli, güncelleyebilmeli ve veri tabanına kaydedebilmelidir; sayfa yenilendiğinde veya yeniden açıldığında kaydedilen plan korunmalıdır. | Zorunlu (MVP) | AC-01 |
| **FR-05** | Deterministik Kural Doğrulama Motoru | Sistem, AI servisini kullanmadan seçilen dönem planı için şu kontrolleri deterministik olarak yürütmelidir: (a) katalogda geçerli ders kodu kontrolü, (b) ön koşul tamamlanma kontrolü, (c) dönem maksimum AKTS yükü kontrolü (varsayılan `30 AKTS`), (d) ders saati çakışması kontrolü, (e) daha önce geçilmiş veya planda mükerrer seçilmiş ders kontrolü. | Zorunlu (MVP) | AC-02, AC-03, AC-05 |
| **FR-06** | Hedef Odaklı ve Gerekçeli AI Önerisi Üretme | Sistem, öğrencinin hedefi, tamamladığı ders kodları ve izinli ders kataloğuna dayanarak yerel AI servisi (Ollama veya `mock`) üzerinden en az bir gerekçeli ders/öğrenme planı önerisi üretebilmelidir. | Zorunlu (MVP) | AC-04 |
| **FR-07** | AI Öneri Doğrulama, Tavsiye Uyarısı ve Kullanıcı Kararı | Her AI önerisi kullanıcıya sunulmadan önce deterministik kural motorundan (FR-05) geçirilmelidir. Çelişkili veya geçersiz ders önerileri açıkça uyarılmalı ya da elenmelidir. Arayüzde *"tavsiye niteliğindedir"* uyarısı görünmeli ve kullanıcı öneriyi **kabul etme, reddetme veya düzenleme** aksiyonlarına sahip olmalıdır. | Zorunlu (MVP) | AC-05, AC-07 |
| **FR-08** | AI Öneri Geçmişi ve Sürüm Kaydı | Üretilen her AI önerisi; özet, gerekçe, model/sürüm bilgisi, kural doğrulama uyarıları ve kullanıcının verdiği karar (`beklemede`, `kabul`, `reddedildi`, `duzenlendi`) ile birlikte veri tabanına kaydedilmeli ve geçmişten görüntülenebilmelidir. | Zorunlu (MVP) | AC-07 |
| **FR-09** | Güvenli Hata ve Fallback Akışı | AI servisi kapalı olduğunda, bağlantı reddedildiğinde veya `AI_TIMEOUT_SECONDS` aşıldığında uygulama hata verip çökmemeli; kullanıcıya anlaşılır bir bilgilendirme mesajı göstererek manuel ders planlama ve kural doğrulama akışını kesintisiz sürdürmelidir. | Zorunlu (MVP) | AC-06 |
| **FR-10** | Danışman ve Öğrenci Görünümü | Sistem; öğrencinin kendi planlama panosunun yanında, akademik danışmanın seçtiği öğrencinin akademik geçmişini, güncel dönem planını, kural uyarılarını ve AI öneri geçmişini inceleyebileceği temel bir danışman görünümü sunmalıdır. | Zorunlu (MVP) | AC-01, AC-07 |

---

## 3. Fonksiyonel Olmayan Gereksinimler (NFR-01 – NFR-06)

| Kod | Kategori | Gereksinim Tanımı | Ölçülebilir Hedef |
| :--- | :--- | :--- | :--- |
| **NFR-01** | Kullanılabilirlik / Duyarlı Tasarım | Arayüz hem masaüstü (`>= 1024px`) hem mobil (`360px – 430px`) ekranlarda yatay taşma olmadan kullanılabilir olmalı; temel ders ekleme ve kural sonucu görme akışı en fazla 3 adımda tamamlanabilmelidir. | Mobil ve masaüstü görünüm kontrol listesi %100 geçer. |
| **NFR-02** | Güvenlik ve Anahtar Yönetimi | Gizli yapılandırmalar, token veya API anahtarları hiçbir koşulda kaynak koduna, istemci tarafı JS/HTML dosyalarına veya Git geçmişine yazılmamalıdır; ortam ayarları yalnızca sunucu tarafında `.env` üzerinden okunmalıdır. | Repo taramasında `0` gizli anahtar/sır ihlali; `.env` `.gitignore` içinde. |
| **NFR-03** | Veri Gizliliği ve Minimizasyon | Veri tabanı, seed dosyaları, testler ve dokümantasyonda gerçek öğrenci kişisel verisi (gerçek ad-soyad, TCKN, gerçek öğrenci no, e-posta, telefon) bulunmamalıdır. AI servisine yalnızca asgari ve anonim alanlar gönderilmelidir. | `0` gerçek kişisel veri; AI payload'ında kimlik alanı yok. |
| **NFR-04** | Doğruluk ve Determinizm | Akademik kural doğrulaması (ön koşul, AKTS, çakışma) aynı girdi için her zaman birebir aynı sonucu üretmeli ve AI servisinin durumundan tamamen bağımsız olmalıdır. | Deterministik birim testleri %100 geçer; AI kapalıyken de aynı sonuç. |
| **NFR-05** | Güvenilirlik ve Hata Toleransı | AI servisinin ulaşılamaz olması, geçersiz JSON dönmesi veya `AI_TIMEOUT_SECONDS` (varsayılan `15 sn`) süresini aşması durumunda HTTP 500 fırlatılmamalı; güvenli fallback yanıtı dönülmelidir. | Hata enjeksiyonu testinde `0` işlenmemiş istisna (`unhandled exception`). |
| **NFR-06** | Açıklanabilirlik ve Şeffaflık | Her AI önerisi; (1) önerinin neden yapıldığını anlatan okunabilir gerekçeyi, (2) varsa kural motoru uyarılarını, (3) *"resmi danışmanlık kararının yerine geçmez"* uyarısını içermelidir. | 5+ vakalık AI kalite değerlendirmesinde tüm vakalarda gerekçe + uyarı bulunur. |

---

## 4. Ölçülebilir Kabul Kriterleri (AC-01 – AC-08)

### AC-01 — Dönem Planı Kaydetme ve Kalıcılık (`FR-01`, `FR-02`, `FR-03`, `FR-04`)
- **Ön Koşul (Given):** Sentetik öğrenci `ogrenci_01` ve geçerli ders kataloğu veri tabanında yüklüdür.
- **Eylem (When):** Kullanıcı `2026-2027 Güz` dönemi için geçerli dersler seçip planı kaydeder ve sayfayı yeniler (veya API üzerinden planı tekrar sorgular).
- **Beklenen Sonuç (Then):** Kaydedilen plan ve seçilen tüm dersler veri tabanından eksiksiz geri yüklenir; HTTP durumu `200/201` döner ve veri kaybı yaşanmaz.
- **Doğrulama Yöntemi:** Entegrasyon testi + manuel tarayıcı yenileme testi.

### AC-02 — Ön Koşulu Sağlanmayan Dersin Deterministik Tespiti (`FR-05`, `NFR-04`)
- **Ön Koşul (Given):** Öğrenci `BIL101` dersini tamamlamamıştır; `BIL201` dersinin varsayımsal ön koşulu `BIL101` olarak tanımlıdır.
- **Eylem (When):** Öğrenci dönem planına `BIL201` dersini ekler ve doğrulamayı tetikler (AI servisi kapalı olsa bile).
- **Beklenen Sonuç (Then):** Deterministik kural motoru `valid = False` döner ve uyarı listesinde `BIL201` ile eksik ön koşul `BIL101` açıkça belirtilir.
- **Doğrulama Yöntemi:** Birim testi (`pytest`) + API doğrulama testi.

### AC-03 — Maksimum Dönem AKTS Sınırının Aşılmasının Tespiti (`FR-05`, `NFR-04`)
- **Ön Koşul (Given):** Dönem maksimum AKTS sınırı `30` olarak yapılandırılmıştır.
- **Eylem (When):** Öğrenci toplam AKTS değeri `30` üzerinde olan (ör. `31` veya `36 AKTS`) bir ders seti seçer ve planı doğrular.
- **Beklenen Sonuç (Then):** Deterministik kural motoru `valid = False` döner ve mevcut toplam AKTS ile izin verilen `30` sınırını içeren açık bir uyarı üretir.
- **Doğrulama Yöntemi:** Birim testi (`pytest`) + arayüz uyarı kontrolü.

### AC-04 — Öğrenci Profili ve Hedefine Uygun Gerekçeli AI Önerisi (`FR-06`, `NFR-06`)
- **Ön Koşul (Given):** `ogrenci_01` profilinde hedef (`"Veri Bilimi ve Yapay Zekâ"`) ve tamamlanan dersler tanımlıdır; AI sağlayıcısı (Ollama veya `mock`) etkindir.
- **Eylem (When):** Kullanıcı "AI Önerisi Al" isteğini gönderir.
- **Beklenen Sonuç (Then):** Sistem boş olmayan bir öneri özeti, öğrencinin hedefi ve geçmişiyle ilişkili gerekçe metni ve zorunlu *"tavsiye niteliğindedir"* uyarısını döner.
- **Doğrulama Yöntemi:** API testi + 5+ vakalık AI kalite değerlendirmesi (`P3-17`).

### AC-05 — AI Önerisinin Kural Motoru ile Doğrulanması ve Çelişki Engelleme (`FR-07`, `NFR-04`)
- **Ön Koşul (Given):** AI servisi (veya test simülasyonu), ön koşulu sağlanmamış, katalogda olmayan veya AKTS sınırını aşan bir ders önerisi üretir.
- **Eylem (When):** Öneri kullanıcıya dönülmeden önce doğrulama katmanından geçirilir.
- **Beklenen Sonuç (Then):** Kural motoru çelişkiyi yakalar; geçersiz ders önerisi ya engellenir/elenir ya da kullanıcıya açık kural ihlali uyarısıyla işaretlenir; geçersiz öneri sessizce geçerli plan gibi sunulmaz.
- **Doğrulama Yöntemi:** Çelişki testleri (`P3-16`) + birim/entegrasyon testleri.

### AC-06 — AI Servisi Kapalı / Ulaşılamaz Olduğunda Güvenli Fallback (`FR-09`, `NFR-05`)
- **Ön Koşul (Given):** AI servisi kapalıdır, yanlış porttadır veya zaman aşımı (`AI_TIMEOUT_SECONDS`) oluşturacak şekilde engellenmiştir.
- **Eylem (When):** Kullanıcı AI önerisi talep eder ve ardından manuel ders planı oluşturmaya devam eder.
- **Beklenen Sonuç (Then):** Uygulama çökmez ve `500 Internal Server Error` üretmez; `available = False` ile güvenli kullanıcı uyarısı döner ve manuel ders seçimi + kural doğrulaması + plan kaydetme normal şekilde çalışır.
- **Doğrulama Yöntemi:** Negatif/hata enjeksiyonu testi + manuel demo testi.

### AC-07 — AI Önerisi Üzerinde Kullanıcı Kararı ve Geçmiş Kaydı (`FR-07`, `FR-08`, `FR-10`)
- **Ön Koşul (Given):** `ogrenci_01` için bir AI önerisi üretilmiştir.
- **Eylem (When):** Kullanıcı öneriyi kabul eder, reddeder veya düzenleyerek kaydeder; ardından öneri geçmişi ekranını (veya danışman görünümünü) açar.
- **Beklenen Sonuç (Then):** Öneri içeriği, gerekçesi, sürüm/zaman bilgisi ve kullanıcının son kararı veri tabanında saklanır ve geçmiş listesinde doğru durum etiketiyle görüntülenir.
- **Doğrulama Yöntemi:** Veri tabanı kalıcılık testi + arayüz akış testi.

### AC-08 — Temiz Kurulum, Gizlilik, Gizli Anahtar Güvenliği ve Duyarlı Arayüz (`NFR-01`, `NFR-02`, `NFR-03`)
- **Ön Koşul (Given):** Proje reposu, kurulum talimatları (`README.md`), sentetik seed verileri ve çalışan web uygulaması hazırdır.
- **Eylem (When):** Uygulama temiz bir ortamda örnek/seed veriyle kurulup çalıştırılır; repo gizli bilgi/kişisel veri taramasından geçirilir ve uygulama hem masaüstü hem mobil görünümde açılır.
- **Beklenen Sonuç (Then):** Uygulama temiz kurulumda örnek/seed veriyle sorunsuz açılıp çalışır; repoda gerçek API anahtarı veya gerçek öğrenci kişisel verisi bulunmaz; `.env` dosyası commit edilmemiştir; temel formlar ve planlama ekranı mobil ve masaüstünde bozulmadan kullanılır.
- **Doğrulama Yöntemi:** Temiz kurulum/seed kontrolü (`P3-19`, `P3-21`), güvenlik/gizlilik kontrol listesi (`P3-20`) ve responsive arayüz kontrolü.

---

## 5. Gereksinim – Kabul Kriteri – İş Paketi İzlenebilirlik Matrisi

| Kabul Kriteri | İlgili FR / NFR | Başlıca Uygulama İş Paketleri | Test / Doğrulama Paketi |
| :--- | :--- | :--- | :--- |
| **AC-01** | FR-01, FR-02, FR-03, FR-04, FR-10 | P3-07, P3-08, P3-09 | P3-12, P3-19 |
| **AC-02** | FR-05, NFR-04 | P3-03, P3-10 | P3-12, P3-19 |
| **AC-03** | FR-05, NFR-04 | P3-03, P3-10 | P3-12, P3-19 |
| **AC-04** | FR-06, NFR-06 | P3-11, P3-13, P3-14 | P3-17, P3-19 |
| **AC-05** | FR-07, NFR-04 | P3-10, P3-11, P3-13 | P3-16, P3-19 |
| **AC-06** | FR-09, NFR-05 | P3-11, P3-13 | P3-16, P3-19 |
| **AC-07** | FR-07, FR-08, FR-10 | P3-14, P3-15 | P3-19 |
| **AC-08** | NFR-01, NFR-02, NFR-03 | P3-05, P3-06, P3-07 | P3-20, P3-19 |
