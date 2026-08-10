---
name: youtube-video-workflow
description: 把一支原始影片做成完整的 YouTube 上架包——智能剪口播（去靜音）、Groq Whisper 轉字幕、疑慮術語人工確認、時間碼驗證、標題候選、封面圖、描述與 SEO、打包交付，以及可選的亮點短片（結尾字卡、燒字幕、9:16 直式版）。當使用者說「幫我剪這支影片」「處理 raw/<video-id>」「做成 YouTube 上架包」「跑完整工作流」「這支要上片」「幫我出短片／Shorts／精華」「幫我轉字幕」「產標題」「做封面」「寫 metadata」「打包 output」，或直接說「用 youtube-video-workflow」時使用。也適用於只想跑其中一段（只剪片、只轉字幕、只做封面）的情況。
---

# youtube-video-workflow — YouTube 影片生產總控（Claude Code 版）

這份文件是**給 AI Agent 讀的作業說明書**。人類使用者要看的是 `docs/WORKFLOW.md`。

本技能是**自帶腳本的可攜式工作流**：所有指令只呼叫 `$SKILL_DIR/scripts/` 底下的腳本，
封面另外呼叫 `<專案根>/skills/cover-image/draw.py`。除此之外不依賴任何其他技能。

---

## 開始之前：三個 STOP 關卡 + 一個硬關卡

**這四個關卡是本工作流的行為契約。程式不會強制它們，全靠你遵守。違反任何一條就是任務失敗。**

| 關卡 | 位置 | 你必須停下來等什麼 | 違反的後果 |
|---|---|---|---|
| 🛑 **STOP 1** | 長片 Step 3-5 之後 | 把疑慮術語（人名、產品名、縮寫、數字、機構名）**列在對話中**，等使用者逐項勘誤 | 你自己猜錯的字會直接進成品，而且沒有人會發現 |
| 🛑 **STOP 2** | 短片 S3 | 三個候選版本（A 痛點型／B 好奇型／C 承諾型）的時間碼與劇本，等使用者選 A/B/C | 剪出使用者不要的短片，白燒一次編碼 |
| 🛑 **STOP 3** | 長片 Step 4（10 個）、短片 S8（3 個） | 標題候選清單，等使用者**選編號** | 資料夾名一旦建立，後面所有檔名都跟著錯 |
| ⛔ **硬關卡** | 長片 Step 3-7 | `validate_srt.py` 必須 exit 0 | 段數或時間碼對不上就**中止交付**，回報差異，**不得硬出成品** |

**強制措辭，請照做：**

- 標題**不准自己挑**。列完 10 個就停，等使用者講編號。
- 疑慮術語**不准自己猜**。看起來很明顯也不准，那是使用者的專有名詞、不是你的。
- 短片版本**不准自己選**。三版都列出來，等使用者拍板。
- `validate_srt.py` 不過**不准往下跑**。不要「先交付再說」，不要「差一段應該還好」。
- 剪片參數**不准跳過試剪**就整支跑完，除非使用者明講「照預設直接跑完」。

---

## 順序相依鐵則（做錯就整條重來）

1. **先剪片，再轉字幕。** 對原始檔轉字幕再去剪片，時間碼會全部錯位。這是本工作流最致命也最常見的錯誤。
2. **字幕鏈八步不可跳、不可換順序。** 特別是不可跳過 `apply_vocab.py`——`validate_srt.py` 是拿 `vocab.srt` 當比對基準，跳過它基準就錯了。
3. **短片四步不可調換**：`clip_cut → add_end_card → burn_subtitles → make_vertical`。
   - 字卡要在**燒字幕之前**加，否則字卡上會被燒上字幕。
   - 直式版必須用**已燒字幕版**當輸入，字幕才會跟前景等比縮放（不用重燒，直式版也自帶字卡）。
4. **短片階段必須在長片跑完之後**（要有 `cut.mp4` 與 `clean.srt` 才有東西可切）。
5. **清字時段數不變、時間碼不動**，這是硬關卡能過的前提。
6. **短片切點一律對齊字幕段落邊界**，不准切到一句話中間。
7. `resegment.py --audio` 給的必須是「**送去 Groq 轉錄的同一支檔案**」，否則靜音偵測與時間軸對不上。

---

## 隱私與安全（每次都適用）

- **Groq 會把你的完整音訊上傳到第三方雲端服務。** 影片內容可能涉及個資、未公開資料或敏感議題時，**先停下取得使用者同意**；不同意就不要上傳，建議改用本地 Whisper。
- **OpenAI 生封面時，人物基準照會被上傳到 OpenAI。** 第一次生封面前提醒使用者一次。
- **絕不顯示、回傳、寫入或提交任何 API key。** 只從環境變數或使用者家目錄讀取，不要求使用者把 key 貼在對話裡，不把 key 印進日誌。
- 不把影片、音訊、`config/` 的個人設定加入 git。

---

## 路徑契約：先設定 `$SKILL_DIR`

所有指令一律寫成 `$SKILL_DIR/scripts/<name>.py`，不要只寫檔名。開工前先設定變數。

**情境 A：技能裝在專案內**（`<專案根>/skills/youtube-video-workflow/`，最常見）

```bash
# bash / zsh — 在專案根目錄執行
SKILL_DIR="$PWD/skills/youtube-video-workflow"
```
```powershell
# PowerShell — 在專案根目錄執行
$SkillDir = (Resolve-Path "./skills/youtube-video-workflow").Path
```

**情境 B：技能裝在全域**（`~/.claude/skills/youtube-video-workflow/`）

```bash
# bash / zsh — 專案根目錄仍然是 cwd，只有技能在別處
SKILL_DIR="$HOME/.claude/skills/youtube-video-workflow"
```
```powershell
# PowerShell
$SkillDir = Join-Path $HOME ".claude/skills/youtube-video-workflow"
```

> 全域安裝時 `Resolve-Path "./skills/..."` 會失敗——那是情境 A 專用的寫法，別照抄。
> 判斷方式：本 `SKILL.md` 的所在資料夾就是 `$SKILL_DIR`。

**其餘路徑約定**

```
<專案根>    = 目前工作目錄（cwd）。所有指令都在這裡執行。
<video-id>  = 使用者自取的工作代號，只用來當中間檔資料夾名（例：demo-ep01）
<AGENT_TAG> = 讀 config/channel.json 的 AGENT_TAG，讀不到就是空字串（預設）

raw/<video-id>/          原始素材（使用者放）
working/<video-id>/      中間產物
working/<video-id>/_subtitles/   字幕鏈四階段產物
output/<標題><AGENT_TAG>/        交付
```

**跨平台寫法規則**

- 路徑一律用**正斜線** `/`。反斜線在 bash/macOS 會被當跳脫字元。
- 多行指令：bash 用 `\` 續行、PowerShell 用反引號 `` ` ``。**不要跨 shell 直接複製**，兩種語法互不相容。
- 含空白的路徑一律加雙引號。

---

## 設定檔（全部可有可無）

`config/` 底下四個檔案都是**選用**的。腳本讀不到就印一行 `[INFO]` 照常往下跑，
用空表或內建預設值，**不會報錯、exit code 仍是 0**。所以第一次跑可以什麼都不設定。

| 檔案 | 誰讀 | 讀不到的行為 |
|---|---|---|
| `config/vocab.json` | `apply_vocab.py` | 不做任何機械替換 |
| `config/dubious-terms.txt` | `find_dubious_terms.py` | 報表 0 筆 |
| `config/replacements.tsv` | `finalize_subtitles.py` | 只套用指令列的 `--replace` |
| `config/channel.json` | **你**（寫封面 prompt、字卡、metadata 時取用） | 用中性預設值 |

`channel.json` 你會用到的鍵：`CHANNEL_NAME`、`AGENT_TAG`、`ACCENT_COLOR`、`CHANNEL_TAG`、`END_CARD_TEXT`、`FONT_PATH`。
細節看 `config/README.md`。**`AGENT_TAG` 預設是空字串**——它原本是為了比較「同一支影片交給不同 AI 代理人做」的成果才存在的，
一般使用者不需要，維持空字串最乾淨（也順便避開 PowerShell 的中括號萬用字元坑）。

---

## 先讀（存在才讀，不存在就跳過）

1. `<專案根>/CLAUDE.md` — 專案契約，有衝突時以它為準
2. `<專案根>/HANDOFF.md` — 上一次做到哪
3. `<專案根>/README.md`
4. `$SKILL_DIR/references/cleanup-rules.md` — **清字階段必讀**
5. `$SKILL_DIR/references/marketing-spec.md` — **寫 metadata 前必讀，一律以它為準**
6. `$SKILL_DIR/references/vocabulary.example.md` — 專有名詞參考
7. `<專案根>/assets/style/cover-style.md`、`assets/style/reference-thumbnails.png` — **生封面前必讀**

---

# 階段 1：長片（必跑）

## Step 0 — 環境自檢

```bash
# 優先：專案根的加強版檢查（含 drawtext / libass / 中文字型 / config 檢查）
python scripts/check-env.py
```
```powershell
python scripts/check-env.py
```

技能裝在全域、或專案沒有 `scripts/check-env.py` 時，改跑技能自帶的精簡版：

```bash
python "$SKILL_DIR/scripts/preflight.py"
```
```powershell
python "$SkillDir/scripts/preflight.py"
```

- exit 0 才往下。`[WARN]` 不擋（例如 Groq key 還沒設——剪片階段用不到）。
- `[ERR]` 一定要先修：Python < 3.10、缺 ffmpeg／ffprobe／auto-editor。
- `auto-editor --version` 回傳 **exit code 255 是正常的**，不要誤判成沒安裝。
- `auto-editor.exe` 不在 PATH 沒關係，`smart_cut.py` 會 fallback 到 `python -m auto_editor`。

## Step 1 — 收件與建工作空間

確認**只有一支**輸入影片，然後建資料夾、讀規格。

```bash
mkdir -p "working/<video-id>/_subtitles"
ffprobe -v error -show_entries format=duration \
  -show_entries stream=width,height,r_frame_rate,avg_frame_rate \
  -of json "raw/<video-id>/source.mp4"
```
```powershell
New-Item -ItemType Directory -Force "working/<video-id>/_subtitles" | Out-Null
ffprobe -v error -show_entries format=duration `
  -show_entries stream=width,height,r_frame_rate,avg_frame_rate `
  -of json "raw/<video-id>/source.mp4"
```

> `_subtitles/` **建議先建好**（不是硬性前提）。字幕鏈的 `transcribe_groq.py`、`resegment.py`、
> `find_dubious_terms.py`、`finalize_subtitles.py` 寫檔前都會自動建立上層目錄，單獨重跑也不會炸。
> **真正不會自動建目錄的只有 `apply_vocab.py` 與 `srt_to_txt.py`**——輸出資料夾不存在時是這兩支會失敗。
> 一次建好，後面每一步都順。

回報給使用者：原長、解析度、幀率、有無音軌。

## Step 2 — 智能剪口播（去靜音）

**先剪 45 秒樣本給使用者聽節奏，確認參數後才剪全片。**（使用者明講「直接跑完」才可略過。）

```bash
# 2-1 從全片約 1/3 處擷 45 秒樣本
ffmpeg -ss <全長/3 秒數> -t 45 -i "raw/<video-id>/source.mp4" -c copy \
  "working/<video-id>/sample.mp4"

python "$SKILL_DIR/scripts/smart_cut.py" "working/<video-id>/sample.mp4" \
  --out "working/<video-id>/sample.cut.mp4" \
  --threshold 0.04 --margin "0.25sec,0.25sec"

# 2-2 使用者確認參數後，用「完全相同的參數」剪全片
python "$SKILL_DIR/scripts/smart_cut.py" "raw/<video-id>/source.mp4" \
  --out "working/<video-id>/<video-id>.cut.mp4" \
  --threshold 0.04 --margin "0.25sec,0.25sec"
```
```powershell
python "$SkillDir/scripts/smart_cut.py" "raw/<video-id>/source.mp4" `
  --out "working/<video-id>/<video-id>.cut.mp4" `
  --threshold 0.04 --margin "0.25sec,0.25sec"
```

**參數**

| 參數 | 必填 | 預設 | 說明 |
|---|---|---|---|
| `input` positional | ✅ | — | 輸入影片 |
| `--out` | ✅ | — | 輸出（會自動建上層資料夾） |
| `--threshold` | ✖ | `0.04` | 音量門檻，傳給 auto-editor 的 `--edit audio:threshold=` |
| `--margin` | ✖ | `"0.25sec,0.25sec"` | 每段語音前後保留秒數，支援前後不對稱如 `"0sec,0.1sec"` |
| `--temp-dir` | ✖ | 系統暫存 | 中間產物位置。**不要指到雲端同步資料夾**，會讓寫入保護失效 |

**調參方向**

- 起手：`--threshold 0.04 --margin "0.25sec,0.25sec"`
- **剪到字**（句首句尾被吃掉）→ `--threshold 0.02 --margin "0.5sec,0.5sec"`
- **剪太鬆**（停頓還在）→ `--threshold 0.05`，再不夠 `0.06`
- **要極俐落、開頭不留白** → `--threshold 0.06 --margin "0sec,0.1sec"`（實測可剪掉約 80%，依講話節奏而異）

**內部行為（知道就好，不用干預）**：腳本用 `Fraction` 精確比對 `avg_frame_rate` 與 `r_frame_rate`，
只要不相等就判定 VFR，先轉 CFR 再剪（否則 auto-editor 可能在影片中段開始輸出全黑畫面）。
螢幕錄影幾乎必然觸發這條，所以會多一次全片重編碼，**慢是正常的**。
全程在系統暫存區完成，成功才複製回目標路徑。

**跑完必做**：用 ffprobe 比對原長與新長，抽查開頭／中段／尾段的畫面與聲音，
回報「原長 MM:SS → 新長 MM:SS（剪掉 X.X%）」。**看到黑畫面就不要交付**，重跑。

## Step 3 — 轉字幕（八個子步驟，順序不可調換）

```
3-1 transcribe_groq.py     → _subtitles/raw.json     word-level 時間碼
3-2 resegment.py           → _subtitles/raw.srt      中文語感精準斷句
3-3 apply_vocab.py         → _subtitles/vocab.srt    機械詞彙替換（跨段引擎）
3-4 你親自逐段清字          → （在對話中判讀，先不寫檔）
3-5 find_dubious_terms.py  → _subtitles/dubious-terms.md
    🛑 STOP 1 ── 列出疑慮段落，停下等使用者勘誤
3-6 finalize_subtitles.py  → _subtitles/clean.srt    套用使用者的更正
3-7 validate_srt.py        ⛔ 硬關卡
3-8 srt_to_txt.py          → <video-id>.txt，並把 clean.srt 複製成 <video-id>.srt
```

四階段檔名（`raw.json → raw.srt → vocab.srt → clean.srt`）**務必保留**，這是可稽核的軌跡，出錯時能定位是哪一步壞的。

### 3-1 Groq 轉錄

**可以直接餵 `cut.mp4`，不需要先抽音訊。** 腳本內部會處理，超過 24 MB 會自動用 ffmpeg 壓成 16kHz/mono/32kbps 暫存 mp3 再上傳。

```bash
python "$SKILL_DIR/scripts/transcribe_groq.py" "working/<video-id>/<video-id>.cut.mp4" \
  --out "working/<video-id>/_subtitles/raw.json"
```

| 參數 | 必填 | 預設 |
|---|---|---|
| `audio` positional | ✅ | — |
| `--out` | ✖ | 同名 `.groq.json` |
| `--model` | ✖ | `whisper-large-v3-turbo` |
| `--language` | ✖ | `zh`（非中文內容改 `en`／`ja`／`ko`…） |
| `--prompt` | ✖ | 通用繁中提示 |
| `--prompt-file` | ✖ | 從文字檔讀 prompt。優先序 `--prompt` > `--prompt-file` > 預設 |
| `--temp-dir` | ✖ | 系統暫存目錄。大檔（>24 MB）壓縮時的暫存位置 |

- 把使用者的專有名詞放進 `--prompt` 或 `--prompt-file`，可明顯提高辨識率。
- Key 讀取順序（三層）：環境變數 `GROQ_API_KEY` → **目前工作目錄的 `.env`**（`GROQ_API_KEY=xxx`，`KEY=VALUE` 格式）
  → `~/.groq_api_key`（**整份檔案就是 key 本身**，沒有等號也沒有引號）。
  ⚠️ `.env` 讀的是**目前工作目錄**的那一份，不是 repo 根目錄的——從別的資料夾執行會讀不到，所以指令一律在專案根目錄下。
  ⚠️ 兩種檔案格式**不同**，不要互相照抄。
- 壓縮暫存位置：預設寫系統暫存目錄。**受限環境（只被允許寫專案目錄內）或系統暫存空間不足時**，
  改用 `--temp-dir "working/<video-id>/_tmp"` 指到專案內。
- 常見錯誤：**檔案過大時 Groq 回的是 `502` 不是 `413`**（被 Cloudflare 擋掉），錯誤訊息會誤導。`401` 多半是 key 尾端多了換行。

### 3-2 精準斷句

```bash
python "$SKILL_DIR/scripts/resegment.py" "working/<video-id>/_subtitles/raw.json" \
  --audio "working/<video-id>/<video-id>.cut.mp4" \
  --out "working/<video-id>/_subtitles/raw.srt"
```

| 參數 | 必填 | 預設 |
|---|---|---|
| `json_file` positional | ✅ | — |
| `--out` | ✅ | — |
| `--audio` | ✖ | 無。給了才跑 ffmpeg silencedetect 修段界留白，**必須是送去轉錄的同一支檔案** |
| `--silence-db` / `--silence-dur` | ✖ | `-35` / `0.25` |
| `--max-duration` / `--min-duration` | ✖ | `3.0` / `0.6` |
| `--max-chars` / `--soft-chars` | ✖ | `15` / `10` |

- 後四個常數是**為繁體中文口播調校**的。換語言、或使用者語速差很多（字幕過長或過碎）時才調。
- 切點優先序：強標點 `。！？!?…` > segment 邊界 > 弱標點 `，、；：` > 硬切。含兩層孤兒殘尾防護。
- 輸出時間碼會做單調化並把 <0.3s 的段拉長，**不完全等於 Whisper 原始 word timestamp**。不要對外宣稱 100% 一致。

### 3-3 機械詞彙替換

```bash
python "$SKILL_DIR/scripts/apply_vocab.py" "working/<video-id>/_subtitles/raw.srt" \
  --out "working/<video-id>/_subtitles/vocab.srt"
```

| 參數 | 必填 | 預設 |
|---|---|---|
| `src` positional | ✅ | — |
| `--out` | ✅ | — |
| `--vocab` | ✖ | 自動尋找 `config/vocab.json`；找不到就空表（不替換、exit 0） |

- 核心是**跨段替換引擎**：把所有段落接成長字串處理，命中跨段詞後按原長度比例分回各段，
  **保證段數／段號／時間碼完全不變**——這是硬關卡能過的前提。
- 詞表**順序即優先序，長詞必須排前面**。JSON 壞掉會 exit 1（設定檔壞掉不該被靜默略過），檔案不存在則靜默略過。

### 3-4 逐段清字（你親自做）

**先 Read `$SKILL_DIR/references/cleanup-rules.md`**，然後完整讀過 `vocab.srt`（不是抽樣看）。

五不可（違反即失敗）：① 不動時間碼 ② 不合併段落 ③ 不拆分段落 ④ 不搬移文字（第 5 段的話留在第 5 段）⑤ 不增刪語意。
應該做：修同音錯字、補全形標點、刪贅詞（「那個那個」刪掉、「對對對」留一個）。
刪完會變空段就保留原樣。發現 Whisper 斷句斷錯，**不要動**——時間碼正確比斷句完美重要。

> 標點一定要補。`srt_to_txt.py` 只在強標點處換段，沒補標點的話整份逐字稿會變成一大段。

### 3-5 撈疑慮術語 → 🛑 STOP 1

```bash
python "$SKILL_DIR/scripts/find_dubious_terms.py" "working/<video-id>/_subtitles/vocab.srt" \
  --out "working/<video-id>/_subtitles/dubious-terms.md"
```

| 參數 | 必填 | 說明 |
|---|---|---|
| `src` positional | ✅ | — |
| `--out` | ✅ | — |
| `--terms "a,b,c"` | ✖ | 自訂術語表。**是「完全取代」不是「附加」** |
| `--terms-file` | ✖ | 術語檔路徑，一行一詞。同樣是完全取代 |

優先序：`--terms` > `--terms-file` > 環境變數 `YTWF_DUBIOUS_TERMS` > `config/dubious-terms.txt` > 空表。

**🛑 STOP 1：** Read 產出的 `dubious-terms.md`，把每個疑慮段落（**段號 + 時間碼 + 原文 + 你的建議**）
列在對話中，**停下來問使用者怎麼改**。

- 不准自己猜人名、機構名、產品名、縮寫、數字。
- 可以給建議，但要標明是建議，等使用者確認。
- 使用者說「這些都對，不用改」也算通過——但你必須問過。

### 3-6 套用更正

```bash
python "$SKILL_DIR/scripts/finalize_subtitles.py" "working/<video-id>/_subtitles/vocab.srt" \
  --out "working/<video-id>/_subtitles/clean.srt" \
  --replace "舊字->新字" \
  --replace "390:AGE->Agent"
```
```powershell
python "$SkillDir/scripts/finalize_subtitles.py" "working/<video-id>/_subtitles/vocab.srt" `
  --out "working/<video-id>/_subtitles/clean.srt" `
  --replace "舊字->新字" `
  --replace "390:AGE->Agent"
```

| 參數 | 必填 | 說明 |
|---|---|---|
| `src` positional | ✅ | — |
| `--out` | ✅ | — |
| `--replace` | ✖ | 可重複多次 |
| `--replacements-file` | ✖ | TSV 內建表，預設找 `config/replacements.tsv` |

**兩種規則行為不同，這是最容易踩的坑：**

| 寫法 | 作用範圍 | 大小寫 | 詞界 |
|---|---|---|---|
| `"舊->新"`（全域） | 整份字幕 | **不敏感** | **沒有詞界限制** |
| `"390:舊->新"`（段號） | 只有第 390 段 | **敏感** | 同上，但範圍限縮到單段；**先於全域規則執行** |

> 全域規則沒有詞界，`Gem->Gems` 會把 `Gemini` 改成 `Gemsini`。
> **只要那個字可能誤傷別處，一律改用段號規則。**
> 反過來，若某個詞被 Whisper 切在兩段邊界上，段號規則吃不到，得用全域規則（它有跨段引擎）或拆成兩條段號規則。

### 3-7 時間碼硬關卡 ⛔

```bash
python "$SKILL_DIR/scripts/validate_srt.py" \
  --raw   "working/<video-id>/_subtitles/vocab.srt" \
  --clean "working/<video-id>/_subtitles/clean.srt"
```

- 兩個都是**必填的具名參數**，沒有 positional。`--raw` 一定是 `vocab.srt`、`--clean` 一定是 `clean.srt`。
- 檢查：段數一致 → 段號吻合、時間碼字串完全相同、clean 文字非空 → 格式 `\d{2}:\d{2}:\d{2},\d{3}`、`start ≤ end`、不與前段重疊。
- **exit code 非 0 → 立刻中止，回報差異給使用者，不得交付。**
- 段數不一致時腳本會提早 return，看不到後續問題——先把段數修對再重跑。

### 3-8 純文字稿

```bash
python "$SKILL_DIR/scripts/srt_to_txt.py" "working/<video-id>/_subtitles/clean.srt" \
  --out "working/<video-id>/<video-id>.txt"
cp "working/<video-id>/_subtitles/clean.srt" "working/<video-id>/<video-id>.srt"
```
```powershell
python "$SkillDir/scripts/srt_to_txt.py" "working/<video-id>/_subtitles/clean.srt" `
  --out "working/<video-id>/<video-id>.txt"
Copy-Item -LiteralPath "working/<video-id>/_subtitles/clean.srt" `
  -Destination "working/<video-id>/<video-id>.srt" -Force
```

## Step 4 — 產 10 個標題候選（🛑 STOP 3）

1. 讀 `working/<video-id>/<video-id>.txt`（**清字後的真實逐字稿，不是憑印象想像**）。
2. 讀 `$SKILL_DIR/references/marketing-spec.md`。
3. 產 **10 個**標題，四組策略各 2–3 個，並在每個標題後標註是哪一組：
   - 痛點／解放型
   - 教學／Know-how 型
   - 對比／反問型
   - 具體／案例型
4. 寫進 `working/<video-id>/titles.md`，同時把清單列在對話中。
5. **停下來等使用者選編號。不准自己挑，不准往下跑。**

## Step 5 — 建立輸出資料夾

使用者選定標題後：

1. 清洗不合法字元（**以 Windows 為最嚴格基準**）：`？！：／＼ ? ! : / \ < > | " *` 去除或換成全形等價字元。
2. 確保**不以空白或句點結尾**（Windows 會產生無法刪除的資料夾）。
3. 讀 `config/channel.json` 的 `AGENT_TAG`（讀不到＝空字串）。
4. 建 `output/<清洗後標題><AGENT_TAG>/`。

> **資料夾名加 tag，資料夾內的檔名不加。**
>
> **PowerShell 警告**：若 `AGENT_TAG` 含中括號（例如 ` [Claude]`），PowerShell 會把中括號當萬用字元，
> 所有 `Copy-Item` / `Move-Item` / `Remove-Item` / `Test-Path` **必須加 `-LiteralPath`**，
> 否則會**靜默找不到檔案**（不報錯，只是什麼都沒做）。bash 沒這問題，但含空白的路徑仍要雙引號。

## Step 6 — 產封面

### 生封面前 SOP（缺一不可，每一張封面都要重做一次）

1. **Read `assets/style/reference-thumbnails.png`** — 使用者頻道既有封面的拼圖。
   *檔案不存在（新頻道還沒有封面）就跳過這步，不要卡住。*
2. **Read `assets/style/cover-style.md`** — 色票、構圖、主題配色規則、prompt 範本。
3. **Read `assets/persona/<YOUR_PERSONA>.png`** — 人物基準照。
   **每次都要重新讀原始基準照。絕對不可以拿上一張生成的封面當輸入**——模型會放大誤差，越生越不像本人。
   這條規則程式不會強制，只有你會遵守。
4. 依主題決定強調色（看 `cover-style.md` 的對照表，或用 `channel.json` 的 `ACCENT_COLOR`）。
5. 寫 prompt，再呼叫 `draw.py`。

> **為什麼要先 Read 風格參考圖？** 因為 `draw.py --edit` **一次只能吃一張輸入圖**。
> 人物基準照與風格參考圖沒辦法同時傳進去，風格只能靠你先「看過」再用文字寫進 prompt。

### Prompt 範本

`{}` 是填空欄位。**只描述位置與場景，不要重新描述五官、髮型、服裝。**
你若在 prompt 裡說「穿藍色上衣」但基準照是黑外套，模型會妥協產生四不像。

```
YouTube 封面 16:9，{CHANNEL_NAME} 頻道 {CHANNEL_STYLE} 風格。本支影片主題為 {TOPIC}，採用 {ACCENT_COLOR} 主題配色。

背景：{BG_COLOR} 漸層底，{ACCENT_COLOR} 放射光線與粒子特效，細微網格紋理，科技未來感。

人物：畫面右側放置輸入基準照中的人物，姿勢為 {POSE}，表情自信微笑看向鏡頭，{ACCENT_COLOR} rim light 打在邊緣輪廓。人物樣貌、五官、髮型、服裝全部延續輸入的基準照，不要更動。

主視覺（左側中下方）：{TOPIC_VISUAL}，周圍有發光暈。

文字（左半邊）：
- 系列標籤（左上）：『{SERIES_LABEL}』白色細字
- 主標題（左中央）：『{TITLE_LINE_1}\n{TITLE_LINE_2}』兩行，{TITLE_COLOR} 超粗黑體中文，粗黑描邊 5px，佔畫面寬約 45%
- 副標題：『{SUBTITLE}』白色細字，兩側裝飾橫線

整體：高對比、教學頻道氣口。
不要：純白底、自然風景、寫實生活感、3D 浮雕字。
```

### 呼叫（Claude Code 版走 `draw.py`）

```bash
python skills/cover-image/draw.py "<你寫好的 prompt>" \
  --edit "assets/persona/<YOUR_PERSONA>.png" \
  --size 1536x1024 \
  --quality low \
  --name cover \
  --outdir "output/<標題><AGENT_TAG>"
```
```powershell
python skills/cover-image/draw.py "<你寫好的 prompt>" `
  --edit "assets/persona/<YOUR_PERSONA>.png" `
  --size 1536x1024 `
  --quality low `
  --name cover `
  --outdir "output/<標題><AGENT_TAG>"
```

| 參數 | 說明 |
|---|---|
| `prompt` positional | 你寫的 prompt |
| `--edit` | 人物基準照。**這就是人物一致性的來源，不要省略** |
| `--size` | 只支援 `1024x1024` / `1536x1024` / `1024x1536` / `auto`。**沒有真正的 16:9**，封面用 `1536x1024` |
| `--quality` | **預設就是 `low`，維持 low**。要升 medium/high 必須先問使用者（費用差 4～17 倍） |
| `--name` / `--outdir` | 輸出檔名前綴與目錄 |

**跑完必做（三件事）：**

1. `draw.py` 輸出**一定帶時間戳** `cover_<YYYYMMDD_HHMMSS>.png`，沒辦法直接產出 `cover.png`。
   **改名成 `cover.png`，並刪掉時間戳版本**，不要留殘檔。
2. 用 Read 工具**看一眼**成品，確認人物樣貌延續基準照、文字沒有錯字、主色正確、重要元素沒被裁切。
3. 不滿意就重生——**重生時一樣是餵原始基準照**，不是餵剛剛那張。

**必須在 repo 根目錄執行 `draw.py`**：它會從 cwd 讀 `.env`，`--outdir` 的相對路徑也是相對 cwd。

### 沒有人物基準照時的 fallback

`assets/persona/` 是空的（模板 clone 下來本來就沒有照片，使用者要自備）時：

1. 先問使用者要不要補一張半身去背 PNG（建議 ≥600px、均勻打光、穿著固定，只放一張）。
2. 使用者不想放照片、或想先跑完流程 → **拿掉整段 `--edit`，改生不含真人的主題封面**：
   純色／漸層底 + 大標題 + 主題示意圖（終端機視窗、流程圖、產品 mockup 等）。
3. **這種情況下絕對不可以宣稱封面「像本人」或「延續了人物形象」。** 明確告訴使用者這是無真人版本，
   之後補上基準照可以重生。

### 封面路線的其他注意事項

- 需要 `OPENAI_API_KEY`（環境變數 → cwd 的 `.env` → `~/.openai.env`，**這把是 `KEY=VALUE` 格式，和 Groq 那把不同**）。
- gpt-image-2 需要 OpenAI 完成 **Individual 驗證**。未驗證會回 `403 Organization must be verified`——
  這不是 key 打錯，別讓使用者白繞。
- `429 insufficient_quota` 是帳戶餘額為 0，不是速率限制。
- `draw.py` 的速率狀態放在 `~/.cache/draw-skill/`。看起來卡住時**不要刪那個目錄**去規避 API 限制，等它就好。

## Step 7 — 寫 metadata

**先 Read `$SKILL_DIR/references/marketing-spec.md`，一律以它為準。** 以下是最低要求：

依**清字後的 `.txt` 逐字稿**產出 `output/<標題><AGENT_TAG>/metadata.md`，至少含六區塊：

1. **10 個標題候選**，並標註使用者選定的那一個。
2. **影片描述 ≤300 字**：前兩行 Hook 必須吸睛 + 3 個關鍵知識點列點 + CTA。第一段的情緒要呼應選定標題的類型。
3. **社群貼文**（FB / IG / Threads）：**嚴禁任何 Emoji**、每段 ≤3 行、150–200 字、結尾一個能引發思考的互動問題。
4. **SEO 關鍵字 15–20 個** + **「YouTube 標籤欄位（直接複製）」**：主／次／長尾／競品各一份半形逗號分隔版，
   外加一份**「全部一次貼」整合版**，讓使用者能直接複製到後台。
5. **章節時間碼**（依字幕段落產生，建議性質）。
6. **上架前 checklist**：標題／封面／字幕／描述前 100 字含主關鍵字／章節／標籤／播放清單／社群同步。

素材必須呼應字幕真實內容，不要編造影片裡沒講的東西。

## Step 8 — 打包與自我檢查（長片 **5 檔**）

```
output/<標題><AGENT_TAG>/
├── <標題>.mp4        ← 從 working/<video-id>/<video-id>.cut.mp4 複製過來改名
├── <標題>.srt        ← clean.srt
├── <標題>.txt        ← 清字後逐字稿
├── cover.png
└── metadata.md
```

```bash
cp "working/<video-id>/<video-id>.cut.mp4" "output/<標題><AGENT_TAG>/<標題>.mp4"
cp "working/<video-id>/<video-id>.srt"     "output/<標題><AGENT_TAG>/<標題>.srt"
cp "working/<video-id>/<video-id>.txt"     "output/<標題><AGENT_TAG>/<標題>.txt"
```
```powershell
Copy-Item -LiteralPath "working/<video-id>/<video-id>.cut.mp4" `
  -Destination "output/<標題><AGENT_TAG>/<標題>.mp4" -Force
Copy-Item -LiteralPath "working/<video-id>/<video-id>.srt" `
  -Destination "output/<標題><AGENT_TAG>/<標題>.srt" -Force
Copy-Item -LiteralPath "working/<video-id>/<video-id>.txt" `
  -Destination "output/<標題><AGENT_TAG>/<標題>.txt" -Force
```

**長片自我檢查清單（逐項確認，不要憑印象打勾）**

- [ ] 資料夾名結尾是 `<AGENT_TAG>`（空字串也算通過），**資料夾內檔名沒有 tag**
- [ ] 5 個檔案齊全，且都能開啟
- [ ] 影片檔名等於 YouTube 標題（不含 tag）
- [ ] 影片時長與 Step 2 回報的一致，抽查三個時間點沒有黑畫面、有聲音
- [ ] `validate_srt.py` 通過（Step 3-7 的 exit 0）
- [ ] `cover.png` 存在、用 Read 看過、16:9、人物延續基準照（或已明確標示為無真人版）、主色正確
- [ ] **沒有殘留 `cover_<時間戳>.png`**
- [ ] `metadata.md` 含「全部一次貼」整合版標籤段
- [ ] `HANDOFF.md` 已更新

## Step 9 — 更新交班

更新 `<專案根>/HANDOFF.md`：完成項目、輸出資料夾位置、封面狀態、待使用者確認的事項、下一步。
寫得像給完全不知情的人看——不要假設下一個接手的人（或 agent）知道你做了什麼。

> 使用者沒有要短片的話，工作到這裡結束。

---

# 階段 2：短片（使用者要求才跑）

**前置條件（硬性）**：`working/<video-id>/<video-id>.cut.mp4` 與 `working/<video-id>/<video-id>.srt`
都存在，且 SRT 時間碼是對齊 **cut.mp4**（不是原始檔）。

## S1 — 讀完整字幕

**強制完整讀過 `working/<video-id>/<video-id>.srt`**，理解時間碼分布。
不准只看片段、只看開頭、或只看你覺得有趣的地方就下手抓亮點。

## S2 — 亮點偵測

逐段依七類檢核表給 0–3 分：痛點宣告／反問句／數字承諾／強斷言／轉折揭密／價值結算／行動指令。

## S3 — 三候選版本（🛑 STOP 2）

組三個版本，每版三幕結構：

| | Hook | Body | CTA |
|---|---|---|---|
| 長度 | ≤5 秒 | 60–100 秒，3–6 段（最多 8 段） | 5–15 秒 |

- A 痛點型／B 好奇型／C 承諾型，三版的 Hook 取向不同。
- **先以 60 秒為目標，上限 120 秒。**
- **每個切點必須對齊字幕段落邊界**，不准切到一句話中間。
- 寫進 `working/<video-id>/shorts-candidates.md`：三版的時間碼、三幕劇本、預估長度。
- **把三版列在對話中，停下來等使用者選 A/B/C。不准自己挑。**（使用者自己給時間碼也可以。）

## S4 — 切片組片

```bash
python "$SKILL_DIR/scripts/clip_cut.py" \
  --input-mp4 "working/<video-id>/<video-id>.cut.mp4" \
  --input-srt "working/<video-id>/<video-id>.srt" \
  --segments "00:00:08.500-00:00:13.200,00:00:45.100-00:01:30.800" \
  --out-dir "working/<video-id>/short-tmp/A" \
  --basename short \
  --max-duration 120.0
```

| 參數 | 必填 | 預設 |
|---|---|---|
| `--input-mp4` / `--input-srt` / `--segments` / `--out-dir` | ✅ | — |
| `--basename` | ✖ | `short`（輸出 `short.mp4` / `short.srt` / `short.txt`） |
| `--audio-fade` | ✖ | `0.0`（關閉）。切點聽起來太「硬」時設 `0.05` 通常就夠 |
| `--max-duration` | ✖ | `120.0`。**只警告不阻擋**，超長還是會照跑，靠你把關 |

- 時間格式支援 `HH:MM:SS`、`HH:MM:SS.mmm`、`HH:MM:SS,mmm`、`MM:SS`、`SS`。
- 段落會**自動依起始時間排序** → 做不到「把後面的段搬到前面當 hook」的非線性重組。這是限制不是 bug。
- 段落格式錯、結束 ≤ 開始、段重疊、超出片長 → 直接 exit 1。
- 一律重新編碼（不能 `-c copy`）：切點通常不在 keyframe，stream copy 會出現開頭黑畫面。**慢是正常的。**
- **輸出檔名只靠 `--out-dir` 或 `--basename` 區分**。做 A/B/C 三候選時務必給不同的 out-dir，否則第二次會覆蓋第一次。

## S5 — 加結尾字卡

```bash
python "$SKILL_DIR/scripts/add_end_card.py" \
  --input-mp4 "working/<video-id>/short-tmp/A/short.mp4" \
  --output-mp4 "working/<video-id>/short-tmp/A/short_with_card.mp4" \
  --duration 3.0
```

| 參數 | 必填 | 預設 |
|---|---|---|
| `--input-mp4` / `--output-mp4` | ✅ | — |
| `--duration` | ✖ | `3.0` 秒 |
| `--text` | ✖ | `完整影片請見說明欄`（也可用 `channel.json` 的 `END_CARD_TEXT`） |
| `--font` | ✖ | 字型**檔案路徑**（不是字型名稱）。優先序：`--font` > 環境變數 `YTWF_FONT` > `channel.json` 的 `FONT_PATH` > 平台內建 fallback |
| `--font-size` | ✖ | `0` ＝依影片高度自動換算（1080p 約 72） |
| `--bg-color` / `--text-color` | ✖ | `0x000000` / `0xFFFFFF`，支援 `#RRGGBB` |
| `--border-color` / `--border-width` | ✖ | `0x000000` / `0`（不描邊） |

- 字卡畫布的解析度／fps／pix_fmt／音訊參數**一律沿用輸入影片**，確保 concat 不會失敗。
- 需要 ffmpeg 帶 `drawtext`（libfreetype）。缺少時腳本會明確報錯並給安裝指令。
- 找不到中文字型時腳本會 exit 1 並列出嘗試過的路徑——**這是刻意的，總比默默畫出豆腐字好**。

**輸出 `short_with_card.mp4` ＝ 16:9 乾淨版（交付檔之一）。**

## S6 — 燒字幕

```bash
python "$SKILL_DIR/scripts/burn_subtitles.py" \
  "working/<video-id>/short-tmp/A/short_with_card.mp4" \
  "working/<video-id>/short-tmp/A/short.srt" \
  "working/<video-id>/short-tmp/A/short_subtitled.mp4"
```

**三個位置參數，順序固定：`input_mp4` `srt` `output_mp4`。**

| 參數 | 預設 | 說明 |
|---|---|---|
| `--font-name` | 依平台自動選 | 字型**名稱**（不是檔名），必須是系統實際存在的字型。傳 `""` 停用 |
| `--font-size` | `0` | ASS 座標單位（畫布 384×288 等比縮放）。`0` ＝沿用 ffmpeg 預設，短片建議 20–24 |
| `--fonts-dir` | 無 | 字型沒裝進系統時，把字型檔放這裡再搭配 `--font-name` |
| `--force-style` | 無 | 附加的 libass 設定，與前兩者衝突時以本參數為準 |
| `--crf` | `20` | 數字越小畫質越好、檔案越大 |

> **【降級規則，務必遵守】** 燒完一定要實際看一眼輸出畫面。
> 若出現豆腐字（□□□）代表系統沒有該字型——**ffmpeg 這時仍然回傳 exit 0，不會報錯**。
> 遇到這種情況：改為交付**外掛 SRT 字幕檔**並註明未燒錄，
> **不可宣稱已完成燒錄**，也不可把豆腐字的影片當成品交出去。

**輸出 `short_subtitled.mp4` ＝ 16:9 字幕版（交付檔之一）。**

## S7 — 轉 9:16 直式

```bash
python "$SKILL_DIR/scripts/make_vertical.py" \
  "working/<video-id>/short-tmp/A/short_subtitled.mp4" \
  --out "working/<video-id>/short-tmp/A/short_916.mp4" \
  --crf 20
```

| 參數 | 必填 | 預設 |
|---|---|---|
| `input` positional | ✅ | — |
| `--out` | ✅ | — |
| `--crf` | ✖ | `20` |
| `--audio-bitrate` | ✖ | `192k` |
| `--width` / `--height` | ✖ | `1080` / `1920`（必須是偶數，H.264 限制） |
| `-v` / `--verbose` | ✖ | 印出完整 ffmpeg 指令與完整 stderr。**失敗時用這個重跑再看錯誤** |

- 模糊背景填充、**內容不裁切**：背景放大裁切後套 gblur，前景等比縮放置中疊上。
- 輸出後會用 ffprobe 硬驗證解析度必須符合，不符就 exit 1。
- **輸入必須是已燒字幕版**（S6 的輸出），字幕才會跟著前景等比縮放，不用重燒。

**輸出 `short_916.mp4` ＝ 9:16 直式版（Shorts 發布用，交付檔之一）。**

## S8 — 短片標題（🛑 STOP 3）

產 **3 個**更短、更聳動的候選（每個 ≤40 字）→ 寫進 `working/<video-id>/short-titles.md`
→ 列在對話中 → **停下等使用者選**。

## S9 — 短片 metadata

**Read `$SKILL_DIR/references/marketing-spec.md` 的「短片差異」章節**並套用其覆寫規則。重點：

- 標題 **3 個**（不是 10 個）
- 描述 **≤150 字**，前 50 字最關鍵
- 開頭 3 個 Hashtag，**`#Shorts` 必備**（另加 `channel.json` 的 `CHANNEL_TAG`）
- YouTube 標籤整合版**結尾補上 `Shorts,短影片`**（繁中頻道慣例，非中文頻道請調整）
- 社群貼文更短更挑釁（Reels／TikTok 口吻），**仍然禁 Emoji**
- **不需要**章節時間碼

## S10 — 打包與自我檢查（短片 **7 檔**）

```
output/<短片標題><AGENT_TAG> (Short)/
├── <短片標題>.mp4              ← short_with_card.mp4（16:9 乾淨版）
├── <短片標題>_字幕版.mp4        ← short_subtitled.mp4
├── <短片標題>_直式9x16.mp4      ← short_916.mp4
├── <短片標題>.srt              ← clip_cut 重編過的 short.srt
├── <短片標題>.txt              ← short.txt
├── cover.png                   ← 16:9，與長片共用樣板與人物基準照
└── metadata.md
```

**短片自我檢查清單**

- [ ] 7 個檔案齊全，且都能開啟
- [ ] 資料夾名結尾是 `<AGENT_TAG> (Short)`
- [ ] 總長 ≤120 秒（目標 60 秒內），Hook ≤5 秒
- [ ] **每個切點都對齊字幕段落邊界**，沒有切到句子中間
- [ ] 字幕版實際看過，**不是豆腐字**（是的話依降級規則改交付外掛 SRT）
- [ ] 直式版解析度確認為 1080×1920，內容沒被裁切
- [ ] `metadata.md` 含 `#Shorts`，標籤整合版結尾有 `Shorts,短影片`
- [ ] 標題 ≤40 字
- [ ] `cover.png` 存在、沒有殘留時間戳檔
- [ ] `HANDOFF.md` 已更新

跑完同樣要**更新 `HANDOFF.md`**（同 Step 9）。

---

## 失敗處理

| 狀況 | 處置 |
|---|---|
| 找不到 Groq key | 停在字幕步驟，告訴使用者三個安全位置（環境變數 `GROQ_API_KEY`、專案根目錄的 `.env`、或 `~/.groq_api_key`）。**不要請使用者把 key 貼在對話中。** |
| 大檔壓縮時寫不進暫存目錄 | 受限環境下系統暫存可能不可寫。改用 `--temp-dir "working/<video-id>/_tmp"` 把暫存指到專案內再重跑。 |
| Groq 回 502／檔案仍過大 | 這通常是檔案超過上限被擋掉，不是伺服器故障。切成有重疊的小段分別轉錄再合併時間碼，不要壓到難以辨識的音質。 |
| 剪完出現黑畫面 | 不要交付。確認 VFR→CFR 有跑到，重剪後抽查多個時間點。 |
| `validate_srt.py` 不過 | 中止交付，把差異（段數、哪一段時間碼不同）回報給使用者。**不得硬出。** |
| 燒中文字幕變豆腐字 | 檢查 ffmpeg 是否含 `subtitles`（libass）與字型；仍失敗就交付外掛 SRT 並註明未燒錄。 |
| 封面 `403 Organization must be verified` | 這是 OpenAI 帳號未完成 Individual 驗證，不是 key 錯。告訴使用者去 platform 完成驗證。 |
| `assets/persona/` 沒有照片 | 走 Step 6 的 fallback（無真人主題封面），**明確說明不是真人版**。 |
| 雲端同步資料夾寫入不穩、檔案「消失」 | 保留系統暫存區的成功產物，確認大小與時長後再複製回專案；不要把 `--temp-dir` 指到同步資料夾。 |
| 使用者中途打斷或改需求 | 立刻停下目前階段，依最新指示續跑。**不要跨越任何 STOP 關卡去追進度。** |

---

## 踩坑速查

- 多數腳本（含 `resegment.py`）寫檔前都會自動建立上層目錄，**只有 `apply_vocab.py` 與 `srt_to_txt.py` 不會**——輸出資料夾不存在時是這兩支會失敗。先建好 `_subtitles/` 一勞永逸。
- `transcribe_groq.py` 的 `.env` 是從**目前工作目錄**讀的，跑到別的目錄就讀不到 key。
- `find_dubious_terms.py --terms` 是**完全取代**不是附加，給了之後設定檔的詞表整個作廢。
- `finalize_subtitles.py` 的全域規則**大小寫不敏感且無詞界**，會誤傷（`Gem->Gems` 把 `Gemini` 變 `Gemsini`）→ 用段號規則。
- 跨段替換是**按原字數比例**分回各段的，新舊字數差很多時斷點會不自然。這是為了保住段數與時間碼付的代價。
- `clip_cut.py` 輸出檔名固定，同一個 `--out-dir` 跑第二次直接覆蓋。
- `make_vertical.py` 失敗時預設只印 stderr 末段，加 `-v` 重跑看完整訊息。
- `draw.py` 對 cwd 極度敏感（`.env`、`--outdir` 相對路徑都相對 cwd）→ **在 repo 根目錄執行**。
- SRT 讀取一律容忍 BOM、寫出不帶 BOM。使用者用 Windows 編輯器另存 UTF-8 with BOM 再回流不會壞。
- `$SKILL_DIR/scripts/test_cross_segment.py` 是給開發者跑的單元測試，**不是工作流的一部分**，日常不用執行。
