# CLAUDE.md — YouTube 影片自動化工作流（Claude Code 專案契約）

> **你是 Claude Code。動手之前，依序讀這兩份：**
>
> 1. **`HANDOFF.md`** — 上一次做到哪、目前卡在哪、下一步是什麼。**不讀就開工＝重做別人已經做完的事。**
> 2. **`skills/youtube-video-workflow/SKILL.md`** — 完整操作手冊：每一步的指令、參數、輸入輸出檔名。
>
> 本檔是**專案契約**（規範、鐵則、目錄約定）；`SKILL.md` 是**操作手冊**（怎麼下指令）。
> 兩者衝突時：**規範以本檔為準，指令參數以腳本實際的 `--help` 為準。**

---

## 專案簡介

這是一條 **YouTube 影片自動化生產線**。使用者把原始影片丟進 `raw/`，Agent 接力完成：

1. **智能剪口播** — auto-editor 去靜音，得到純人聲版本
2. **語音轉字幕** — Groq Whisper 產 word-level 時間碼 → 精準斷句 → 詞彙替換 → 逐段清字 → 硬關卡驗證
3. **生 10 個標題候選** → **停下來等使用者挑一個**
4. **以選定標題建資料夾，產出**：封面圖、YouTube 描述、社群貼文、SEO 關鍵字與標籤
5. **打包交付** — 影片、字幕、純文字稿、封面、文案一份齊全
6. **（選用）短片階段** — 從長片字幕抓亮點，剪 ≤2 分鐘短片，含結尾字卡、燒字幕、9:16 直式版

最終交付：`output/<YouTube 標題>/` 一個資料夾內含完整上架素材包。

---

## 開工三步（每次對話開始都要做）

```bash
# 1. 讀交班檯：上次做到哪
#    Read HANDOFF.md

# 2. 環境自檢：ffmpeg / auto-editor / API key / 中文字型 / config 是否就緒
python scripts/check-env.py

# 3. 讀操作手冊
#    Read skills/youtube-video-workflow/SKILL.md
```

`check-env.py` 只有在**真的不能跑**（Python < 3.10、缺 ffmpeg/ffprobe、缺 auto-editor）時才回非 0；
`[WARN]` 不擋流程（例如還沒設 API key，但剪片步驟本來就不需要 key）。

---

## 資料夾結構

```
<repo 根>/
├── CLAUDE.md                # 本檔：專案契約（Claude Code 先讀）
├── HANDOFF.md               # 交班檯：目前狀態／下一步（每次收工必更新）
├── README.md                # 給人看的說明：這是什麼、能做什麼
├── SETUP.md                 # 安裝、API key、個人化清單、第一次跑的流程
├── requirements.txt         # pip 依賴（auto-editor / openai）
├── .env.example             # API key 範本（複製成 .env 後填值）
├── .gitignore
│
├── config/                  # 你的個人設定（程式裡零硬編碼，全部外移到這裡）
│   ├── README.md            # 四個設定檔的格式、優先序、三個踩坑說明
│   └── *.example.*          # 範本；複製成同名去掉 .example 的檔案才會生效
│
├── raw/                     # 使用者放原始影片素材：raw/<video-id>/原始.mp4
├── working/                 # 中間產物：剪好的片、四階段字幕、標題候選（不進 git）
├── output/                  # 最終交付：output/<標題>/ 一支影片一個資料夾（不進 git）
│
├── assets/
│   ├── persona/             # 你的人物基準照（自備，不進 git；沒有就走無真人封面）
│   └── style/               # 封面風格指南 cover-style.md、頻道封面參考圖（自備）
│
├── docs/
│   └── WORKFLOW.md          # 工作流全貌：每一步的輸入輸出與踩坑總表
│
├── scripts/
│   ├── check-env.py         # 環境自檢（開工第一件事）
│   └── quick_validate.py    # repo 自我檢查：SKILL.md、設定範本、個資殘留掃描
│
└── skills/
    ├── youtube-video-workflow/
    │   ├── SKILL.md         # 總控說明書：長片 9 步 + 短片 10 步的完整指令
    │   ├── references/      # 清字規則、行銷規格、可攜安裝說明
    │   └── scripts/         # 14 支腳本，全部標準庫（auto-editor 是唯一外部工具）
    └── cover-image/
        └── draw.py          # 封面生成（OpenAI gpt-image-2）
```

> `raw/`、`working/`、`output/` 只保留 `.gitkeep`，內容一律不進版控。詳見 `.gitignore`。

---

## 工作流摘要

> **完整指令與參數看 `skills/youtube-video-workflow/SKILL.md`；每一步的輸入輸出與踩坑看 `docs/WORKFLOW.md`。**
> 下面只是讓你知道整條路長什麼樣子、以及絕對不能跳過的關卡。

### 長片（階段 1，必跑）

| Step | 做什麼 | 產出 |
|---|---|---|
| 0 | 環境自檢 | `check-env.py` exit 0 |
| 1 | 建工作空間（`working/<video-id>/_subtitles/` **要先手動建**） | 空資料夾 |
| 2 | 智能剪口播：**先剪 45 秒樣本給使用者確認參數**，再剪全片 | `<video-id>.cut.mp4` |
| 3 | 轉字幕鏈（8 個子步驟，**順序不可調換**） | `clean.srt` + `.txt` |
| 4 | 產 **10 個**標題候選 | `titles.md`（🛑 等使用者選） |
| 5 | 用選定標題建輸出資料夾 | `output/<標題>/` |
| 6 | 產封面 | `cover.png` |
| 7 | 寫 metadata（描述／社群／SEO 標籤） | `metadata.md` |
| 8 | 打包 **5 個檔案** + 自我檢查 | 交付包 |
| 9 | 更新 `HANDOFF.md` | 交班 |

**Step 3 的字幕鏈（跳步就會壞）：**

```
transcribe_groq.py  → _subtitles/raw.json    （Groq Whisper，word-level 時間碼）
resegment.py        → _subtitles/raw.srt     （依語感精準斷句）
apply_vocab.py      → _subtitles/vocab.srt   （機械詞彙替換，跨段引擎）
Agent 逐段清字        （在對話中判讀，不寫檔；規則見 references/cleanup-rules.md）
find_dubious_terms.py → _subtitles/dubious-terms.md
   🛑 STOP 1 —— 列出疑慮術語，等使用者勘誤
finalize_subtitles.py → _subtitles/clean.srt （套用使用者更正）
validate_srt.py       ⛔ 硬關卡
srt_to_txt.py         → <video-id>.txt
```

**長片交付 5 檔**：`<標題>.mp4`／`.srt`／`.txt`／`cover.png`／`metadata.md`

### 短片（階段 2，使用者要求才跑）

前置條件：長片的 `cut.mp4` 與 `clean.srt` 都已存在（時間碼必須對齊 `cut.mp4`）。

```
讀完整字幕 → 亮點評分 → 三候選版本（🛑 STOP 2）
→ clip_cut.py → add_end_card.py → burn_subtitles.py → make_vertical.py
→ 3 個短片標題（🛑 STOP 3）→ metadata → 打包 7 檔
```

**短片交付 7 檔**：`<標題>.mp4`（16:9 乾淨版）／`_字幕版.mp4`／`_直式9x16.mp4`／`.srt`／`.txt`／`cover.png`／`metadata.md`

---

## 🛑 行為契約：三個 STOP 關卡 + 一個硬關卡

**這四條是整套工作流最重要的部分。程式不會強制執行，全靠你遵守。**

| 關卡 | 位置 | 等什麼 | 違反的後果 |
|---|---|---|---|
| 🛑 **STOP 1** | 長片字幕鏈 `find_dubious_terms` 之後 | 把疑慮術語**逐條列在對話中**，等使用者勘誤 | 你自己猜人名／產品名 → 字幕出錯而且沒人知道 |
| 🛑 **STOP 2** | 短片三候選版本 | 等使用者選 A／B／C | 剪出使用者不要的短片，白燒一次編碼 |
| 🛑 **STOP 3** | 長片 10 個標題、短片 3 個標題 | 等使用者選編號 | 資料夾一旦建立，後面所有檔名都跟著錯 |
| ⛔ **硬關卡** | `validate_srt.py` 回傳非 0 | 無 | **立刻中止交付、回報差異、不得硬出成品** |

> 措辭要明確：**不准自己挑、不准「先往下做等等再問」、不准為了流暢而跳過。**
> 停下來問一句的成本，遠低於整支影片重做。

---

## ⚠️ 五條鐵則（做錯就整條重來）

1. **先剪片、再轉字幕。** 對原始檔轉字幕再去剪片，時間碼會全部錯位——這是本工作流最常見的致命錯誤。
2. **清字時不准動時間碼、不准改段數。** raw 幾段，clean 就是幾段；不合併、不拆分、不搬移文字。
   這是 `validate_srt.py` 能過的前提。詳細規則見 `skills/youtube-video-workflow/references/cleanup-rules.md`。
3. **短片鏈順序不可調換**：`clip_cut → add_end_card → burn_subtitles → make_vertical`。
   字卡要在燒字幕**之前**加（否則字卡上會被燒到字幕）；直式版必須用**已燒字幕版**當輸入。
4. **短片切點一律對齊字幕段落邊界**，不准切在一句話中間。
5. **燒字幕出現豆腐字（□□□）時 ffmpeg 仍會回 exit 0。** 燒完必須自己看過畫面；
   確認失敗就改交付外掛 SRT，**不可宣稱已燒錄**。

---

## 封面規範

### 1. 人物基準照（最高優先序）

- 人物照放在 `assets/persona/<YOUR_PERSONA>.png`，**它不在 repo 裡**（`.gitignore` 已擋，肖像不進版控），
  使用者必須自備一張半身去背 PNG。
- 生封面時帶 `--edit assets/persona/<YOUR_PERSONA>.png`，gpt-image-2 會延續臉、髮型、體型、穿著。
- **每一次生封面都必須重新讀取這張原始基準照。**
  **絕對不可以拿上一張已生成的封面（或任何衍生圖）當 `--edit` 輸入**——
  模型會逐代放大誤差，人物越生越不像，而且**沒有任何錯誤提示**。
- **沒有人物照怎麼辦**：生一張不含真人的主題封面，或請使用者補圖。
  **不得憑空聲稱成品「像本人」。**

### 2. 生封面前的 SOP（缺一不可，每次都要重做）

1. `Read assets/style/reference-thumbnails.png` — 看頻道既有封面參考圖
   （**新頻道還沒有這張圖就跳過這步**，不要卡在這裡）
2. `Read assets/style/cover-style.md` — 色票、構圖、主題配色規則、prompt 範本
3. `Read assets/persona/<YOUR_PERSONA>.png` — **每次重新讀原始基準照**
4. 依主題決定強調色（見 `cover-style.md` 的「主題 → 主色」對照表）
5. 寫 prompt → 呼叫 `draw.py`

### 3. 呼叫方式

```bash
python skills/cover-image/draw.py "<你的 prompt>" \
  --edit "assets/persona/<YOUR_PERSONA>.png" \
  --size 1536x1024 --quality low --name cover \
  --outdir "output/<標題>"
```

- **品質一律 `low`。** 除非使用者明確要求 medium／high（要印出來、要最好品質），
  否則不要自作主張升級——每升一階都是好幾倍的錢。
- `--size` 只支援 `1024x1024` / `1536x1024` / `1024x1536` / `auto`，**沒有真正的 16:9**。封面用 `1536x1024`。
- `draw.py` 的輸出**一定帶時間戳**（`cover_<YYYYMMDD_HHMMSS>.png`）。
  跑完要**改名成 `cover.png` 並刪掉時間戳版本**，交付資料夾內不可留殘檔。
- `draw.py` 對工作目錄敏感（讀 cwd 的 `.env`、`--outdir` 相對路徑也相對於 cwd）→ **在 repo 根目錄執行**。

### 4. Prompt 撰寫鐵則

**只描述位置與場景，不要重新描述人物的五官、髮型、穿著。**
一旦在 prompt 裡重述外觀（例如寫「藍色上衣」但基準照是黑外套），模型會兩邊妥協，
生出四不像。範本見 `assets/style/cover-style.md`。

> 規則衝突時的優先序：**人物基準照 > 風格指南 > 個別影片的 prompt 變化**

---

## 設定檔 `config/`

程式裡**沒有任何硬編碼的個人詞彙**，全部外移到 `config/`。
repo 只放 `*.example.*` 範本，**複製成去掉 `.example` 的檔名才會生效**。

| 檔案 | 誰讀它 | 作用 | 讀不到時 |
|---|---|---|---|
| `vocab.json` | `apply_vocab.py` | 機械詞彙替換表（固定會被聽錯的專有名詞） | 空表 → 完全不替換 |
| `dubious-terms.txt` | `find_dubious_terms.py` | 要盯的專有名詞清單，用來撈疑慮段落 | 空表 → 報表 0 筆 |
| `replacements.tsv` | `finalize_subtitles.py` | 每次都要套的人工更正表 | 空表 → 只套指令列的 `--replace` |
| `channel.json` | Agent（寫封面 prompt／字卡／metadata 時） | 頻道名、`AGENT_TAG`、強調色、`FONT_PATH`、`END_CARD_TEXT` | 用中性預設值 |

**共同原則：檔案不存在 ＝ 該功能不啟用。** 腳本會印一行 `[INFO]` 然後照常往下跑，
**不報錯、exit code 仍是 0**。所以使用者可以先什麼都不設定就把整條流程跑完。
（例外：設定檔**存在但格式壞掉**會明確報錯 exit 1 —— 那是「設定壞了」不是「沒設定」。）

格式細節、優先序、三個必讀的踩坑（順序即優先序／單字全域替換的風險／跨段比例分配的代價）
全部寫在 **`config/README.md`**，改設定前先讀它。

### 輸出資料夾與 `AGENT_TAG`

- 預設 `AGENT_TAG` 是**空字串**，輸出就是 `output/<標題>/`。
- 若使用者在 `config/channel.json` 設了 tag（原始設計是為了比較不同 AI 代理人的產出），
  資料夾變成 `output/<標題> [Tag]/`，短片是 `output/<短片標題> [Tag] (Short)/`。
  **只有資料夾加 tag，裡面的檔名不加。**
- **資料夾命名清洗**：移除或以全形字元取代 `？！：／＼ ? ! : / \ < > | " *`，
  且**不以空白或句點結尾**（Windows 會產生無法刪除的資料夾）。以 Windows 為最嚴格基準。
- ⚠️ 方括號在 PowerShell 是萬用字元：資料夾名含 `[...]` 時，
  `Copy-Item`／`Move-Item`／`Test-Path` 一律要加 `-LiteralPath`，否則**靜默找不到檔案**。

---

## 語言與風格

- 所有回應、文件、commit 訊息一律使用**繁體中文**；程式碼變數名維持英文，註解用繁體中文。
- 動手改東西前**先確認計畫**，優先保留原有資料結構。
- 交付文案（描述、社群貼文、SEO）一律依 `skills/youtube-video-workflow/references/marketing-spec.md`，
  **先 Read 它再寫**，不要憑印象。

---

## 🔑 API Key 政策（不可協商）

本工作流最多需要兩把 key：`GROQ_API_KEY`（字幕，必要）、`OPENAI_API_KEY`（封面，需要生圖時才要）。

- **只從環境變數或使用者家目錄的檔案讀取。** 腳本已實作這套優先序，你不需要也不准另闢蹊徑。
- **絕對不准把 key 寫進 repo 內的任何檔案**（`.env` 已被 `.gitignore` 擋掉，但你仍不該去寫它）。
- **絕對不准在對話、log、錯誤訊息、截圖說明中複述 key 的內容**——包含「只顯示前幾碼」也不行。
  需要確認時，只回報「有／沒有」與「來自哪個來源」，`check-env.py` 就是這樣做的。
- 兩把 key 的檔案**格式不同**，這是最常見的搞混點：
  - `~/.groq_api_key` → **整份檔案就是 key 本身**（純文字，不要寫 `KEY=...`）
  - `~/.openai.env` → **`KEY=VALUE` 格式**（`OPENAI_API_KEY=...`）
- `.env` 讀的是**目前工作目錄**，不是 repo 根 → 一律在 repo 根目錄執行指令。
- 提醒使用者：key 檔不要放在雲端同步資料夾內。

### 隱私告知（必須主動說，不要等使用者問）

- 用 Groq 轉字幕時，**完整音訊會上傳到 Groq 的雲端服務**。
- 用 `--edit` 生封面時，**人物基準照會上傳到 OpenAI**。

影片內容若涉及個資、未公開資料或敏感議題，**先停下來取得使用者同意再上傳**。
不接受的話，字幕可改用本地 Whisper（較慢、無 word-level 時間碼，需跳過 `resegment.py`）。

---

## 收工：更新 `HANDOFF.md`

**每次工作結束前都要更新 `HANDOFF.md`**，寫得像給一個完全不知道前情的陌生人看。至少交代：

- 這次做完了什麼、產出檔案在哪個路徑
- 目前卡在哪一個 STOP 關卡、在等使用者的什麼回覆
- 下一步具體要做什麼指令
- 有沒有已知問題或待審事項

規則寫在 `HANDOFF.md` 檔頭：**只保留最近 3 個狀態**，更舊的搬到 `HANDOFF-archive.md`。

> 收工前也建議跑一次 `python scripts/quick_validate.py`：
> 檢查 SKILL.md 引用的腳本是否都在、設定範本是否齊全、有沒有個人資訊殘留在檔案裡。
