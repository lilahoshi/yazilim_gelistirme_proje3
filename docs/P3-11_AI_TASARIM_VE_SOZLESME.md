# AI Kullanım Senaryosu, Girdi/Çıktı Sözleşmesi ve Mahremiyet Tasarımı (P3-11)

**İş Paketi:** P3-11 — AI Tasarımı (2. Hafta)  
**Sorumlu:** İsmail Korkmaz (`@ismailkorkmaz6806`) — Analist / Geliştirici  
**İlgili Issue:** `#17`  
**Bağlı İş Paketleri:** `P3-10` (Deterministik Kural Motoru), `P3-13` (Ollama Entegrasyonu — Leyla), `P3-14` (Öneri Arayüzü — Sümeyye), `P3-15` (Öneri Geçmişi DB Kaydı — İsmail), `P3-16` / `P3-17` (AI Çelişki ve Kalite Testleri — Hilal)

---

## 1. AI Kullanım Senaryosu ve Rol Sınırı

Sistemde yapay zekâ (**yerel Ollama — `qwen2.5:3b`**) yalnızca **gerekçeli ve düzenlenebilir ders/öğrenme planı tavsiyesi** üretmek için kullanılır. Akademik kuralların bağlayıcı denetimi hiçbir koşulda AI'ya devredilmez (`FR-05`, `FR-06`, `FR-07`, `NFR-04`, `NFR-06`).

### Zorunlu İş Akışı (AI + Deterministik Kural Motoru)

```mermaid
flowchart LR
    A["Anonim Öğrenci Girdisi\n(hedef, seviye, tamamlananlar)"] --> B["AI Sağlayıcı\n(Ollama qwen2.5:3b / mock)"]
    B -->|"JSON yanıtı"| C["JSON Şema Ayrıştırma"]
    C -->|"Geçerli JSON"| D["Deterministik Kural Motoru\n(app/rules/validator.py · K-01..K-06)"]
    D --> E["Katalog Dışı Dersleri Ele\n+ Uyarıları İşaretle (AC-05)"]
    E --> F["Zorunlu Tavsiye Uyarısı +\nKullanıcı Kararı (Kabul/Düzenle/Red)"]
    F --> G["Veri Tabanı Kaydı\n(AI_Oneri + OneriDers · P3-15)"]
    B -->|"Kapalı / Zaman Aşımı"| H["Güvenli Fallback (AC-06)\nManuel Planlamaya Devam"]
    C -->|"Bozuk JSON"| H
```

### Zorunlu Tavsiye Uyarısı (`ADVISORY_NOTICE`)
Her AI önerisinde aşağıdaki metin sunucu tarafından sabit olarak eklenir (`app/ai/advisor.py`) ve model çıktısına bağlı değildir:
> *"Bu çıktı yapay zekâ destekli bir öneridir; resmi akademik danışmanlık kararının yerine geçmez."*

---

## 2. Veri Minimizasyonu ve Mahremiyet Tablosu (`NFR-03`)

Ollama yerel makinede çalışsa dahi **savunma derinliği (defense in depth)** ilkesi gereği modele yalnızca öneri üretimi için zorunlu olan anonim akademik alanlar gönderilir.

| Veri Grubu | AI'ye Gönderilir mi? | Gönderilen / Engellenen Alanlar | Gerekçe |
| :--- | :---: | :--- | :--- |
| **Akademik Hedef & Seviye** | **Evet** | `hedef` (ör. `"Veri Bilimi ve Yapay Zekâ"`), `seviye` (ör. `2`) | Derslerin öğrenci profiline uygun seçilmesi ve gerekçelendirilmesi için zorunlu. |
| **Tamamlanan Ders Kodları** | **Evet** | `tamamlanan_dersler` (yalnızca ders kodları: `["BIL101", "MAT101"]`) | Ön koşul ve tekrar eden ders bilgisini modele bağlam olarak vermek için. |
| **İzinli Ders Kataloğu** | **Evet** | `aday_katalog` (`kod`, `ad`, `akts`, `onkosullar`, `zaman_dilimi`) | Modelin katalog dışı ders uydurmasını (halüsinasyon) azaltmak için. |
| **Dönem Kısıtı** | **Evet** | `donem` (`yil`, `ad`), `max_akts` (`30`) | Önerinin AKTS sınırına yakın üretilmesi için. |
| **Kimlik ve İletişim Bilgileri** | **HAYIR** | Gerçek ad-soyad, TCKN, gerçek öğrenci no, e-posta, telefon, IP adresi | Sistemde hiç tutulmaz; asla AI'ye gönderilmez (`NFR-03`). |
| **Takma Ad / İç ID'ler** | **HAYIR** | `ogrenci_id`, `takma_ad`, `plan_id` | Modelin öneri üretmek için kullanıcı kimliğine ihtiyacı yoktur. |
| **Sırlar ve Yapılandırma** | **HAYIR** | `.env` değişkenleri, API anahtarları, veritabanı bağlantı URL'si | Güvenlik ve anahtar koruması (`NFR-02`). |
| **Ham Sohbet / Geçmiş Not Detayları** | **HAYIR** | Harf notu dökümü, önceki serbest metin sohbetleri | Gereksiz veri paylaşımını önleme (veri minimizasyonu). |

---

## 3. Yapılandırılmış Girdi ve Çıktı JSON Sözleşmesi

### 3.1. AI Servis Girdi Şeması (`AIRequestPayload`)

```json
{
  "hedef": "Veri Bilimi ve Yapay Zekâ",
  "seviye": 2,
  "donem": {
    "yil": 2026,
    "ad": "guz",
    "max_akts": 30
  },
  "tamamlanan_dersler": ["BIL101", "MAT101", "BIL102"],
  "aday_katalog": [
    {
      "kod": "BIL201",
      "ad": "Veri Yapıları",
      "akts": 6,
      "onkosullar": ["BIL101"],
      "zaman_dilimi": "PZT-13:00"
    },
    {
      "kod": "BIL202",
      "ad": "Veri Tabanı Yönetim Sistemleri",
      "akts": 6,
      "onkosullar": ["BIL102"],
      "zaman_dilimi": "SAL-13:00"
    }
  ]
}
```

### 3.2. LLM Ham Çıktı Sözleşmesi (Ollama JSON Mode)

Ollama `format: "json"` parametresiyle aşağıdaki şemada yanıt üretmeye zorlanır:

```json
{
  "ozet": "Veri Bilimi hedefinize uygun olarak temel algoritma ve veri yönetimi dersleri önerildi.",
  "genel_gerekce": "Tamamladığınız BIL101 ve BIL102 derslerinin ardından BIL201 ve BIL202, üst sınıftaki Makine Öğrenmesi dersinin ön koşul temelini oluşturur.",
  "onerilen_dersler": [
    {
      "kod": "BIL201",
      "gerekce": "Veri Bilimi ve Makine Öğrenmesi (BIL305) için zorunlu ön koşuldur."
    },
    {
      "kod": "BIL202",
      "gerekce": "Büyük veri setlerini yönetme ve SQL temeli kazandırır."
    },
    {
      "kod": "BIL204",
      "gerekce": "Algoritma analizi ve olasılık mantığı için matematiksel temel sağlar."
    }
  ]
}
```

### 3.3. Sunucu Doğrulamalı API Yanıt Sözleşmesi (`AIRecommendationResponse`)

Sunucu, ham LLM çıktısını aldıktan sonra **deterministik kural motorundan (`validate_term_plan`)** geçirir ve istemciye şu sözleşmeyle döner:

```json
{
  "available": true,
  "provider": "ollama",
  "model_surumu": "ollama/qwen2.5:3b",
  "ozet": "Veri Bilimi hedefinize uygun olarak temel algoritma ve veri yönetimi dersleri önerildi.",
  "gerekce": "Tamamladığınız BIL101 ve BIL102 derslerinin ardından BIL201 ve BIL202, üst sınıftaki Makine Öğrenmesi dersinin ön koşul temelini oluşturur.",
  "onerilen_dersler": [
    {
      "kod": "BIL201",
      "ad": "Veri Yapıları",
      "akts": 6,
      "gerekce": "Veri Bilimi ve Makine Öğrenmesi (BIL305) için zorunlu ön koşuldur.",
      "onkosul_uygun": true
    },
    {
      "kod": "BIL202",
      "ad": "Veri Tabanı Yönetim Sistemleri",
      "akts": 6,
      "gerekce": "Büyük veri setlerini yönetme ve SQL temeli kazandırır.",
      "onkosul_uygun": true
    },
    {
      "kod": "BIL204",
      "ad": "Ayrık Matematik",
      "akts": 5,
      "gerekce": "Algoritma analizi ve olasılık mantığı için matematiksel temel sağlar.",
      "onkosul_uygun": true
    }
  ],
  "toplam_akts": 17,
  "akts_uygun": true,
  "kural_gecerli": true,
  "uyarilar": [],
  "elenen_kodlar": [],
  "notice": "Bu çıktı yapay zekâ destekli bir öneridir; resmi akademik danışmanlık kararının yerine geçmez."
}
```

### 3.4. Veri Tabanı Kayıt Eşlemesi (`P3-15` Hazırlığı — Master–Detail)

Başarılı üretilen öneri `AI_Oneri` (Master) ve `OneriDers` (Detail) tablolarına şu şekilde eşlenir:
- **`AI_Oneri`:** `ozet`, `gerekce`, `uyari` (`uyarilar` + `elenen_kodlar` özeti), `durum="beklemede"`, `akts_uygun`, `model_surumu`, `olusturma_tarihi`, `karar_tarihi=None`.
- **`OneriDers`:** Yalnızca katalogda bulunan her önerilen ders için `(oneri_id, ders_id, onkosul_uygun)` satırı eklenir. Katalog dışı (`K-01`) halüsinasyon kodlar yabancı anahtar (`FK -> Ders.id`) nedeniyle `OneriDers` tablosuna **yazılmaz**, yalnızca `AI_Oneri.uyari` alanında kaydedilir.
- Kullanıcı *Kabul / Düzenle / Reddet* aksiyonunu verdiğinde `AI_Oneri.durum` (`kabul`, `duzenlendi`, `reddedildi`) ve `karar_tarihi` güncellenir.

---

## 4. Prompt Şablonu Taslağı (`qwen2.5:3b`)

### Sistem Prompt'u (`SYSTEM_PROMPT`)
```text
Sen üniversite öğrencileri için Türkçe çalışan bir akademik ders planlama asistanısın.
Kurallar:
1. Yalnızca sana verilen "aday_katalog" listesindeki ders kodlarını öner; katalogda olmayan hiçbir ders kodu üretme.
2. "tamamlanan_dersler" listesindeki dersleri tekrar önerme.
3. Önerdiğin derslerin toplam AKTS değeri "max_akts" sınırını aşmamalıdır.
4. Ön koşulu "tamamlanan_dersler" içinde bulunmayan dersleri önerme.
5. Aynı "zaman_dilimi" değerine sahip iki dersi birlikte önerme.
6. Yanıtını SADECE geçerli bir JSON nesnesi olarak ver; markdown kod bloğu veya ek açıklama ekleme.
7. Çıktı şeması: {"ozet": str, "genel_gerekce": str, "onerilen_dersler": [{"kod": str, "gerekce": str}]}
```

### Kullanıcı Prompt'u (`USER_PROMPT_TEMPLATE`)
```text
Öğrenci hedefi: {hedef}
Sınıf seviyesi: {seviye}
Hedef dönem: {yil} {donem_ad} (Maksimum AKTS: {max_akts})
Tamamlanan ders kodları: {tamamlanan_dersler}
Aday ders kataloğu (JSON):
{aday_katalog_json}

Yukarıdaki kısıtlara uyarak bu öğrenci için en uygun dönem ders önerisini JSON formatında üret.
```

---

## 5. Kaynak, Zaman Aşımı ve Test Modu Sınırları

| Parametre | Varsayılan Değer | Açıklama |
| :--- | :--- | :--- |
| **`AI_PROVIDER`** | `mock` *(geliştirme/CI)* / `ollama` *(canlı demo)* | Ekip üyelerinin Ollama kurulu olmayan makinelerde de geliştirme ve `pytest` yapabilmesi için `mock` modu deterministik ve anlık örnek öneri döner. |
| **`AI_MODEL`** | `qwen2.5:3b` | Yerel donanımlarda hızlı çalışan hafif açık kaynak model (maliyet: `0 TL`). |
| **`AI_BASE_URL`** | `http://localhost:11434` | Yalnızca yerel Ollama sunucusu; harici ücretli API kullanılmaz. |
| **`AI_TIMEOUT_SECONDS`** | `15` saniye | İstek bu süreyi aşarsa bağlantı sonlandırılır ve güvenli fallback yanıtı dönülür (`NFR-05`). |
| **`num_predict` (Token Sınırı)** | `512` token | Aşırı uzun/sonsuz yanıt üretimini ve yüksek bellek tüketimini engeller. |
| **`temperature`** | `0.2` | Daha tutarlı, kural uyumlu ve tekrarlanabilir JSON çıktısı üretir. |
| **Maksimum Yanıt Boyutu** | `16 KB` | Sunucu tarafında aşırı büyük yanıtlar reddedilerek fallback'e düşürülür. |

---

## 6. Hata, Çelişki ve Fallback Senaryoları (`AC-05`, `AC-06`)

| Senaryo | Tespit Yöntemi | Sistemin Davranışı | HTTP / DB Etkisi |
| :--- | :--- | :--- | :--- |
| **1. Ollama servisi kapalı / bağlantı reddedildi** | `httpx.ConnectError` | Uygulama çökmez; `available=False` ve *"AI öneri servisi şu anda kullanılamıyor. Manuel ders planlamaya devam edebilirsiniz."* mesajı döner (`AC-06`). | HTTP `200` (güvenli JSON) · DB'ye boş kayıt **yazılmaz**. |
| **2. Yanıt zaman aşımı (`> 15 sn`)** | `httpx.TimeoutException` | İstek kesilir, güvenli fallback mesajı döner (`NFR-05`, `AC-06`). | HTTP `200` · DB'ye boş kayıt **yazılmaz**. |
| **3. Bozuk veya eksik JSON yanıtı** | `json.JSONDecodeError` / şema doğrulama hatası | Ham bozuk metin kullanıcıya ham olarak basılmaz; güvenli fallback mesajı ve *"manuel planlamaya devam edin"* uyarısı döner. | HTTP `200` · DB'ye bozuk kayıt **yazılmaz**. |
| **4. Katalog dışı ders kodu (Halüsinasyon)** | Deterministik kural motoru (`K-01`) | Geçersiz ders kodu `onerilen_dersler` listesinden elenir, `elenen_kodlar` ve `uyarilar` listesine eklenir (`AC-05`). | Geçerli kalan dersler sunulur; elenen kod `AI_Oneri.uyari`'ya not düşülür. |
| **5. Ön koşul / AKTS / Çakışma ihlali** | Deterministik kural motoru (`K-02`, `K-03`, `K-04`, `K-05`, `K-06`) | `kural_gecerli=False` işaretlenir, ilgili `uyarilar` kullanıcıya açıkça gösterilir; kullanıcı düzenlemeden geçersiz planı onaylayamaz (`AC-05`). | `akts_uygun` / `onkosul_uygun` snapshot olarak kaydedilir. |
| **6. Boş öneri listesi** | `len(onerilen_dersler) == 0` | Kullanıcıya *"Uygun ders önerisi üretilemedi, manuel planlama yapabilirsiniz."* uyarısı gösterilir. | HTTP `200` · Manuel planlama kesintisiz devam eder. |
