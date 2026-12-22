# MVP Kapsamı ve AI Maliyet / Risk Planı (P3-05)

## 1. MVP Kapsamı

### MVP Dahilinde (Zorunlu Çekirdek)
- **Öğrenci Profili ve Akademik Geçmiş (FR-01, FR-03):** Sentetik/anonim öğrenci profili oluşturma/düzenleme, tamamlanan ve planlanan derslerin görüntülenmesi.
- **Ders Kataloğu ve Dönem Yönetimi (FR-02):** Ders, dönem, kredi/AKTS ve varsayımsal ön koşul bilgilerinin ilişkisel veri tabanında (3NF) yönetimi.
- **Dönem Planı ve Kalıcılık (FR-04, AC-01):** Öğrencinin dönem dersi seçip planı veri tabanına kaydetmesi ve sayfa yenilendiğinde verinin korunması.
- **Deterministik Kural Motoru (FR-05, NFR-04, AC-02, AC-03):** AI'dan bağımsız olarak ön koşul ve maksimum dönem AKTS yükü doğrulaması.
- **Açıklanabilir AI Öneri Akışı (FR-06, FR-07, FR-08, NFR-06, AC-04, AC-05, AC-07):** Öğrenci hedefi ve kayıtlarına dayalı gerekçeli öneri üretme, kural motoruyla doğrulama, kullanıcı kabul/ret/düzenleme imkânı ve öneri geçmişinin kaydı.
- **Güvenli Hata / Fallback Akışı (FR-09, NFR-05, AC-06):** AI servisi ulaşılamaz olduğunda uygulamanın çökmeden manuel planlamaya devam etmesi.
- **Danışman / Öğrenci Görünümü (FR-10):** Öğrenci planı ve geçmişinin temel danışman/öğrenci bakış açısıyla görüntülenmesi.
- **Duyarlı Arayüz ve Güvenlik (NFR-01, NFR-02, NFR-03, AC-08):** Mobil/masaüstü uyumlu formlar, sıfır gerçek kişisel veri, repoda sıfır gizli anahtar.

### MVP Dışında (Zaman Kalırsa Bonus)
- **PWA Özellikleri:** Ana ekrana ekleme, çevrimdışı kayıtlı plan görüntüleme, service worker ve bildirimler (yalnızca 3. hafta sonunda zorunlu veri tabanı ve AI akışı eksiksiz çalıştıysa ele alınacaktır).
- **Gelişmiş Kurumsal Entegrasyonlar:** Gerçek OBS bağlantısı veya kurumsal kimlik doğrulama (kapsam dışı; tüm veriler sentetik/anonimdir).

---

## 2. AI Sağlayıcı ve Maliyet Planı

- **Seçilen Yöntem:** Yerel açık kaynak LLM çalıştırıcısı **Ollama** (`http://localhost:11434`). Model adı ve sürümü ekip donanımlarına uygun hafif bir model (ör. 2B–4B parametreli) olarak test edilip kesinleştirilecektir.
- **Maliyet Sınırı:** 0 TL (yerel açık kaynak çalıştırma; harici ücretli API veya kredi kartı gerektirmez).
- **Veri Minimizasyonu ve Mahremiyet:** Veriler yerel makine dışına çıkmaz; buna rağmen AI çağrısına yalnızca asgari alanlar gönderilir (öğrenci hedefi, tamamlanmış ders kodları, izinli ders kataloğu ve AKTS/ön koşul kısıtları).

---

## 3. Teknik Risk ve Önlem Kaydı

| Risk ID | Risk Tanımı | Olasılık / Etki | Önlem ve Azaltma Planı | Sorumlu |
| :--- | :--- | :--- | :--- | :--- |
| **R-01** | Ollama servisinin kapalı olması veya yanıtın zaman aşımına uğraması | Orta / Yüksek | Zaman aşımı (`AI_TIMEOUT_SECONDS`) ve güvenli fallback akışı ile manuel planlama kesintisiz sürdürülür (AC-06). | Leyla |
| **R-02** | AI'nın ön koşulu sağlanmayan veya katalogda olmayan ders önermesi | Yüksek / Yüksek | Her AI çıktısı kullanıcıya sunulmadan önce deterministik kural motorundan geçirilir; çelişkiler engellenir veya uyarılır (AC-05). | İsmail & Hilal |
| **R-03** | Gizli yapılandırmaların yanlışlıkla repoya veya istemci koduna yazılması | Düşük / Kritik | `.gitignore` ile `.env` dışlanır, yapılandırma yalnızca sunucu tarafında okunur, PR incelemesinde gizli bilgi kontrolü yapılır (NFR-02, AC-08). | Leyla & Hilal |
| **R-04** | Gerçek öğrenci verilerinin örnek veri olarak kullanılması | Düşük / Kritik | Tüm seed ve test kayıtları sentetik/anonim takma adlarla oluşturulur (NFR-03, P3-20). | Hilal & İsmail |
| **R-05** | 2. hafta çekirdek akışının (DB + CRUD + kural motoru) gecikmesi | Orta / Yüksek | 1. hafta sonunda ER şeması ve kurallar dondurulur; 2. hafta ortasında erken entegrasyon testi (P3-12) yapılır. | Leyla |
| **R-06** | Üye bazlı GitHub kod katkısının dengesiz kalması | Orta / Yüksek | Her iş paketi Issue + PR ile takip edilir; her hafta sonunda üye bazlı commit/PR kontrolü yapılır (P3-23). | Leyla |
| **R-07** | Ekip üyelerinin bilgisayarlarında büyük modellerin yavaş çalışması veya Ollama kurulu olmaması | Orta / Orta | Küçük boyutlu (2B–4B) model seçilir; geliştirme ve testlerde `AI_PROVIDER=mock` seçeneğiyle bağımsız çalışma sağlanır. | Leyla |
