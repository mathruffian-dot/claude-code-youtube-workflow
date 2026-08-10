# 腳本 API 參考手冊

`skills/youtube-video-workflow/scripts/` 底下 14 支腳本的逐支規格。

- **流程怎麼串**（先剪片再轉字幕、三個 STOP 關卡、資料夾命名）→ 看 `CLAUDE.md` 與 skill 的 `SKILL.md`
- **設定檔格式**（`config/` 底下四個檔）→ 看 `config/README.md`
- **環境安裝與 API Key** → 看 `SETUP.md`
- **本頁**只回答「這支腳本吃什麼、吐什麼、有哪些參數、會在哪裡咬人」

本頁所有參數表都逐一比對過原始碼，並跑過 `python <script> --help` 核對。若你改過腳本，請以程式碼為準並回來更新本頁。

文中的 `<video-id>` 是你自取的工作代號（例如 `demo-ep01`），只用來當中間檔資料夾名，不會出現在最終交付物裡。

---

## 總表

| 腳本 | 階段 | 網路呼叫 | 寫檔 | 執行時間量級 |
|---|---|---|---|---|
| `preflight.py` | 0 環境自檢 | 無 | 否（只印報告） | 秒（auto-editor 檢查最多等 20 秒） |
| `smart_cut.py` | 1 長片 · 剪輯 | 無 | 是（影片） | 分鐘 ～ 數十分鐘（VFR 來源會多一次全片重編） |
| `transcribe_groq.py` | 1 長片 · 字幕 | **有（唯一一支）** | 是（JSON） | 分鐘（受上傳頻寬與片長影響） |
| `resegment.py` | 1 長片 · 字幕 | 無 | 是（SRT） | 秒 ～ 分鐘（給 `--audio` 才會掃全片找靜音） |
| `apply_vocab.py` | 1 長片 · 字幕 | 無 | 是（SRT） | 亞秒 |
| `find_dubious_terms.py` | 1 長片 · 字幕（STOP 1 素材） | 無 | 是（Markdown） | 亞秒 |
| `finalize_subtitles.py` | 1 長片 · 字幕 | 無 | 是（SRT） | 亞秒 |
| `validate_srt.py` | 1 長片 · 字幕（⛔ 硬關卡） | 無 | **否**（純檢查） | 亞秒 |
| `srt_to_txt.py` | 1 長片 · 交付 | 無 | 是（純文字） | 亞秒 |
| `clip_cut.py` | 2 短片 | 無 | 是（影片＋SRT＋TXT） | 十秒 ～ 分鐘 |
| `add_end_card.py` | 2 短片 | 無 | 是（影片，另建暫存資料夾） | 十秒 ～ 分鐘（跑兩次 ffmpeg） |
| `burn_subtitles.py` | 2 短片 | 無 | 是（影片） | 十秒 ～ 分鐘 |
| `make_vertical.py` | 2 短片 | 無 | 是（影片） | 分鐘（`gblur` 是整條管線最重的 filter） |
| `test_cross_segment.py` | 維護 · 自我測試 | 無 | 只寫系統暫存 | 亞秒（24 個測試 < 0.1 秒） |

**唯一會把你的資料送出去的是 `transcribe_groq.py`**（音訊上傳到 Groq）。其餘 13 支全部在本機跑完。

長片鏈的固定順序（不可調換）：

```
smart_cut → transcribe_groq → resegment → apply_vocab
          → （Agent 逐段清字，不寫檔）
          → find_dubious_terms  🛑 STOP 1
          → finalize_subtitles → validate_srt ⛔ → srt_to_txt
```

短片鏈的固定順序（不可調換）：

```
clip_cut → add_end_card → burn_subtitles → make_vertical
```

---

## preflight.py

**一句話用途**：開工前檢查剪輯與字幕環境是否齊備，只印「有沒有」，絕不印出任何 API key 的內容。

**依賴**：Python 標準庫（`shutil` / `subprocess`）。會去呼叫外部的 `ffmpeg`、`ffprobe`、`python -m auto_editor`。

**輸入 → 輸出**：無輸入 → 主控台報告（不寫任何檔案）。

**CLI**

| 參數 | 必填 | 預設 | 說明 |
|---|---|---|---|
| （無） | — | — | 這支**沒有使用 argparse**，不吃任何參數 |

> ⚠️ 因為沒有 argparse，`python preflight.py --help` **不會印說明，而是直接跑一次檢查**。想看完整說明就看本節。

**內部關鍵行為**

- 檢查五項：Python ≥ 3.10、`ffmpeg` 在 PATH、`ffprobe` 在 PATH、`sys.executable -m auto_editor --version`（timeout 20 秒）、Groq API key 是否存在。
- auto-editor 用的是「**跑 preflight 的那一個 Python**」去 `-m auto_editor`，不是找 PATH 上的執行檔。只要 `--version` 有印出任何一行（stdout 或 stderr）就判定通過，**不看 exit code**。
- Groq key：先看環境變數 `GROQ_API_KEY`，再看家目錄的 `.groq_api_key`。只印「已由哪個來源提供」，**不印內容、不印片段**。⚠️ **這支不看 `.env`**（真正轉字幕的 `transcribe_groq.py` 會看），所以 key 只寫在 `.env` 時這裡仍會報一行 WARN，但轉字幕其實跑得起來。
- 退出碼：Python／ffmpeg／ffprobe／auto-editor 四項全過才回 0。**Groq key 缺席只算 WARN，不影響退出碼**（因為剪輯還是能跑）。

**踩坑**

- auto-editor 必須裝在跑 preflight 的那個 Python 環境。用 pipx 或系統層全域執行檔安裝時，這裡會誤報「找不到」，但 `smart_cut.py` 其實跑得起來（它會先找 PATH 上的 `auto-editor`）。
- 反過來說：`auto-editor` 執行檔**不在 PATH 也沒關係**，`smart_cut.py` 會 fallback 到 `python -m auto_editor`。這對「`pip install --user` 但 Scripts 目錄沒進 PATH」的 Windows 使用者很重要。
- `auto-editor --version` 在某些版本會回 **exit code 255，那是正常的**，不要誤判成安裝失敗。
- 這支**不檢查** ffmpeg 的 `drawtext`（libfreetype）／`subtitles`（libass）filter、中文字型、OpenAI key、`config/` 設定檔。要完整體檢請跑 repo 根目錄的 `scripts/check-env.py`。

---

## smart_cut.py

**一句話用途**：用 auto-editor 去掉音量低於門檻的靜音片段，把原始口播剪成「只剩人聲」的影片。

**依賴**：`ffmpeg`、`ffprobe`、`auto-editor`（CLI 或 `python -m auto_editor` 皆可）。Python 端只用標準庫。

**輸入 → 輸出**：`raw/<video-id>/原始.mp4` → `working/<video-id>/<video-id>.cut.mp4`

**CLI**

| 參數 | 必填 | 預設 | 說明 |
|---|---|---|---|
| `input` | ✅ 位置參數 | — | 輸入影片檔 |
| `--out` | ✅ | — | 輸出影片檔；上層資料夾會自動建立 |
| `--margin` | ✖ | `0.25sec,0.25sec` | 每段語音前後保留的長度，支援前後不對稱寫法（例 `"0sec,0.1sec"`） |
| `--threshold` | ✖ | `0.04` | 音量門檻，原字串餵給 auto-editor 的 `--edit audio:threshold=` |
| `--temp-dir` | ✖ | 系統暫存區 | 本機暫存根目錄 |

**調參方向**（統一用這一版，不要三套並存）

| 症狀 | 怎麼調 |
|---|---|
| 剪到字（句首句尾被吃掉） | `--threshold 0.02 --margin "0.5sec,0.5sec"` |
| 剪太鬆（停頓還留著） | `--threshold 0.05` → `0.06` |
| 要極俐落、開頭不留白 | `--threshold 0.06 --margin "0sec,0.1sec"` |

建議先從全片中段擷 45 秒樣本試剪，確認參數再剪全片。

**內部關鍵行為**

- `check_deps()`：`ffmpeg` 與 `ffprobe` 缺任一就 exit 1（`ffprobe` 是 VFR 偵測與時長統計要用的）。auto-editor 先找 PATH 上的 CLI，找不到才 fallback 成 `python -m auto_editor`。
- **VFR 偵測**：用 `Fraction` 精確比對 `avg_frame_rate` 與 `r_frame_rate`，**只要不相等就判為 VFR**，沒有容差。判為 VFR 就先轉 CFR 30fps（`-fps_mode cfr -r 30 -c:v libx264 -preset veryfast -crf 18 -c:a copy`）再交給 auto-editor。
  - 沒有容差是刻意的：實測過的案例裡，幀率約 29.99999 fps 的螢幕錄影若用 0.01 容差就會漏判，auto-editor 剪到數分鐘後開始輸出全黑畫面、只剩聲音。
- **全程在本機暫存區完成**（`tempfile.TemporaryDirectory(prefix="smart-cut-")`），成功後才 `shutil.copy2` 回 `--out`。這是為了避免雲端同步資料夾在長時間寫入時把輸出檔弄丟。
- 跑完印 `原長 HH:MM:SS → 新長 HH:MM:SS（剪掉 X.X%）`（超過一小時也會正確印成 `01:18:30`）。

**踩坑**

- **螢幕錄影幾乎必然被判成 VFR**，所以每次剪片都會多一次 libx264 全片重編碼，時間成本相當高。這是刻意的取捨（見上），不要為了省時間去加容差。
- `--temp-dir` **不要指到雲端同步資料夾**，否則「先寫本機再複製回來」這層保護就等於沒有。
- `--threshold` 是字串，直接拼進 auto-editor 的參數。寫錯格式不會在這支報錯，而是 auto-editor 自己噴錯。
- auto-editor 的 `--margin` 語法在不同大版本間有差異；`"0.25sec,0.25sec"` 這種寫法是對照近版驗證過的。升級 auto-editor 後若參數被拒，先跑 `auto-editor --help` 確認語法。

---

## transcribe_groq.py

**一句話用途**：把音訊或影片丟給 Groq 的 Whisper API，取回含 word-level 時間碼的 verbose JSON。

**依賴**：只用 Python 標準庫（`urllib` 手刻 multipart，**刻意不依賴 `requests` 或 `groq` 套件**）。檔案超過大小上限時才需要 `ffmpeg`。需要 **Groq API Key**。

**輸入 → 輸出**：`working/<video-id>/<video-id>.cut.mp4` → `working/<video-id>/_subtitles/raw.json`

**CLI**

| 參數 | 必填 | 預設 | 說明 |
|---|---|---|---|
| `audio` | ✅ 位置參數 | — | 音訊或影片檔；**mp4 可直接餵，不必先抽音訊** |
| `--out` | ✖ | 輸入檔換副檔名成 `.groq.json` | 輸出 JSON 路徑；上層資料夾會自動建立 |
| `--model` | ✖ | `whisper-large-v3-turbo` | Groq 模型名稱 |
| `--language` | ✖ | `zh` | ISO-639-1 語言代碼。**傳空字串 `""` 代表整個欄位不送**，讓 Groq 自動偵測 |
| `--prompt` | ✖ | 無（落到下一順位） | 提示詞，用來提高專有名詞辨識率 |
| `--prompt-file` | ✖ | 無（落到預設值） | 從文字檔讀提示詞，方便長期維護自己的專有名詞清單 |
| `--temp-dir` | ✖ | 系統暫存目錄 | 檔案超過 24 MB 需要壓縮時，暫存 mp3 要寫到哪裡。受限沙箱下系統暫存可能不可寫，這時指到專案內（例如 `working/<video-id>/_tmp`） |

提示詞優先序：`--prompt` > `--prompt-file` > 內建預設值「以下為繁體中文口語內容。」
`--prompt-file` 指到不存在／空的檔案時只印 `[WARN]` 並退回預設值，**不中斷流程**。

**API Key 尋找順序**（三段，先命中先用）：

```
1. 環境變數 GROQ_API_KEY
2. 目前工作目錄的 .env（KEY=VALUE 格式：GROQ_API_KEY=xxx）
3. 家目錄的 ~/.groq_api_key（純 key 檔）
4. 都沒有 → 印申請指引後 exit 1
```

兩個檔案的**格式不一樣**，這是最常見的搞混點：`.env` 是 `GROQ_API_KEY=xxx` 的 KEY=VALUE 格式；
`~/.groq_api_key` 則是**整個檔案就是那串 key**，不加等號、不加引號。

⚠️ 讀的是**目前工作目錄**的 `.env`，不是 repo 根目錄的。從別的資料夾下指令就會讀不到 —— 請一律在 repo 根目錄執行。

**內部關鍵行為**

- 送出的欄位：`response_format=verbose_json`、`timestamp_granularities[]` 同時要 `word` 與 `segment`。下一棒 `resegment.py` 吃的就是 `words`。
- **上限 24 MB**（Groq 官方上限 25 MB，這裡留 1 MB 緩衝）。超過就自動用 ffmpeg 壓成 16kHz mono 32kbps mp3 到系統暫存區（檔名 `ytwf-transcribe-<pid>.mp3`），壓完仍超標才 exit 1。暫存檔在 `finally` 清除，失敗也會清。暫存位置可用 `--temp-dir` 改寫，該目錄建不起來時會明確報錯並提示改用 `--temp-dir`。
- 上傳時檔名一律改寫成 `audio.<小寫副檔名>`，`Content-Type` 固定送 `audio/mpeg`（即使實際是 mp4）。
- HTTP timeout 600 秒。常見錯誤碼（401／403／413／429／400／5xx）都有中文的「該怎麼辦」提示。
- **API key 只出現在 HTTP 標頭裡**，任何 print 或錯誤訊息都不會帶出 key 內容。

**踩坑**

- 🔒 **隱私**：跑這支等於把**完整音訊上傳到第三方雲端服務**。素材涉及個資、未公開資料或敏感議題時，請先取得當事人同意，或改用本地 Whisper。
- **超過大小上限時 Groq 回的是 `502 Bad Gateway` 不是 `413`**（被前面的 Cloudflare 擋掉）。錯誤訊息看起來像「伺服器壞掉」，實際是檔案太大。腳本的錯誤提示已經替你翻譯過這一條。
- ⚠️ **受限沙箱下壓縮會失敗**：代理人只被允許寫專案目錄內時，系統暫存目錄不可寫，超過 24 MB 觸發壓縮就會停在建暫存目錄那一步。這時加 `--temp-dir "working/<video-id>/_tmp"`。
- 整個音訊檔會 `read_bytes()` 讀進記憶體再組 multipart，24 MB 的檔案峰值記憶體約 2 倍以上。
- `Content-Type` 寫死成 `audio/mpeg` 是**脆弱假設**（目前 Groq 接受）。若哪天 API 變嚴格，這裡會是第一個壞掉的地方。
- `--out` 的預設值用 `with_suffix()`，**只換最後一個副檔名**：`<video-id>.cut.mp4` → `<video-id>.cut.groq.json`。照工作流跑時請明確指定 `--out`。
- 若輸出 JSON 的 `words` 是 0 筆會印 `[WARN]`，代表 `resegment.py` 會退回用 segment 切段，字幕明顯變粗糙——通常是 `--model` 選到不支援 word timestamps 的模型。
- 改 `--language` 不是改一個參數就好：`resegment.py` 的斷句常數（每段秒數、字數上限、標點集、發語詞白名單）全都是為繁體中文口播調校的，換語言要一起重調。

---

## resegment.py

**一句話用途**：拿 Groq 的 word-level JSON 重新切段，產出「中文語感精準斷句」的 SRT。

**依賴**：Python 標準庫。給 `--audio` 時會呼叫 `ffmpeg`（`silencedetect`）。

**輸入 → 輸出**：`_subtitles/raw.json` → `_subtitles/raw.srt`

**CLI**

| 參數 | 必填 | 預設 | 說明 |
|---|---|---|---|
| `json_file` | ✅ 位置參數 | — | `transcribe_groq.py` 產出的 JSON（需含 `words`） |
| `--out` | ✅ | — | 輸出 SRT 路徑；上層資料夾會自動建立 |
| `--audio` | ✖ | 無 | 原始音訊檔，用於 `silencedetect` 修正留白 |
| `--silence-db` | ✖ | `-35` | 靜音閾值 dB（整數） |
| `--silence-dur` | ✖ | `0.25` | 最短靜音秒數 |
| `--max-duration` | ✖ | `3.0` | 單段最長秒數 |
| `--min-duration` | ✖ | `0.6` | 單段最短秒數，低於此值不主動切段 |
| `--max-chars` | ✖ | `15` | 單段字數硬上限（**全形記 1、半形記 0.5**） |
| `--soft-chars` | ✖ | `10` | 單段字數軟上限，到此值遇弱標點就切 |

> 後四個是斷句調校參數，**預設值是為繁體中文口播調校的**。換語言、或講話節奏差很多時要重調。

**內部關鍵行為**

- 以**所有 words** 為基準做單趟掃描（不按 segment 過濾，避免丟字）；`segment.end` 只當「偏好切點」提示。
- **切點優先序**（由上往下判斷，先命中先切）：
  1. 強標點 `。！？!?…` ＋ 已達最短秒數
  2. segment 邊界（`±0.25s` 內）＋ 已達最短秒數 ＋ 至少 4 字
  3. 軟上限 ＋ 弱標點 `，、；：,;:` ＋ 已達最短秒數
  4. 超過硬上限但剛好落在任一標點
  5. 硬超標（超過 `max-duration + 0.8` 或 `max-chars + 3`）→ 先往回 4 個詞找標點；再不行只在「安全邊界」切（標點結尾／下一個詞以空白開頭／CJK 與非 CJK 交界）；極端超標（`+2.5` 秒或 `+8` 字）才接受硬切
- **前瞻守衛 `punct_ahead()`**：規則 2 與 5 想在非標點處切時，若接下來 2 個詞內（總計不超過 4 字）就有標點收尾，寬限不切，等標點處漂亮收尾。避免「一句話的最後一個字被截到下一段開頭」。例外：帶標點的詞若是發語詞（`好，`／`嗯，`／`欸，`…）那是下一句的開頭，不算即將收尾。
- **孤兒殘尾救援 `rescue_orphan_tails()`**：最終防線。段首若是「≤2 字＋標點」的句尾殘字，而且前一段沒有以標點收尾，整批搬回前一段。
- 尾巴不足 3 字會併入前一段。
- 給 `--audio` 時用 `silencedetect` 把每段結尾縮到靜音起點、下一段起點推到靜音結束，讓字幕在真正靜音處留白。
- JSON 若沒有 `words` 但有 `segments`，會退回直接用 segments 當字幕（品質差很多）；兩者都沒有就 exit 1。
- 會比對輸入輸出總字數，不一致只印 `[WARN]`，**不中斷**。

**踩坑**

- `--audio` **必須是送去 Groq 轉錄的同一支檔案**，否則 silencedetect 抓到的靜音點會跟字幕時間軸整體對不上。
- **輸出時間碼不完全等於 Whisper 的原始 word timestamp**：寫檔前會做單調化（後段起點不早於前段終點）並把不足 0.3 秒的段拉長到 0.3 秒。這是為了避免播放器上字幕重疊閃爍。不影響下游（`validate_srt` 比的是 `vocab.srt` 與 `clean.srt`），但文件與交付說明別宣稱「100% 等於 Whisper 原值」。
- `detect_silence()` 是用 regex 解析 **ffmpeg 的 stderr 文字輸出**。ffmpeg 版本或建置改變輸出格式時會**靜默失效**——你只會看到「偵測到 0 段靜音」，不會有錯誤。
- `apply_silence_gaps()` 對每個 entry **只處理第一個命中的靜音就 break**。同一段內有多個停頓時，只有第一個會被拿來修正。
- 字數上限是「全形 1、半形 0.5」的加權值，不是字元數。中英夾雜的內容實際切出來會比 15 個字元長。

---

## apply_vocab.py

**一句話用途**：對 SRT 做機械式詞彙替換（修 Whisper 的固定誤聽），**支援跨段偵測**，段數／段號／時間碼一律不動。

**依賴**：Python 標準庫。

**輸入 → 輸出**：`_subtitles/raw.srt` → `_subtitles/vocab.srt`（＋ 讀 `config/vocab.json`）

**CLI**

| 參數 | 必填 | 預設 | 說明 |
|---|---|---|---|
| `src` | ✅ 位置參數 | — | 輸入 SRT |
| `--out` | ✅ | — | 輸出 SRT |
| `--vocab` | ✖ | 自動搜尋 | 詞彙表 JSON 路徑 |

**詞彙表尋找順序**

1. `--vocab <path>`
2. 環境變數 `YTWF_VOCAB`
3. 由**目前工作目錄**往上找 `config/vocab.json`
4. 由**本腳本所在位置**往上找 `config/vocab.json`
5. 都沒有 → 用空表（等於不替換），印一行 `[INFO]` 後**正常結束（exit 0）**

cwd 優先於腳本位置，是為了讓「skill 被複製到全域目錄、但工作目錄是另一個專案」時，專案端的設定勝出。

**設定檔格式**是 **array of pairs**（不是 object）：

```json
[
  ["Cloud Code", "Claude Code"],
  ["Cloud", "Claude"]
]
```

**內部關鍵行為**

- **跨段替換引擎**：Whisper 斷句後，一個詞可能被切在相鄰兩段的邊界（段 12 結尾「…我們打開 Cloud」＋ 段 13 開頭「Code 來示範」）。逐段 `text.replace` 永遠湊不齊。本腳本先把所有段落的文字「虛擬接合」成一條長字串（另存等長的 owner 陣列記錄每個字屬於哪一段），在長字串上替換，命中跨段詞時把替換結果**按各段原本貢獻的字數比例**分配回去。
- `_distribute()` 用比例 + 最大餘數法分配；只要新字串夠長，**保證每個來源段至少分到 1 個字**（`validate_srt` 不允許空段）。若某段真的被清空而原本有字，會退回原文。
- 只動文字行（第 3 行起），段號與時間碼那兩行原封不動；分隔符與非文字區塊也原樣保留。
- 讀入用 `utf-8-sig`（容忍 BOM），寫出用 `utf-8`（不帶 BOM）。CRLF 會被保留。

**退出碼**

| 情境 | 退出碼 |
|---|---|
| 正常完成（含「找不到設定檔 → 空表」） | 0 |
| 設定檔存在但 JSON 壞掉／格式錯 | **1**（且不產出檔案） |

「找不到」與「壞掉」刻意分開處理：沒設定檔是正常狀態，設定檔壞掉不該被靜默略過。

**踩坑**

- 🔴 **順序即優先序**。由上往下依序套用，所以**長詞必須排在短詞前面**。把 `["Cloud","Claude"]` 排到 `["Cloud Code","Claude Code"]` 前面，後者就永遠不會命中，還會產生連鎖誤判。
- 🔴 **單字的全域替換很危險**。像 `Cloud → Claude` 這種規則，會把你講「雲端 cloud」的段落一起改掉。這類規則只適合特定主題的頻道，而且一定要放在清單最後。
- **比例分配的代價**：新舊字數差很多時（例如 3 個字換成 5 個字），跨段的斷點會落在不自然的位置。這是為了保住段數與時間碼不變（讓 `validate_srt` 過）付的代價。這類詞建議改用 `finalize_subtitles.py` 的**段號規則**處理。
- ⚠️ **`--out` 的上層資料夾不會自動建立**。指到不存在的資料夾會直接噴 `FileNotFoundError` traceback（exit 1）。這是 14 支裡兩個例外之一（另一個是 `srt_to_txt.py`）。
- 輸入檔不存在時**沒有友善訊息**，直接 traceback exit 1。
- 接手別人的 repo 時要注意：`config/vocab.json` 不進版控，但如果對方誤傳了，裡面裝的是**他頻道的字典**，套在你的內容上會亂改。

---

## find_dubious_terms.py

**一句話用途**：把字幕裡含專有名詞／音譯疑慮的段落全部撈成一份 Markdown 對照表，交給**人**逐段確認——這是 🛑 STOP 1 的素材。

**依賴**：Python 標準庫。

**輸入 → 輸出**：`_subtitles/vocab.srt` → `_subtitles/dubious-terms.md`（＋ 讀 `config/dubious-terms.txt`）

**CLI**

| 參數 | 必填 | 預設 | 說明 |
|---|---|---|---|
| `src` | ✅ 位置參數 | — | 輸入 SRT |
| `--out` | ✅ | — | 輸出 Markdown 路徑；上層資料夾會自動建立 |
| `--terms` | ✖ | 自動搜尋 | 逗號分隔的詞表 |
| `--terms-file` | ✖ | 自動搜尋 | 詞表檔（一行一詞） |

**術語表尋找順序**（先命中者**完全取代**其餘來源，**不是累加**）

1. `--terms "a,b,c"`
2. `--terms-file <path>`
3. 環境變數 `YTWF_DUBIOUS_TERMS`（值先當路徑檢查，該檔不存在時才當逗號分隔詞表解析）
4. `<專案根>/config/dubious-terms.txt`（先找 cwd 的 `config/`，再往上找 4 層）
5. 都沒有 → 空表，印 `[INFO]` 並照常輸出一份 0 筆的報表，**絕不報錯**

詞表檔格式：一行一詞、`#` 開頭整行是註解、空行略過、前後空白自動去除、以 `utf-8-sig` 讀取（容忍 BOM）。

**內部關鍵行為**

- 比對方式：**忽略大小寫的字面比對，沒有詞界限制**。詞表放 `gem` 會連 `Gemini` 一起撈出來——這是刻意的，**寧可多撈不可漏撈**。
- 詞表為空時**直接跳過比對**，不建正則。（若硬建，空的 alternation 會變成零寬度匹配，把每一段都誤判成命中。）
- 輸出的 Markdown 會把命中的詞用 `**粗體**` 標起來；長詞先替換，避免被子字串重複影響。

**踩坑**

- 🔴 `--terms` 是「**完全取代**」不是「附加」。一旦給了這個參數，`--terms-file`、環境變數與 `config/dubious-terms.txt` **全部作廢**。這是最容易誤會的一點。
- ⚠️ **輸入檔不存在時只印 `[ERR]` 但退出碼仍是 0**，而且不會產生輸出檔。在腳本裡串接時，不要只靠退出碼判斷成功，要檢查輸出檔是否存在。
- 這一步的產物是給人看的，不是給 AI 自己猜的。Agent 自行決定人名／產品名怎麼改 = 字幕出錯而且沒有人會發現。

---

## finalize_subtitles.py

**一句話用途**：把「人工確認過的更正」套回字幕，產出最終 `clean.srt`；只動文字行，段數／段號／時間碼一律不變。

**依賴**：Python 標準庫。

**輸入 → 輸出**：`_subtitles/vocab.srt` → `_subtitles/clean.srt`（＋ 讀 `config/replacements.tsv`）

**CLI**

| 參數 | 必填 | 預設 | 說明 |
|---|---|---|---|
| `src` | ✅ 位置參數 | — | 輸入 SRT（通常是 `vocab.srt`） |
| `--out` | ✅ | — | 輸出 SRT；上層資料夾會自動建立 |
| `--replace` | ✖（可多次） | 空 | 替換規則 `'舊字->新字'` 或 `'390:舊字->新字'` |
| `--replacements-file` | ✖ | 自動搜尋 | 內建替換表 TSV 路徑 |

**🔴 兩種 `--replace` 規則行為不同，這是本腳本最容易踩的坑**

| | 全域規則 `"舊->新"` | 段號規則 `"390:舊->新"` |
|---|---|---|
| 作用範圍 | 整份字幕每一段 | 只有第 390 段 |
| 大小寫 | **忽略大小寫**（`re.IGNORECASE`） | **大小寫敏感**（`str.replace`） |
| 詞界 | **沒有詞界限制** | 沒有詞界限制 |
| 執行順序 | 後 | **先** |
| 跨段偵測 | ✅ 有 | ❌ 沒有 |

實例：`--replace "Gem->Gems"` 會把 `Gemini` 改成 `Gemsini`。**只要那個字有可能誤傷別處，一律改用段號規則。**

**內建替換表尋找順序**

1. `--replacements-file <path>`
2. 環境變數 `YTWF_REPLACEMENTS`（先當路徑檢查，該檔不存在時才當 `舊->新,舊2->新2` 規則字串解析）
3. `<專案根>/config/replacements.tsv`（先找 cwd 的 `config/`，再往上找 4 層）
4. 都沒有 → 空表，印一行 `[INFO]`，照常完成，**絕不報錯**

TSV 格式：每行 `舊字<TAB>新字`；`#` 開頭整行是註解；空行略過；缺 TAB 的行只印 `[WARN]` 跳過不中斷。內建表是**大小寫敏感的字面替換**（與全域 `--replace` 不同），所以大小寫變體要各寫一行。套用順序在全域規則之後。

**內部關鍵行為**

- 執行順序：段號規則（逐段）→ 全域規則（跨段引擎，regex op）→ 內建替換表（跨段引擎，literal op）。
- 跨段替換引擎與 `apply_vocab.py` 同款（虛擬接合 + 比例分配），額外支援 regex op；零寬度匹配會被跳過，避免無限迴圈。
- 函式庫呼叫端注意：`build_global_ops` / `apply_replacements` / `process_srt` 的 `builtin_replaces` 傳 `None` **一律視為空表，不會自動去讀設定檔**。讀設定檔是 `main()` 的責任，這樣呼叫端與測試的行為才可預期。

**踩坑**

- ⚠️ **輸入檔不存在時只印 `[ERR]` 但退出碼仍是 0**（與 `find_dubious_terms.py` 相同）。串接時要檢查輸出檔是否存在。
- ⚠️ 這支讀輸入 SRT 用的是 **`utf-8`（不是 `utf-8-sig`）**，是全 repo 的例外。輸入若帶 BOM，BOM 會原樣被寫進輸出；下游 `validate_srt.py` 讀取時用 `utf-8-sig` 會自動剝掉，所以實務上不會壞，但別依賴這個巧合。
- **段號規則沒有跨段引擎**。若那個要改的詞剛好被 Whisper 切在兩段邊界，段號規則抓不到——這時要改用全域規則，或拆成兩條段號規則分別收拾兩段。
- TSV 的分隔必須是**真正的 TAB 字元**。有些編輯器會把 TAB 自動轉成空白，那樣整行會被 `[WARN]` 跳過。
- 全域規則的 `re.escape` 只保證「舊字」被當字面看待；「新字」是直接當替換字串用，不會再跳脫。

---

## validate_srt.py

**一句話用途**：⛔ **整條字幕鏈唯一的 fail-hard 硬關卡**——比對清洗後的 SRT 與原始 SRT 的時間碼、段號、段數完全一致。

**依賴**：Python 標準庫。

**輸入 → 輸出**：`_subtitles/vocab.srt` ＋ `_subtitles/clean.srt` → 主控台報告（**不寫任何檔案**）＋ 退出碼

**CLI**

| 參數 | 必填 | 預設 | 說明 |
|---|---|---|---|
| `--raw` | ✅ | — | 清洗前的 SRT（工作流裡是 `vocab.srt`） |
| `--clean` | ✅ | — | 清洗後的 SRT（工作流裡是 `clean.srt`） |

> 這支的 argparse **沒有寫 help 文字**，`--help` 只會印出參數名稱。以本節為準。

**內部關鍵行為**

檢查三組共五項：

1. **段數一致**（`raw` vs `clean`）
2. 逐段比對：**段號字串相同**、**時間碼字串完全相同**、`clean` 的**文字不可為空**
3. `clean` 自身：時間碼格式合法、起始 ≤ 結束、與前一段不重疊（單調遞增）

通過時印段數與總時長，回 0；任一項失敗印 `[FAIL]` 與逐條差異，回 1。

**踩坑**

- 🔴 **段數不一致會提早 `return 1`**，不會繼續列出後面的問題。除錯時看不到全貌，要先把段數修對才看得到其他錯誤。
- **時間碼比對是「字串完全相等」**，不是數值比較。`00:00:01,500` 與 `00:00:01,5` 會被判成不同。
- 時間碼 regex 強制 `\d{2}:\d{2}:\d{2},\d{3}`。超過 99 小時、單位數小時、或用 `.` 當毫秒分隔（部分字幕工具的輸出）都會被判格式錯誤。
- `--raw` 與 `--clean` **接錯順序或接錯檔案，這道關卡就形同虛設**。工作流裡 `--raw` 必須是 `vocab.srt`、`--clean` 必須是 `clean.srt`。跳過 `apply_vocab.py` 直接精修會讓比對基準錯位。
- 這支回非 0 時的正確處置是：**中止交付、回報差異、不得硬出**。不要用「反正字幕看起來還行」繞過去。

---

## srt_to_txt.py

**一句話用途**：把清字後的 SRT 轉成可讀的純文字稿（給影片描述、社群貼文、封面素材用）。

**依賴**：Python 標準庫。

**輸入 → 輸出**：`_subtitles/clean.srt` → `<video-id>.txt`

**CLI**

| 參數 | 必填 | 預設 | 說明 |
|---|---|---|---|
| `src` | ✅ 位置參數 | — | 輸入 SRT |
| `--out` | ✅ | — | 輸出純文字路徑 |

> 這支的 argparse 也**沒有寫 help 文字**。以本節為準。

**內部關鍵行為**

- 移除段號與時間碼；同一句子的片段（沒以強標點結尾）自動串接。
- **只在強標點 `。！？!?…` 後換段**，段落之間空一行。
- 兩個 ASCII 字元相接時會補一個半形空白（避免英文黏在一起），中文之間直接相接不插空白。
- 跑完印段落數與不含空白的字數。

**踩坑**

- 🔴 **若清字階段沒有補標點，整份稿會變成一大段。** 這是這支最常見的「輸出看起來壞掉」的原因，問題其實出在上游。
- ⚠️ **`--out` 的上層資料夾不會自動建立**，指到不存在的資料夾會噴 `FileNotFoundError` traceback。這是 14 支裡兩個例外之一（另一個是 `apply_vocab.py`）。
- 解析時要求每個區塊**至少 3 行**（段號＋時間碼＋文字）。只有段號與時間碼、沒有文字行的區塊會被**直接略過**，不會報錯——所以輸出字數比預期少時，先回頭看 SRT 有沒有空文字段。

---

## clip_cut.py

**一句話用途**：從長片切出多個時間段、串成一支短片，並依新時間軸重編 SRT 與純文字稿。

**依賴**：`ffmpeg`、`ffprobe`。Python 端只用標準庫。

**輸入 → 輸出**：`<video-id>.cut.mp4` ＋ `<video-id>.srt` → `<out-dir>/<basename>.mp4` ＋ `.srt` ＋ `.txt`

**CLI**

| 參數 | 必填 | 預設 | 說明 |
|---|---|---|---|
| `--input-mp4` | ✅ | — | 來源長片 |
| `--input-srt` | ✅ | — | 來源字幕（會被重編） |
| `--segments` | ✅ | — | 時間段，格式 `起-迄,起-迄`，例 `00:00:05.000-00:00:10.500,00:01:23-00:01:38` |
| `--out-dir` | ✅ | — | 輸出資料夾；會自動建立 |
| `--basename` | ✖ | `short` | 輸出檔名前綴（產出 `<basename>.mp4/.srt/.txt`） |
| `--audio-fade` | ✖ | `0.0`（關閉） | 每段切點的音訊淡入淡出秒數 |
| `--max-duration` | ✖ | `120.0` | 短片最長秒數（超過**只警告、不阻擋**） |

時間格式支援 `HH:MM:SS`、`HH:MM:SS.mmm`、`HH:MM:SS,mmm`、`MM:SS`、`SS`。

**內部關鍵行為**

- `parse_segments()` 會 `sys.exit(1)` 的四種情況：段格式缺 `-`、結束 ≤ 開始、段之間重疊、任一段超出影片總長 + 0.5 秒。
- 影片走 `filter_complex` 的 `trim` + `concat` **重新編碼**（libx264 preset medium crf 20 / aac 192k / `+faststart`）。
- `--audio-fade > 0` 時在每段音訊頭尾各做一次淡入淡出，避免切點落在波形非零處造成「喀」的爆音。淡入淡出長度會自動夾限在該段長度的一半以內；傳負值直接報錯退出。
- SRT 重編：與各段有交集的字幕保留、截到段邊界、依累計時間軸位移、段號從 1 重新編。
- `--basename` 為空或含 `/` `\` 會被擋下。

**為什麼一律重新編碼、不能 `-c copy`**

切點幾乎不會剛好落在 keyframe（I-frame）上。用 `-c copy` 串流複製時，ffmpeg 只能從切點前的 keyframe 開始，該段開頭會出現黑畫面或殘影，各段時間戳也接不起來、音訊常常不同步。所以固定用一次編碼時間換乾淨的切點。

**踩坑**

- 🔴 **段落會自動依起始時間排序** → **做不到非線性重組**。想把後段內容拉到最前面當 Hook，這支辦不到，必須先分別切成兩支再用其他方式串接。這是設計不是 bug。
- 🔴 `--max-duration` **只警告不阻擋**。超過上限仍會照剪，長度把關要靠人工檢查清單。
- 🔴 同一個 `--out-dir` 跑第二次會**直接覆蓋**前一次的輸出。做 A／B／C 三候選時，請給不同的 `--out-dir` 或不同的 `--basename`。
- ⚠️ 讀 SRT 用的是 **`utf-8`（不是 `utf-8-sig`）**。輸入字幕若帶 BOM，第一段的段號會變成 `﻿1`、`int()` 解析失敗，**那一段會被靜默跳過**。字幕從本工作流一路產下來不會有 BOM；用 Windows 編輯器另存過的要注意。
- ⚠️ 影片濾鏡固定 `-map [a]`，**來源沒有音軌就會 ffmpeg 失敗**。
- 短片切片一律**對齊字幕段落邊界**，不要切到一句話中間——這是文件規範，程式不會替你檢查。

---

## add_end_card.py

**一句話用途**：在短片結尾接上一張純程式生成的結尾字卡（預設文案「完整影片請見說明欄」）。

**依賴**：`ffmpeg`（**必須含 `drawtext` filter**，即編譯時帶 `--enable-libfreetype`）、`ffprobe`。需要一個**中文字型檔**。

**輸入 → 輸出**：`<basename>.mp4` → `<basename>_with_card.mp4`（另在輸入影片旁建暫存資料夾 `end-card-tmp/`，跑完自動刪）

**CLI**

| 參數 | 必填 | 預設 | 說明 |
|---|---|---|---|
| `--input-mp4` | ✅ | — | 輸入短片（會被接上字卡） |
| `--output-mp4` | ✅ | — | 輸出影片路徑；上層資料夾會自動建立 |
| `--duration` | ✖ | `3.0` | 字卡停留秒數（≤ 0 直接報錯退出） |
| `--text` | ✖ | 見下 | 字卡文案 |
| `--font` | ✖ | 自動尋找 | 字型「**檔案路徑**」（不是字型名稱） |
| `--font-size` | ✖ | `0` | 字級（px）；**0 ＝ 依影片高度自動換算**（約 `height/15`，1080p 約 72） |
| `--bg-color` | ✖ | `0x000000` | 字卡底色，支援 `0xRRGGBB`／`#RRGGBB`／ffmpeg 色名 |
| `--text-color` | ✖ | `0xFFFFFF` | 文字顏色 |
| `--border-color` | ✖ | `0x000000` | 文字描邊顏色 |
| `--border-width` | ✖ | `0` | 文字描邊寬度，0 ＝ 不描邊 |

文案優先序：`--text` > `config/channel.json` 的 `END_CARD_TEXT` > 內建預設「完整影片請見說明欄」。

**字型解析順序**（先找到先用）

1. `--font` 指定的路徑（**指定了但檔案不存在會直接 exit 1**，不會偷偷換別的）
2. 環境變數 `YTWF_FONT`（相容別名：`END_CARD_FONT`）
3. `config/channel.json` 的 `FONT_PATH`（讀不到就靜默略過）
4. 各平台內建 fallback 清單（Windows 微軟正黑體／雅黑／黑體／細明體；macOS PingFang／STHeiti／Hiragino／Arial Unicode；Linux 多條 Noto CJK 與文泉驛路徑）
5. 全部落空 → **明確報錯 exit 1 並印出已嘗試的路徑**，不靜默生出豆腐字

**內部關鍵行為**

- **畫布解析度／fps／pix_fmt／音訊取樣率／聲道數全部從輸入影片讀**，不寫死 1920×1080。1440p 螢幕錄影或已轉 9:16 的來源都能正確 concat。
- pix_fmt 有安全清單，不在清單內就退回 `yuv420p`；fps 讀到 `0/0` 之類異常值會退回 30。
- 執行前會跑 `ffmpeg -filters` 檢查 `drawtext` 是否存在，缺就報錯並給三平台安裝指令；連 ffmpeg 都叫不動時只 `[WARN]` 不阻擋。
- concat 前對兩軌加 `setsar=1`（concat filter 要求解析度與 SAR 都一致）。
- 來源**沒有音軌時自動走 `a=0` 分支**，輸出也不含音軌。
- 顏色、路徑、文字都有跳脫處理（`:`、`%`、`'`、反斜線），冒號與百分比的文案不會炸掉 filter。

**踩坑**

- 🔴 **字卡必須在燒字幕之前加**。順序反過來，字卡上會被燒上一行字幕。
- ⚠️ 許多精簡版／static build 的 ffmpeg **沒有 `drawtext`**（缺 libfreetype），會報 `No such filter: drawtext`。`preflight.py` 不檢查這一項，repo 根的 `scripts/check-env.py` 才檢查。
- ⚠️ 暫存字卡寫在 **`--input-mp4` 所在的資料夾**底下（`end-card-tmp/`），不是系統暫存區。若工作目錄在雲端同步資料夾內，會多一次同步進出。正常結束會自動刪掉；被 Ctrl+C 中斷時會殘留。
- `--font` 要的是**字型檔案路徑**；`burn_subtitles.py` 的 `--font-name` 要的是**字型名稱**。兩者不能混用，這是最常搞混的一對參數。

---

## burn_subtitles.py

**一句話用途**：用 ffmpeg 把 SRT 燒進影片（硬字幕）。

**依賴**：`ffmpeg`（**必須含 `subtitles` filter**，即編譯時帶 `--enable-libass`）。需要系統裡有**中文字型**。

**輸入 → 輸出**：`<basename>_with_card.mp4` ＋ `<basename>.srt` → `<basename>_subtitled.mp4`

**CLI**

| 參數 | 必填 | 預設 | 說明 |
|---|---|---|---|
| `input_mp4` | ✅ 位置參數 1 | — | 輸入影片 |
| `srt` | ✅ 位置參數 2 | — | SRT 字幕檔 |
| `output_mp4` | ✅ 位置參數 3 | — | 輸出影片；上層資料夾會自動建立 |
| `--font-name` | ✖ | 依平台自動選 | 字幕字型「**名稱**」（不是檔名）。傳空字串 `""` 可停用，改由 ffmpeg 自行決定 |
| `--font-size` | ✖ | `0` | 字級（ASS 座標單位）；**0 ＝ 不指定、沿用 ffmpeg 預設** |
| `--fonts-dir` | ✖ | 無 | 額外字型資料夾（字型沒安裝到系統時用） |
| `--force-style` | ✖ | 無 | 附加的 libass `force_style` 設定，逗號分隔 |
| `--crf` | ✖ | `20` | libx264 品質參數 |

各平台的 `--font-name` 預設值：Windows `Microsoft JhengHei`、macOS `PingFang TC`、Linux `Noto Sans CJK TC`。

**內部關鍵行為**

- 音訊 `-c:a copy`（不重編），只重編視訊。
- 執行前檢查 `subtitles` filter 是否存在，缺就報錯並提示「在修好之前請改交付外掛 SRT」。
- **會 `os.chdir()` 切到 SRT 所在目錄再跑 ffmpeg**（規避 Windows 路徑跳脫問題），並以 `try/finally` 保證工作目錄一定還原，即使 ffmpeg 拋例外也一樣。
- `--force-style` 串接在 `--font-name`／`--font-size` 之後，**同名項目以使用者的 `--force-style` 為準**。
- `--font-size` 的單位是 ASS 座標單位：ffmpeg 由 SRT 轉 ASS 時預設畫布是 384×288，再等比縮放到影片實際解析度。所以「20」看起來會比你想像的大。短片建議 20–24。預設 0 是刻意的——不寫入這一項，視覺才會與既有成品一致。

**踩坑**

- 🔴🔴 **豆腐字降級規則（本腳本最容易出事的地方）**：燒完**必須實際打開輸出影片看一眼**。若字幕顯示成豆腐字（□□□）或整排空白，代表系統找不到指定的字型——而 **ffmpeg 在這種情況下仍然會回傳 exit code 0**，不會有任何錯誤訊息。此時正確處置是**改為交付外掛 SRT 字幕檔**，並在交班紀錄註明「字型不可用、未燒錄」，**絕不可宣稱已完成燒錄**。
- `--font-name` 要填「系統裡實際存在的字型名稱」，不是字型檔名（是 `Microsoft JhengHei` 不是 `msjh.ttc`）。查名稱：Windows「設定 → 個人化 → 字型」；macOS「字體簿」；Linux `fc-list :lang=zh`。
- 想用不在系統字型庫的字型：把字型檔放進一個資料夾，用 `--fonts-dir` 指到它，再用 `--font-name` 填該字型的**內部名稱**。
- 因為會動到行程層級的 cwd，**不可在多執行緒環境中呼叫 `burn()`**。
- 位置參數順序是 `輸入影片 → 字幕 → 輸出影片`，三個都沒有旗標，接錯順序不會有語法錯誤、只會產生錯誤的結果。

---

## make_vertical.py

**一句話用途**：把 16:9 短片轉成 9:16 直式（Shorts 用），用模糊背景填滿上下，內容完全不裁切。

**依賴**：`ffmpeg`、`ffprobe`。

**輸入 → 輸出**：`<basename>_subtitled.mp4` → `<basename>_vertical.mp4`

**CLI**

| 參數 | 必填 | 預設 | 說明 |
|---|---|---|---|
| `input` | ✅ 位置參數 | — | 輸入 mp4（**建議用已燒字幕版**） |
| `--out` | ✅ | — | 輸出 mp4；上層資料夾會自動建立 |
| `--crf` | ✖ | `20` | x264 品質（數字愈小畫質愈好） |
| `--audio-bitrate` | ✖ | `192k` | 音訊位元率（與管線前段的 `clip_cut`／`add_end_card` 一致） |
| `--width` | ✖ | `1080` | 輸出寬度 |
| `--height` | ✖ | `1920` | 輸出高度 |
| `-v` / `--verbose` | ✖ | 關 | 印出完整 ffmpeg 指令與完整 stderr（除錯用） |

**內部關鍵行為**

- filter 做法：同一畫面複製兩路，一路放大裁滿目標尺寸再高斯模糊（`gblur=sigma=25`）當背景，一路等比縮到目標寬度置中當前景，最後 `overlay` 置中並 `setsar=1`。
- **內容完整保留**（螢幕示範不能裁掉 UI），上下由模糊背景補滿。
- 音訊用 `-map 0:a?`，**沒有音軌也能跑**（輸出就沒有音軌）。
- 寬高必須是**正整數且為偶數**（H.264 限制），不合直接報錯退出。
- 轉檔後用 ffprobe 讀出實際寬高並轉成整數比對（不是字串比對），對不上就 exit 1。
- 失敗時預設印 ffmpeg stderr 的**最後 2000 字元**，超長會多提示一行「完整訊息請加 `-v` 重跑」。

**踩坑**

- 🔴 **輸入必須用「已燒字幕版」**。這樣字幕會跟著前景一起等比縮放，不用重燒；直式版因此也自帶結尾字卡，不需另做直式字卡。用未燒字幕的版本當輸入，直式版就沒有字幕。
- `gblur` 是整條管線最重的 filter，這一步通常比前面三支都慢。
- 改 `--width`／`--height` 只改輸出尺寸，模糊背景的 filter 本體不變，所以任何直式比例都能用（例如 `--width 720 --height 1280`）。

---

## test_cross_segment.py

**一句話用途**：跨段詞彙替換引擎的單元測試——確認替換後段數、段號、時間碼都沒被動到（也就是 `validate_srt` 還能過）。

**依賴**：Python 標準庫（`unittest`）。會從**同目錄**動態載入 `apply_vocab.py`、`validate_srt.py`、`finalize_subtitles.py`。

**輸入 → 輸出**：無輸入 → 主控台測試結果（測試用的 SRT 寫在系統暫存目錄，跑完自動清掉）

**CLI**

| 參數 | 必填 | 預設 | 說明 |
|---|---|---|---|
| （無自訂參數） | — | — | `python test_cross_segment.py` 直接跑；也吃 `unittest` 的標準參數 |

```bash
python test_cross_segment.py                       # 24 個測試，verbosity=2
python -m unittest test_cross_segment              # 等價
python -m unittest test_cross_segment.TestFinalize # 只跑其中一組
```

**內部關鍵行為**

- 五組測試共 **24 個**：`TestDistribute`（比例分配器 4）、`TestApplyVocabEngine`（跨段引擎 5）、`TestApplyVocabFile`（整份 SRT 結構保存 3）、`TestFinalize`（兩種規則的行為契約 9）、`TestReplacementsTsvParsing`（TSV 解析容錯 3）。
- **不依賴任何設定檔**：所有替換規則都在測試裡直接傳入，所以不論使用者有沒有建立自己的 `config/vocab.json`、`config/replacements.tsv`，結果都一樣。
- 受測模組**找不到時整組 `skipUnless` 跳過**，不會在 import 階段就 `ImportError` 炸掉 CI。
- 把幾個已知陷阱釘成了測試：內建表大小寫敏感、全域規則 `IGNORECASE`、全域規則無詞界（`Abc->Abcx` 會把 `Abcdef` 變 `Abcxdef`）、段號規則大小寫敏感、空表是 no-op。

**踩坑**

- ⚠️ `TestApplyVocabFile` 呼叫 `apply_vocab.process_srt(src, dst)` 時**沒有傳 `pairs`**，所以那三個測試**會實際去讀你的 `config/vocab.json`**。斷言只檢查結構（段數／段號／時間碼），所以詞表內容不影響結果——但**詞表格式壞掉會讓這組測試以例外失敗**。可以把它當成 vocab.json 的煙霧測試。
- 跑完會在 `scripts/` 底下留下 `__pycache__/`（動態載入產生的）。已在 `.gitignore` 內，不必手動清。

---

## 共同慣例

### 編碼

- **SRT 讀入一律用 `utf-8-sig`**（容忍 BOM）、**寫出一律用 `utf-8`（不帶 BOM）**。使用者用 Windows 編輯器另存成「UTF-8 with BOM」再回流也不會壞。
- **兩個例外**（歷史遺留，行為已知）：
  - `finalize_subtitles.py` 讀輸入用 `utf-8`，BOM 會被原樣帶到輸出（下游 `validate_srt.py` 讀時會自動剝掉，所以不會壞）。
  - `clip_cut.py` 讀 SRT 用 `utf-8`，**輸入帶 BOM 時第一段會被靜默跳過**。
- 設定檔（`vocab.json` / `dubious-terms.txt` / `replacements.tsv`）一律用 `utf-8-sig` 讀。

### 執行方式

- 所有腳本都是 **`python <script.py>` 直接跑，不是 `python -m <module>`**。腳本之間沒有 import 依賴（唯一例外是 `test_cross_segment.py` 動態載入同目錄的三支）。
- 路徑一律用**正斜線 `/`**，在 Windows 與 macOS／Linux 都能用。反斜線在 bash 會被當跳脫字元。
- 多行指令的續行符號在 bash 是 `\`、在 PowerShell 是反引號。**跨 shell 直接複製會壞**，不確定時寫成單行最保險。

### 退出碼

- 慣例是 **0 成功 / 1 失敗**。
- ⛔ **`validate_srt.py` 是唯一的 fail-hard 關卡**。它回非 0 就中止交付、回報差異、不得硬出。其餘腳本的退出碼是給你判斷用的，不構成流程關卡。
- ⚠️ **有幾個「exit 0 但其實沒做事」的情境要自己防**：

| 腳本 | 情境 | 行為 |
|---|---|---|
| `find_dubious_terms.py` | 輸入 SRT 不存在 | 印 `[ERR]`，**exit 0**，不產出檔案 |
| `finalize_subtitles.py` | 輸入 SRT 不存在 | 印 `[ERR]`，**exit 0**，不產出檔案 |
| `apply_vocab.py` | 找不到 `config/vocab.json` | 印 `[INFO]`，**exit 0**，內容原樣複製一份 |
| `find_dubious_terms.py` | 找不到術語表 | 印 `[INFO]`，**exit 0**，輸出 0 筆報表 |
| `finalize_subtitles.py` | 找不到內建替換表 | 印 `[INFO]`，**exit 0**，只套用 `--replace` |
| `burn_subtitles.py` | 字型不存在（豆腐字） | **ffmpeg 回 0**，影片有產出但字幕不可讀 |

  串接腳本時請**檢查輸出檔是否存在**，不要只靠退出碼。

- **設定檔一律「讀不到就靜默降級」**：找不到就當空表照常跑完（exit 0）。唯一的例外是 `apply_vocab.py` —— 設定檔**存在但 JSON 壞掉**會 exit 1 並且不產出檔案（設定壞掉不該被靜默略過）。

### `--out` 的上層資料夾

多數腳本會自動 `mkdir(parents=True)`，**兩個例外**指到不存在的資料夾會直接噴 `FileNotFoundError`：

| 會自動建立 | 不會自動建立 |
|---|---|
| `smart_cut.py` `transcribe_groq.py` `resegment.py` `find_dubious_terms.py` `finalize_subtitles.py` `clip_cut.py` `add_end_card.py` `burn_subtitles.py` `make_vertical.py` | **`apply_vocab.py`**、**`srt_to_txt.py`** |

### 環境變數總表

| 變數 | 用於 | 內容 |
|---|---|---|
| `GROQ_API_KEY` | `transcribe_groq.py` | Groq API key（優先序最高：環境變數 → 目前工作目錄的 `.env` → 家目錄的 `~/.groq_api_key`） |
| `YTWF_VOCAB` | `apply_vocab.py` | 詞彙表 JSON 的**路徑** |
| `YTWF_DUBIOUS_TERMS` | `find_dubious_terms.py` | 詞表檔**路徑**，或逗號分隔的詞表 |
| `YTWF_REPLACEMENTS` | `finalize_subtitles.py` | 替換表 TSV **路徑**，或 `舊->新,舊2->新2` 規則字串 |
| `YTWF_FONT`（別名 `END_CARD_FONT`） | `add_end_card.py` | 中文字型**檔案路徑** |

`YTWF_*` 三個設定變數都是「先當路徑檢查，該檔不存在時才當內容解析」（`YTWF_VOCAB` 只吃路徑）。

### Windows 中文編碼注意事項

- 主控台是 cp950 時，印繁體中文可能丟 `UnicodeEncodeError`。`add_end_card.py` 與 `burn_subtitles.py` 已內建把 stdout／stderr 轉成 UTF-8 的保護；其餘腳本若在你的環境印字出錯，跑之前先設：

  ```powershell
  # PowerShell
  $env:PYTHONUTF8 = '1'
  $env:PYTHONIOENCODING = 'utf-8'
  ```

  ```bash
  # bash / zsh
  export PYTHONUTF8=1
  export PYTHONIOENCODING=utf-8
  ```

- **PowerShell 沒有 `VAR=x cmd` 這種行內環境變數前綴語法**，要拆成兩句（如上）。
- **含中括號的資料夾名是 PowerShell 的陷阱**：`[` `]` 會被當萬用字元。凡是 `Copy-Item`／`Move-Item`／`Remove-Item`／`Test-Path` 碰到這種路徑，**必須用 `-LiteralPath`**，否則會**靜默找不到檔案**。bash 沒有這個問題，但含空白的路徑仍要用雙引號包起來。
- **檔名清洗以 Windows 為最嚴格基準**：`？！：／＼?!:/\<>|"*` 這些字元要去除或換成全形等價字元，而且**不可以用空白或句點結尾**（否則 Windows 會出現無法刪除的資料夾）。
- 含中文的路徑建議用 PowerShell 執行，不要用 Git Bash。
