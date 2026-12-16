# Interview Copilot

Online mülakatlarda karşı tarafın sorularını canlı dinleyip Türkçeye çeviren ve
seçili profile göre cevap önerisi üreten masaüstü yardımcı (macOS).

## Ne yapıyor (Aşama 1)

- Uygulama açılınca ana pencere gelir. Soldaki menüden Ana sayfa, Profiller, Deneme
  mülakatı ve Ayarlar sayfalarına geçilir; hepsi aynı penceredir. Copilot (görüşme
  sırasında üstte duran saydam pencere) ana sayfadaki "Copilot'u aç" düğmesiyle ayrı
  açılır. Copilot'taki ✕ yalnızca onu kapatır; uygulama ana pencere kapanınca kapanır.

- Mikrofon ve sistem sesini ayrı ayrı (çift kaynak) veya tek başına dinler.
  Bir kaynak koparsa kalanla devam eder ve göstergede "koptu" yazar.
- Konuşmayı Deepgram ile canlı yazıya döker; tek kaynakta konuşmacı ayrıştırma
  kullanır (ilk konuşan mülakatçı sayılır, ayrıştırma yoksa hepsi karşı taraf).
- Karşı tarafın konuşmasını Türkçe altyazı olarak gösterir.
- Pencere odaktayken `Space` ile profil ve konuşma geçmişine göre cevap üretir; cevap
  düz metin olarak kelime kelime akar. Aynı tuş cevabı yeniden üretir.
  Başka bir uygulama öndeyken (ör. görüşme penceresi) `⌘⇧Space` / `Ctrl+Shift+Space`
  aynı işi yapar. Son 5 cevap, cevap panelindeki oklarla tekrar açılabilir.
- Otomatik cevap (cevap panelinden aç/kapat): mülakatçı ~1,2 sn susunca son söylediği
  soruysa cevap kendiliğinden üretilir. "?" ile bitiyorsa hemen, bitmiyorsa çeviri
  modeline "soru mu?" diye sorulur. Elle üretme her zaman çalışır.
- Doğal konuşma (cevap panelinden aç/kapat): açıkken her cevaba "um, well" gibi
  dolgu sözcükleri, "..." duraklamaları ve ara sıra küçük düzeltmeler eklenir.
  Ne kadar sık olacağı Ayarlar'dan seçilir (Az / Orta / Çok).
- Birden fazla profil: oluştur, düzenle, sil, kopyala; mülakat sırasında değiştir.
- Mülakat başlayınca pencere arka planı saydamlaşır.
- Mikrofon seçimi: kulaklık, MacBook mikrofonu veya sistem varsayılanı.
- Sesli deneme mülakatı (ana penceredeki "Deneme mülakatı" sayfası): ayrı profilli bir mülakatçı
  (ad, unvan, şirket, pozisyon, ilan, tarz, ses, soru sayısı, notlar) girişten
  kapanışa kadar mülakat yapar. Ağırlıklı olarak seni tanımaya yönelik, biraz da
  işle ilgili sorular sorar; cevabını mikrofondan dinleyip takip sorusu sorar veya
  konuyu değiştirir. ~2,5 sn susunca ya da "Bitirdim"e basınca sıra ona geçer.
  Sesi Deepgram Aura ile üretilip `afplay` ile çalınır. Söyledikleri Copilot'a da
  doğrudan iletilir: Copilot onu sistem sesinden duymuş gibi altyazı, çeviri ve
  cevap önerisi üretir. Deneme açıkken Copilot hoparlörden duyulan mülakatçı sesini
  (sistem sesi ya da o konuşurken mikrofon) yok sayar, böylece hiçbir şey iki kez
  gelmez. Önce Copilot'ta mülakatı başlat, sonra denemeyi.
- Ayarlar sayfası: cevap seviyesi (Kolay / Orta / Zor) ile cevap ve çeviri
  modeli. Değişiklik sonraki cevaptan itibaren geçerli olur.

## Kurulum

Gerekenler: [uv](https://docs.astral.sh/uv/), Node.js 20+, bir Deepgram API
anahtarı ve yerelde çalışan EasyCLIProxyAPI.

```bash
cp .env.example .env
```

```bash
cd backend && uv sync
```

Proje kök klasöründeki `.env` içine `DEEPGRAM_API_KEY` ve proxy anahtarını (`ANTHROPIC_API_KEY`)
yaz; proxy anahtarı EasyCLIProxyAPI'deki "Access key" değeridir. Proxy adresi varsayılan olarak `http://127.0.0.1:8317`.

```bash
cd desktop && npm install
```

## Verileri başka bilgisayara taşıma

Veritabanı (`backend/data/copilot.db`) repoya girmez. Profilleri, mülakatçıları ve ayarları
JSON olarak dışa aktarıp başka bilgisayarda içe aktarabilirsin (aynı adlı kayıtlar atlanır):

```bash
cd backend && uv run python -m app.seed export ../seed/my-seed.json
```

```bash
cd backend && uv run python -m app.seed import ../seed/my-seed.json
```

Örnek veriyle denemek için: `cd backend && uv run python -m app.seed import ../seed/example-seed.json`

## Çalıştırma

```bash
cd desktop && npm run dev
```

Uygulama backend'i kendisi başlatır ve kapanırken durdurur.

macOS izinleri: ilk açılışta mikrofon izni istenir. Sistem sesi için
Sistem Ayarları > Gizlilik ve Güvenlik > Ekran ve Sistem Sesi Kaydı altında
uygulamaya (geliştirme sırasında Electron'a) izin verip yeniden başlat.

## Testler

```bash
cd backend && uv run pytest --cov=app
```

```bash
cd desktop && npm test && npm run typecheck
```

## Yapı

```
backend/app/
  main.py        FastAPI uygulaması, /ws ve /api/profiles
  profiles/      profil modeli, SQLite deposu, REST uçları
  stt/           Deepgram canlı yazıya dökme
  llm/           Claude ile çeviri ve cevap (anthropic SDK, base_url)
  session/       mülakat oturumu ve WebSocket mesaj sözleşmesi
  interviewers/  deneme mülakatçısı profilleri (model, depo, REST)
  practice/      sesli deneme mülakatı: istem, sıra yönetimi, /ws/practice
  tts/           Deepgram Aura seslendirme ve afplay ile çalma
desktop/src/
  main/          pencereler, kısayol, backend'i başlatma
  preload/       arayüze açılan güvenli köprü
  renderer/src/  overlay, profil ekranı, ses yakalama
```

## Sıradaki (Aşama 2)

Otomatik tetikleme, kalıcı stil talimatı, anlık not kutusu, ayarlar ekranı
(kısayol, cevap uzunluğu, sessizlik süresi).

## .app olarak paketleme (macOS)

```bash
cd desktop && npm run package
```

Çıktı: `desktop/release/mac-arm64/Interview Copilot.app`. Backend PyInstaller ile
derlenip uygulamanın içine konur; paketlenmiş uygulama için Python, Node.js veya `uv`
kurulu olması gerekmez. Paketlemek için ise geliştirme kurulumu (yukarıdaki adımlar) gerekir.

- En az macOS 13 ister. Ad-hoc imzalıdır (geliştirici sertifikası yok); başka bir Mac'e
  kopyalanırsa ilk açılışta sağ tık → Aç gerekebilir.
- Ayarlar, `.env` ve veritabanı `~/Library/Application Support/Interview Copilot/` klasöründe
  durur. İlk açılışta `.env` şablonu oraya kopyalanır; anahtarları yazıp uygulamayı yeniden aç.
- EasyCLIProxyAPI yine ayrıca kurulu ve çalışıyor olmalı.
- Geliştirme sürümündeki profilleri taşımak için `app.seed export` ile dışa aktarıp
  paketlenmiş uygulamanın veritabanına içe aktarabilirsin:

```bash
cd backend && uv run python -m app.seed import ../seed/my-seed.json --db "$HOME/Library/Application Support/Interview Copilot/copilot.db"
```

