---
name: package-macos-app
description: Builds, rebuilds and verifies the Interview Copilot macOS app ("Interview Copilot.app") from this repo with `npm run package` (PyInstaller-compiled backend + electron-builder, ad-hoc signed). Use this whenever the user wants the app packaged or repackaged, a fresh .app after code changes, a release/distributable build, or asks why the packaged app won't start, can't find its keys or has no profiles — including Turkish requests like "uygulamayı paketle", ".app olarak paketle", "app'i yeniden derle", "paketlenmiş uygulama açılmıyor". Not for running the dev version (`npm run dev`) or for Windows/Linux builds, which this setup does not produce.
---

# Interview Copilot'u .app olarak paketleme

Bu repo, `desktop/` altındaki Electron uygulamasını ve `backend/` altındaki Python
sunucusunu tek bir macOS uygulamasına paketler. Sonuç Python, Node.js veya `uv`
kurulu olmayan bir Mac'te de çalışır; ama paketlemek için geliştirme kurulumu gerekir.

## Paket nasıl kuruluyor (neyi neden bilmen gerekiyor)

- `npm run package` sırayla şunları yapar: `electron-vite build` → `scripts/build-backend.sh`
  (backend'i PyInstaller ile `desktop/build/backend/` klasörüne derler) → `electron-builder --mac`
  (`desktop/electron-builder.yml`). Çıktı: `desktop/release/mac-arm64/Interview Copilot.app`.
- Backend paketin içinde `Contents/Resources/backend/copilot-backend/` altında durur.
  Hangi backend'in çalışacağına `desktop/src/main/backendCommand.ts` karar verir:
  geliştirmede projenin `.venv` Python'u, paketlenmiş uygulamada bu derlenmiş program.
- Paketlenmiş uygulamanın verileri `~/Library/Application Support/Interview Copilot/`
  klasöründedir (`.env`, `copilot.db`, tarayıcı verisi). Geliştirme sürümü ise
  `interview-copilot-desktop` klasörünü ve projedeki `.env` ile `backend/data/copilot.db`'yi
  kullanır. Electron bu iki klasörü `app.setPath('userData', …)` ile ayırır; backend'e
  klasörü `COPILOT_DATA_DIR` ortam değişkeniyle söyler (`backend/app/config.py`).
  Bu yüzden paketlenmiş uygulama ilk açılışta profilsiz ve anahtarsız başlar. Bu bir hata değil.
- İlk açılışta `.env.example`, `env.example` adıyla paketten veri klasörüne kopyalanır ve
  ana pencerenin üstünde "API anahtarlarını gir" uyarısı çıkar. Uyarı açılışı bekletmez.
- İmza ad-hoc'tur (`identity: '-'`), geliştirici sertifikası yoktur. Başka bir Mac'te ilk
  açılışta sağ tık → Aç gerekebilir. En düşük sürüm macOS 13'tür (Electron 45 öyle istiyor).

## Adımlar

Aşağıdaki her komut repo kökünden çalıştırılır. Shell bir önceki `cd` yüzünden başka bir
klasörde kalmış olabilir, o yüzden gerekiyorsa önce köke dön.

### 1. Ön kontroller

Paketi bozuk kodla üretmemek için önce testleri çalıştır:

```bash
cd desktop && npm run typecheck && npm test
```

```bash
cd backend && uv run pytest -q
```

Biri başarısızsa paketleme yapma; kullanıcıya hangi testin düştüğünü söyle.

Port 47615'e bak. Paketleme için boş olması gerekmez, ama 5. adımdaki doğrulama için gerekir:

```bash
lsof -nP -iTCP:47615 -sTCP:LISTEN
```

Portu bir geliştirme sürümü ya da açık bir `.app` tutuyorsa, onu yalnızca **sen**
başlattıysan kapat. Kullanıcının açtığı bir uygulamayı kapatma; ona sor ya da
doğrulamanın açılış kısmını atla.

### 2. Paketle

```bash
cd desktop && npm run package
```

Yaklaşık 1–2 dakika sürer. İlk seferde PyInstaller `uv` üzerinden, Electron da
electron-builder tarafından indirilir. Başarılı bir çalışmanın sonunda
`• signing … identityName=-` satırı görünür. `skipped macOS notarization` uyarısı normaldir.

### 3. Doğrula

Bu skill'in betiği imzayı, paket içeriğini ve Info.plist'i denetler. `--launch` ile
derlenmiş backend'i geçici bir veri klasörüyle başlatıp yanıt verdiğini de dener:

```bash
.claude/skills/package-macos-app/scripts/verify-app.sh --launch
```

Çıkış kodu bulunan sorun sayısıdır. Pakete `.env` ya da `.db` girmişse betik bunu sorun
sayar. Bu kişisel anahtarların ya da verilerin pakete sızması demektir, böyle bir paketi
kullanıcıya verme.

### 4. İstenirse uygulamayı aç

```bash
open "desktop/release/mac-arm64/Interview Copilot.app"
```

Açtıktan sonra backend'in çalıştığını `curl -s http://127.0.0.1:47615/api/health` ile
kontrol edebilirsin. Ana pencereye bakmak için computer-use araçlarını kullanacaksan
uygulamanın paket kimliği `local.interview-copilot.desktop`'tır.

### 5. Kullanıcıya rapor ver

Şunları söyle: `.app`'in yolu, boyutu, doğrulama sonucu ve neyi **denemediğin**.
Mikrofon, sistem sesi, Copilot penceresi ve gerçek bir mülakat API anahtarı ve izin
gerektirir; bunları denemediysen açıkça söyle. Paketlenmiş uygulama ilk kez kuruluyorsa,
anahtarların `~/Library/Application Support/Interview Copilot/.env` dosyasına yazılması
ve uygulamanın yeniden açılması gerektiğini de ekle.

## Dikkat edilecekler

- **Kullanıcının anahtarlarını kendiliğinden kopyalama.** Projedeki `.env`'i paketlenmiş
  uygulamanın veri klasörüne taşımak işini kolaylaştırır, ama bu onun gizli anahtarlarıdır.
  Önce sor. Profilleri taşımak için README'deki seed komutlarını öner:
  `uv run python -m app.seed export …` sonra `import … --db "$HOME/Library/Application Support/Interview Copilot/copilot.db"`.
- **`uv sync --no-dev` çalıştırma.** Bu, geliştirme ortamındaki pytest gibi araçları siler.
  PyInstaller zaten yalnızca kullanılan modülleri pakete alır.
- **Gizli dosyalar `ls`'te görünmez.** Veri klasöründe `.env`'e bakarken `ls -a` kullan.
- **İlk açılış bazen takılır.** Yeniden paketlenmiş bir uygulama `open` ile ilk açılışta
  bir kez ilerlemeden bekleyebiliyor (büyük olasılıkla macOS'un yeni imzayı denetlemesi).
  Uygulamayı kapatıp yeniden aç. Hâlâ ilerlemiyorsa programı doğrudan çalıştırıp
  çıktısını oku:
  `"desktop/release/mac-arm64/Interview Copilot.app/Contents/MacOS/Interview Copilot"`
- **Yeni Python bağımlılığı eklendiyse** ve paketlenmiş backend `ModuleNotFoundError`
  veriyorsa, o paket modüllerini çalışma anında dinamik yüklüyordur. `build-backend.sh`
  içindeki PyInstaller komutuna `--collect-submodules <paket>` ekle (uygulamanın kendi
  `app` paketi ve `uvicorn` zaten ekli).
- **`npm audit` uyarıları** genellikle electron-builder gibi derleme araçlarındandır.
  Dağıtılan bağımlılıkları `npm audit --omit=dev` ile kontrol et.
- **Commit:** Paketleme değişikliklerini commit'lersen bu projede commit'lere ve PR'lara
  Claude imzası eklenmez (`GITHUB_WORKFLOW.md`). `desktop/build/` ve `desktop/release/`
  `.gitignore`'dadır; onları commit'leme.

## Sorun giderme

| Belirti | Olası neden | Ne yap |
|---|---|---|
| "Backend bulunamadı (…/copilot-backend)" | `build-backend.sh` çalışmamış ya da `build/backend` silinmiş | `npm run package:backend`, sonra yeniden paketle |
| "47615 portunu başka bir program kullanıyor" | Geliştirme sürümü ya da başka bir `.app` açık | Seninse kapat, değilse kullanıcıya sor |
| Uygulama açılıyor ama profil yok | Paketlenmiş sürüm ayrı veritabanı kullanıyor | Beklenen durum; seed ile taşımayı öner |
| Copilot "anahtar yok" diyor | Veri klasöründeki `.env` boş | Kullanıcı anahtarları yazıp uygulamayı yeniden açmalı |
| "imza geçersiz" | Paket imzadan sonra değiştirilmiş | Yeniden paketle; `.app`'in içine elle dosya koyma |
