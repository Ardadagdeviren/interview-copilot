#!/usr/bin/env bash
# Paketlenmiş Interview Copilot.app'i denetler.
# Kullanım: verify-app.sh [app yolu] [--launch]
#   --launch: içindeki backend'i geçici bir veri klasörüyle başlatıp /api/health'i dener.
# Çıkış kodu: hata sayısı (0 = her şey yolunda).
set -uo pipefail

REPO_DIR="$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
APP="$REPO_DIR/desktop/release/mac-arm64/Interview Copilot.app"
LAUNCH=false
for arg in "$@"; do
  case "$arg" in
    --launch) LAUNCH=true ;;
    *) APP="$arg" ;;
  esac
done

BACKEND_PORT=47615
HEALTH_URL="http://127.0.0.1:$BACKEND_PORT/api/health"
BACKEND_START_SECONDS=8
RES="$APP/Contents/Resources"
BACKEND_BIN="$RES/backend/copilot-backend/copilot-backend"
failures=0

ok() { echo "  ✓ $1"; }
fail() { echo "  ✗ $1"; failures=$((failures + 1)); }

echo "Denetlenen: $APP"
if [ ! -d "$APP" ]; then
  fail "uygulama bulunamadı; önce 'cd desktop && npm run package' çalıştır"
  exit "$failures"
fi

echo "İmza"
if codesign --verify --deep --strict "$APP" 2>/dev/null; then ok "imza geçerli"; else fail "imza geçersiz (codesign --verify --deep --strict)"; fi

echo "İçerik"
[ -f "$RES/app.asar" ] && ok "app.asar var" || fail "app.asar yok"
[ -x "$BACKEND_BIN" ] && ok "derlenmiş backend var ve çalıştırılabilir" || fail "backend yok: $BACKEND_BIN"
[ -f "$RES/env.example" ] && ok ".env şablonu (env.example) var" || fail "env.example yok"
leaked_env="$(find "$APP" -name '.env' -o -name '*.db' 2>/dev/null)"
[ -z "$leaked_env" ] && ok "pakette .env veya veritabanı yok" || fail "pakete gizli/kişisel dosya girmiş: $leaked_env"

echo "Info.plist"
PLIST="$APP/Contents/Info.plist"
min_os="$(/usr/libexec/PlistBuddy -c 'Print :LSMinimumSystemVersion' "$PLIST" 2>/dev/null)"
echo "  · en düşük macOS: ${min_os:-bilinmiyor}"
for key in NSMicrophoneUsageDescription NSAudioCaptureUsageDescription; do
  /usr/libexec/PlistBuddy -c "Print :$key" "$PLIST" >/dev/null 2>&1 && ok "$key var" || fail "$key yok"
done

echo "Boyut: $(du -sh "$APP" | cut -f1)"

if [ "$LAUNCH" = true ]; then
  echo "Backend açılış denemesi"
  if lsof -nP -iTCP:$BACKEND_PORT -sTCP:LISTEN >/dev/null 2>&1; then
    echo "  · atlandı: $BACKEND_PORT portunu başka bir süreç kullanıyor (geliştirme sürümü ya da açık bir .app)"
  else
    data_dir="$(mktemp -d)"
    COPILOT_DATA_DIR="$data_dir" "$BACKEND_BIN" >"$data_dir/backend.log" 2>&1 &
    pid=$!
    sleep "$BACKEND_START_SECONDS"
    if curl -sf "$HEALTH_URL" | grep -q '"service":"interview-copilot"'; then ok "backend yanıt verdi"; else fail "backend yanıt vermedi; günlük: $data_dir/backend.log"; fi
    [ -f "$data_dir/copilot.db" ] && ok "veritabanı veri klasöründe oluştu" || fail "veritabanı COPILOT_DATA_DIR'de oluşmadı"
    kill "$pid" 2>/dev/null
    wait "$pid" 2>/dev/null
  fi
fi

if [ "$failures" -eq 0 ]; then echo "Sonuç: sorun yok"; else echo "Sonuç: $failures sorun"; fi
exit "$failures"
