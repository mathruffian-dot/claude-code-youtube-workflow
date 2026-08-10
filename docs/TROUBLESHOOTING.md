# 踩坑總表

**跑不動的時候先看這裡。** 這份文件依「你實際看到的症狀」編排，不是依步驟順序 —— 直接用瀏覽器的 Ctrl+F 搜尋你看到的錯誤訊息片段最快。

每一條的格式都是：**症狀** → **原因** → **解法**。

---

## 先做這件事：兩分鐘分診

八成的問題，這兩支腳本會直接告訴你答案：

```bash
python scripts/check-env.py       # 環境、ffmpeg 進階功能、API key、字型、config
python scripts/quick_validate.py  # 腳本語法、SKILL.md 引用、個資殘留
```

`check-env.py` 的輸出規則：

| 標記 | 意思 | 影響 exit code？ |
|---|---|---|
| `[OK]` | 沒問題 | — |
| `[INFO]` | 純提示（例如「你還沒建 config/vocab.json」） | 否 |
| `[WARN]` | 少了它某些步驟會停，但不擋你跑其他步驟（例如缺 API key） | **否** |
| `[ERR]` | 一定跑不動（Python 太舊、缺 ffmpeg、缺 auto-editor） | **是，exit 1** |

未通過的項目下面會直接跟一行 `-> 怎麼修`。

---

## 目錄

- [A. 環境裝不起來](#a-環境裝不起來)
- [B. API key 相關](#b-api-key-相關)
- [C. 剪片階段](#c-剪片階段)
- [D. 字幕階段](#d-字幕階段)
- [E. 短片階段](#e-短片階段)
- [F. 封面階段](#f-封面階段)
- [G. Windows / macOS / Linux 各自的坑](#g-windows--macos--linux-各自的坑)
- [H. 「明明照做卻跑不動」的隱性落差](#h-明明照做卻跑不動的隱性落差)

---

## A. 環境裝不起來

### A-1 `[ERR] 需要 Python 3.10 以上`

**原因**：部分腳本用了 `X | None` 這種 3.10 才有的型別語法。3.9 會在 import 階段就 `TypeError`。

**解法**：升級 Python。已經裝了新版但還是報錯，代表你跑的是舊的那個直譯器：

```bash
python --version          # 看你實際跑的是哪一版
python3 --version         # macOS/Linux 常常這支才是新的
```

Windows 上如果同時有多版，用 `py -3.12 scripts/check-env.py` 明確指定。

---

### A-2 `[ERR] 找不到 ffmpeg。請先安裝 ffmpeg 並加入 PATH。`

**原因**：ffmpeg 沒裝，或裝了但不在 PATH。

**解法**：

```powershell
# Windows
winget install Gyan.FFmpeg
```
```bash
# macOS
brew install ffmpeg
# Ubuntu / Debian
sudo apt install ffmpeg
```

裝完**開一個新的終端機視窗**再試（PATH 變更不會套用到已開啟的視窗）。驗證：`ffmpeg -version`。

---

### A-3 `[ERR] 找不到 ffprobe（通常與 ffmpeg 同包）`

**原因**：你裝的是精簡版 ffmpeg，或用了某些只打包 `ffmpeg` 執行檔的 conda / static build。`smart_cut.py`、`clip_cut.py`、`add_end_card.py` 都要靠 `ffprobe` 讀影片規格。

**解法**：改裝完整版（上面那些指令都含 ffprobe）。**特別注意**：舊版的 `smart_cut.py` 只檢查 ffmpeg 不檢查 ffprobe，所以會「跑到一半才炸」；本 repo 已在啟動時就檢查，看到這則訊息就代表還沒開始處理你的影片，不會有半成品。

---

### A-4 `[ERR] 找不到 auto-editor。請先安裝：pip install auto-editor`

**原因**：沒裝，或**裝在別的 Python 環境**。

**解法**：一定要裝在「你用來跑腳本的那個 Python」底下：

```bash
python -m pip install auto-editor
```

**不要**用 `pip install auto-editor`（那個 `pip` 可能屬於別的直譯器），也不要用 pipx —— `check-env.py` 是用 `sys.executable -m auto_editor` 檢查的，裝成獨立執行檔會被判定成沒裝。

> 反過來說：`auto-editor.exe` **不在 PATH 沒關係**。`smart_cut.py` 會 fallback 到 `python -m auto_editor`。這對「`pip install --user` 但 Scripts 目錄不在 PATH」的 Windows 使用者很重要。

---

### A-5 `auto-editor --version` 回傳 exit code 255，我以為裝壞了

**原因**：**這是正常的。** auto-editor 印完版本號就以 255 結束，不是錯誤。

**解法**：不用管。`check-env.py` 已經把 255 視為正常並在輸出中註明；它是靠訊息裡有沒有 `No module named` 來判斷真的沒裝。

---

### A-6 `[ERR] 你的 ffmpeg build 缺少 drawtext filter（沒有 libfreetype），無法生成文字字卡。`

**症狀**：也可能直接看到 ffmpeg 的 `No such filter: 'drawtext'`。

**原因**：ffmpeg 編譯時沒帶 `--enable-libfreetype`。許多精簡版、static build、某些 Docker 映像檔都是這樣。

**解法**：換一個完整版 ffmpeg（winget / brew / apt 的官方包都有）。驗證：

```bash
ffmpeg -filters | grep drawtext
```

在完全沒辦法換的環境（例如受限的 CI），只能放棄結尾字卡這一步 —— 短片交付時省略 `add_end_card.py`，直接把 `short.mp4` 拿去燒字幕。

---

### A-7 `[ERR] 你的 ffmpeg build 缺少 subtitles filter（沒有 libass），無法燒錄字幕。`

**原因**：同上，缺 `--enable-libass`。

**解法**：換完整版 ffmpeg。**在修好之前，請改交付外掛 SRT 字幕檔，不要宣稱已燒錄。**

---

### A-8 `[ERR] 找不到任何可用的中文字型，無法生成結尾字卡。`

**原因**：`add_end_card.py` 依序找 `--font` → 環境變數 `YTWF_FONT`（別名 `END_CARD_FONT`）→ `config/channel.json` 的 `FONT_PATH` → 平台內建 fallback 清單，全部落空。常見於乾淨的 Linux 容器（根本沒裝 CJK 字型）。

**解法**（三選一）：

```bash
# 1. 直接指定
python .../add_end_card.py --font "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" ...

# 2. 環境變數
export YTWF_FONT="/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"

# 3. 寫進 config/channel.json
#    { "FONT_PATH": "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" }
```

Linux 沒有中文字型的話先裝：`sudo apt install fonts-noto-cjk`。

錯誤訊息本身會列出「已嘗試過的路徑」，照著看比猜快。

---

### A-9 `ModuleNotFoundError: No module named 'openai'`

**原因**：`skills/cover-image/draw.py` 需要 OpenAI SDK（只有生封面這一步用得到）。

**解法**：`python -m pip install openai`，或 `python -m pip install -r requirements.txt`。

不想生封面就不用裝 —— 見 `docs/CUSTOMIZE.md` 的〈我不要 AI 生封面〉。

---

## B. API key 相關

### B-1 `[ERR] 找不到 Groq API Key。請用下列任一種方式提供：`

**原因**：三個來源都落空 —— 環境變數 `GROQ_API_KEY` 沒設、**當前工作目錄**沒有含 `GROQ_API_KEY=` 的 `.env`、家目錄也沒有 `~/.groq_api_key`。

`transcribe_groq.py` 的尋找順序是：

```
環境變數 GROQ_API_KEY  →  當前工作目錄的 .env（GROQ_API_KEY=xxx）  →  ~/.groq_api_key（純 key）
```

**解法**：三選一。

```powershell
# Windows：只對目前視窗有效
$env:GROQ_API_KEY = "gsk_你的key"
# Windows：永久寫進使用者環境變數（要開新視窗才生效）
[Environment]::SetEnvironmentVariable("GROQ_API_KEY", "gsk_你的key", "User")
```
```bash
# macOS / Linux：寫進 ~/.zshrc 或 ~/.bashrc
export GROQ_API_KEY="gsk_你的key"
```

或放家目錄檔案：

```powershell
Set-Content -Path "$env:USERPROFILE\.groq_api_key" -Value "gsk_你的key" -NoNewline -Encoding utf8
```
```bash
printf '%s' 'gsk_你的key' > ~/.groq_api_key && chmod 600 ~/.groq_api_key
```

或寫進 repo 根目錄的 `.env`（**`KEY=VALUE` 格式**，與 `~/.groq_api_key` 不同）：

```
GROQ_API_KEY=gsk_你的key
```

跑 `python scripts/check-env.py` 會告訴你它**從哪個來源**讀到 key（只印來源，不印內容）。
但注意它**不讀 `.env` 找 Groq key**，見 [B-2b](#b-2b-env-裡明明有-groq-key-卻讀不到)。

---

### B-2 兩把 key 的檔案格式不一樣，我搞混了

**這是最常見的搞混點，值得單獨列一條。**

先講**相同**的部分：兩把 key 的讀取優先序完全對稱 ——

```
環境變數  →  當前工作目錄的 .env  →  家目錄檔案
```

`.env` 兩把都用 `KEY=VALUE`，而且共用同一份檔案。真正會搞混的是**家目錄那兩個檔案**：

| 檔案 | 格式 | 範例內容 |
|---|---|---|
| `~/.groq_api_key` | **純 key，整份檔案就是 key 本身** | `gsk_xxxxxxxx` |
| `~/.openai.env` | **`KEY=VALUE` 格式** | `OPENAI_API_KEY=sk-xxxxxxxx` |

寫錯格式的症狀是「檔案明明在，程式說找不到」。`~/.groq_api_key` 寫成 `GROQ_API_KEY=gsk_...` 會讓整串（含前綴）被當成 key 送出去，得到 401。

---

### B-2b `.env` 裡明明有 Groq key 卻讀不到

**兩個完全不同的原因，先分清楚是哪一種**：

| 症狀 | 原因 | 解法 |
|---|---|---|
| `transcribe_groq.py` 報 `[ERR] 找不到 Groq API Key` | 它讀的是**當前工作目錄**的 `.env`，不是 repo 根目錄的。你在 `working/` 或別的資料夾下指令就找不到 | **回 repo 根目錄執行**，或改用環境變數／`~/.groq_api_key`（那兩個與工作目錄無關） |
| `check-env.py` 顯示 `[WARN] 找不到 Groq API key`，但轉字幕其實跑得起來 | `check-env.py` 與 `preflight.py` 查 Groq key 時**只看環境變數與 `~/.groq_api_key`，不讀 `.env`** | **這是預期行為，不是錯**。不用重辦 key，直接往下跑。要讓體檢也變 `[OK]` 就改用環境變數或家目錄檔 |

---

### B-3 `[WARN] ~/.groq_api_key 存在但內容是空的`

**原因**：寫檔時被截斷，或用了會產生 BOM / UTF-16 的方式寫入。

**解法**：重新寫一次，**務必用 `-NoNewline -Encoding utf8`**（PowerShell）或 `printf '%s'`（bash）。用記事本另存成「UTF-16 LE」會直接壞掉 —— 腳本雖然有 `.strip()`，但救不了編碼問題。

---

### B-4 Groq 回 `401 Unauthorized`

**原因**（三種，訊息本身會列出來）：

1. key 尾端多了換行或空白 —— 尤其用 `>` 重導向寫檔時。
2. key 已經在 console 撤銷。
3. **前面的來源蓋過了你剛改的那個** —— 你改了 `~/.groq_api_key`，但 shell 裡還留著舊的 `GROQ_API_KEY`，或工作目錄的 `.env` 裡有一把舊的。
4. **`~/.groq_api_key` 寫成了 `GROQ_API_KEY=gsk_...`** —— 那個檔案是純 key，`KEY=VALUE` 只用在 `.env` 裡。整串含前綴被當成 key 送出去，必然 401。

**解法**：先確認優先序是「環境變數 > 當前工作目錄的 `.env` > 家目錄檔案」，由前往後排查。

```powershell
$env:GROQ_API_KEY        # 看看是不是還有舊值卡著
Remove-Item Env:\GROQ_API_KEY
```
```bash
echo "${GROQ_API_KEY:0:8}…"   # 只看前 8 碼確認是哪一把
unset GROQ_API_KEY
```

---

### B-5 Groq 回 `502 Bad Gateway`（明明不是伺服器壞掉）

**原因**：**檔案太大被 Cloudflare 擋掉**，Groq 上限 25 MB。這個錯誤訊息極度誤導 —— 它不會回 `413 Payload Too Large`。

**解法**：`transcribe_groq.py` 在 >24 MB 時會自動壓成 16kHz / mono / 32kbps mp3 再上傳，通常不會遇到。若你看到 `[ERR] 壓縮後仍 XX MB，超過 24.0 MB 上限`，代表影片真的太長：

```bash
# 手動切成兩段分別轉錄，之後再把第二段的時間碼整體平移合併
ffmpeg -i input.mp4 -t 1800 -c copy part1.mp4
ffmpeg -i input.mp4 -ss 1800 -c copy part2.mp4
```

**更好的做法是先跑 `smart_cut.py`**：去掉靜音後音訊時長常常砍掉 30–80%，檔案大小與費用同步下降。

> ⚠️ **受限沙箱下這個自動壓縮會失敗**：暫存 mp3 預設寫系統暫存目錄，而代理人若只被允許寫專案目錄內，
> 那裡不可寫，就會停在建暫存目錄那一步。加 `--temp-dir` 指到專案內即可：
>
> ```bash
> python "$SKILL_DIR/scripts/transcribe_groq.py" "working/<video-id>/<video-id>.cut.mp4" \
>   --out "working/<video-id>/_subtitles/raw.json" --temp-dir "working/<video-id>/_tmp"
> ```

---

### B-6 Groq 回 `429 Too Many Requests`

**原因**：兩種可能 —— 短時間請求太密集（頻率），或超過免費層每日額度（額度）。

**解法**：等一下再試；到 <https://console.groq.com> 看用量確認是哪一種。額度用完就是等隔天，或升級方案。

---

### B-7 OpenAI 回 `403 Organization must be verified`

**原因**：**沒有完成 Individual 驗證。** gpt-image-2 硬性要求，這是新手最常誤判成「key 貼錯」的一則。

**解法**：到 <https://platform.openai.com> → **Settings → Organization → General → Verify Organization**，完成 Individual 驗證（要身分證件與臉部驗證）。**驗證後可能要等幾分鐘到數小時才生效。**

---

### B-8 OpenAI 回 `429 insufficient_quota`

**原因**：這**不是** rate limit，是**帳戶餘額為 0**。OpenAI API 是預付制。

**解法**：Billing → 加值。

---

### B-9 `.env` 明明存在，`draw.py` 卻說找不到 key

（Groq 那把的同類問題見 [B-2b](#b-2b-env-裡明明有-groq-key-卻讀不到)，機制一樣。）

**原因**：`draw.py` 讀的是 **`Path.cwd()/.env`**，也就是「你執行指令時所在的目錄」，不是 repo 根目錄。

**解法**：一律**在 repo 根目錄執行**指令，或改用環境變數（環境變數優先序最高，最不會出這種事）。

還有一個相關陷阱：底層用 `os.environ.setdefault()`，所以**已存在的環境變數不會被 `.env` 覆蓋**。改了 `.env` 沒生效時，先檢查 shell 裡是不是還留著舊的 `OPENAI_API_KEY`。

---

### B-10 我不小心把 key 提交上去了

**解法**（照順序做，不要跳）：

1. **先去 console 撤銷那把 key**（Groq / OpenAI 都可以一鍵 revoke）。這一步最重要 —— 只要 key 還有效，改 git 歷史沒有意義。
2. 產生新的 key。
3. 再處理 git 歷史。

另外確認一件事：**`~/.groq_api_key` 不要放在任何雲端同步資料夾裡**（同步服務會把它上傳，其他裝置也讀得到）。

---

## C. 剪片階段

### C-1 剪出來的影片跑到一半整段變黑，只剩聲音

**原因**：來源是**可變幀率（VFR）**，螢幕錄影幾乎必然如此。auto-editor 處理 VFR 素材時會在中途輸出全黑畫面。

**解法**：`smart_cut.py` 已經內建防護 —— 用 `Fraction` 精確比對 `avg_frame_rate` 與 `r_frame_rate`，只要不相等就先轉 CFR。你會看到：

```
[INFO] 偵測到 VFR，先在本機暫存區轉 CFR 再剪輯
```

如果你自己改過 VFR 判定（例如改成「差距 > 0.01 fps 才算 VFR」），請改回精確比對 —— 容差比對會漏判 29.99999 fps 這種案例，黑畫面就是這樣來的。

代價是每次剪片多一次全片重編碼，比較慢。**這是刻意的取捨**，不要為了省時間拿掉。

---

### C-2 剪到字：句首或句尾被吃掉

**原因**：音量門檻太高或前後保留太短。

**解法**：

```bash
python "$SKILL_DIR/scripts/smart_cut.py" input.mp4 --out out.mp4 \
  --threshold 0.02 --margin "0.5sec,0.5sec"
```

門檻調低（更容易把小聲的字判定成「有聲」）+ 前後保留加大。

---

### C-3 剪太鬆：該剪的停頓還在

**解法**：把門檻往上調，一次一階：

```bash
--threshold 0.05     # 還是太鬆再往上
--threshold 0.06     # 節奏極俐落；搭配 --margin "0sec,0.1sec" 開頭不留白
```

> **每次都先剪 45 秒樣本試聽**，不要對 40 分鐘的素材直接賭：
> ```bash
> ffmpeg -ss <全長的三分之一> -t 45 -i "raw/<video-id>/original.mp4" -c copy "working/<video-id>/sample.mp4"
> python "$SKILL_DIR/scripts/smart_cut.py" "working/<video-id>/sample.mp4" --out "working/<video-id>/sample.cut.mp4" --threshold 0.04 --margin "0.25sec,0.25sec"
> ```

---

### C-4 輸出檔跑完就不見了 / 檔案損毀無法開啟

**原因**：輸出目錄在**雲端同步資料夾**內。同步服務對「長時間持續寫入的大檔」處理很差，檔案可能被同步掉、變成 0 byte 或半成品。

**解法**：`smart_cut.py` 已經內建防護 —— 全程在系統暫存區完成，**成功之後才 `shutil.copy2` 回目標位置**。

但有一個破口：**如果你用 `--temp-dir` 把暫存區指到同步資料夾內，這層保護就完全失效**。`--temp-dir` 只在「系統碟空間不足」時才需要用，而且要指到另一顆**本機**磁碟。

---

### C-5 `[ERR] auto-editor 失敗，退出碼 N` / `[ERR] auto-editor 未產生有效影片`

**原因**：來源檔損毀、沒有音軌（去靜音需要音軌）、或磁碟空間不足。

**解法**：

```bash
ffprobe -v error -show_streams input.mp4 | grep codec_type   # 確認有 audio
df -h    # 或 Windows: Get-PSDrive
```

沒有音軌的素材本來就不該跑 `smart_cut.py`。

---

### C-6 剪完印出的時長是 `78:30` 而不是 `01:18:30`

**原因**：舊版 `smart_cut.py` 的時間格式化只做 `divmod(seconds, 60)`，超過 60 分鐘就會印成分鐘數。

**解法**：本 repo 已修成 HH:MM:SS。你如果從別處複製了舊版腳本，換回這一份。

---

## D. 字幕階段

### D-1 字幕整份錯位，越後面差越多

**原因**：**你對原始檔轉字幕，之後才剪片。** 這是整條工作流最致命也最常見的錯誤。

**這件事不會有任何程式報錯** —— `validate_srt.py` 只比對清字前後兩份字幕的一致性，它不知道影片被剪過。一路 exit 0，直到你把成品傳上去才發現。

**解法**：重跑。順序永遠是：

```
剪片（或確定影片不會再動） → 轉字幕
```

`transcribe_groq.py` 的輸入必須是 `working/<video-id>/<video-id>.cut.mp4`，也就是**最終成片**。

---

### D-2 `[FAIL] 驗證失敗：` — `validate_srt.py` 過不了

**原因**：清字階段動到了不該動的東西。這是整條流程**唯一的 fail-hard 點**，它在保護「字幕能對上影片」這件事。

**解法**：對照清字五不可自我檢查：

| 你可能做了 | 檢查方式 |
|---|---|
| 改到時間碼（哪怕 1 毫秒） | 訊息會指出是第幾段 |
| 合併段落 | **段數不一致會提早 return 1**，訊息只會告訴你段數對不上 |
| 拆分段落 | 同上 |
| 把某段的文字整個刪光 | 「clean 文字非空」檢查會抓到 |
| 重新編號段號 | 段號比對會抓到 |

> ⚠️ **段數不一致時，它不會列出後續問題** —— 你看到的只有「段數對不上」這一條，其他錯誤全被短路掉。先把段數修回來，再跑第二次看還有沒有別的問題。

**規矩：exit code 非 0 → 中止交付、回報差異、不得硬出成品。** 不要為了交件把驗證註解掉。

---

### D-3 `validate_srt.py` 說時間碼格式錯誤，但我看起來很正常

**原因**：格式檢查是嚴格的 `HH:MM:SS,mmm`。以下都會被判錯：

- 用 `.` 當毫秒分隔（`00:00:01.500`）—— 部分字幕工具的預設輸出
- 單位數小時（`0:00:01,500`）
- 超過 99 小時

**解法**：改回 `00:00:01,500` 的寫法。如果是別的工具產的 SRT，先做一次格式正規化再進流程。

---

### D-4 `[ERR] JSON 無 words 也無 segments`

**原因**：`resegment.py` 拿到的 JSON 不是 `transcribe_groq.py` 的輸出格式。

**解法**：它要的頂層結構是：

```json
{ "words": [ {"word": "...", "start": 0.1, "end": 0.4} ],
  "segments": [ {"start": 0.0, "end": 3.2, "text": "..."} ] }
```

只有 `segments` 沒有 `words` **不會壞**，但會降級成「直接拿 segment 當段落」，等於沒有精準斷句。本地 Whisper 的輸出把 words 放在每個 segment 底下，要先攤平 —— 轉換腳本見 `docs/CUSTOMIZE.md` 的〈換用本地 Whisper〉。

---

### D-5 `[WARN] 這份 JSON 沒有 word-level 時間碼，resegment.py 會退回用 segment 切段`

**原因**：轉錄請求沒有拿到 word timestamps（通常是換了模型或改了參數）。

**解法**：確認呼叫時有送 `timestamp_granularities[]=word`（`transcribe_groq.py` 預設就有送）。若你換了 `--model`，確認該模型支援 word-level。

---

### D-6 字幕每段都超長／超短，一行塞不下

**原因**：`resegment.py` 的切段常數是**針對繁體中文口播調校**的：`--max-duration 3.0`、`--min-duration 0.6`、`--max-chars 15`、`--soft-chars 10`。換語言（或講話節奏差很多）就會不合用。

**解法**：用 CLI 參數調，不要改程式：

```bash
python "$SKILL_DIR/scripts/resegment.py" raw.json --out raw.srt \
  --max-chars 42 --soft-chars 28 --max-duration 5.0    # 英文起點
```

字寬計算是 ASCII 記 0.5、非 ASCII 記 1.0，所以英文的 `--max-chars` 要放大 2–3 倍才合理。

---

### D-7 段界留白修正好像沒作用 / 偵測到 0 段靜音

**原因**（兩種）：

1. **沒給 `--audio`** —— 不給就完全不跑 silencedetect。
2. `detect_silence()` 是用 regex 解析 **ffmpeg 的 stderr 文字輸出**。ffmpeg 版本或建置改變輸出格式時會**靜默失效**（偵測到 0 段靜音、不報錯）。

**解法**：先確認有給 `--audio`，而且**必須是送去轉錄的同一支檔案** —— 給錯檔（例如給原始檔而不是 cut.mp4）時，靜音點與字幕時間軸根本對不上。

要驗證 ffmpeg 這邊有沒有正常輸出：

```bash
ffmpeg -i "working/<video-id>/<video-id>.cut.mp4" -af silencedetect=n=-35dB:d=0.25 -f null - 2>&1 | grep silence_
```

有東西就代表格式沒變；完全沒有輸出就是版本差異造成的解析失效。

---

### D-8 詞彙替換完全沒作用

**症狀**：主控台印出 `[INFO] 未載入詞彙表，略過機械替換`。

**原因**：`config/vocab.json` 不存在。**這是設計行為，不是錯誤** —— 所有設定檔遵守「不存在＝不啟用，印一行 INFO 後照常往下跑，exit 0」。

**解法**：

```bash
cp config/vocab.example.json config/vocab.json
```

注意：`.example.` 的範本檔**不會生效**，一定要複製成正式檔名。

---

### D-9 `vocab.json` 存在但腳本 exit 1 說 JSON 解析失敗

**原因**：**設定檔存在但壞掉**，這跟「設定檔不存在」是兩回事 —— 前者會明確報錯並中止（且不產出檔案），因為你顯然是想用它。

常見成因：

- 在 `.json` 裡寫了 `//` 註解（JSON 不支援註解）
- 最後一筆多了逗號
- 用了 JSON object `{"舊": "新"}` —— **會被明確擋掉**，必須用 array of pairs

**解法**：照錯誤訊息給的行號欄號修。要寫說明就寫在 `config/README.md` 或另一個 `.md` 檔，不要塞進 JSON。

---

### D-10 替換把不該改的字改掉了

**三種不同的誤傷，解法不同**：

| 症狀 | 原因 | 解法 |
|---|---|---|
| 講「雲端」的地方被改成別的詞 | `vocab.json` 裡有 `["Cloud","Claude"]` 這種**單字全域替換**。替換沒有詞界概念 | 刪掉它，改用雙字詞（`Cloud Code`）精準命中。範本檔**刻意沒有放**這條 |
| `Gemini` 變成 `Gemsini` | `finalize_subtitles.py` 的**全域規則** `--replace "Gem->Gems"` 是 `re.IGNORECASE` 且**無詞界限制** | 改用**段號規則** `--replace "390:Gem->Gems"`，只作用在第 390 段，而且**大小寫敏感** |
| 某條規則明明寫了卻沒生效 | `vocab.json` 是**陣列，順序即優先序**。前面的規則先換掉，後面就再也看不到那個字 | 長詞排前面、短詞排後面 |

`AIGC` 被改成「人工智慧GC」也是同一類問題。**寧可多寫幾條長詞，不要圖方便寫一條短詞。**

---

### D-11 跨段的詞替換後，斷點落在很奇怪的位置

**症狀**：一個詞被 Whisper 切在兩段邊界，替換後新字的分配比例看起來很怪。

**原因**：跨段替換引擎會把所有段落接成長字串做替換，再**按各段原本貢獻的字數比例**把結果分回去。當新舊字數差很多時（4 字換成 6 字、又剛好被切成 3+1），分配就不會落在你直覺的位置。

**這不是 bug，是為了保住段數與時間碼付的代價** —— 保住它們，`validate_srt.py` 才過得了。

**解法**：

- 盡量讓新舊字數接近（只差空白的那種最安全）。
- 字數差很大又很在意斷點的詞，別放進 `vocab.json`，留到 `finalize_subtitles.py` 用**段號規則**逐段處理。
- 注意：`finalize_subtitles.py` 的**全域規則有跨段引擎、段號規則沒有**。遇到跨段的詞要用全域規則，或分成兩條段號規則各修一半。

---

### D-12 `--terms` 給了自訂術語，結果原本的都不見了

**原因**：`--terms` 是「**完全取代**」不是「附加」。一旦給了它，`--terms-file`、環境變數 `YTWF_DUBIOUS_TERMS`、`config/dubious-terms.txt` **全部作廢**。

**解法**：要長期使用的詞就寫進 `config/dubious-terms.txt`；`--terms` 留給一次性的臨時查詢。

---

### D-13 疑慮術語報表是 0 筆

**症狀**：`[INFO] 找不到術語表（--terms / --terms-file / YTWF_DUBIOUS_TERMS / config/dubious-terms.txt）`

**原因**：沒建 `config/dubious-terms.txt`。報表還是會產出，只是 0 筆。

**解法**：`cp config/dubious-terms.example.txt config/dubious-terms.txt` 然後換成**你自己**的專有名詞。

> 這一步做不做，決定了 🛑 STOP 1 這道人工勘誤關卡有沒有意義。報表 0 筆時，那道關卡等於不存在。

---

### D-14 純文字稿整份變成一大段，完全沒換行

**原因**：`srt_to_txt.py` **只在強標點 `。！？!?…` 處換段**。如果清字階段沒有補標點，它就找不到任何換段點。

**解法**：回到清字步驟把標點補上（這本來就是「應該做」的四件事之一：同音錯字、補全形標點、刪贅詞、保留空段），再重跑一次 `srt_to_txt.py`。

---

### D-15 `FileNotFoundError` — `apply_vocab.py` 或 `srt_to_txt.py` 寫不出檔案

**原因**：**這兩支腳本不會自動建立輸出目錄**（其他多數腳本會）。照順序跑不會遇到，因為前一步已經把 `_subtitles/` 建好了；**單獨重跑某一步**時才會踩到。

**解法**：先建目錄。

```bash
mkdir -p "working/<video-id>/_subtitles"
```
```powershell
New-Item -ItemType Directory -Force "working\<video-id>\_subtitles"
```

---

### D-16 SRT 開起來開頭有奇怪字元，或編輯後回流就壞掉

**原因**：BOM。

**解法**：本流程的慣例是 **讀取用 `utf-8-sig`（容忍 BOM）、寫出用 `utf-8`（不帶 BOM）**。所以你用 Windows 編輯器另存成「UTF-8 with BOM」再放回流程**不會壞**。真的壞掉的是存成 UTF-16 或 ANSI/cp950 —— 改回 UTF-8 即可。

---

## E. 短片階段

### E-1 短片開頭有一小段黑畫面

**原因**：切點通常不在 keyframe 上，用 `-c copy` 做 stream copy 會保留到前一個 keyframe 之間的殘影。

**解法**：`clip_cut.py` **固定重新編碼**（`libx264 -preset medium -crf 20`）就是為了避開這件事。代價是慢。**不要為了加速把它改成 `-c copy`。**

---

### E-2 `[ERR] 段 X-Y 超出影片總長 Z` / 段落驗證失敗直接退出

**原因**：`clip_cut.py` 會在開跑前驗證所有段落，以下情況直接 `sys.exit(1)`：

- 格式缺 `-`（要寫成 `開始-結束`）
- 結束時間 ≤ 開始時間
- 段落彼此重疊
- 超出影片總長（有 0.5 秒容差）

**解法**：時間格式支援 `HH:MM:SS`、`HH:MM:SS.mmm`、`HH:MM:SS,mmm`、`MM:SS`、`SS`，挑一種寫好。超出片長多半是你算的是**原始檔**的時間碼，但輸入是剪過的 cut.mp4。

---

### E-3 我想把後面的段落放到前面當 hook，但順序自己被改掉了

**原因**：`clip_cut.py` **會自動依起始時間排序**段落。這是限制不是 bug —— 它做不到非線性重組。

**解法**：真的要非線性重組，得分兩次跑（每段各自輸出）再自己用 ffmpeg concat 接起來。

---

### E-4 做 A/B/C 三個候選，第二個把第一個蓋掉了

**原因**：輸出檔名預設是 `short.mp4` / `short.srt` / `short.txt`。同一個 `--out-dir` 跑第二次就直接覆蓋。

**解法**：兩種都行 —— 用不同的 `--out-dir`，或用 `--basename`：

```bash
--out-dir "working/<video-id>/short-tmp/A"     # 分目錄
--basename candA                                # 或分檔名前綴
```

---

### E-5 `[WARN] 短片總長 XXXs > 120.0s，建議減少段落` 但它還是跑完了

**原因**：`--max-duration` **只警告不阻擋**。

**解法**：這是刻意的（有時你確實要做長一點的版本）。要守住 120 秒得靠人工 checklist。

---

### E-6 加字卡時 concat 失敗，或接起來畫面錯亂

**原因**（兩種）：

1. **解析度不一致**。舊版 `add_end_card.py` 字卡固定產 1920×1080，來源是 1440p 螢幕錄影或已轉 9:16 的 1080×1920 就會接不起來。本 repo 已改成**從來源 ffprobe 讀解析度**，理論上不會再遇到。
2. **SAR（像素長寬比）不一致**。已在 concat 前對兩軌加 `setsar=1` 處理。

**解法**：確認你用的是本 repo 的版本（跑一次 `--help`，有 `--bg-color` / `--text-color` 就是新版）。仍失敗的話貼出 `[ERR] 拼接失敗, rc=N` 前後的 ffmpeg 訊息。

---

### E-7 燒出來的字幕是豆腐字 □□□，但 ffmpeg 說成功

**原因**：**這是最陰險的一個坑。** libass 找不到中文字型時會畫成方塊，**而 ffmpeg 仍然回 exit code 0**。程式端無法偵測，只能靠人眼。

Windows 上通常剛好 fallback 到有中文的字型所以「看起來能用」；Linux / macOS / Docker 極可能中招。

**解法**：

```bash
python "$SKILL_DIR/scripts/burn_subtitles.py" in.mp4 in.srt out.mp4 \
  --font-name "Noto Sans CJK TC"        # 要用「字型名稱」不是檔名
```

查系統實際有哪些字型名稱：

```bash
fc-list :lang=zh family        # Linux / macOS
```
```powershell
[System.Drawing.FontFamily]::Families | Select-Object Name    # Windows
```

還是不行就加字型目錄：`--fonts-dir "/path/to/fonts"`。

> **降級規則（必須遵守）**：豆腐字時 ffmpeg 仍回 exit 0，跑完你一定要**實際開啟影片看一眼**。
> 修不好就**改交付外掛 SRT 字幕檔，不可宣稱已燒錄**。腳本跑完也會印一行 `[CHECK]` 提醒你。

---

### E-8 `[ERR] 輸出解析度異常：WxH` — 直式版驗證失敗

**原因**：`make_vertical.py` 轉完會用 ffprobe **硬驗證**輸出必須等於你要的尺寸（預設 1080×1920）。對不上就 exit 1，不交付半成品。

**解法**：

- 先看 `[ERR] ffmpeg 轉檔失敗` 的訊息。預設只印 stderr 末段 2000 字元，加 `-v` 重跑可看完整指令與完整 stderr。
- 自訂尺寸時，`--width` / `--height` **必須是正偶數**（H.264 限制），奇數會被擋下。

---

### E-9 直式版的音質比 16:9 版差

**原因**：舊版管線裡三段編碼的音訊位元率不一致（`clip_cut` / `add_end_card` 是 192k，`make_vertical` 是 128k）。

**解法**：本 repo 已統一成 192k，並外露 `--audio-bitrate`。要更高就 `--audio-bitrate 256k`。

---

### E-10 直式版沒有字幕 / 字卡

**原因**：**短片鏈的順序做錯了。** 正確順序是：

```
clip_cut → add_end_card → burn_subtitles → make_vertical
```

- 字卡必須在**燒字幕之前**加 —— 否則字卡上會被燒到字幕。
- 直式版必須用**已燒字幕版**當輸入 —— 字幕會跟著前景等比縮放，不用重燒；直式版因此自帶字卡。

**解法**：從 `clip_cut` 重跑一次，別跳步。

---

## F. 封面階段

### F-1 `403 Organization must be verified`

見 [B-7](#b-7-openai-回-403-organization-must-be-verified)。這是封面步驟最常見的卡點，而且訊息看起來像 key 有問題，其實不是。

---

### F-2 人物越生越不像本人

**原因**：拿**上一張生成的封面**當 `--edit` 的輸入。模型會放大每一代的誤差，人物逐代漂移。

**這條規則只存在於文件，程式不會強制** —— 沒有任何錯誤提示，你只會覺得「怎麼越來越不像」。

**解法**：**每一次生封面都重新讀原始的人物基準照**：

```bash
python skills/cover-image/draw.py "<prompt>" \
  --edit "assets/persona/<YOUR_PERSONA>.png" \
  --size 1536x1024 --quality low --name cover --outdir "output/<標題>"
```

`--edit` 永遠指向 `assets/persona/` 底下那張原始檔，不指向任何 `output/` 裡的東西。

---

### F-3 生出來的人物四不像：臉是對的但衣服顏色不對，或整體很怪

**原因**：prompt 裡**重新描述了人物的五官或穿著**，和基準照打架。例如你寫「穿藍色襯衫」但基準照是黑色外套 —— 模型會妥協，產出兩者的混合物。

**解法**：prompt **只描述位置與場景**：

```
人物：畫面右側放置輸入基準照中的人物，姿勢為雙手抱胸，表情自信微笑看向鏡頭。
人物樣貌、五官、髮型、服裝全部延續輸入的基準照，不要更動。
```

---

### F-4 找不到 `cover.png`，只有 `cover_20260101_120000.png`

**原因**：`draw.py` 的輸出**一定帶時間戳**：`<name>_<YYYYMMDD_HHMMSS>.png`。沒辦法直接產出 `cover.png`。

**解法**：跑完手動改名，**並刪掉時間戳版本**：

```bash
mv "output/<標題>/cover_20260101_120000.png" "output/<標題>/cover.png"
```
```powershell
Move-Item -LiteralPath "output\<標題>\cover_20260101_120000.png" "output\<標題>\cover.png"
```

交付前的自我檢查一定要有這條：**沒有殘留 `cover_<時間戳>.png`**。

---

### F-5 圖生到別的資料夾去了

**原因**：`draw.py` 對「當前工作目錄」極度敏感：

1. `.env` 讀 `Path.cwd()/.env`
2. 沒給 `--outdir` 時，它會看 `cwd/slides` 存不存在來決定預設輸出到 `slides/generated/` 還是 `generated/`
3. `--outdir` 給相對路徑時，也是相對於 cwd

**解法**：**一律在 repo 根目錄執行**，而且**一律明確給 `--outdir`**（不確定就給絕對路徑）。

---

### F-6 生圖卡住不動，或 Windows 上圖片刪不掉、複製失敗

**原因**（兩種）：

1. **速率節流的鎖檔殘留**。`draw.py` 把速率狀態寫在 `~/.cache/draw-skill/`，用 mkdir 當鎖（300 秒後視為 stale）。程序被硬殺時，鎖目錄最多殘留 5 分鐘，看起來像卡住。
   **等 5 分鐘就好，不要刪這個目錄來規避 API 限制。**
2. **檔案 handle 沒關閉**。`edit()` 用 `open(path,"rb")` 傳圖但沒有用 `with` 包起來，Windows 上批次生圖時會鎖住檔案，導致後續複製或刪除失敗。
   **解法**：跑完關掉 Python 程序（處理完一批就結束），或改成一次生一張。

---

### F-7 `--edit` 只能吃一張圖，但 SOP 要我同時參考人物照和封面拼圖

**原因**：這是 API 限制，`--edit` 一次只接受一張輸入圖。

**解法**：**風格參考靠「先看過再寫進 prompt」**——

1. 先用 Read 工具看 `assets/style/reference-thumbnails.png`（人眼／AI 眼看一次）
2. 把看到的風格特徵寫進 prompt 文字
3. `--edit` 留給人物基準照

---

### F-8 我沒有人物照

**解法**：生不含真人的主題封面（產品截圖、示意圖、大字標題），把 `--edit` 整段拿掉。

**不得憑空聲稱「像本人」。** 沒有基準照時，模型畫出來的人臉跟你沒有任何關係。

---

## G. Windows / macOS / Linux 各自的坑

### G-1 PowerShell：資料夾名含 `[` `]` 時檔案「不見了」

**症狀**：`Copy-Item`、`Test-Path`、`Remove-Item`、`Get-ChildItem` 對 `output/我的標題 [Claude]/` 這種資料夾**靜默失敗** —— 不報錯，只是什麼都沒做。

**原因**：**方括號在 PowerShell 是萬用字元**（字元集合），`[Claude]` 會被解讀成「C、l、a、u、d、e 其中一個字元」。

**解法**（三選一）：

```powershell
Copy-Item -LiteralPath "output\我的標題 [Claude]\cover.png" -Destination ".\backup\"   # 加 -LiteralPath
Get-ChildItem -LiteralPath "output\我的標題 [Claude]"
```

或者**根本不要用方括號**：`config/channel.json` 的 `AGENT_TAG` 預設就是空字串。真要標記改用 `" -A"` 之類不含方括號的寫法。

Bash 沒有這個問題，但含空白的路徑仍然要用雙引號包起來。

---

### G-2 複製文件裡的多行指令，貼到另一個 shell 就壞掉

**原因**：續行符號兩邊不通用。

| Shell | 續行符號 | 貼到另一邊會怎樣 |
|---|---|---|
| bash / zsh | `\` | PowerShell 把 `\` 當路徑分隔符 |
| PowerShell | `` ` ``（反引號） | bash 把反引號當命令替換 |

**解法**：跨 shell 時**把指令寫成一行**最安全。文件裡的範例請認明它標的是哪一種 shell。

---

### G-3 路徑用反斜線，在 macOS / Linux 被當成跳脫字元

**症狀**：`skills\cover-image\draw.py` 在 bash 變成 `skillscover-imagedraw.py`。

**解法**：**一律用正斜線 `/`**。Windows 的 Python 與 ffmpeg 都吃正斜線，反過來則不行。

唯一例外是 **ffmpeg drawtext 的字型路徑**，Windows 上要特別跳脫冒號：

```
fontfile='C\:/Windows/Fonts/msjh.ttc'
```

---

### G-4 `UnicodeEncodeError: 'cp950' codec can't encode character`

**原因**：Windows 主控台預設是 cp950，印含中文或特殊符號的訊息時會炸。

**解法**：本 repo 的腳本都已在啟動時把 stdout/stderr 轉成 UTF-8，不會再遇到。**但你自己寫的腳本或第三方工具（例如本地 Whisper）還是會炸**：

```powershell
$env:PYTHONUTF8 = "1"; $env:PYTHONIOENCODING = "utf-8"
python your_script.py
```

⚠️ **`VAR=x command` 這種行內環境變數前綴語法在 PowerShell 不成立**，一定要拆成兩句（用 `;` 隔開）。

---

### G-5 Windows：含中文的路徑處理出問題

**解法**：**用 PowerShell 執行，不要用 Git Bash**。Git Bash 對中文路徑的處理在某些情境下會出錯。

---

### G-6 資料夾建出來就刪不掉

**原因**：資料夾名**以空白或句點結尾**。Windows 允許建立、但之後無法用一般方式刪除。

**解法**：清洗標題時除了移除 `？！：／＼ ? ! : / \ < > | " *`，還要確保**不以空白或句點結尾**。

（這套清洗規則是以 Windows 為最嚴格基準訂的。macOS / Linux 其實只需要處理 `/` 與 NUL，但跨平台協作時照 Windows 標準做最省事。）

---

### G-7 macOS / Linux：字型相關的問題比 Windows 多

**原因**：Windows 剛好內建了帶中文的字型，所以「什麼都不設定也能動」；其他系統沒有這個運氣。

會受影響的兩個地方，機制**完全不同**別搞混：

| 步驟 | 需要什麼 | 怎麼指定 |
|---|---|---|
| 結尾字卡（`add_end_card.py`，drawtext） | 字型**檔案路徑** | `--font` / `YTWF_FONT` / `config/channel.json` 的 `FONT_PATH` |
| 燒字幕（`burn_subtitles.py`，libass） | 字型**名稱** | `--font-name`（＋必要時 `--fonts-dir`） |

Linux 先確保裝了 CJK 字型：`sudo apt install fonts-noto-cjk`。

---

## H. 「明明照做卻跑不動」的隱性落差

這一節列的是**文件寫了、但 clone 下來就是不成立**的東西。它們不會有錯誤訊息，只會讓你懷疑人生。

### H-1 人物基準照根本不存在

**症狀**：照 SKILL.md 的封面步驟跑，`--edit assets/persona/...` 報找不到檔案。

**原因**：`.gitignore` 擋掉了 `assets/persona/*.png|jpg|jpeg`（**這是刻意的** —— 沒有人該把肖像照推上公開 repo），所以 clone 下來這個資料夾是空的。但 SKILL.md 硬性要求生封面時必帶 `--edit`。

**這是新使用者第一個會撞到的牆。**

**解法**（二選一）：

1. **自備一張**半身去背 PNG 放進 `assets/persona/`（建議 ≥600px、均勻打光、穿著固定、只放一張），並把文件裡所有 `<YOUR_PERSONA>` 佔位符換成你的檔名。
2. **不放照片**：把 `--edit` 整段拿掉，改走純文字／純主題封面。

---

### H-2 `assets/style/reference-thumbnails.png` 也不存在

**症狀**：生封面 SOP 的第一步就是 Read 這張圖，但檔案不在。

**原因**：同上，那是使用者自己的頻道封面拼圖，不進 repo。

**解法**：

- **已有頻道**：自己截 9–12 張既有封面拼成一張放進去。
- **新頻道還沒有封面**：**直接跳過這一步**，改為在 `assets/style/cover-style.md` 用文字把你要的風格寫清楚。這不是錯誤。

---

### H-3 三個 STOP 關卡沒有任何程式在強制

**症狀**：AI 一路跑到底，自己挑了標題、自己猜了人名、剪出你沒要的短片版本。

**原因**：三個 STOP 關卡是**行為契約，不是程式強制**：

| 關卡 | 位置 | 等什麼 | 沒停下來的後果 |
|---|---|---|---|
| 🛑 STOP 1 | 長片 Step 3-5 之後 | 疑慮術語列給你勘誤 | AI 自己猜人名／產品名 → 字幕出錯而且沒人知道 |
| 🛑 STOP 2 | 短片 S3 | 三個候選版本（A 痛點／B 好奇／C 承諾）等你選 | 剪出你不要的短片，白燒一次編碼 |
| 🛑 STOP 3 | 長片 Step 4（10 個標題）、短片 S8（3 個） | 等你選編號 | **資料夾名一旦建立，後面所有檔名都跟著錯** |

**解法**：

- 在入口檔（`CLAUDE.md`）與 `SKILL.md` 用**強措辭**：「不准自己挑」「不准往下跑」「停下來等使用者回覆」。措辭一軟，AI 就會自己往前衝。
- 換 AI Agent 時**逐字保留這幾道關卡**，這是整套工作流最有價值的設計。

（第四道是**硬關卡** `validate_srt.py` —— 那個有程式強制，見 [D-2](#d-2-fail-驗證失敗--validate_srtpy-過不了)。）

---

### H-4 「每次重新讀人物基準照」也是純文件規則

見 [F-2](#f-2-人物越生越不像本人)。程式不會強制，沒有錯誤提示，只會慢慢漂移。

---

### H-5 技能裝在全域時，`$SKILL_DIR` 取不到

**症狀**：文件的 `$SkillDir = (Resolve-Path ".\skills\youtube-video-workflow").Path` 這行失敗。

**原因**：那行假設技能在**專案內**。裝在全域技能目錄時路徑不成立。

**解法**：手動設定。

```powershell
# 專案內（預設）
$SkillDir = (Resolve-Path ".\skills\youtube-video-workflow").Path
# 全域安裝
$SkillDir = "$HOME\.claude\skills\youtube-video-workflow"
```
```bash
# 專案內（預設）
SKILL_DIR="$(pwd)/skills/youtube-video-workflow"
# 全域安裝
SKILL_DIR="$HOME/.claude/skills/youtube-video-workflow"
```

---

### H-6 設定檔的搜尋順序不如預期

**症狀**：明明有 `config/vocab.json`，卻讀到別的（或讀不到）。

**原因**：搜尋順序是

```
指令列參數  →  環境變數 YTWF_*  →  從「目前工作目錄」往上找 config/<檔名>
            →  從「腳本所在位置」往上找  →  空表／預設值
```

**cwd 優先於腳本位置**，這是刻意的 —— 技能被複製到全域目錄時，仍然以「你目前的專案」的設定勝出。

**解法**：**在 repo 根目錄執行指令**。要明確指定就用 CLI 參數（`--vocab` / `--terms-file` / `--replacements-file`）或環境變數：

| 設定檔 | 環境變數 | CLI 參數 |
|---|---|---|
| `config/vocab.json` | `YTWF_VOCAB` | `--vocab` |
| `config/dubious-terms.txt` | `YTWF_DUBIOUS_TERMS` | `--terms-file`（`--terms` 直接給詞） |
| `config/replacements.tsv` | `YTWF_REPLACEMENTS` | `--replacements-file` |
| `config/channel.json` 的字型 | `YTWF_FONT`（別名 `END_CARD_FONT`） | `--font` |

---

### H-7 短片是 7 個檔案，長片是 5 個 —— 我漏交了

**原因**：兩種交付的清單不一樣，很容易照著長片的清單去檢查短片。

**長片（5 檔）**

```
output/<標題><AGENT_TAG>/
├── <標題>.mp4
├── <標題>.srt
├── <標題>.txt
├── cover.png
└── metadata.md
```

**短片（7 檔）**

```
output/<短片標題><AGENT_TAG> (Short)/
├── <短片標題>.mp4              ← 16:9 乾淨版（含結尾字卡）
├── <短片標題>_字幕版.mp4        ← 16:9 燒字幕版
├── <短片標題>_直式9x16.mp4      ← 9:16 直式版（發 Shorts 用）
├── <短片標題>.srt
├── <短片標題>.txt
├── cover.png
└── metadata.md
```

**另外**：資料夾名結尾才加 `AGENT_TAG`，**內部檔名不加**。

---

### H-8 `quick_validate.py` 說我的文件裡有絕對路徑，但那是我故意寫的

**原因**：個資掃描會抓磁碟機絕對路徑與家目錄路徑。系統路徑與字型路徑已在放行清單內，但其他的會被標出來。

**解法**：確實需要示範絕對路徑時，**在那一行加上註解標記 `redact-ok`** 即可豁免。

**不要去放寬正則** —— 那等於把整個掃描器關掉。

含佔位符（`<>`、`{}`、`%`、`$`、`你的`、`YOUR`）的路徑本來就自動豁免，所以寫成 `C:\Users\<你的帳號>\.groq_api_key` 不會被抓。

---

### H-9 我要把自己的敏感關鍵字加進掃描器

**原因**：`quick_validate.py` 的黑名單是用 **SHA-256 雜湊**存的，不是明文 —— 明文清單等於把要防堵的字串親手發佈到公開 repo，而且掃描器會掃到自己而永遠 fail。

**解法**：

```bash
python scripts/quick_validate.py --add-keyword <你的關鍵字>
```

它會印出要貼進腳本常數的雜湊值。

其他掃描行為：預設略過 `raw/` `working/` `output/`（那是你自己的素材），`--all` 可以全掃。

---

## 還是解決不了？

開 issue 之前先把這兩個輸出準備好，八成的問題可以直接從這裡看出來：

```bash
python scripts/check-env.py
python scripts/quick_validate.py
```

issue 該寫什麼（作業系統、Python 版本、ffmpeg 版本、完整指令、完整錯誤訊息）見 `docs/CUSTOMIZE.md` 的〈貢獻回來〉。

---

**相關文件**：`README.md`（這是什麼）｜ `SETUP.md`（怎麼裝）｜ `docs/CUSTOMIZE.md`（改成你自己的）｜ `config/README.md`（設定檔細節）
