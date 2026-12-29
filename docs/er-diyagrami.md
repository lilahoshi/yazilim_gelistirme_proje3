# P3-04 / P3-07: ER Diyagramı ve Veri Sözlüğü

Sorumlu: Hilal Akça — Test/Kalite, Geliştirici

İlgili issue: #5, #13

Bu doküman ikinci hafta geliştirilen SQLAlchemy modelleri
ve sentetik seed verileriyle uyumlu olacak şekilde güncellenmiştir.

## ER diyagramı

```mermaid
erDiagram
    Ogrenci ||--o{ Hedef : "belirler"
    Ogrenci ||--o{ DersKaydi : "sahiptir"
    Ogrenci ||--o{ DonemPlani : "olusturur"
    Ders ||--o{ DersKaydi : "kaydedilir"
    Donem |o--o{ DersKaydi : "icerir"
    Donem ||--o{ DonemPlani : "kapsar"
    Ders ||--o{ DersOnkosul : "onkosul ister"
    Ders ||--o{ DersOnkosul : "onkosul olur"
    DonemPlani ||--o{ DonemPlaniDetay : "icerir"
    Ders ||--o{ DonemPlaniDetay : "planlanir"
    DonemPlani ||--o{ AI_Oneri : "alir"
    Hedef |o--o{ AI_Oneri : "dayanak olur"
    AI_Oneri ||--o{ OneriDers : "onerir"
    Ders ||--o{ OneriDers : "onerilir"

    Ogrenci {
        int id PK
        varchar takma_ad UK
        int seviye
        datetime olusturma_tarihi
    }

    Hedef {
        int id PK
        int ogrenci_id FK
        varchar aciklama
        boolean aktif
    }

    Ders {
        int id PK
        varchar kod UK
        varchar ad
        int akts
        varchar zaman_dilimi
    }

    DersOnkosul {
        int ders_id PK, FK
        int onkosul_ders_id PK, FK
    }

    Donem {
        int id PK
        int yil
        varchar ad
        int max_akts
    }

    DersKaydi {
        int id PK
        int ogrenci_id FK
        int ders_id FK
        int donem_id FK
        varchar durum
        varchar sonuc
    }

    DonemPlani {
        int id PK
        int ogrenci_id FK
        int donem_id FK
        varchar durum
        datetime olusturma_tarihi
    }

    DonemPlaniDetay {
        int plan_id PK, FK
        int ders_id PK, FK
    }

    AI_Oneri {
        int id PK
        int plan_id FK
        int hedef_id FK
        text ozet
        text gerekce
        text uyari
        varchar durum
        boolean akts_uygun
        varchar model_surumu
        datetime olusturma_tarihi
        datetime karar_tarihi
    }

    OneriDers {
        int oneri_id PK, FK
        int ders_id PK, FK
        boolean onkosul_uygun
    }
```

## Veri sözlüğü

### Ogrenci

| Alan | Tip | Anahtar | Boş olabilir | Açıklama |
| --- | --- | --- | --- | --- |
| id | int | PK | Hayır | Otomatik artan |
| takma_ad | varchar(50) | UK | Hayır | Benzersiz sentetik takma ad |
| seviye | int | - | Hayır | 1 ile 6 arasında sınıf düzeyi |
| olusturma_tarihi | datetime | - | Hayır | Kayıt zamanı |

### Hedef

| Alan | Tip | Anahtar | Boş olabilir | Açıklama |
| --- | --- | --- | --- | --- |
| id | int | PK | Hayır | Otomatik artan |
| ogrenci_id | int | FK | Hayır | Ogrenci.id |
| aciklama | varchar(255) | - | Hayır | Akademik hedef |
| aktif | boolean | - | Hayır | Güncel hedef mi, varsayılan True |

### Ders

| Alan | Tip | Anahtar | Boş olabilir | Açıklama |
| --- | --- | --- | --- | --- |
| id | int | PK | Hayır | Otomatik artan |
| kod | varchar(20) | UK | Hayır | Benzersiz ders kodu |
| ad | varchar(100) | - | Hayır | Ders adı |
| akts | int | - | Hayır | 0'dan büyük |
| zaman_dilimi | varchar(30) | - | Evet | K-04 ders çakışma kontrolü |

### DersOnkosul

| Alan | Tip | Anahtar | Boş olabilir | Açıklama |
| --- | --- | --- | --- | --- |
| ders_id | int | PK, FK | Hayır | Ders.id |
| onkosul_ders_id | int | PK, FK | Hayır | Ders.id, ders_id'den farklı |

### Donem

| Alan | Tip | Anahtar | Boş olabilir | Açıklama |
| --- | --- | --- | --- | --- |
| id | int | PK | Hayır | Otomatik artan |
| yil | int | Bileşik UK | Hayır | Akademik yılın başlangıç yılı |
| ad | varchar(20) | Bileşik UK | Hayır | guz, bahar, yaz |
| max_akts | int | - | Hayır | Varsayılan 30, 0'dan büyük |

### DersKaydi

| Alan | Tip | Anahtar | Boş olabilir | Açıklama |
| --- | --- | --- | --- | --- |
| id | int | PK | Hayır | Otomatik artan |
| ogrenci_id | int | FK, Bileşik UK | Hayır | Ogrenci.id |
| ders_id | int | FK, Bileşik UK | Hayır | Ders.id |
| donem_id | int | FK, Bileşik UK | Evet | Donem.id, geçici olarak isteğe bağlı |
| durum | varchar(20) | - | Hayır | tamamlandi, devam_ediyor, basarisiz |
| sonuc | varchar(20) | - | Evet | gecti, kaldi veya diğer sonuç bilgileri |

### DonemPlani

| Alan | Tip | Anahtar | Boş olabilir | Açıklama |
| --- | --- | --- | --- | --- |
| id | int | PK | Hayır | Otomatik artan |
| ogrenci_id | int | FK, Bileşik UK | Hayır | Ogrenci.id |
| donem_id | int | FK, Bileşik UK | Hayır | Donem.id |
| durum | varchar(20) | - | Hayır | taslak, kaydedildi |
| olusturma_tarihi | datetime | - | Hayır | Kayıt zamanı |

### DonemPlaniDetay

| Alan | Tip | Anahtar | Boş olabilir | Açıklama |
| --- | --- | --- | --- | --- |
| plan_id | int | PK, FK | Hayır | DonemPlani.id |
| ders_id | int | PK, FK | Hayır | Ders.id |

### AI_Oneri

| Alan | Tip | Anahtar | Boş olabilir | Açıklama |
| --- | --- | --- | --- | --- |
| id | int | PK | Hayır | Otomatik artan |
| plan_id | int | FK | Hayır | DonemPlani.id |
| hedef_id | int | FK | Evet | Hedef.id |
| ozet | text | - | Hayır | Öneri özeti |
| gerekce | text | - | Hayır | Önerinin gerekçesi |
| uyari | text | - | Evet | Belirsizlik veya uyarı |
| durum | varchar(20) | - | Hayır | beklemede, kabul, reddedildi, duzenlendi |
| akts_uygun | boolean | - | Hayır | AKTS denetim sonucu |
| model_surumu | varchar(50) | - | Hayır | Kullanılan model/yöntem |
| olusturma_tarihi | datetime | - | Hayır | Üretim zamanı |
| karar_tarihi | datetime | - | Evet | Kullanıcı karar zamanı |

### OneriDers

| Alan | Tip | Anahtar | Boş olabilir | Açıklama |
| --- | --- | --- | --- | --- |
| oneri_id | int | PK, FK | Hayır | AI_Oneri.id |
| ders_id | int | PK, FK | Hayır | Ders.id |
| onkosul_uygun | boolean | - | Hayır | Ön koşul denetim sonucu |

## Bileşik benzersizlik kısıtları

- Donem: (`yil`, `ad`)
- DersKaydi: (`ogrenci_id`, `ders_id`, `donem_id`)
- DonemPlani: (`ogrenci_id`, `donem_id`)

Bileşik benzersizlik kısıtları, ilgili alanların tek tek
değil birlikte benzersiz olmasını sağlar.

## Bileşik birincil anahtarlar

- DersOnkosul: (`ders_id`, `onkosul_ders_id`)
- DonemPlaniDetay: (`plan_id`, `ders_id`)
- OneriDers: (`oneri_id`, `ders_id`)

## CHECK kısıtları

- Ogrenci.seviye: 1–6 arasında olmalıdır.
- Ders.akts: 0'dan büyük olmalıdır.
- Donem.max_akts: 0'dan büyük olmalıdır.
- DersOnkosul: Ders kendi kendisinin ön koşulu olamaz.
- DersKaydi.durum: tamamlandi, devam_ediyor, basarisiz.
- DonemPlani.durum: taslak, kaydedildi.
- AI_Oneri.durum: beklemede, kabul, reddedildi, duzenlendi.

## Yabancı anahtar ve silme davranışları

SQLite yabancı anahtar kontrolü database.py içerisinde
her yeni bağlantıda etkinleştirilir.

- CASCADE: Bağlı kayıtların otomatik silinmesi.
- RESTRICT: Referans verilen kaydın silinmesinin engellenmesi.
- SET NULL: Bağlı hedef silindiğinde önerinin korunması.

## 3NF değerlendirmesi

- **1NF:** Her alan tek değer tutar. Birden fazla ön koşul,
  plan dersi ve önerilen ders ayrı tablolarda saklanır.
- **2NF:** Bileşik anahtarlı tablolarda anahtar olmayan
  alanlar anahtarın tamamına bağlıdır.
- **3NF:** Ders bilgileri yalnızca Ders tablosunda saklanır.
  AI_Oneri içerisinde ogrenci_id tekrar edilmez,
  plan_id üzerinden elde edilir.
- **Denetim sonuçları:** akts_uygun ve onkosul_uygun,
  öneri anındaki kontrol sonuçlarının saklanmasını sağlar.

## Sentetik seed verileri

Veriler docs/data/sentetik_test_verisi.json dosyasından alınır.

| Tablo | Kayıt sayısı |
| --- | ---: |
| Ogrenci | 4 |
| Hedef | 4 |
| Ders | 12 |
| DersOnkosul | 9 |
| Donem | 2 |
| DersKaydi | 10 |
| DonemPlani | 0 |
| DonemPlaniDetay | 0 |
| AI_Oneri | 0 |
| OneriDers | 0 |
| Toplam | 41 |

Seed işlemi sırasında mevcut kayıtlar kontrol edilerek
mükerrer veri oluşturulması önlenir.

## Kişisel veri ve gizlilik

Gerçek ad, soyad, öğrenci numarası, telefon ve e-posta
gibi kişisel veri alanları bulunmaz.

Öğrenciler yalnızca sentetik takma adlarla tanımlanır.

## Varsayımlar ve açık konular

- MVP kapsamında danışman için ayrı tablo oluşturulmamıştır.
- AI_Oneri.hedef_id, ilgili planın sahibi olan öğrenciye
  ait olmalıdır. Bu bir uygulama düzeyi kuralıdır.
- Sentetik veri setindeki sınıf ve dönem bilgileri
  seed sırasında standart formata dönüştürülür.
- Sentetik ders kayıtlarında dönem bilgisi bulunmadığından
  DersKaydi.donem_id geçici olarak NULL kabul etmektedir.
- SQLite, NULL içeren bileşik UNIQUE kısıtlarında
  mükerrer kayıtlara izin verebilir. Dönem bilgisinin
  zorunluluğu ekip ile netleştirilecektir.
- P3-08 kapsamındaki geçici API şemasının nihai SQLAlchemy
  modelleriyle bütünleştirilmesi gerekmektedir.
- create_all işlemi yeni tabloları oluşturur; mevcut
  tabloları otomatik olarak migrate etmez.

## P3-07 doğrulama sonuçları

- Oluşturulan tablo sayısı: 10
- Sentetik kayıt sayısı: 41
- Veritabanı bütünlük testleri: 8/8 başarılı
- Regresyon testleri: 35/35 başarılı
- Başarısız test: 0
- Regresyon testi uyarısı: 4

## İkinci hafta değişiklikleri

- SQLAlchemy ilişkisel modelleri oluşturuldu.
- PK, FK, UNIQUE ve CHECK kısıtları tanımlandı.
- Ders tablosuna zaman_dilimi alanı eklendi.
- Veri tipleri mevcut API ve seed yapısıyla hizalandı.
- SQLite yabancı anahtar kontrolü etkinleştirildi.
- Tekrar çalıştırılabilir seed işlemi hazırlandı.
- Veritabanı bütünlük testleri eklendi.
- ER diyagramı ve veri sözlüğü güncellendi.