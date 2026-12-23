# P3-04: ER Diyagramı ve Veri Sözlüğü (Taslak)

İlgili issue: #5

## ER diyagramı

```mermaid
erDiagram
    Ogrenci ||--o{ Hedef : "belirler"
    Ogrenci ||--o{ DersKaydi : "sahiptir"
    Ogrenci ||--o{ DonemPlani : "olusturur"
    Ders ||--o{ DersKaydi : "kaydedilir"
    Donem ||--o{ DersKaydi : "icerir"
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
        tinyint seviye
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
        tinyint akts
    }
    DersOnkosul {
        int ders_id PK, FK
        int onkosul_ders_id PK, FK
    }
    Donem {
        int id PK
        smallint yil UK
        varchar ad UK
        tinyint max_akts
    }
    DersKaydi {
        int id PK
        int ogrenci_id FK, UK
        int ders_id FK, UK
        int donem_id FK, UK
        varchar durum
        varchar sonuc
    }
    DonemPlani {
        int id PK
        int ogrenci_id FK, UK
        int donem_id FK, UK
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
| takma_ad | varchar(50) | UK | Hayır | Sentetik takma ad |
| seviye | tinyint | - | Hayır | Sınıf düzeyi |
| olusturma_tarihi | datetime | - | Hayır | Kayıt zamanı |

### Hedef

| Alan | Tip | Anahtar | Boş olabilir | Açıklama |
| --- | --- | --- | --- | --- |
| id | int | PK | Hayır | Otomatik artan |
| ogrenci_id | int | FK | Hayır | Ogrenci.id |
| aciklama | varchar(255) | - | Hayır | Akademik hedef |
| aktif | boolean | - | Hayır | Güncel hedef mi |

### Ders

| Alan | Tip | Anahtar | Boş olabilir | Açıklama |
| --- | --- | --- | --- | --- |
| id | int | PK | Hayır | Otomatik artan |
| kod | varchar(10) | UK | Hayır | Ders kodu |
| ad | varchar(100) | - | Hayır | Ders adı |
| akts | tinyint | - | Hayır | 0’dan büyük |

### DersOnkosul

| Alan | Tip | Anahtar | Boş olabilir | Açıklama |
| --- | --- | --- | --- | --- |
| ders_id | int | PK, FK | Hayır | Ders.id |
| onkosul_ders_id | int | PK, FK | Hayır | Ders.id, ders_id’den farklı |

### Donem

| Alan | Tip | Anahtar | Boş olabilir | Açıklama |
| --- | --- | --- | --- | --- |
| id | int | PK | Hayır | Otomatik artan |
| yil | smallint | UK | Hayır | ad ile birlikte benzersiz |
| ad | varchar(20) | UK | Hayır | guz, bahar, yaz |
| max_akts | tinyint | - | Hayır | Varsayımsal üst sınır |

### DersKaydi

| Alan | Tip | Anahtar | Boş olabilir | Açıklama |
| --- | --- | --- | --- | --- |
| id | int | PK | Hayır | Otomatik artan |
| ogrenci_id | int | FK, UK | Hayır | Ogrenci.id |
| ders_id | int | FK, UK | Hayır | Ders.id |
| donem_id | int | FK, UK | Hayır | Donem.id |
| durum | varchar(20) | - | Hayır | devam, tamamlandi, kaldi |
| sonuc | varchar(2) | - | Evet | Harf notu |

### DonemPlani

| Alan | Tip | Anahtar | Boş olabilir | Açıklama |
| --- | --- | --- | --- | --- |
| id | int | PK | Hayır | Otomatik artan |
| ogrenci_id | int | FK, UK | Hayır | Ogrenci.id |
| donem_id | int | FK, UK | Hayır | Donem.id |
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
| durum | varchar(20) | - | Hayır | beklemede, kabul, red, duzenlendi |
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

## 3NF değerlendirmesi

- **1NF:** Her alan tek değer tutar. Birden fazla ön koşul, plan dersi ve önerilen ders ayrı tablolarda satır olarak saklanır.
- **2NF:** Bileşik anahtarlı tablolarda (DersOnkosul, DonemPlaniDetay, OneriDers) anahtarın yalnızca bir parçasına bağlı alan yoktur.
- **3NF:** Anahtar olmayan alanlar başka bir anahtar olmayan alana bağlı değildir. Ders bilgileri yalnızca Ders tablosunda durur; AI_Oneri içinde `ogrenci_id` tekrar edilmez, `plan_id` üzerinden bulunur.
- **Denetim sonuçları:** `akts_uygun` ve `onkosul_uygun`, öneri anındaki sonucun kaydıdır. Katalog veya kayıtlar sonradan değişebileceği için bilinçli olarak saklanır.

## Kişisel veri

Ad, soyad, öğrenci numarası, e-posta gibi alanlar yoktur. Öğrenci yalnızca sentetik `takma_ad` ile tanınır.

## Varsayımlar

- MVP’de danışman için ayrı tablo yoktur; danışman aynı plan ve geçmiş verisini görür.
- `AI_Oneri.hedef_id`, planın sahibi olan öğrenciye ait olmalıdır (uygulama kuralı).
- Alan adları ve akademik kurallar P3-03 ile hizalanacaktır.
