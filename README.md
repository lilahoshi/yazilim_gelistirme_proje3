# Proje 3 — AI Destekli Akademik Danışmanlık ve Ders Planlama Sistemi

**Ders:** Yazılım Geliştirme — Proje 3
**Grup:** Grup 3 (4 kişi)
**Süre:** 4 Hafta (Resmi ara teslim yok; tüm çıktılar 4. hafta sonunda ortak canlı demo ile teslim edilir)
**Değerlendirme:** %60 Grup Ürünü + %40 Bireysel Katkı

## Dokümantasyon
- **[Rol ve Sorumluluk Dağılımı](docs/ROLES.md)** — Üye bazlı esas roller, geliştirici sorumlulukları ve GitHub kanıt kuralları.
- **[4 Haftalık Zaman Çizelgesi ve Görev Planı](docs/TIMELINE_AND_TASKS.md)** — Haftalık iş paketleri (P3-01 – P3-24), sorumlular, beklenen çıktılar ve doğrulama ölçütleri.
- **[MVP Kapsamı ve AI Maliyet / Risk Planı](docs/MVP_VE_RISK_PLANI.md)** — Zorunlu çekirdek kapsam, Ollama seçimi ve teknik risk kaydı.
- **[Wireframe ve Ekran Akışı (P3-06)](docs/P3-06_WIREFRAME_VE_EKRAN_AKISI.md)** — Öğrenci, planlama, AI öneri ve danışman ekranlarının mobil/masaüstü prototipleri (`/wireframe/`).

## Hızlı Kurulum ve Çalıştırma (Python 3.12+)

```bash
# 1. Ortam şablonunu kopyalayın (gerçek anahtarları asla commit etmeyin)
cp .env.example .env

# 2. Sanal ortam oluşturun ve paketleri yükleyin (uv veya standart venv)
uv venv .venv && uv pip install --python .venv/bin/python -r requirements.txt
# Alternatif (uv yoksa):
# python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt

# 3. Testleri çalıştırın
.venv/bin/pytest -v

# 4. Geliştirme sunucusunu başlatın ([http://127.0.0.1:8000](http://127.0.0.1:8000))
.venv/bin/uvicorn app.main:app --reload
```

## Temel Çalışma Kuralları
1. **Her iş GitHub’da izlenebilir olmalıdır:** Yapılan her görev için ilgili Issue, commit ve Pull Request (PR) bağlantısı bireysel katkının zorunlu kanıtıdır.
2. **Herkes yazılım geliştiricidir:** Her üye esas rolünün yanında aktif kod geliştirme sorumluluğu üstlenir.
3. **Veri gizliliği ve anahtar güvenliği:** Gerçek öğrenci verisi yerine yalnızca sentetik/anonim örnekler kullanılır; API anahtarları ve gizli bilgiler kesinlikle repoya yazılmaz.
4. **AI ve akademik kurallar ayrıdır:** Ön koşul, kredi/AKTS ve kayıt kuralları deterministik doğrulama katmanında kontrol edilir; AI önerileri yalnızca gerekçeli ve düzenlenebilir tavsiye niteliğindedir.
