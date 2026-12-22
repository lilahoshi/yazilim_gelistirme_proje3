# 4 Haftalık SDLC Zaman Çizelgesi ve Görev Dağılımı

Haftalık toplantılar rehberlik ve soru-cevap niteliğindedir. Resmi ara teslim yoktur; tüm proje çıktıları 4. hafta sonunda ortak canlı demo ile teslim edilir.

## Haftalık Genel Bakış

| Hafta | Hedef Tarih Aralığı | Faz | Odak |
| :--- | :--- | :--- | :--- |
| **1. Hafta** | 23 Aralık – 29 Aralık | Analiz ve Kavramsal Tasarım | Gereksinimler, örnek kurallar, ER diyagramı, repo/pano kurulumu, wireframe tasarımları |
| **2. Hafta** | 30 Aralık – 5 Ocak | Veri Tabanı ve Ana İş Akışı | İlişkisel şema/seed, CRUD API, planlama ekranları, deterministik kural motoru, AI girdi/çıktı tasarımı, erken test |
| **3. Hafta** | 6 Ocak – 12 Ocak | Yapay Zekâ Entegrasyonu ve Kalite | AI öneri servisi, gerekçe/geri bildirim arayüzü, öneri geçmişi kaydı, çelişki testleri, 5+ vaka AI değerlendirmesi, AI dokümantasyonu |
| **4. Hafta** | 13 Ocak – 19 Ocak | Kabul Testi, Belgeleme ve Teslim | FR/AC kabul testi matrisi, güvenlik/gizlilik kontrolü, README ve kullanıcı rehberi, rapor/sunum, GitHub katkı kontrolü, final sürüm ve canlı demo |

---

## 1. Hafta — Analiz ve Kavramsal Tasarım (Başlangıç: 23 Aralık)

| Kod | Görev | Sorumlu | Beklenen Mühendislik Çıktısı | Doğrulama Ölçütü |
| :--- | :--- | :--- | :--- | :--- |
| **P3-05** | GitHub repo, issue panosu, rol/görev dağılımı ve AI maliyet/risk planını kurma | **Leyla** | Repo, issue listesi, rol dokümanı, MVP ve risk kaydı, `.gitignore`/`.env.example` | Her üyeye geliştirme görevi atanmış; API anahtarı gizli kalıyor |
| **P3-01** | Öğrenci ve akademik danışman paydaşlarını ve 3+ kullanım senaryosunu belirleme | **İsmail** | Paydaş listesi, 3+ kullanıcı hikâyesi | Roller, ihtiyaç ve amaç açık; varsayımlar işaretli |
| **P3-02** | Ders seçimi, akademik durum ve öneri ihtiyaçlarını FR/NFR olarak yazma | **İsmail** | FR/NFR listesi ve ölçülebilir kabul kriterleri | AI öneri ve kural denetimi birbirinden ayrılmış |
| **P3-03** | Ön koşul, AKTS yükü ve çakışma gibi örnek akademik kuralları tanımlama | **İsmail** | Örnek kurallar ve sentetik test veri seti | Kurallar örnek/varsayımsal; gerçek kurum mevzuatı olarak sunulmuyor |
| **P3-04** | Öğrenci, ders, dönem, kayıt, hedef ve öneri ER diyagramını hazırlama | **Hilal** | ER diyagramı ve veri sözlüğü taslağı (en az 3NF) | Ana ilişkiler, PK/FK ve saklanacak öneri gerekçesi gösterilmiş |
| **P3-06** | Öğrenci panosu, ders planı, öneri ve danışman ekranlarının wireframe tasarımı | **Sümeyye** | Mobil/masaüstü wireframe ve ekran akışı | Ders seçimi ve AI öneri ekranı bulunuyor |

*1. Hafta senkron notu:* **İsmail** ve **Hilal**, P3-03 ve P3-04 alan adları ile kuralların uyumlu ilerlemesi için erken aşamada birlikte hizalanmalıdır.

---

## 2. Hafta — Veri Tabanı ve Ana İş Akışı (Hedef: 30 Aralık – 5 Ocak)

| Kod | Görev | Sorumlu | Beklenen Mühendislik Çıktısı | Doğrulama Ölçütü |
| :--- | :--- | :--- | :--- | :--- |
| **P3-07** | İlişkisel şemayı oluşturma, bütünlük kısıtları ve sentetik örnek veri yükleme | **Hilal** | SQL/ORM şema, migration, seed | Ders, kayıt, dönem ilişkileri çalışır; örnek veri kişisel değildir |
| **P3-08** | Öğrenci/ders/dönem CRUD ve listeleme API işlevlerini geliştirme | **Leyla** | Çalışan CRUD ve servis uçları | Ekleme, okuma, güncelleme ve silme doğrulanmış |
| **P3-09** | Akademik geçmiş ve dönem planlama ekranını uygulama | **Sümeyye** | Ders seçimi ve akademik durum ekranları | Örnek öğrenci için plan kaydedilip geri yükleniyor |
| **P3-10** | Ön koşul ve dönem yükü doğrulama kurallarını kodlama | **İsmail** | Deterministik kural doğrulayıcı | Geçersiz plan AI kullanmadan tespit ediliyor |
| **P3-11** | AI girdisi, çıktısı, kaynak sınırı ve hata/mahremiyet önlemlerini tasarlama | **İsmail** | AI kullanım senaryosu, girdi/çıktı şeması | AI önerisi açıkça tavsiye olarak işaretlenmiş |
| **P3-12** | Veri tabanı, ekranlar ve kuralların bütünleşik erken testi | **Hilal** | İşlevsel test kaydı ve hata issue listesi | En az CRUD + kural doğrulama sonuçları kayıtlı |

---

## 3. Hafta — Yapay Zekâ Entegrasyonu ve Kalite (Hedef: 6 Ocak – 12 Ocak)

| Kod | Görev | Sorumlu | Beklenen Mühendislik Çıktısı | Doğrulama Ölçütü |
| :--- | :--- | :--- | :--- | :--- |
| **P3-13** | Öğrenci profiline göre ders/öğrenme planı önerisi üretme | **Leyla** | Çalışan AI servis çağrısı/model akışı ve güvenli hata akışı | Öneri öğrencinin girdiği hedef ve ders verisiyle ilişkili |
| **P3-14** | AI önerilerinde gerekçe, uyarı ve kullanıcı geri bildirimi gösterme | **Sümeyye** | Öneri ekranı, gerekçe ve geri bildirim kontrolleri | Kullanıcı öneriyi kabul/ret veya düzenleme yapabiliyor |
| **P3-15** | AI önerileri, sürümü ve kullanıcı kararını veri tabanına kaydetme | **İsmail** | Öneri geçmişi tabloları ve kayıt akışı | Öneriler geçmişte görülebiliyor; hassas veri gereksiz saklanmıyor |
| **P3-16** | Kural çelişkisi ve geçersiz ders önerisine karşı güvenlik kontrolleri | **Hilal** | Çelişki testleri, başarısız durum kayıtları | Yanlış ön koşul/AKTS önerisi engelleniyor ya da uyarılıyor |
| **P3-17** | AI çıktı kalitesi için örnek vaka seti ve değerlendirme ölçütleri hazırlama | **Hilal** | En az 5 örnek vaka ve sonuç değerlendirmesi | Uygunluk, açıklanabilirlik, tutarlılık ve hata halleri ölçülüyor |
| **P3-18** | AI teknik akışı ve kullanıcı deneyimi ekranlarını belgeleme | **Sümeyye** | AI kullanım açıklaması, ekran görüntüleri | Hangi verinin AI’ye gittiği ve sınırlamalar net |

---

## 4. Hafta — Kabul Testi, Belgeleme ve Teslim (Hedef: 13 Ocak – 19 Ocak)

| Kod | Görev | Sorumlu | Beklenen Mühendislik Çıktısı | Doğrulama Ölçütü |
| :--- | :--- | :--- | :--- | :--- |
| **P3-19** | FR/AC/test eşleştirmesi ve uçtan uca kabul testleri (AC-01 – AC-08) | **Hilal** *(İsmail ile)* | Kabul testi matrisi ve son hata durumu | Kritik iş akışları geçiyor; açık kritik kusur listeleniyor |
| **P3-20** | Gizli anahtar, kişisel veri, hatalı öneri ve erişim testlerini tamamlama | **Hilal** | Güvenlik ve gizlilik kontrol listesi | Gerçek öğrenci verisi yok; sırlar commit edilmemiş |
| **P3-21** | README, kurulum/seed, kullanıcı ve AI sınırlama rehberini bitirme | **Sümeyye** | README, kullanıcı kılavuzu ve örnek senaryo | Bağımsız kullanıcı örnek veriyle uygulamayı açabiliyor |
| **P3-22** | Grup raporu, AI değerlendirme bulguları, sunum ve demo akışı | **Sümeyye** *(Tüm Ekip ile)* | Rapor, slayt, demo senaryosu | Web + veri tabanı + AI zinciri demoda gösteriliyor |
| **P3-23** | Tüm üyelerin geliştirme ve görev katkılarını GitHub üzerinden kontrol etme | **Leyla** | Üye bazlı issue/commit/PR listesi | Her üyenin somut teknik katkısı gösterilebilir |
| **P3-24** | Sürüm etiketi, GitHub/LMS teslimi, bireysel raporlar, akran formları ve canlı demo | **Tüm Ekip** *(Leyla koordinasyonunda)* | Final sürüm, repo, LMS, sunum ve demo bağlantıları | Dört haftalık proje çıktıları eksiksiz teslim |

## Nihai Teslim Kontrol Formu
- [ ] Repo ve okunabilir README
- [ ] Çalışan uygulama/demo
- [ ] Veri tabanı şeması, seed/migration
- [ ] AI teknik açıklaması, örnek çıktı ve başarısızlık hali
- [ ] Gereksinim ve kabul testleri (AC-01 – AC-08)
- [ ] Kullanıcı dokümanı
- [ ] Grup raporu
- [ ] Bireysel rol + geliştirici raporları
- [ ] Sunum ve ortak demo
- [ ] Akran değerlendirme formları
