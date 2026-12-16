# Interview Copilot — Kod İnceleme ve İyileştirme Önerileri

> **Tarih:** 2026-12-16  
> **Son güncelleme:** 2026-12-16 — Tur 1 (`1.1`–`1.6`) uygulandı ve `main`'e merge edildi.  
> **Kapsam:** `backend/app/` (gerçek zamanlı oturumlar, STT, TTS, LLM, API, DB, yapılandırma) ve `desktop/src/` (Electron main, preload, ses hattı, React/WebSocket arayüzü)

Genel mimari temiz, modüler ve okunabilir; ancak gerçek zamanlı mülakat akışında yarış koşulları, kaynak sızıntıları, yüksek gecikme ve çökme riskine yol açabilecek somut noktalar aşağıda öncelik sırasına göre listelenmiştir.

---

## 1. Kritik Düzeltmeler (Bug, Race Condition ve Çökme Riskleri)

- [x] **1.1 Copilot oturumunda görev sızıntısı ve iç içe geçen cevap çerçeveleri**
  - **Dosyalar:** `backend/app/copilot/session.py:289-328, 430-467, 517-528, 552-558`, `backend/app/copilot/gated_sender.py:23-29, 42-46`
  - **Sorun:**
    1. `_on_transcript` ve `handle_fed_interviewer` içinde `_cancel_question_wait()` çağrısı `await self._send(...)` *öncesinde* çalışıyor; `_commit_utterance` ise önceki görevi iptal etmeden `self._question_task = asyncio.create_task(...)` atıyor. İki ses kaynağı veya feed çakıştığında eski görev sahipsiz kalabilir.
    2. `_answer_when_question_ends` içinde `self._question_task = None` ataması `await self.generate_answer()` *öncesinde* yapıldığı için `_shutdown()` aktif cevabı göremez/iptal edemez.
    3. `_adopt_when_confirmed` içinde `check` görevi `LlmError`/`CancelledError` dışında bir hata fırlatırsa `answer` görevi iptal edilmeden kalır.
    4. `GatedSender.send`, `check` tamamlandığı anda `_adopt_answer` eski cevabı iptal etmeden yeni cevabın `answer_start`/`answer_delta` çerçevelerini gönderir. Benzer şekilde manuel `generate_answer()` yeni cevabı eskisini iptal etmeden başlatır.
  - **Önerilen Çözüm:**
    - `_commit_utterance` içinde `_question_task` atamasından hemen önce `self._cancel_question_wait()` çağırın.
    - `_question_task = None` temizliğini `finally:` bloğuna taşıyıp yalnızca `self._question_task is asyncio.current_task()` ise sıfırlayın.
    - `_adopt_when_confirmed` içinde sahiplenilmeyen her durumda `try/except BaseException:` ile `answer` görevini iptal edin.
    - Manuel `generate_answer()` içinde önce önceki `_answer_task`'ı iptal edip `await` edin; spekülatif cevaplarda `GatedSender` kapısını `_adopt_answer()` içinde önceki görev kapandıktan sonra açın.
  - **Durum (kısmen uygulandı):**
    - ✅ (1) `_commit_utterance`, yeni `_question_task` oluşturmadan önce `_cancel_question_wait()` çağırıyor. Çakışan iki mülakatçı cümlesinin aynı metin için iki soru kontrolü başlattığı testle doğrulanıp düzeltildi (`test_overlapping_interviewer_sentences_leave_a_single_question_wait`).
    - ✅ (3) `_adopt_when_confirmed`, beklenmeyen hatada (`except Exception`) loglayıp erken başlayan `answer` görevini iptal ediyor ve istemciye hata gönderiyor (`test_unexpected_question_check_error_cancels_the_parallel_answer`).
    - ⛔ (2) Uygulanmadı: `_question_task = None` ataması bilerek `generate_answer()` öncesinde. `finally`'ye taşınırsa `generate_answer` içindeki `_cancel_question_wait()` çalışan görevin kendisini iptal eder. Aktif cevap zaten `_adopt_answer` ile `_answer_task`'a geçtiği için `_shutdown()` onu iptal edebiliyor.
    - ⛔ (4) Uygulanmadı: Cevap çerçevelerinin kısa çakışması kritik değil; her cevabın kendi `id`'si var ve reducer `state.answer?.id` ile süzüyor.

- [x] **1.2 WebSocket gönderimlerinde kilit ve kopma istisnası eksikliği**
  - **Dosya:** `backend/app/realtime/socket.py:34-43`
  - **Sorun:** `_pump` (mic/system), `_translate`, `_tag`, `_stream_answer`, `handle_audio` ve `_dispatch` görevleri aynı `websocket.send_json()` çağrısını kilitsiz ve eşzamanlı yapıyor. Ayrıca yalnızca `(WebSocketDisconnect, RuntimeError)` yakalanıp sadece `application_state` kontrol ediliyor; ani TCP kopmalarında `OSError`/`ConnectionResetError` veya `ConnectionClosed` kaçıp görevleri düşürebiliyor.
  - **Önerilen Çözüm:** Bağlantı başına `asyncio.Lock` ile `send_json` çağrılarını serileştirin, hem `application_state` hem `client_state == WebSocketState.CONNECTED` kontrolü yapın ve `(WebSocketDisconnect, RuntimeError, OSError)` (ve varsa `websockets.exceptions.ConnectionClosed`) yakalayın.
  - **Durum (kısmen uygulandı):**
    - ✅ `create_sender` artık `OSError`'ı da yakalıyor (uvicorn'un `ClientDisconnected`'ı `OSError` alt sınıfı; ayrıca `ConnectionResetError`, `BrokenPipeError`). Test: `test_sender_ignores_abrupt_connection_loss`.
    - ⛔ `asyncio.Lock` eklenmedi: Tek iş parçacıklı asyncio'da `send_json` çağrıları sırayla ASGI'ye iletiliyor; kilit gereksiz.

- [x] **1.3 Deneme mülakatında hatalı turda sıranın boş geçmesi ve `InterviewerFeed` kilitlenmesi**
  - **Dosyalar:** `backend/app/practice/session.py:293-322, 403-405`, `backend/app/interviewers/feed.py:20, 28-30, 46-55`
  - **Sorun:**
    1. İlk `LlmError`/`TtsError` oluştuğunda `_interviewer_turn` boş mülakatçı satırı gönderip (`""`) sırayı adaya geçiriyor; aday sorulmamış bir soru için süre altında kalıyor.
    2. `LlmError`/`TtsError` dışında beklenmeyen bir istisna fırlarsa `_set_speaking(False)` hiç çalışmıyor; `InterviewerFeed._is_speaking` kalıcı olarak `True` kaldığı için bağlı tüm Copilot oturumlarının mikrofonu sessize kilitleniyor.
    3. `InterviewerFeed._is_speaking` tek boolean olduğu için çakışan oturumlar birbirinin durumunu ezebiliyor; `publish()` dinleyicileri sırayla `await` ettiği için yavaş bir dinleyici tüm TTS akışını geciktiriyor.
  - **Önerilen Çözüm:**
    - `_interviewer_turn` konuşma gövdesini `try ... finally: self._set_speaking(False)` ile sarın.
    - Başarısız ilk turda boş mesajla adaya geçmek yerine kısa bekleme ile tekrar deneyin veya açık bir hata/tekrar dene durumu gönderin.
    - `InterviewerFeed` içinde tek boolean yerine aktif konuşmacı kümesi (`set[object]`) tutun ve `publish()` içinde `asyncio.gather(..., return_exceptions=True)` kullanın.
  - **Durum (kısmen uygulandı):**
    - ✅ (2) `_interviewer_turn` artık beklenmeyen hataları da (`except Exception`) loglayıp başarısız tur sayıyor; "konuşuyor" bayrağı serbest kalıyor ve sıra adaya geçiyor. `try/finally` yerine bu yol seçildi, çünkü tur da takılı kalmamalı. Hatanın bayrağı kilitlediği testle yeniden üretildi (`test_unexpected_turn_error_releases_speaking_and_hands_turn_to_candidate`).
    - ⛔ (1) Değiştirilmedi: İlk başarısız turda sıranın adaya geçmesi bilinçli tasarım (`test_llm_failure_reports_error_and_lets_candidate_retry`); aday konuşunca tur yeniden denenir. Boş satır arayüzde zaten gösterilmiyor (`upsertLine`).
    - ⛔ (3) Uygulanmadı: Pratikte aynı anda tek deneme mülakatı açık oluyor.

- [x] **1.4 İptal edilen Anthropic SSE akışlarının açık kalması**
  - **Dosyalar:** `backend/app/practice/speech.py:49`, `backend/app/copilot/session.py:573-581`, `backend/app/copilot/interviewer_role.py:66-70`, `backend/app/llm/service.py:169-221`
  - **Sorun:** `stream_answer` ve `stream_interviewer_turn` async generator'ları tüketici iptal edildiğinde veya erken çıktığında (ör. `TtsError` veya `await out.send(...)` sırasında iptal) `aclose()` hemen çağrılmadığı için üst HTTP akışı GC'ye kadar açık kalıp bağlantı ve LLM token'ı tüketmeye devam ediyor.
  - **Önerilen Çözüm:** Tüm async generator döngülerini `async with contextlib.aclosing(stream) as chunks:` ile sarın.
  - **Durum (uygulandı):** `copilot/session.py`, `copilot/interviewer_role.py` ve `practice/speech.py` içindeki üç LLM akışı `aclosing` ile sarıldı. Not: Düzeltme öncesi test de geçti; CPython'da asyncio'nun async generator finalizer'ı `aclose()`'u pratikte hemen zamanlıyor, yani sızıntının etkisi beklenenden düşük. Değişiklik kapanışı GC zamanlamasından bağımsız yapıyor; test regresyon koruması olarak kaldı (`test_stopping_mid_answer_closes_the_llm_stream_right_away`).

- [x] **1.5 Renderer reducer'larında eksik `default` dalı ve güvensiz JSON cast (uygulama çökmesi)**
  - **Dosyalar:** `desktop/src/renderer/src/overlay/sessionReducer.ts:100-173`, `desktop/src/renderer/src/overlay/useInterview.ts:38-47`, `desktop/src/renderer/src/practice/practiceReducer.ts:50-87`, `desktop/src/renderer/src/practice/usePractice.ts:22-31`
  - **Sorun:** `parseServerMessage()` ve `parseMessage()` sadece `'type' in parsed` kontrolü yapıp körü körüne cast ediyor; iki reducer'ın `switch` bloğunda da `default: return state` yok. Backend'den gelen tanınmayan herhangi bir `type` reducer'ın `undefined` döndürmesine ve React ağacının çökmesine neden olur.
  - **Önerilen Çözüm:** İki reducer'a da `default: return state` (ve uyarı logu) ekleyin; parser'larda `typeof parsed.type === 'string'` ve beklenen mesaj tiplerini doğrulayan tip koruyucular kullanın.
  - **Durum (uygulandı):** İki reducer'a `default: return state` eklendi. Yeni `ws/parseMessage.ts` (`parseTypedMessage`) yalnızca nesne olan ve `type` alanı bilinen tiplerden biri olan mesajları kabul ediyor; bilinmeyenleri uyarı loglayıp yok sayıyor. Bilinen tip listeleri (`SERVER_MESSAGE_TYPES`, `PRACTICE_SERVER_MESSAGE_TYPES`) `Record<...['type'], true>` ile protokole bağlı; yeni tip eklenip listeye eklenmezse tip kontrolü hata veriyor. Testler: `parseMessage.test.ts` ve iki reducer testine "bilinmeyen mesaj" senaryosu.

- [x] **1.6 `useInterview` ve `usePractice` içinde `start()` / `stop()` asenkron yarış koşulu**
  - **Dosyalar:** `desktop/src/renderer/src/overlay/useInterview.ts:102-159`, `desktop/src/renderer/src/practice/usePractice.ts:96-116`, `desktop/src/renderer/src/practice/PracticeRoom.tsx:62, 140-143`
  - **Sorun:** `await startCapture(...)` beklenirken kullanıcı "Bitir"e basarsa (Deneme ekranında `phase === 'starting'` iken düğme görünür), WebSocket koparsa, bileşen unmount olursa veya çift başlatma yapılırsa: sonradan çözülen `Capture` durdurulmaz (mikrofon/sistem sesi kalıcı sızar) ve durdurulmuş oturuma `start`/`practice_start` mesajı gönderilir.
  - **Önerilen Çözüm:** `startTokenRef = useRef(0)` ve `isDisposedRef` kullanın; her `start()`, `stop()`, `onclose` ve cleanup anında token'ı artırın. `await startCapture(...)` dönüşünde token değişmişse veya soket kapalıysa yakalanan tüm capture'ları anında `.stop()` edip çıkın.
  - **Durum (uygulandı):** Token mantığı saf bir yardımcıya çıkarıldı: `audio/startGuard.ts` (`begin` / `invalidate` / `isCurrent`). Her iki hook'ta `start()` token alıyor; `stop()`, `onclose` ve unmount cleanup token'ı geçersiz kılıyor. Bayat başlatmada geç açılan capture'lar hemen `.stop()` ediliyor ve sunucuya `start`/`practice_start` gönderilmiyor; bayat mikrofon hatası da arayüze yansıtılmıyor. Açılış sırasında "Bitir"e basılırsa backend her durumda `stopped`/`practice_stopped` döndüğü için arayüz `idle`'a dönüyor. Testler: `startGuard.test.ts`. Hook'lar doğrudan test edilmedi (projede React test kütüphanesi yok); manuel doğrulama önerilir.

---

## 2. Yüksek Öncelikli İyileştirmeler (Performans, Gecikme, Kaynak Sızıntıları ve Güvenlik)

### Backend — Gerçek Zamanlı Akış, STT/TTS ve LLM

- [ ] **2.1 `AsyncAnthropic` varsayılan retry (`max_retries=2`) ve 60 sn timeout kaynaklı 3 dakikaya varan takılmalar**
  - **Dosya:** `backend/app/llm/service.py:35, 64-69, 79, 105-167`
  - **Sorun:** `create_client()` varsayılan `max_retries=2` ve `timeout=60.0` bırakıyor. Geçici bir 5xx/429/zaman aşımında `is_question` veya `is_answer_complete` gibi anlık kontroller 180 saniyeye kadar bekleyebiliyor; `list_models()` bile 5 sn × 3 denemede ~15 sn+ takılabiliyor.
  - **Önerilen Çözüm:** Gerçek zamanlı metodlarda `max_retries=0` kullanın ve çağrı tipine göre kısa timeout tanımlayın (`is_question` / `is_answer_complete`: 3–4 sn, `translate` / `tag_utterance`: 8–10 sn, `list_models`: 5 sn ve `max_retries=0`).

- [ ] **2.2 `practice/speech.py` içinde sınırsız paralel TTS çağrıları**
  - **Dosya:** `backend/app/practice/speech.py:34-44, 69-73`
  - **Sorun:** Claude'un akıttığı her cümle için beklemeden `asyncio.create_task(tts.synthesize(...))` başlatılıyor. 6–10 cümlelik bir yanıt Deepgram Aura'ya aynı anda 6–10 paralel POST atarak 429 rate-limit riski, gereksiz RAM tüketimi ve erken durdurmada boşa kredi harcaması yaratıyor. Ayrıca `speak()` içindeki `_first_known` bilinmeyen alt-istisnaları loglamadan yutuyor.
  - **Önerilen Çözüm:** `asyncio.Queue(maxsize=2)` veya `asyncio.Semaphore(2)` ile en fazla 1–2 cümle önden sentezleyin; beklenmeyen alt-istisnaları loglayıp hata zincirini (`from None` yerine) koruyun.

- [ ] **2.3 `DeepgramStream` içinde `OSError` yakalama, send timeout ve `KeepAlive` eksikliği**
  - **Dosya:** `backend/app/stt/deepgram.py:54, 70-94, 106`
  - **Sorun:** `send_audio()`, `events()` ve `close()` yalnızca `WebSocketException` yakalıyor (`ConnectionResetError`/`BrokenPipeError`/`TimeoutError` kaçıyor); `send_audio()` timeout'suz; 10 sn ses kesildiğinde `{"type": "KeepAlive"}` gönderilmediği için Deepgram `NET-0001` ile bağlantıyı koparıyor; `type == "Error"` mesajları loglanmıyor.
  - **Önerilen Çözüm:** `(WebSocketException, OSError, TimeoutError)` yakalayın, `send()` için 5 sn `wait_for` ekleyin, ses duraklamasında ~5 sn'de bir `{"type": "KeepAlive"}` ve düzgün kapanışta `{"type": "CloseStream"}` gönderin; `Error` mesajlarını loglayın.

- [ ] **2.4 `AfplayPlayer` subprocess ve geçici dosya hataları**
  - **Dosya:** `backend/app/tts/player.py:27-64`
  - **Sorun:**
    - `_write_temp` sırasında iptal olursa geçici `.mp3` dosyası `finally: os.remove(path)` çalışmadan diskte kalır.
    - macOS'ta `os.killpg` işlem zombi/sonlanmışsa `PermissionError` (`EPERM`) fırlatabilir ve `process.wait()` atlanır.
    - `process.wait()` için timeout yok (Bluetooth kulaklık kopmasında CoreAudio/afplay takılırsa oturum sonsuza kadar donar).
    - `shutil.which` her cümlede event loop'ta senkron çalışıyor; `stderr=DEVNULL` hata teşhisini gizliyor; boş `audio` baytları kontrol edilmiyor.
  - **Önerilen Çözüm:** `shutil.which` sonucunu önbelleğe alın; `not audio` ise erken dönün; `process.returncode is None` kontrolüyle `(ProcessLookupError, PermissionError)` bastırıp `process.kill()` fallback ekleyin; `process.wait()` için güvenlik timeout'u (ör. 60 sn) ve `stderr=PIPE` hata logu ekleyin; temp dosya temizliğini iptale dayanıklı yapın.

- [ ] **2.5 `PracticeSession._lose_mic` yarışı ve `AudioSources.mark_lost` görev sızıntısı**
  - **Dosyalar:** `backend/app/practice/session.py:185-193, 203-217`, `backend/app/copilot/sources.py:68-77`
  - **Sorun:** `_lose_mic`, `self._stream`'i ilk `await`'ten önce sıfırlamadığı için `handle_audio` ve `_pump` aynı anda çift `"error"` ve `"practice_stopped"` gönderebiliyor. `AudioSources.mark_lost` ise `_streams`'ten kaynağı silerken `_pump_tasks[source]` görevini iptal etmiyor.
  - **Önerilen Çözüm:** `_lose_mic` içinde ilk `await`'ten önce `self._stream` referansını temizleyin (veya `_stopping` bayrağı koyun); `mark_lost` içinde `self._pump_tasks.pop(source, None)` yapıp mevcut görev değilse iptal edin.

- [ ] **2.6 Arka plan görevlerinde yakalanmayan istisnaların istemciyi asılı bırakması**
  - **Dosyalar:** `backend/app/copilot/session.py:326, 328, 490, 547, 605-608`, `backend/app/practice/session.py:139, 228, 291, 366`
  - **Sorun:** `_answer_task`, `_question_task`, `_turn_task`, `_pause_task`, `_feedback_task` ve `_background` görevlerinde done-callback yok. Örneğin `_write_feedback` beklenmeyen bir hata fırlatırsa `self._feedback_task` sıfırlanmıyor ve arayüz sonsuza kadar yükleniyor durumunda kalıyor.
  - **Önerilen Çözüm:** `CancelledError` dışındaki istisnaları loglayan ortak bir task yardımcısı ekleyin ve `_write_feedback`, `_interviewer_turn`, `_stream_answer` içinde en üst düzey `except Exception:` güvenlik ağıyla istemciye ilgili hata olayını gönderin.

### Backend — Yaşam Döngüsü, DB ve API Güvenliği

- [ ] **2.7 FastAPI `lifespan` eksikliği (HTTP istemci sızıntısı) ve Uvicorn graceful shutdown**
  - **Dosyalar:** `backend/app/main.py:32-57`, `backend/app/tts/deepgram.py:18-20, 42-43`, `backend/app/server.py:13-50`
  - **Sorun:**
    - `DeepgramTts.close()` tanımlı olmasına rağmen hiç çağrılmıyor; `AsyncAnthropic.close()` da çağrılmıyor (`httpx.AsyncClient` bağlantı havuzları sızıyor).
    - `uvicorn.run(...)` içinde `timeout_graceful_shutdown` yok; açık WebSocket bağlantıları varken `SIGTERM` gelince backend kapanmadan asılı kalabiliyor.
    - `watch_parent()` içinde `raw.isdigit()` `"0"` değerini kabul ediyor (`os.kill(0, 0)` süreç grubunu kontrol eder, hep canlı görünür) ve 1 sn'lik polling PID tekrar kullanımına/zombi ebeveynlere açık.
  - **Önerilen Çözüm:**
    - `FastAPI(lifespan=lifespan)` ekleyip açılışta `init_db`, kapanışta owned `tts.close()` ve `llm.close()` çağırın.
    - `uvicorn.run(..., timeout_graceful_shutdown=5)` ekleyin; `HOST`/`PORT` değerlerini yapılandırılabilir yapın.
    - `watch_parent()` içinde `parent_pid > 1` doğrulayın ve `os.getppid() == parent_pid` (veya stdin EOF takibi) kullanın.

- [ ] **2.8 SQLite WAL modu, `SettingsRepository` önbelleği ve şema migrasyon mekanizması**
  - **Dosyalar:** `backend/app/db/database.py:8-59`, `backend/app/settings/repository.py:19-30`, `backend/app/interviewers/repository.py:10-13`
  - **Sorun:**
    - Her sorguda yeni SQLite bağlantısı açılıyor, salt-okunur sorgularda bile `commit()` yapılıyor ve WAL modu kapalı.
    - Her LLM çağrısında `asyncio.to_thread(self._user_settings.get)` ile diskten ayar okunuyor.
    - `InterviewerRepository` kolonları `InterviewerInput.model_fields`'tan dinamik üretiyor ancak `PRAGMA user_version` migrasyonu yok; yeni alan eklendiğinde mevcut kullanıcı veritabanları `OperationalError` ile kırılır. Ayrıca tabloda `CHECK` kısıtları yok.
  - **Önerilen Çözüm:**
    - `init_db()` içinde `PRAGMA journal_mode = WAL; PRAGMA synchronous = NORMAL;` ve bağlantılarda `PRAGMA foreign_keys = ON; PRAGMA busy_timeout = 5000;` ayarlayın (salt-okunur bağlantılarda `commit()` atmayın).
    - `SettingsRepository` içine `threading.Lock` korumalı bellek içi önbellek ekleyin (`update()` anında tazelensin).
    - `PRAGMA user_version` tabanlı basit sürüm migrasyonları ve temel `CHECK` kısıtları ekleyin.

- [ ] **2.9 Eksik global hata yakalayıcıları (422 / 500 CORS bozulması) ve yerel API kimlik doğrulaması**
  - **Dosyalar:** `backend/app/main.py:58-75`, `backend/app/config.py:41-45`
  - **Sorun:**
    - Yalnızca `HTTPException` yakalanıyor. `RequestValidationError` (422) standart `{"success": false, ...}` zarfını bozuyor; yakalanmayan 500 hataları ise `CORSMiddleware` dışına düşerek Electron renderer'da CORS/ağ hatası olarak görünüyor.
    - `allowed_origins` üretimde bile `localhost:5173` ve `file://` izinlerini açık tutuyor; herhangi bir yerel süreç veya 5173 portundaki bir sayfa tüm CV'leri okuyup ücretli oturum başlatabilir.
  - **Önerilen Çözüm:**
    - `RequestValidationError` (422) ve `Exception` (500, traceback loglu) için standart JSON zarfı dönen handler'lar ekleyin.
    - Electron main process'in açılışta rastgele bir token (`COPILOT_AUTH_TOKEN`) üretip backend'e geçirdiği ve REST/WS isteklerinde doğrulanan hafif bir kimlik doğrulama ekleyin; `5173` origin'ini yalnızca geliştirme modunda açın.

### Masaüstü — Electron, Ses Hattı ve Arayüz

- [ ] **2.10 Backend başlangıç çökmesinin sessiz kalması ve kapanış yaşam döngüsü**
  - **Dosyalar:** `desktop/src/main/backend.ts:31-57`, `desktop/src/main/index.ts:40-44, 68-75`
  - **Sorun:** `startBackend()` Python'u `spawn` eder etmez çözülüyor; süreç anında çökerse hata diyaloğu gösterilmiyor ve arayüz `"Backend'e bağlanılıyor…"` ekranında kalıyor. Kapanış ise `will-quit`/`before-quit` yerine yalnızca senkron `process.on('exit')` içinde yapıldığı için `SIGTERM` sonrası bekleme ve `SIGKILL` fallback uygulanamıyor.
  - **Önerilen Çözüm:** `startBackend()` içinde `/api/health` ile `child.once('exit')`/`error` olaylarını yarıştırıp erken çökmelerde `stderr` ile reddedin; `before-quit`/`will-quit` aşamasında 2–3 sn bekleyip kapanmazsa `SIGKILL` gönderin.

- [ ] **2.11 Kapatılmış `overlayWindow` referans sızıntısı ve canlı oturum kapatma koruması**
  - **Dosyalar:** `desktop/src/main/index.ts:54-61`, `desktop/src/main/windows.ts:59-72`
  - **Sorun:** `overlayWindow.on('closed')` referansı `null` yapmıyor. Yan panellerden biri kaydedilmemiş değişiklik nedeniyle `app.quit()`'i durdurursa overlay yok edilmiş ama referans dolu kalıyor; `second-instance` olayı `"Object has been destroyed"` fırlatıyor ve kullanıcı overlay'i geri açamıyor. Ayrıca `second-instance` minimize pencereyi `restore()`/`focus()` etmiyor.
  - **Önerilen Çözüm:** `closed` olayında `overlayWindow = null` yapın, `second-instance` içinde `overlayWindow && !overlayWindow.isDestroyed()` kontrol edip `restore()` + `focus()` (yoksa yeniden oluşturma) uygulayın; canlı mülakatta `Cmd+Q`/`Cmd+W` için de kapanış koruması ekleyin.

- [ ] **2.12 Üretim CSP'sinde `ws://localhost:5173` ve overlay'de `setContentProtection(true)` eksikliği**
  - **Dosyalar:** `desktop/src/renderer/index.html:6-9`, `desktop/src/main/windows.ts:41-56`, `desktop/src/main/permissions.ts:6-10`, `desktop/src/main/index.ts:31-35`
  - **Sorun:**
    - `index.html` CSP'si üretimde de `ws://localhost:5173` izni bırakıyor; `object-src 'none'`, `base-uri 'none'`, `form-action 'none'` eksik.
    - `setPermissionRequestHandler` pencere/origin kontrolü yapmadan her pencereye `media`/`display-capture` veriyor ve `setPermissionCheckHandler` tanımlı değil.
    - Overlay penceresinde `window.setContentProtection(true)` çağrılmadığı için ekran paylaşımında overlay karşı tarafa görünür.
  - **Önerilen Çözüm:** CSP'yi main process'te `onHeadersReceived` ile dev/prod ayrımı yaparak verin; `display-capture` iznini yalnızca `overlayWindow.webContents` ile sınırlayın; `createOverlayWindow()` içinde `window.setContentProtection(true)` (veya varsayılan açık ayar) ekleyin.

- [ ] **2.13 `getSystemStream()` global loopback yarışı ve `startCapture()` sızıntı / `sampleRate` eksikleri**
  - **Dosya:** `desktop/src/renderer/src/audio/capture.ts:26-91`
  - **Sorun:**
    - `enableLoopbackAudio()`/`disableLoopbackAudio()` global durum değiştiriyor; üst üste gelen iki çağrıda ilkinin `finally` bloğu ikincinin loopback'ini kapatıyor (ve `disableLoopbackAudio` hata verirse asıl hatayı maskeliyor).
    - `new AudioWorkletNode(...)` ve `createMediaStreamSource().connect()` `try/catch` bloğunun dışında; hata fırlarsa `MediaStream` ve `AudioContext` sızıyor.
    - `context.state === 'suspended'` için `await context.resume()` çağrılmıyor ve `context.sampleRate !== 16_000` kontrol edilmiyor.
    - `stop()` düğümleri `disconnect()` etmiyor, `port.onmessage` ve track `'ended'` dinleyicilerini temizlemiyor; `node.onprocessorerror` dinlenmiyor.
  - **Önerilen Çözüm:** `getSystemStream` çağrılarını promise kuyruğuyla serileştirip `finally` içindeki `disableLoopbackAudio()`'yu `try/catch` ile sarın; tüm node kurulumu ve `resume()` çağrısını `try/catch` içine alın; `sampleRate` uyumsuzluğunu tespit edin (veya worklet'te yeniden örnekleyin); `stop()` temizliğini eksiksiz yapın.

- [ ] **2.14 `useAudioTest` ile 60–120 fps tüm `Overlay` re-render'ı ve stream sızıntısı**
  - **Dosyalar:** `desktop/src/renderer/src/overlay/useAudioTest.ts:13-73`, `desktop/src/renderer/src/overlay/Overlay.tsx:62`
  - **Sorun:** `startMeter()` her `requestAnimationFrame` karesinde kaynak başına `setLevels()` çağırıyor (`dual` modda ~120 state güncellemesi/sn) ve bu hook doğrudan `Overlay` kökünde çağrıldığı için tüm arayüz saniyede 120 kez yeniden render oluyor. Ayrıca `micId` değiştiğinde sistem sesi akışı da sıfırlanıyor, `startMeter` hata durumunda `stream` durdurulmuyor ve `sourcesKey` değiştiğinde eski seviyeler temizlenmiyor.
  - **Önerilen Çözüm:** `useAudioTest` hook'unu izole bir `AudioTestMeters` alt bileşenine taşıyın, güncellemeleri ~15–20 fps'e (veya sadece yüzde değiştiğinde) kısıtlayın, `mic` ve `system` efektlerini ayırın ve hata durumunda track'leri kapatın.

- [ ] **2.15 `start` öncesi PCM çerçevesi gönderimi ve WebSocket backpressure eksikliği**
  - **Dosyalar:** `desktop/src/renderer/src/overlay/useInterview.ts:108-115, 137-146`, `desktop/src/renderer/src/practice/usePractice.ts:101-113`
  - **Sorun:** `startCapture()`, `{ type: 'start' }` gönderilmeden önce binary PCM çerçeveleri yollamaya başlıyor ve `socket.bufferedAmount` kontrol edilmiyor.
  - **Önerilen Çözüm:** `onChunk` gönderimini oturum başladıktan sonraya kapılayın (`canSendAudioRef`) ve `socket.bufferedAmount > 64 * 1024` ise ses çerçevelerini düşürün.

- [ ] **2.16 `usePractice` içinde takılı kalan `feedbackStatus` ve kontrolsüz `socket.send()`**
  - **Dosyalar:** `desktop/src/renderer/src/practice/usePractice.ts:73-76`, `desktop/src/renderer/src/practice/practiceReducer.ts:83-85, 93-96`
  - **Sorun:** Bağlantı koptuğunda (`connection: false`) veya genel `error` geldiğinde `feedbackStatus: 'loading'` sıfırlanmadığı için kullanıcı `"Geri bildirim hazırlanıyor…"` durumunda kilitli kalıyor. Ayrıca `usePractice.ts:75` `readyState === WebSocket.OPEN` kontrolü yapmadan `socket.send()` çağırıyor ve sıfır cevapla biten mülakatta otomatik geri bildirim istiyor.
  - **Önerilen Çözüm:** Kopma ve hata anında `loading` durumunu `'idle'` yapın; doğrudan `socket.send` yerine `send({ type: 'request_feedback' })` kullanın.

- [ ] **2.17 Bloklayıcı `window.confirm()` ile canlı ses ve WebSocket akışının donması**
  - **Dosyalar:** `desktop/src/renderer/src/overlay/Overlay.tsx:141-144` (ayrıca `ProfilesScreen.tsx:33, 80`, `InterviewersEditor.tsx:35, 71`, `PracticeScreen.tsx:52`)
  - **Sorun:** Canlı mülakatta `✕` düğmesine basıldığında senkron `window.confirm()` renderer iş parçacığını tamamen durdurup ses gönderimini ve altyazı akışını kesiyor.
  - **Önerilen Çözüm:** Bloklamayan uygulama içi onay bileşeni veya asenkron Electron `dialog.showMessageBox` IPC çağrısı kullanın.

---

## 3. Orta Öncelikli İyileştirmeler (Dayanıklılık, UX ve Mimari Temizlik)

### Backend

- [ ] **3.1 `CopilotSession.start()` paralel Deepgram bağlantısı ve temiz hata geri alması**
  - **Dosya:** `backend/app/copilot/session.py:105-135`
  - **Sorun:** `dual` modda `mic` ve `system` sırayla açılıyor (bağlantı gecikmesi 2 kat) ve `mic` hemen `_pump` başlatıyor; `system` başarısız olursa `self._profile`/`_partner`/`_role` kirli kalıyor; `interviewer` rolünde bile `self._feed`'e abone olunuyor.
  - **Önerilen Çözüm:** Kaynakları `asyncio.gather` ile paralel açın, başarı sonrası state'i kesinleştirip pompaları başlatın ve `self._role is None` değilse `self._feed`'e abone olmayın.

- [ ] **3.2 Ortak mülakatta `tag_utterance` + `auto_answer` yarışı ve önbelleksiz CV gönderimi**
  - **Dosyalar:** `backend/app/copilot/session.py:319-328, 418-434`, `backend/app/llm/service.py:128-156`, `backend/app/llm/tagging.py:75-97`
  - **Sorun:** Sistem sesinden gelen partner cümlesi etiketlenmeden (~0.5–1.5 sn) otomatik cevap (0.5 sn) tetiklenip partnerin cümlesine cevap üretebiliyor. Ayrıca her cümlede 3.000 karaktere kadar `me.cv` + `partner.cv` önbelleksiz `user` mesajında gidiyor.
  - **Önerilen Çözüm:** `self._partner` varken otomatik cevap öncesi bekleyen tag görevini kısa bir üst süreyle bekleyin; statik CV bağlamını `system` altında `cache_control: {"type": "ephemeral"}` ile gönderin.

- [ ] **3.3 Sınırsız geçmiş büyümesi ve `O(N²)` konuşma oluşturma**
  - **Dosyalar:** `backend/app/copilot/session.py:71, 321`, `backend/app/copilot/lines.py:135-139`, `backend/app/interviewers/prompts.py:239-252`
  - **Sorun:** `CopilotSession._history` sınırsız büyüyor ve `InterviewerRole` tüm geçmişi kesmeden Claude'a gönderiyor. `_conversation` ve `build_turn_messages` döngü içinde `[*turns[:-1], ...]` ile $O(N^2)$ kopyalama yapıyor.
  - **Önerilen Çözüm:** `InterviewerScript.messages` için makul bir pencere sınırı (ayrı `interviewer_turns` sayacıyla) ekleyin; yerel liste oluşturucularda `.append()` / `[-1] = ...` kullanın.

- [ ] **3.4 `PracticeSession._remaining_wait` süre hesabı ve spekülatif tur pipelining**
  - **Dosya:** `backend/app/practice/session.py:237-255`
  - **Sorun:** `_remaining_wait()`, `is_answer_complete()` çağrısının harcadığı süreyi düşmüyor; her turda `is_answer_complete` ile `stream_interviewer_turn` sıralı çalışarak +0.5–1.5 sn gecikme ekliyor.
  - **Önerilen Çözüm:** Çağrı süresini `loop.time()` ile ölçüp `max(0.0, target - elapsed)` döndürün; isteğe bağlı olarak `CopilotSession`'daki gibi LLM akışını spekülatif başlatıp TTS'i `DONE` onayı sonrası çalın.

- [ ] **3.5 `CopilotSession._open_ids` bayat ID kalması ve `receive_frames` sessiz `ValidationError`**
  - **Dosyalar:** `backend/app/copilot/session.py:281-310`, `backend/app/realtime/socket.py:46-59`, `backend/app/copilot/socket.py:28-32`, `backend/app/practice/socket.py:26-30`
  - **Sorun:** Ara transkript açıkken `feed.is_speaking` `True` olursa `_open_ids["mic"]` silinmiyor ve sonraki konuşma eski satırın üstüne yazılıyor. Ayrıca `_dispatch` içindeki `ValidationError` istemciye bildirilmeden yutuluyor (modeldeki Türkçe hata mesajları hiç görünmüyor) ve `receive_frames` `WebSocketDisconnect` yakalamıyor.
  - **Önerilen Çözüm:** `practice_role is None` durumunda `_open_ids` içinden ilgili kaynağı silin; `ValidationError` anında istemciye `{"type": "error", "message": ...}` gönderin.

- [ ] **3.6 LLM yanıt ayrıştırma ve `DeepgramTts` dayanıklılığı**
  - **Dosyalar:** `backend/app/llm/service.py:105-126, 158-167`, `backend/app/practice/feedback.py:14, 88-98, 120-128`, `backend/app/practice/session.py:390-393`, `backend/app/tts/deepgram.py:22-40`
  - **Sorun:**
    - `verdict.startswith("YES")` / `"DONE"` markdown sarılı yanıtlarda (`**YES**`) başarısız olur; `stop_reason == "refusal"` veya beklenmeyen yanıtlar loglanmıyor.
    - `parse_feedback` `rfind("}")` kullanıyor (metin sonunda `}` geçerse kırılır), `hire_decision` büyük/küçük harfe duyarlı, `answers` varsayılanı yok ve alttaki `ValidationError`/`JSONDecodeError` loglarda gizleniyor.
    - `DeepgramTts.synthesize()` 2.000 karakterlik API sınırını kontrol etmiyor, ayrı `connect`/`read` timeout'u yok ve bayat keep-alive `RemoteProtocolError` hatasında yeniden denemiyor.
  - **Önerilen Çözüm:** Kararları regex (`\b(YES|NO)\b` / `\b(DONE|WAIT)\b`) ile okuyun; `parse_feedback`'te `json.JSONDecoder().raw_decode` kullanıp `exc_info=True` loglayın; `DeepgramTts`'te 1.900 karakter bölme/kırpma, `httpx.Timeout(20.0, connect=5.0)` ve tek `RemoteProtocolError` retry ekleyin.

- [ ] **3.7 API anahtarları (`SecretStr`), girdi doğrulama tutarlılığı ve ters katman bağımlılığı**
  - **Dosyalar:** `backend/app/config.py:17-38`, `backend/app/profiles/models.py:9-29`, `backend/app/interviewers/models.py:25-52`, `backend/app/llm/service.py:21-22`
  - **Sorun:**
    - `deepgram_api_key` ve `anthropic_api_key` düz `str`; `Settings` model/URL/effort doğrulaması yapmıyor (geçersiz `.env` `create_app()` sırasında patlar).
    - `ProfileInput` `extra="forbid"` eksik; path `id` parametreleri `ge=1` kısıtına sahip değil.
    - Alt katman `app.llm.service`, üst katman `app.practice` modülünden doğrudan prompt import ediyor (ters/döngüsel bağımlılık).
  - **Önerilen Çözüm:** Anahtarları `SecretStr` yapın, `ProfileInput`'a `extra="forbid"` ve path ID'lerine `Path(ge=1)` ekleyin; prompt'ları `LlmService` metodlarına parametre olarak geçin.

- [ ] **3.8 Backend CRUD tekrarı, atomik olmayan `duplicate()`/`import_seed()` ve gözlemlenebilirlik**
  - **Dosyalar:** `backend/app/profiles/{repository,router}.py`, `backend/app/interviewers/{repository,router}.py`, `backend/app/settings/router.py`, `backend/app/api.py`, `backend/app/server.py:48`, `backend/app/main.py:77-87`
  - **Sorun:**
    - `profiles` ve `interviewers` repo/router dosyalarında ~150 satır birebir tekrar var ve `duplicate()` iki ayrı bağlantıda çalışıyor (TOCTOU).
    - `settings/router.py` `Depends(...)` yerine `request.app.state` kullanıyor; route dönüşleri `dict[str, Any]` (OpenAPI şemaları boş).
    - Log formatında zaman damgası (`%(asctime)s`) yok; `/api/health` veritabanı erişilebilirliğini (`SELECT 1`) kontrol etmiyor ve `/api/models` proxy hatasını boş liste ile gizliyor.
  - **Önerilen Çözüm:** `SqliteCrudRepository[TInput, TModel]` (`INSERT/UPDATE ... RETURNING *` ve tek transaction `duplicate()` ile), ortak `app/deps.py` ve jenerik `ApiResponse[T]` tanımlayın; loglara `%(asctime)s` ve `/api/health`'e `db_ok` ekleyin.

### Masaüstü

- [ ] **3.9 `pcm-worklet.js` stereo sağ kanal kaybı ve gereksiz kopyalama**
  - **Dosyalar:** `desktop/src/renderer/src/audio/pcm-worklet.js:13-28`, `desktop/src/renderer/src/audio/pcm.ts:4-9`
  - **Sorun:** Sadece `inputs[0]?.[0]` (sol kanal) alınıyor; stereo sistem sesi veya çift kanallı ses arayüzlerinde sağ kanal kaybolur. Ayrıca her 100 ms'de audio thread'de yeni `Int16Array`, main thread'de de tekrar 3201 baytlık `Uint8Array` tahsis/kopya yapılıyor.
  - **Önerilen Çözüm:** `inputs[0]` içindeki tüm kanalları ortalayarak mono'ya indirin; isteğe bağlı olarak `sourcePrefix`'i worklet'e `processorOptions` ile geçirip tek tamponda paketleyin.

- [ ] **3.10 Mikrofon listesi kenar durumları (`deviceId === ''`, hızlı `devicechange`, `OverconstrainedError`)**
  - **Dosyalar:** `desktop/src/renderer/src/audio/microphones.ts:9-26`, `desktop/src/renderer/src/audio/useMicrophones.ts:8-24`
  - **Sorun:** İzin verilmeden önce dönen boş `deviceId === ''` filtrelenmediği için varsayılan seçenekle `<option value="">` çakışıyor; ardışık `devicechange` olaylarında eski `enumerateDevices()` yenisini ezebiliyor; seçili cihaz çıkarılırsa `{ exact: micId }` `OverconstrainedError` fırlatıyor.
  - **Önerilen Çözüm:** `device.deviceId !== ''` filtresi ekleyin, `useMicrophones` içinde artan istek sayacı tutun ve `OverconstrainedError` durumunda varsayılan mikrofona düşüp kullanıcıyı bilgilendirin.

- [ ] **3.11 WebSocket backoff, optimistic update yarışı, focus HTTP trafiği ve `http.ts` timeout**
  - **Dosyalar:** `desktop/src/renderer/src/overlay/useInterview.ts:65-100`, `desktop/src/renderer/src/practice/usePractice.ts:52-94`, `desktop/src/renderer/src/overlay/useAnswerLevel.ts:22-54`, `desktop/src/renderer/src/settings/SettingsScreen.tsx:45-62`, `desktop/src/renderer/src/overlay/useBackendList.ts:12-27`, `desktop/src/renderer/src/api/http.ts:15-28`
  - **Sorun:**
    - İki WS hook'u ~40 satır tekrar ediyor, sabit 1.5 sn'de bir bağlanıyor ve `onopen`/`onmessage` içinde güncel socket/dispose kontrolü yapmıyor.
    - Hızlı ardışık ayar değişikliklerinde geç başarısız olan eski `PUT /api/settings`, yeni kaydedilen ayarı `setSettings(previous)` ile geri alıyor.
    - Overlay'e her odaklanmada 3 ayrı HTTP isteği gidiyor (canlı mülakat sırasında bile).
    - `http.ts` timeout içermiyor (takılan backend formları `isSaving` durumunda dondurur) ve `GET`/`DELETE` isteklerine de `Content-Type: application/json` ekleyip `init?.headers`'ı eziyor.
  - **Önerilen Çözüm:** Ortak `useWebSocket` (üstel backoff + bayat soket koruması) çıkarın; ayar mutasyonlarında son istek ID'sini takip edin; `isLive` iken focus yenilemelerini atlayın/kısın; `http.ts`'ye `AbortSignal.timeout(15_000)` ve doğru header birleştirme ekleyin.

- [ ] **3.12 `ProfilesScreen` ekstra alan gönderimi, büyük bileşenler, kod tekrarı ve CSS bölünmesi**
  - **Dosyalar:** `desktop/src/renderer/src/profiles/ProfilesScreen.tsx:135-141`, `desktop/src/renderer/src/overlay/Overlay.tsx`, `desktop/src/renderer/src/practice/PracticeRoom.tsx`, `desktop/src/renderer/src/practice/InterviewersEditor.tsx`, `desktop/src/renderer/src/styles.css`
  - **Sorun:**
    - `ProfilesScreen`, `PUT /api/profiles/:id` çağrısında `id`, `created_at`, `updated_at` alanlarını da gönderiyor (`InterviewersEditor` bunları `toInterviewerInput` ile temizliyor).
    - `Overlay.tsx` (326 satır) ve `styles.css` (967 satır) aşırı büyümüş; `.answer__error` gibi özelliğe özel sınıflar ilgisiz ekranlarda kullanılıyor; `.profiles__item` uzun isimlerde taşma korumasına sahip değil.
    - `toMessage()` 6 dosyada, `beforeunload` koruyucusu 2 dosyada tekrarlanıyor; `localStorage` çağrıları tutarsız biçimde `try/catch` ile korunuyor.
  - **Önerilen Çözüm:** `toProfileInput()` ekleyin; `Overlay.tsx`'i `OverlayHeader`/`OverlaySetupFooter` alt bileşenlerine ayırın; `toErrorMessage`, `readStorage`/`writeStorage`, `useBeforeUnloadGuard` yardımcılarını ortaklaştırın; `styles.css`'i `base.css` + ekran bazlı dosyalara bölüp `.profiles__item`'a metin kırpma ekleyin.

- [ ] **3.13 Erişilebilirlik ve klavye UX eksikleri**
  - **Dosyalar:** `desktop/src/renderer/src/overlay/answerShortcut.ts:3, 16-20, 41-48`, `desktop/src/renderer/src/overlay/AnswerLevelPicker.tsx:8-22`, `desktop/src/renderer/src/settings/SettingsScreen.tsx:16-29, 65`, `desktop/src/renderer/src/practice/PracticeRoom.tsx:68-70`, `desktop/src/renderer/src/overlay/AnswerPanel.tsx:135, 139`, `desktop/src/renderer/src/practice/PracticeScreen.tsx:81`
  - **Sorun:**
    - `Space` kısayolu odaklı `<button>`'ları (Otomatik cevap, Doğal konuşma, A+ vb.) ve `contentEditable` alanlarını ezerek cevap üretimi başlatıyor.
    - `role="radiogroup"` / `role="radio"` bileşenlerinde roving `tabIndex` ve `ArrowLeft`/`ArrowRight` desteği yok.
    - `PracticeRoom`, `Subtitles.tsx`'teki gibi `isNearBottom` kontrolü olmadan her satırda kullanıcıyı zorla en alta kaydırıyor.
    - Hata mesajlarında `role="alert"`, bağlantı durumunda `role="status"` eksik.
  - **Önerilen Çözüm:** `answerShortcut.ts`'de `BUTTON` ve `isContentEditable` hariç tutun; radyo gruplarını native `<input type="radio">` veya tam klavye desteğiyle güncelleyin; `PracticeRoom`'a `isNearBottom` kontrolü ve canlı bölgelere `role="alert"`/`"status"` ekleyin.

- [ ] **3.14 Main process yan kontrolleri (kısayol çakışması, `bootstrap().catch`, platform kontrolü, proxy)**
  - **Dosyalar:** `desktop/src/main/index.ts:39, 45-47, 52, 56, 62`, `desktop/src/main/proxy.ts:25-47`, `desktop/src/main/backend.ts:26, 40`
  - **Sorun:** `registerAnswerShortcut()` `false` döndürdüğünde kullanıcıya bildirilmiyor; `app.whenReady().then(bootstrap)` `.catch()` içermiyor; `openScreenSettings` `process.platform === 'darwin'` kontrolü yapmıyor; `proxy.ts` 20 sn'lik polling döngüsünü uygulama kapanırken iptal edemiyor ve 404/500 yanıtlarını bile "up" sayıyor; `.venv/bin/python` ve `app.getAppPath()` paketleme (.asar) için kırılgan.
  - **Önerilen Çözüm:** Kısayol çakışmasını arayüze bildirin, `bootstrap` için `.catch()` ve `openScreenSettings` için `darwin` kontrolü ekleyin, `startProxy` için `AbortSignal` + durum kodu doğrulaması uygulayın.

---

## 4. Küçük Hatalar ve Hızlı Kazanımlar (Quick Wins)

- [ ] **4.1 Sabit metin sızıntısı (`backend/app/copilot/lines.py:47`):** `OPENING_NOTE` içindeki `"introduce yourself and the park"` ifadesi park dışı görüşmelere sızıyor -> `"the workplace"` / `"the company"` yapılmalı.
- [ ] **4.2 Boşa giden tahminlerde `natural_speech` sayacı (`backend/app/copilot/session.py:398-403, 578`):** Sayaç soru onaylanmadan artıyor; `wait_for_confirmation()` `True` döndükten sonra artırılmalı.
- [ ] **4.3 `seed.py` kenar durumları (`backend/app/seed.py:26, 34-94, 116-123`):** `export_seed` olmayan DB yolunda boş dosya oluşturup çöküyor (`db_path.is_file()` kontrolü gerekli); kısmi ayar export'u `import_seed`'i zorunlu alan hatasıyla kırıyor; `version` alanı doğrulanmıyor; `import_seed` tek transaction değil ve JSON içindeki mükerrer isimleri iki kez ekliyor.
- [ ] **4.4 `interviewers/prompts.py` aşama hesabı ve XML kaçışı (`backend/app/interviewers/prompts.py:120-141, 191-207`):** `question_count` 3–4 iken bazı aşamalar atlanıyor, `<= 2` durumunda `ZeroDivisionError` oluşur; `_tagged()` ve `<director_note>` kullanıcı metnindeki kapanış XML etiketlerini kaçırmıyor (aynı şekilde `backend/app/llm/tagging.py:79` XML attribute kaçışı eksik).
- [ ] **4.5 Ölü `name_not_blank` validatörleri (`backend/app/profiles/models.py:18-23`, `backend/app/interviewers/models.py:39-44`):** `str_strip_whitespace=True` + `min_length=1` birlikte olduğu için özel Türkçe mesajlı `name_not_blank` hiç çalışmıyor (`min_length=1` kaldırılmalı veya ölü validatör silinmeli).
- [ ] **4.6 Bağlantı banner'ında yanlış `"Tamam"` düğmesi (`desktop/src/renderer/src/overlay/Overlay.tsx:147, 174-190`):** `!isBackendReady` iken eski `state.notice` varsa `"Backend'e bağlanılıyor…"` yazısının yanında çalışmayan `"Tamam"` / izin düğmesi görünüyor; yalnızca `isBackendReady && state.notice` aktifken gösterilmeli.
- [ ] **4.7 `CopilotSession.set_profile` eşlikçi çakışması (`backend/app/copilot/session.py:506-515`):** Yeni seçilen `profile_id` mevcut `self._partner.id` ile aynıysa kontrol edilmiyor.
- [ ] **4.8 `PracticeSession._finish` ve `stop()` yarışı (`backend/app/practice/session.py:355-359`):** `_shutdown()` sırasında eşzamanlı `stop()` gelirse istemciye `practice_stopped` sonrasında `practice_ended` gidebiliyor.
- [ ] **4.9 `FeedbackReport.tsx` React anahtarı (`desktop/src/renderer/src/practice/FeedbackReport.tsx:78-80`):** `PointList` içinde `key={item}` yerine `${index}-${item}` kullanılmalı (tekrarlı maddelerde anahtar çakışması).
- [ ] **4.10 Cümle bölücü kısaltmalar ve Deepgram `speech_final` (`backend/app/practice/sentences.py:6`, `backend/app/stt/deepgram.py:63-67`):** `U.S.`, `a.m.` gibi kısaltmalarda TTS erken bölünüyor; Deepgram'ın `speech_final` bayrağı atıldığı için ~300 ms ek bekleme oluşuyor.
- [ ] **4.11 Diğer küçük temizlikler:**
  - `backend/app/llm/service.py:38`: `_EFFORT_MODELS` regex'i (`opus-4-[5-8]|sonnet-4-6`) gelecek sürümler için kırılgan.
  - `backend/app/settings/repository.py:25-29`: Tek geçersiz ayar tüm geçerli ayarları sıfırlıyor ve `ValidationError` detayını loglamıyor.
  - `desktop/src/renderer/src/overlay/useInterview.ts:132-133`: Yerel ses hatasını sıfırlamak için sahte `server` `error` dispatch'i yerine `sessionReducer`'a açık `start_failed` aksiyonu eklenebilir.
  - `backend/app/copilot/session.py` + `lines.py`: `InterviewerRole` modundaki rol ters çevrimi (`ROLE_INTERVIEWER` = aday) ile `PracticeSession` / `AudioSources` ses pompası ve `GatedSender` akış iskeleti orta vadede ortaklaştırılabilir.

---

## Önerilen Uygulama Sırası

1. ~~**Tur 1 — Kararlılık (Öncelikli):** `1.1` – `1.6`~~ ✅ **Tamamlandı (2026-12-16).** Uygulanmayan alt maddeler ve gerekçeleri ilgili maddelerin "Durum" notlarında. Testler: backend 234 → 239, masaüstü 79 → 89; tümü geçiyor. Bekleyen manuel kontroller: açılış sırasında "Bitir" ile mikrofonun kapanması; deneme mülakatı + Copilot birlikteyken tur sonrası Copilot mikrofonunun tekrar duyması.
2. **Tur 2 — Gecikme ve Kaynak Güvenliği:** `2.1` – `2.8`, `2.10` – `2.15` (LLM timeout/retry, TTS concurrency sınırı, Deepgram keepalive, `AfplayPlayer`, FastAPI `lifespan` + shutdown, SQLite WAL + ayar önbelleği, `useAudioTest` ve `capture.ts`).
3. **Tur 3 — Güvenlik, UX ve Mimari Temizlik:** `2.9`, `2.16`, `2.17` ile `3.x` ve `4.x` maddeleri.
