# Paydaş Analizi ve Kullanıcı Hikâyeleri (P3-01)

**İş Paketi:** P3-01 — Gereksinim Analizi (1. Hafta)  
**Sorumlu:** İsmail Korkmaz (`@ismailkorkmaz6806`) — Analist / Geliştirici  
**İlgili Issue:** `#2`  
**Veri Politikası:** Bu dokümandaki tüm kişi, profil ve senaryolar **tamamen sentetik ve anonimdir**; gerçek öğrenci veya kurum verisi içermez.

---

## 1. Paydaş Listesi ve Rol Kapsamı

| Paydaş | Tür | Amaç ve İhtiyaçlar | Sistemdeki Kapsam (MVP) | Kapsam Dışı (MVP) |
| :--- | :--- | :--- | :--- | :--- |
| **Öğrenci** *(ör. `ogrenci_01`)* | Birincil Kullanıcı | Tamamladığı dersleri görmek, gelecek dönem ders planını hatasız oluşturmak, ön koşul/AKTS ihlallerini önceden fark etmek, kariyer/öğrenme hedefine uygun gerekçeli AI önerisi almak ve öneriyi kabul/ret/düzenleme yapmak. | Sentetik profil oluşturma/düzenleme, akademik geçmiş görüntüleme, dönem dersi seçme/kaydetme, deterministik kural doğrulama sonuçlarını görme, AI önerisi alma ve karar kaydetme. | Gerçek OBS ders kaydı/kesinleştirme, resmi transkript üretimi, kurumsal kimlik doğrulama. |
| **Akademik Danışman** *(ör. `danisman_01`)* | Birincil Kullanıcı | Sorumlu olduğu öğrencilerin akademik durumunu, oluşturdukları taslak dönem planlarını, kural uyarılarını ve AI öneri geçmişlerini tek ekrandan incelemek; son akademik değerlendirmeyi yapmak. | Öğrenci seçimi, öğrencinin akademik geçmişini, güncel dönem planını, kural ihlali/uyarı durumunu ve AI öneri + öğrenci karar geçmişini salt okunur / danışman görünümünde inceleme. | Resmi kayıt onayı (OBS entegrasyonu), not girişi, çoklu fakülte yetkilendirmesi. |
| **Ders / Müfredat Yöneticisi** *(sistem yöneticisi rolü altında)* | İkincil Paydaş | Ders kataloğu, AKTS değerleri, ön koşul ilişkileri ve dönem tanımlarının tutarlı biçimde sisteme yansıtılmasını sağlamak. | Sentetik ders kataloğu ve dönem verilerinin CRUD/seed üzerinden yönetilmesi. | Dinamik üniversite senato mevzuatı motoru, otomatik ders programı optimizasyonu. |
| **Proje Ekibi (Geliştirici / Test)** | İç Paydaş | Kural motorunun AI'dan bağımsız doğrulukta çalışmasını, veri gizliliğini ve sistemin erişilebilirliğini doğrulamak. | Deterministik testler, AI kalite değerlendirmesi, güvenlik ve gizlilik denetimleri. | Canlı üretim ortamı (production) bulut dağıtımı. |

---

## 2. Kullanıcı Hikâyeleri ve Kullanım Senaryoları

> Tüm senaryolarda sentetik profiller (`ogrenci_01`, `ogrenci_02`, `danisman_01`) ve varsayımsal ders kodları (`BIL101`, `BIL201` vb.) kullanılmıştır.

### US-01 — Akademik Geçmişi Görüntüleme ve Dönem Planı Oluşturma
- **Rol:** Öğrenci (`ogrenci_01` — 2. sınıf, hedef: "Veri Bilimi ve Yapay Zekâ")
- **Kullanıcı Hikâyesi:**  
  *Bir öğrenci olarak*, tamamladığım dersleri ve açılan dönem derslerini tek ekranda görüp dönem planımı seçerek kaydetmek istiyorum; *böylece* yeni dönem başlamadan ders yükümü düzenli biçimde planlayabilirim ve sayfayı yenilediğimde planım kaybolmaz.
- **Ön Koşul:** `ogrenci_01` profili ve varsayımsal ders kataloğu sistemde tanımlıdır.
- **Ana Akış:**
  1. `ogrenci_01` öğrenci panosunu açar; tamamlanan derslerini (`BIL101`, `MAT101` vb.) ve aktif hedefini görüntüler.
  2. Planlama ekranında hedef dönemi (ör. `2026-2027 Güz`) seçer ve ders kataloğundan almak istediği dersleri işaretler.
  3. Sistem seçilen derslerin toplam AKTS yükünü hesaplar ve deterministik kural motorunu çalıştırır.
  4. Kural ihlali yoksa kullanıcı "Planı Kaydet" butonuna tıklar; plan veri tabanına kaydedilir.
  5. Kullanıcı sayfayı yenilediğinde kaydettiği dönem planı eksiksiz geri yüklenir.
- **İlgili Gereksinimler:** `FR-01`, `FR-02`, `FR-03`, `FR-04`, `AC-01`

---

### US-02 — Ön Koşul, AKTS Sınırı ve Çakışma İhlallerinin AI Olmadan Tespiti
- **Rol:** Öğrenci (`ogrenci_02` — 1. sınıf, hedef: "Web ve Yazılım Mühendisliği")
- **Kullanıcı Hikâyesi:**  
  *Bir öğrenci olarak*, ön koşulunu henüz geçmediğim bir dersi seçtiğimde, dönem AKTS sınırını (varsayımsal `30 AKTS`) aştığımda veya saatleri çakışan iki dersi eklediğimde sistemin beni anında ve net gerekçeyle uyarmasını istiyorum; *böylece* geçersiz bir dönem planı oluşturmaktan kaçınabilirim.
- **Ön Koşul:** `ogrenci_02`, `BIL101` dersini henüz tamamlamamıştır.
- **Ana Akış:**
  1. `ogrenci_02`, ön koşulu `BIL101` olan `BIL201 (Veri Yapıları)` dersini planına eklemeye çalışır.
  2. Deterministik kural motoru, AI servisine **hiç başvurmadan** planı kontrol eder.
  3. Sistem `"BIL201 için ön koşul tamamlanmamış: BIL101"` uyarısını görüntüler.
  4. `ogrenci_02` ayrıca toplamı `30 AKTS` üstüne çıkan bir ders kombinasyonu seçtiğinde sistem `"Dönem AKTS sınırı aşıldı"` uyarısını üretir.
  5. Benzer şekilde aynı varsayımsal zaman diliminde yer alan iki ders seçildiğinde çakışma uyarısı gösterilir.
- **İlgili Gereksinimler:** `FR-05`, `NFR-04`, `AC-02`, `AC-03`

---

### US-03 — Hedef Odaklı, Gerekçeli AI Ders Önerisi Alma ve Karar Verme
- **Rol:** Öğrenci (`ogrenci_01` — 2. sınıf, hedef: "Veri Bilimi ve Yapay Zekâ")
- **Kullanıcı Hikâyesi:**  
  *Bir öğrenci olarak*, akademik hedefime ve tamamladığım derslere göre yapay zekâdan gerekçeli ders önerisi almak, bu önerinin akademik kurallara uygun olduğunu görmek ve öneriyi kabul etme, reddetme veya düzenleme kararı vermek istiyorum; *böylece* karar kontrolü bende kalırken daha bilinçli ders seçimi yapabilirim.
- **Ön Koşul:** Yerel AI sağlayıcısı (Ollama veya test ortamında `mock`) erişilebilir durumdadır.
- **Ana Akış:**
  1. `ogrenci_01`, planlama ekranında "AI Önerisi Al" aksiyonunu tetikler.
  2. Sistem AI servisine yalnızca asgari ve anonim verileri gönderir (öğrenci hedefi, tamamlanan ders kodları, izinli katalog ve AKTS/ön koşul kısıtları).
  3. AI servisi önerilen ders listesini ve her ders için kısa gerekçeyi döner.
  4. Öneri ekrana gelmeden önce **deterministik kural motorundan** geçirilir; varsa kural çelişkileri işaretlenir veya engellenir.
  5. Ekranda açık biçimde *"Bu çıktı yapay zekâ destekli bir öneridir; resmi akademik danışmanlık kararının yerine geçmez."* uyarısı, öneri gerekçesi ve `Kabul Et / Düzenle / Reddet` seçenekleri gösterilir.
  6. `ogrenci_01` öneriyi düzenleyerek kabul eder; öneri içeriği, sürümü ve kullanıcı kararı veri tabanındaki öneri geçmişine kaydedilir.
- **İlgili Gereksinimler:** `FR-06`, `FR-07`, `FR-08`, `NFR-03`, `NFR-04`, `NFR-06`, `AC-04`, `AC-05`, `AC-07`

---

### US-04 — AI Servisi Ulaşılamaz Olduğunda Manuel Planlamaya Kesintisiz Devam Etme
- **Rol:** Öğrenci (`ogrenci_03` — 3. sınıf, hedef: "Siber Güvenlik")
- **Kullanıcı Hikâyesi:**  
  *Bir öğrenci olarak*, yerel AI servisi kapalı olduğunda veya yanıt vermediğinde uygulamanın çökmemesini ve manuel ders planlamaya kural doğrulamasıyla devam edebilmeyi istiyorum; *böylece* AI bağımlılığı yüzünden ders planlama sürecim aksamaz.
- **Ön Koşul:** Ollama servisi kapalıdır veya zaman aşımına (`AI_TIMEOUT_SECONDS`) uğramıştır.
- **Ana Akış:**
  1. `ogrenci_03` "AI Önerisi Al" butonuna tıklar.
  2. Arka uç servisi bağlantı hatası veya zaman aşımını yakalar; hata detaylarını sızdırmadan güvenli fallback yanıtı döner.
  3. Ekranda bilgilendirici uyarı gösterilir: *"AI öneri servisi şu anda kullanılamıyor. Manuel ders planlamaya devam edebilirsiniz."*
  4. `ogrenci_03` derslerini elle seçer, kural motoru doğrulamasını çalıştırır ve planını sorunsuz kaydeder.
- **İlgili Gereksinimler:** `FR-09`, `NFR-05`, `AC-06`

---

### US-05 — Akademik Danışmanın Öğrenci Planı ve AI Öneri Geçmişini İncelemesi
- **Rol:** Akademik Danışman (`danisman_01`)
- **Kullanıcı Hikâyesi:**  
  *Bir akademik danışman olarak*, danışmanlığını yaptığım sentetik öğrencilerin akademik geçmişini, oluşturdukları dönem planını, varsa kural uyarılarını ve AI önerilerine verdikleri kararları tek görünümde incelemek istiyorum; *böylece* görüşme öncesinde öğrencinin akademik durumunu hızlıca değerlendirebilirim.
- **Ön Koşul:** En az bir öğrenci için kayıtlı dönem planı ve AI öneri geçmişi mevcuttur.
- **Ana Akış:**
  1. `danisman_01` danışman görünümüne geçer ve öğrenci listesinden `ogrenci_01` profilini seçer.
  2. Öğrencinin seviyesini, hedefini, tamamladığı dersleri ve taslak dönem planını (toplam AKTS + kural doğrulama durumu ile birlikte) görüntüler.
  3. Öğrenciye üretilmiş önceki AI önerilerini, gerekçelerini ve öğrencinin verdiği kararları (`kabul`, `reddedildi`, `duzenlendi`) kronolojik olarak inceler.
- **İlgili Gereksinimler:** `FR-10`, `FR-08`, `NFR-01`

---

## 3. Açıkça İşaretlenen Varsayımlar ve Kapsam Sınırları

Aşağıdaki maddeler proje kapsamında bilinçli olarak kabul edilen **varsayımlardır** ve gerçek bir üniversitenin resmi yönetmeliği değildir:

1. **[VARSAYIM-01] Sentetik Veri Kullanımı:** Sistemde gerçek öğrenci adı, T.C. kimlik numarası, gerçek öğrenci numarası, e-posta veya kurumsal OBS kaydı tutulmaz. Tüm profiller `ogrenci_01`, `danisman_01` gibi anonim takma adlarla temsil edilir.
2. **[VARSAYIM-02] Varsayımsal Akademik Kurallar:** Ön koşul zincirleri, maksimum dönem AKTS sınırı (varsayılan `30 AKTS`) ve ders saati çakışma kuralları yalnızca eğitim ve yazılım mühendisliği gösterimi amaçlı örnek kurallardır (`P3-03` dokümanında detaylandırılmıştır).
3. **[VARSAYIM-03] Kimlik Doğrulama Kapsamı:** MVP kapsamında gerçek SSO/OBS girişi yerine öğrenci ve danışman rolleri arasında hızlı geçiş / profil seçimi modeli varsayılır; böylece 4 haftalık sürede çekirdek veri tabanı, kural motoru ve AI akışına odaklanılır.
4. **[VARSAYIM-04] AI Tavsiye Niteliği:** Yapay zekâ çıktıları hiçbir zaman nihai akademik karar değildir; her zaman deterministik kural motoruyla doğrulanır ve kullanıcı tarafından düzenlenebilir/reddedilebilir tavsiye olarak sunulur.
5. **[VARSAYIM-05] Yerel AI Çalıştırma:** AI öneri servisi sıfır maliyet ve veri gizliliği için yerel **Ollama** (`http://localhost:11434`) üzerinden veya testlerde `AI_PROVIDER=mock` moduyla çalışacak şekilde tasarlanır.
6. **[VARSAYIM-06] Tek Bölüm Örnek Müfredatı:** Sentetik ders kataloğu, gerçekçi ön koşul ve AKTS dağılımını gösterebilmek için tek bir örnek Bilgisayar/Yazılım Mühendisliği müfredatı üzerinden kurgulanır.
