# 改成你自己的工作流

這份文件回答一個問題：**這條工作流是別人的，我要怎麼把它變成我的？**

分成三種讀法：

- **趕時間** → 只讀〈[10 分鐘個人化清單](#1-10-分鐘個人化清單)〉，照表改完就能跑。
- **想改得更深** → 讀〈[四層架構](#2-這個工作流由哪幾層組成)〉搞懂「改哪一層會影響什麼」，再看〈[常見改造情境](#3-常見改造情境)〉。
- **改壞了怕交不出來** → 直接跳〈[改動的安全邊界](#5-改動的安全邊界)〉，那一節寫的是「哪些東西改了會被硬關卡擋下來」。

---

## 目錄

1. [10 分鐘個人化清單](#1-10-分鐘個人化清單)
2. [這個工作流由哪幾層組成](#2-這個工作流由哪幾層組成)
3. [常見改造情境](#3-常見改造情境)
   - [3-1 我不做 YouTube，我要做 Podcast / 線上課程 / 會議記錄](#3-1-我不做-youtube我要做-podcast--線上課程--會議記錄)
   - [3-2 我的內容是英文（或其他語言）](#3-2-我的內容是英文或其他語言)
   - [3-3 我不要自動剪靜音](#3-3-我不要自動剪靜音)
   - [3-4 我不要 AI 生封面](#3-4-我不要-ai-生封面)
   - [3-5 我要換掉 Groq，改用本地 Whisper](#3-5-我要換掉-groq改用本地-whisper)
   - [3-6 我要加一步「自動上傳 YouTube」](#3-6-我要加一步自動上傳-youtube)
   - [3-7 我要改成別的 AI Agent](#3-7-我要改成別的-ai-agent)
4. [`config/channel.json` 完整欄位說明](#4-configchanneljson-完整欄位說明)
5. [改動的安全邊界](#5-改動的安全邊界)
6. [貢獻回來](#6-貢獻回來)

---

## 1. 10 分鐘個人化清單

> 這張表只列**你一定要改的**。改完就能跑第一支影片；其他細節可以邊用邊調。
> 全部改完後跑一次 `python scripts/check-env.py`，再跑 `python scripts/quick_validate.py` 確認沒有殘留。

| # | 檔案 / 位置 | 現在是什麼 | 改成什麼 | 不改會怎樣 |
|---|---|---|---|---|
| 1 | `assets/persona/` | **空的**（只有 `README.md` 與 `.gitkeep`） | 放一張你自己的半身去背 PNG，例如 `assets/persona/<YOUR_PERSONA>.png`；建議 ≥600px、均勻打光、穿著固定，**只放一張** | 封面步驟必定失敗：`--edit` 指到不存在的檔案。這是新使用者第一個會卡住的地方 |
| 2 | `assets/style/cover-style.md` | 一份**範例**風格指南（色票、構圖、prompt 範本都是佔位符） | 整份改寫成你自己的視覺規範：品牌色、字體感覺、主標排版、要／不要出現的元素 | 你的封面會長得像範例，不像你的頻道；主色與主題的對照表對你毫無意義 |
| 3 | `assets/style/reference-thumbnails.png` | **不存在**（只有一份說明用的 README） | 自己截 9–12 張你頻道既有封面，拼成一張圖放這裡 | 生封面 SOP 第一步（Read 參考圖）會找不到檔案。**新頻道還沒有封面就跳過這步**，改為在 `cover-style.md` 用文字把風格寫清楚 |
| 4 | `config/channel.json` | **不存在**（只有 `channel.example.json`） | `cp config/channel.example.json config/channel.json`，填頻道名、標籤、主色、字卡文案、中文字型路徑（欄位說明見[第 4 節](#4-configchanneljson-完整欄位說明)） | 字卡會用內建預設文案；字型找不到時字卡會失敗或畫出方塊；Agent 寫 metadata 時沒有你的頻道資訊可用 |
| 5 | `config/vocab.json` | **不存在**（只有 `vocab.example.json`，內含通用 AI／開發工具詞） | `cp config/vocab.example.json config/vocab.json`，刪掉你用不到的、加進**你的**專有名詞（品牌名、產品名、常被聽錯的術語） | 不會報錯，只是完全不做機械替換 —— 每支影片都要手動修同樣那幾個詞 |
| 6 | `config/dubious-terms.txt` | **不存在**（只有 `dubious-terms.example.txt`） | `cp config/dubious-terms.example.txt config/dubious-terms.txt`，換成你會念到、但不確定 Whisper 有沒有聽對的詞（人名、公司名、產品名） | 🛑 STOP 1 的疑慮報表永遠是 0 筆，等於這道人工勘誤關卡形同虛設 |
| 7 | `HANDOFF.md` | 一份**空骨架** | 每次工作結束前更新「目前狀態／下一步」。如果你是從別人的 repo 接手，先確認裡面沒有前一位使用者的工作日誌 | 多個 agent（或你隔一週回來）接手時不知道上次做到哪，重複勞動或做錯步驟 |
| 8 | `README.md` / `CLAUDE.md` 裡的 repo 連結與專案名 | 模板自己的 URL 與名稱 | 換成 `<YOUR_GITHUB_USER>/<YOUR_REPO>` 與你的專案名 | clone 指令、issue 連結全部指向別人的 repo |
| 9 | API Key | 尚未設定 | `GROQ_API_KEY`（字幕，必要）＋ `OPENAI_API_KEY`（封面，Claude 版必要）。設定方式見 `SETUP.md` | 字幕步驟直接中止；封面步驟報 401 |
| 10 | `config/replacements.tsv`（選用） | **不存在**（只有 `replacements.example.tsv`） | 有「每支影片都要修的同一條更正」再建；沒有就別建 | 沒有任何影響，只是每次都要在指令列打 `--replace` |

**確認改完了：**

```bash
python scripts/check-env.py      # 環境、key、字型、config 是否到位
python scripts/quick_validate.py # 語法、SKILL.md 引用、個資殘留掃描
```

> ⚠️ **接手別人 repo 的人特別注意**：`config/` 底下如果有非 `.example.` 的檔案，那是**前一位使用者的字典**。
> 裡面的人名、學校名、產業術語對你多半沒有意義，甚至會把你的字幕改壞。**先整份看過再決定留不留。**

---

## 2. 這個工作流由哪幾層組成

由外而內四層。**越外層越該由你改，越內層越不該碰。**

```
┌─────────────────────────────────────────────────────────┐
│  入口層  CLAUDE.md / HANDOFF.md                          │  ← AI 讀誰、規矩是什麼
│  ┌───────────────────────────────────────────────────┐  │
│  │  技能層  skills/youtube-video-workflow/SKILL.md    │  │  ← 步驟順序、STOP 關卡
│  │  ┌─────────────────────────────────────────────┐  │  │
│  │  │  腳本層  skills/.../scripts/*.py             │  │  │  ← 演算法，別動
│  │  │  ┌───────────────────────────────────────┐  │  │  │
│  │  │  │  設定層  config/*.json  *.txt  *.tsv   │  │  │  │  ← 你的詞、你的頻道
│  │  │  └───────────────────────────────────────┘  │  │  │
│  │  └─────────────────────────────────────────────┘  │  │
│  └───────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────┘
```

| 層 | 檔案 | 改了會影響什麼 | 風險 |
|---|---|---|---|
| **設定層** | `config/*` | 替換哪些詞、撈哪些疑慮術語、字卡文字、字型、頻道名 | **極低**。所有腳本都遵守「檔案不存在＝該功能不啟用，印一行 `[INFO]` 後照常往下跑、exit 0」 |
| **腳本層** | `skills/youtube-video-workflow/scripts/*.py`、`skills/cover-image/draw.py` | 剪片參數、斷句規則、編碼參數、字幕引擎行為 | **中～高**。跨段替換引擎、切點優先序、VFR 偵測是整套流程的精華，改壞了字幕會過不了硬關卡 |
| **技能層** | `skills/youtube-video-workflow/SKILL.md`、`references/*` | AI 執行的步驟順序、三個 STOP 關卡、清字規則、行銷文案規格 | **中**。步驟順序有嚴格相依（見[第 5 節](#5-改動的安全邊界)），文案規格則可以隨便改 |
| **入口層** | `CLAUDE.md`、`HANDOFF.md` | 哪個 AI 讀哪份文件、專案級規矩、交班格式 | **低**。換 AI Agent 時主要改這一層 |

### 大部分需求只要改設定層

實務上超過八成的個人化需求，答案都在 `config/`：

| 你想要的 | 改哪裡 |
|---|---|
| 「它老是把我的產品名聽錯」 | `config/vocab.json` 加一條 |
| 「我要在勘誤關卡看到某個詞」 | `config/dubious-terms.txt` 加一行 |
| 「字卡文字要換」 | `config/channel.json` 的 `END_CARD_TEXT` |
| 「字幕變成方塊」 | `config/channel.json` 的 `FONT_PATH` |
| 「我不想要資料夾後面那個 `[Claude]` 標籤」 | `config/channel.json` 的 `AGENT_TAG` 設成 `""` |
| 「封面主色要換」 | `config/channel.json` 的 `ACCENT_COLOR` ＋ `assets/style/cover-style.md` |

**不要為了這些需求去改 Python 腳本。** 設定層改壞了最多是「功能沒生效」，腳本層改壞了會產出過不了驗證的字幕。

### 腳本層的一條底線

腳本裡有四塊東西是**整套流程的價值所在**，除非你完全理解它在解什麼問題，否則不要動：

1. **跨段替換引擎**（`apply_vocab.py` / `finalize_subtitles.py`）— 把所有段落接成長字串做替換，再按原字數比例分回各段，藉此保證**段數、段號、時間碼完全不變**。這是後面硬關卡能過的前提。
2. **切點優先序**（`resegment.py`）— 強標點 > segment 邊界 > 弱標點 > 硬切，外加兩層孤兒殘尾防護。
3. **VFR 偵測**（`smart_cut.py`）— 用 `Fraction` 精確比對，只要 `avg_frame_rate ≠ r_frame_rate` 就先轉 CFR。改成「容差比對」會漏判 29.99999fps 的螢幕錄影，剪出來的片子會在中途整段變黑。
4. **時間碼驗證**（`validate_srt.py`）— 唯一的 fail-hard 點。

---

## 3. 常見改造情境

### 3-1 我不做 YouTube，我要做 Podcast / 線上課程 / 會議記錄

這條工作流的骨架其實是「**影音 → 乾淨逐字稿 → 衍生文案**」，YouTube 只是它目前的出海口。三種情境的改法：

#### Podcast

| 步驟 | 怎麼改 |
|---|---|
| Step 2 剪靜音 | **留著**，而且更有用。輸出改成音訊即可：`smart_cut.py` 吃 mp4／也吃純音訊檔 |
| Step 3 字幕鏈 | **完全不動**。這是 Podcast 逐字稿的主力 |
| Step 4 標題 | 留著，改成「單集標題」 |
| Step 6 封面 | 改成單集封面（正方形）。`draw.py` 的 `--size` 只支援 `1024x1024` / `1536x1024` / `1024x1536` / `auto`，Podcast 用 `1024x1024` 剛好 |
| Step 7 metadata | 把 `references/marketing-spec.md` 的「影片描述」改寫成「單集 show notes」：時間軸章節、來賓介紹、提及的連結 |
| 短片階段 | **留著**。Podcast 的短影音切片（audiogram）用得到 `clip_cut` → `burn_subtitles` → `make_vertical` |

#### 線上課程

- **Step 8 打包清單要改**：課程通常要交付「影片 + 字幕 + 逐字稿 + 講義大綱」，把 `metadata.md` 換成 `outline.md`。
- **`marketing-spec.md` 整份重寫**：課程要的是學習目標、前置知識、章節重點，不是 SEO 關鍵字。
- **短片階段可以整段砍掉**，或改成「單元預告片」。
- 清字規則（`references/cleanup-rules.md`）**要保留**，課程字幕的正確性要求比 YouTube 更高。

#### 會議記錄

這是改動最大的一種，因為它**不需要剪片、不需要封面、不需要行銷文案**：

1. 保留：Step 3 字幕鏈（`transcribe_groq` → `resegment` → `apply_vocab` → 清字 → `find_dubious_terms` → `finalize_subtitles` → `validate_srt` → `srt_to_txt`）。
2. 拿掉：Step 2（會議不該剪靜音，沉默本身是資訊）、Step 4/5/6/7、整個短片階段。
3. 新增一步「摘要」：讀 `<video-id>.txt`，產出決議事項、待辦、負責人、期限。
4. `config/dubious-terms.txt` 換成**與會者姓名 + 公司內部術語** —— 這時候 🛑 STOP 1 關卡的價值最大，因為會議記錄把人名寫錯的代價很高。
5. ⚠️ **先確認隱私**：會議音訊會上傳到 Groq。內部會議請先確認公司政策，或改走[本地 Whisper](#3-5-我要換掉-groq改用本地-whisper)。

---

### 3-2 我的內容是英文（或其他語言）

有**三個地方**要一起改，只改一個會出現「語言對了但字幕排版很怪」的狀況。

#### (1) 轉錄語言

```bash
python "$SKILL_DIR/scripts/transcribe_groq.py" "working/<video-id>/<video-id>.cut.mp4" \
  --out "working/<video-id>/_subtitles/raw.json" \
  --language en
```

`--language` 吃 ISO-639-1 代碼（`en` / `ja` / `ko` / `de`…），預設 `zh`。傳空字串 `--language ""` 則整個欄位不送，讓 Groq 自動偵測 —— 多語混講的內容可以試試，但單一語言明確時**指定它比較準**。

順便把 prompt 也換掉（預設值是繁中的提示語）：

```bash
--prompt "The following is spoken English content about software development."
# 或把專有名詞清單寫成檔案
--prompt-file "config/my-prompt.txt"
```

#### (2) 斷句常數

`resegment.py` 的四個預設值是**針對繁體中文口播調校的**，直接套到英文會讓每段字幕短得離譜（英文一個單字就 3–8 個字元，中文一個字算 1）。

| 參數 | 繁中預設 | 英文建議起點 | 意義 |
|---|---|---|---|
| `--max-chars` | `15` | `42` | 每段字數硬上限（ASCII 記 0.5、非 ASCII 記 1.0） |
| `--soft-chars` | `10` | `28` | 軟上限，到此值遇弱標點就切 |
| `--max-duration` | `3.0` | `5.0` | 每段最長秒數 |
| `--min-duration` | `0.6` | `0.8` | 每段最短秒數 |

```bash
python "$SKILL_DIR/scripts/resegment.py" "working/<video-id>/_subtitles/raw.json" \
  --audio "working/<video-id>/<video-id>.cut.mp4" \
  --out "working/<video-id>/_subtitles/raw.srt" \
  --max-chars 42 --soft-chars 28 --max-duration 5.0
```

> 這組數字是**起點不是答案**。剪完第一支片看一眼字幕：一行塞不下就調小 `--max-chars`，字幕閃太快就調大 `--max-duration`。

**還有兩個寫死在程式裡的東西**，英文內容影響不大但值得知道：

- **標點集**：強標點是 `。！？!?…`（已含半形 `!?`），弱標點是 `，、；：`（**不含半形 `,` `;` `:`**）。英文用半形逗號時，弱標點切點會失效，實務上靠 `--max-chars` 硬切也還可用；真的很在意就自己在 `resegment.py` 的標點集加上半形符號。
- **發語詞白名單**（用來辨識「這不是孤兒殘尾」）是中文的「好、嗯、欸、對、來…」。英文換成 `so / well / okay / right` 之類才會生效。

#### (3) 文案的字數規則

`references/marketing-spec.md` 裡的字數是**中文字元數**，英文要換算成單字數，否則會寫出短得莫名其妙的文案：

| 規格 | 中文原值 | 英文換算建議 |
|---|---|---|
| 影片描述 | ≤300 字 | ≤200 words |
| 社群貼文 | 150–200 字 | 80–120 words |
| 短片描述 | ≤150 字 | ≤90 words |
| 標題 | ≤40 字 | ≤60 characters（YouTube 標題以字元計，超過會被截斷） |

另外，短片標籤整合版結尾固定加的 `Shorts,短影片` 是**繁中頻道慣例**，非中文頻道請改成 `Shorts,shorts,short video`。

#### (4) 燒字幕的字型

英文不需要 CJK 字型，可以直接用系統字型：

```bash
python "$SKILL_DIR/scripts/burn_subtitles.py" in.mp4 in.srt out.mp4 --font-name "Arial"
```

---

### 3-3 我不要自動剪靜音

**做法：跳過 Step 2，把後面每一步的輸入從 `<video-id>.cut.mp4` 換成你自己的成片。**

最省事的方式是**保留檔名慣例**：把你剪好的影片複製（或改名）成 `working/<video-id>/<video-id>.cut.mp4`，後面所有步驟、所有文件範例都不用改。

```bash
cp "raw/<video-id>/my-edited.mp4" "working/<video-id>/<video-id>.cut.mp4"
```

⚠️ **這一步是整條流程最容易致命的地方**：

> **時間碼必須對齊「最終成片」。**
> 如果你先對原始檔轉字幕、之後才剪片，字幕會全部錯位，而且**沒有任何程式會報錯** ——
> 一路到交付都是正常的 exit 0，直到你把影片傳上去才發現。

所以順序永遠是：**先確定影片不會再動 → 再轉字幕**。你在剪輯軟體裡剪完、確認不再調整之後，才進 Step 3。

**如果你只是覺得剪太兇／剪太鬆**，別急著整步拿掉，先調參數：

| 症狀 | 調整方向 |
|---|---|
| 剪到字（句首句尾被吃掉） | `--threshold 0.02 --margin "0.5sec,0.5sec"` |
| 剪太鬆（停頓還在） | `--threshold 0.05` → `0.06` |
| 要極俐落、開頭不留白 | `--threshold 0.06 --margin "0sec,0.1sec"` |

而且務必**先剪 45 秒樣本**試聽再剪全片，不要一開始就對 40 分鐘的素材賭運氣。

---

### 3-4 我不要 AI 生封面

三種替代路線，由簡到繁：

#### 路線 A：固定樣板 + 每集換標題（推薦給大多數人）

自己做一張 1280×720 的樣板（Canva、Figma、Photoshop 都行），每集只換文字。可以直接用 repo 已經有的 ffmpeg drawtext 能力，不必額外裝東西：

```bash
ffmpeg -i assets/style/cover-template.png \
  -vf "drawtext=fontfile='C\\:/Windows/Fonts/msjh.ttc':text='你的標題':fontsize=90:fontcolor=white:x=80:y=300:borderw=6:bordercolor=black" \
  -frames:v 1 "output/<標題>/cover.png"
```

> 字型路徑的跳脫規則跟 `add_end_card.py` 一樣：Windows 要寫成 `C\:/Windows/Fonts/msjh.ttc`（冒號前加反斜線、路徑用正斜線）。
> 這一段可以請你的 AI Agent 幫你包成一支 `scripts/make_cover.py`。

#### 路線 B：手動放圖

1. 在 SKILL.md 的 Step 6 改成：「**停下來，請使用者把 `cover.png` 放進 `output/<標題>/`**」。
2. 打包自我檢查清單保留「`cover.png` 存在」這一項。
3. Claude 版可以順便把 `OPENAI_API_KEY` 需求整個拿掉 —— 那把 key 只有生封面在用。

#### 路線 C：換一個生圖服務

`draw.py` 是一支獨立 CLI，介面是「prompt 進、PNG 出」。要換成別的服務（Stable Diffusion、本地 ComfyUI、其他 API），只要寫一支**參數相容**的腳本放回同一個位置即可：

```
必要參數：<prompt>  --name <前綴>  --outdir <目錄>
選用參數：--edit <人物基準照>  --size  --quality
```

SKILL.md 的 Step 6 就不用改。

#### 不管走哪條路線，都會遇到的兩件事

- **`draw.py` 的輸出一定帶時間戳**：`<name>_<YYYYMMDD_HHMMSS>.png`，沒辦法直接產出 `cover.png`。跑完必須改名成 `cover.png` **並刪掉時間戳版本**，否則交付資料夾會多一個殘檔。
- **沒有人物照就不要假裝有**：改用不含真人的主題封面（產品截圖、示意圖、大字標題），並在 prompt 裡拿掉 `--edit`。**不得宣稱「像本人」。**

---

### 3-5 我要換掉 Groq，改用本地 Whisper

#### 你換到的是什麼

| | Groq 雲端 | 本地 Whisper |
|---|---|---|
| 音訊會上傳第三方 | **會** | **不會**（這通常就是你換的理由） |
| 速度 | 快（數分鐘的片子幾十秒） | 慢（無 GPU 時可能比影片還長） |
| 費用 | 按音訊時長計費 | 電費 |
| word-level 時間碼 | **有**（預設就給） | **看你怎麼跑**（見下） |

#### 關鍵：`resegment.py` 需要 word-level 時間碼

`resegment.py` 讀的 JSON 結構是：

```json
{
  "words":    [ {"word": "你好", "start": 0.12, "end": 0.41}, ... ],
  "segments": [ {"start": 0.0, "end": 3.2, "text": "……"}, ... ]
}
```

行為分三種情況：

| JSON 內容 | `resegment.py` 的行為 |
|---|---|
| 有 `words` | **正常**：以所有 word 為基準單趟掃描，套用切點優先序與孤兒殘尾防護 |
| 只有 `segments`、沒有 `words` | **降級**：直接拿 segment 當段落輸出，等於沒有精準斷句（但不會壞） |
| 兩個都沒有 | `[ERR] JSON 無 words 也無 segments` 然後中止 |

#### 兩條路

**路線 1：本地跑出 word-level，繼續用 `resegment.py`（推薦）**

`openai-whisper` 與 `faster-whisper` 都支援 word timestamps：

```bash
pip install openai-whisper
whisper "working/<video-id>/<video-id>.cut.mp4" --model medium --language zh \
  --word_timestamps True --output_format json --output_dir "working/<video-id>/_subtitles"
```

輸出的 JSON 把 word 放在**每個 segment 底下**（`segments[].words[]`），不是頂層的 `words`。寫一支十幾行的轉換腳本把它攤平成上面那個結構即可：

```python
# scripts/whisper_to_groq_json.py（自行新增；把本地 Whisper 的 JSON 轉成 resegment 吃的格式）
import json, sys
src = json.load(open(sys.argv[1], encoding="utf-8"))
words, segments = [], []
for seg in src["segments"]:
    segments.append({"start": seg["start"], "end": seg["end"], "text": seg["text"]})
    for w in seg.get("words", []):
        words.append({"word": w["word"], "start": w["start"], "end": w["end"]})
json.dump({"words": words, "segments": segments},
          open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False)
```

之後的字幕鏈**一步都不用改**。

**路線 2：不要 word-level，跳過 `resegment.py`**

直接用 Whisper 產的 SRT 當 `raw.srt`：

```bash
whisper "…cut.mp4" --model medium --language zh --output_format srt \
  --output_dir "working/<video-id>/_subtitles"
mv "working/<video-id>/_subtitles/<video-id>.cut.srt" "working/<video-id>/_subtitles/raw.srt"
# 之後照常：apply_vocab → 清字 → find_dubious_terms → finalize_subtitles → validate_srt → srt_to_txt
```

代價很具體：**斷句會變差**。Whisper 原生斷句常常一段十幾二十秒、字數爆滿，中文尤其明顯。字幕能用，但不精緻。

#### Windows 額外注意

本地 Whisper 在 Windows 的 cp950 主控台下寫繁中會炸。跑之前先設好：

```powershell
$env:PYTHONUTF8 = "1"; $env:PYTHONIOENCODING = "utf-8"
whisper ...
```

（`VAR=x command` 這種行內環境變數前綴語法在 PowerShell 不成立，一定要拆成兩行。）

---

### 3-6 我要加一步「自動上傳 YouTube」

#### 接點在哪

```
長片：Step 8 打包完成 → 【新增 Step 8.5：上傳】 → Step 9 更新 HANDOFF.md
短片：S10 打包完成   → 【新增 S11：上傳】
```

放在打包之後、交班之前。原因是打包完成時，`output/<標題>/` 裡的五個檔案（或短片的七個檔案）剛好就是上傳所需的全部素材：影片、字幕、封面、metadata。

#### 大致做法

1. 到 Google Cloud Console 開一個專案，啟用 **YouTube Data API v3**，建立 **OAuth 2.0 用戶端 ID（桌面應用程式）**，下載憑證檔。
2. 裝 SDK：`pip install google-api-python-client google-auth-oauthlib`。
3. 寫一支 `scripts/upload_youtube.py`：讀 `output/<標題>/` 的檔案 → `videos.insert` 上傳影片 → `thumbnails.set` 上傳封面 → `captions.insert` 上傳字幕。
4. 標題、描述、標籤從 `metadata.md` 解析出來（所以 `metadata.md` 的區塊標題要固定，方便機器讀）。

#### 六個一定會踩的點

| 坑 | 說明 |
|---|---|
| **配額** | 每次 `videos.insert` 花掉約 1600 units，預設每日配額 10000 units → **每天大約只能傳 6 支**。批次補上舊片會直接撞牆 |
| **未驗證的專案上傳一律鎖成私人** | API 專案沒通過 Google 的稽核前，上傳的影片會被強制設為 private 且無法改公開。要公開必須申請稽核 |
| **憑證絕對不能進 git** | `client_secret*.json`、`token.json` 一律加進 `.gitignore`。這是比 API key 更嚴重的外洩 —— 那是你的 YouTube 帳號本身 |
| **refresh token 會過期** | 測試模式的 OAuth 同意畫面，refresh token 7 天就失效，每週要重新授權一次。把專案發布成「正式」可以解決 |
| **上傳是不可逆的** | 這是整條流程裡唯一「一按下去就對外公開」的動作。**強烈建議加第四個 STOP 關卡**：上傳前把標題、描述、隱私設定印出來，等使用者明確回覆才執行 |
| **預設隱私設定用 `private`** | 讓腳本上傳成私人，你在 YouTube 後台檢查完再手動改公開。這比事後刪片安全得多 |

---

### 3-7 我要改成別的 AI Agent

好消息：**腳本層完全與 Agent 無關**。14 支 Python 腳本只依賴標準庫 + ffmpeg + auto-editor，任何能跑 shell 指令的 Agent 都能驅動。要改的只有入口層與技能層。

#### 三件事要處理

**(1) 入口檔改名**

不同 Agent 讀不同的專案級說明檔：

| Agent | 慣例入口檔 |
|---|---|
| Claude Code | `CLAUDE.md`（本 repo 現況） |
| ChatGPT App / Codex | `AGENTS.md` |
| Gemini CLI | `GEMINI.md` |
| 其他 / 開源 agent | 多數吃 `AGENTS.md`，或在啟動時手動指定 |

最省事的做法：**保留一份真正的內容，其餘用一行指向它**。

```markdown
<!-- AGENTS.md -->
本專案的完整工作契約請讀 `CLAUDE.md`。以下僅為本 Agent 的差異補充：
- 封面生成：改用本 Agent 的內建生圖能力，不呼叫 draw.py
- 輸出標籤：config/channel.json 的 AGENT_TAG
```

**(2) 技能怎麼被讀到**

`skills/youtube-video-workflow/SKILL.md` 是 Claude Code 的 skill 格式（帶 frontmatter，會被自動掃描）。其他 Agent 沒有這套機制，兩種解法：

- **內嵌**：把 SKILL.md 的步驟摘要進入口檔，讓 Agent 一開始就讀到。
- **指路**：在入口檔寫「開工前先完整讀過 `skills/youtube-video-workflow/SKILL.md`」。多數 Agent 有讀檔能力，這樣就夠了。

**(3) 封面路線**

| Agent 有內建生圖？ | 做法 |
|---|---|
| 有（能傳參考圖） | 直接用它，把人物基準照當參考圖傳入。SKILL.md 的 Step 6 改成「呼叫內建生圖」，並註明不需要 `OPENAI_API_KEY` |
| 有（**不能**傳參考圖） | 只能靠 prompt 文字約束，人物**不會**像本人。要嘛接受、要嘛改走[純文字封面](#3-4-我不要-ai-生封面) |
| 沒有 | 保留 `draw.py` —— 它只是一支 CLI，任何 Agent 都叫得動，只要環境有 `OPENAI_API_KEY` |

#### 不要跟著換掉的東西

三個 STOP 關卡（疑慮術語勘誤 / 短片三候選選 A B C / 標題候選選編號）與一個硬關卡（`validate_srt.py`）是**整套工作流最有價值的設計**。

它們在對付一個共同的失效模式：**AI 很擅長「自己決定」然後把錯誤一路帶到交付**。人名猜錯、剪出你不要的短片、資料夾名一旦建立後面全部檔名跟著錯 —— 這些都不會報錯，只會安靜地錯到底。

換 Agent 時請**逐字保留**這四道關卡，而且措辭要強硬（「不准自己挑」「不准往下跑」）。措辭一軟，Agent 就會自己往前衝。

---

## 4. `config/channel.json` 完整欄位說明

複製範本開始：

```bash
cp config/channel.example.json config/channel.json
```

```powershell
Copy-Item config\channel.example.json config\channel.json
```

| 欄位 | 型別 | 預設 | 誰讀它 | 影響哪一步 |
|---|---|---|---|---|
| `CHANNEL_NAME` | string | `""` | Agent | **Step 6 封面**（prompt 裡的頻道名）、**Step 7 metadata**（描述與社群貼文的自稱） |
| `CHANNEL_TAG` | string | `""` | Agent | **短片 S9 metadata**：Hashtag 開頭的頻道標籤（`#{{CHANNEL_TAG}}`）。不含 `#`，直接寫 `MyChannel` |
| `AGENT_TAG` | string | `""`（空字串） | Agent | **Step 5 建輸出資料夾**：`output/<標題><AGENT_TAG>/`。見下方說明 |
| `ACCENT_COLOR` | string | `""` | Agent | **Step 6 封面**：主強調色。寫 hex（`#FF8C42`）或色名（`orange`）都行，它只是被寫進 prompt |
| `END_CARD_TEXT` | string | `完整影片請見說明欄` | **程式**（`add_end_card.py`） | **短片 S5 結尾字卡**的文字。指令列 `--text` 優先於此設定 |
| `FONT_PATH` | string | 無 | **程式**（`add_end_card.py`） | **短片 S5 結尾字卡**的中文字型**絕對路徑**。見下方說明 |

> 這個檔案是 JSON object，**多寫的欄位不會出錯** —— 程式只挑它認得的鍵，其餘由 Agent 自由取用。
> 想加 `TONE_OF_VOICE`、`TARGET_AUDIENCE`、`BG_COLOR` 之類的欄位給 Agent 寫文案時參考，直接加即可。

### `AGENT_TAG` 為什麼預設是空字串

這個標籤的原始設計，是為了把「同一支影片交給不同 AI 代理人做」的成果分開放，方便 A/B 比較兩者差異。**大多數人不需要這個功能**，所以預設空字串。

留著它有一個實際副作用：**方括號在 PowerShell 裡是萬用字元**。資料夾叫 `output/我的標題 [Claude]/` 時，`Copy-Item`、`Test-Path`、`Remove-Item` 會把 `[Claude]` 當成字元集合而**靜默找不到檔案**（不報錯，只是什麼都沒做）。要用就必須全程加 `-LiteralPath`：

```powershell
Copy-Item -LiteralPath "output\我的標題 [Claude]\cover.png" -Destination ".\backup\"
```

如果你真的要做 A/B 比較，建議改用不含方括號的寫法，例如 `AGENT_TAG: " -A"`。

### `FONT_PATH` 要填什麼

**字型檔案的絕對路徑**，不是字型名稱。常見位置：

| 系統 | 範例路徑 |
|---|---|
| Windows | `C:/Windows/Fonts/msjh.ttc`（微軟正黑體）、`C:/Windows/Fonts/msjhbd.ttc`（粗體） |
| macOS | `/System/Library/Fonts/PingFang.ttc` |
| Linux | `/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc` |

`add_end_card.py` 的字型解析順序是：

```
--font 參數  →  環境變數 YTWF_FONT（相容別名 END_CARD_FONT）
             →  config/channel.json 的 FONT_PATH
             →  平台內建 fallback 清單  →  全部落空則明確報錯並 exit 1
```

多數情況下 fallback 清單就夠用，`FONT_PATH` 只有在「你要指定特定字型」或「你的系統字型放在非標準位置」時才需要填。

> ⚠️ **`FONT_PATH` 只管字卡，不管燒字幕。**
> `burn_subtitles.py` 走的是 libass，要的是**字型名稱**不是路徑，用 `--font-name` 指定（預設會依平台自動選：Windows `Microsoft JhengHei` / macOS `PingFang TC` / Linux `Noto Sans CJK TC`）。
> 兩者是不同機制，別搞混。

---

## 5. 改動的安全邊界

### 5-1 動了會被硬關卡擋下來的

`validate_srt.py` 是整條流程**唯一的 fail-hard 點**。它比對清字前（`vocab.srt`）與清字後（`clean.srt`）兩份字幕：

```bash
python "$SKILL_DIR/scripts/validate_srt.py" \
  --raw   "working/<video-id>/_subtitles/vocab.srt" \
  --clean "working/<video-id>/_subtitles/clean.srt"
```

它會擋下這些事：

| 你做了什麼 | 會怎樣 |
|---|---|
| **改動時間碼**（哪怕只改 1 毫秒） | 逐段字串比對，立刻 FAIL |
| **合併段落**（把兩段併成一段） | 段數不一致，**立刻 return 1 且不再往下檢查**（所以你看不到其他問題的全貌） |
| **拆分段落** | 同上 |
| **刪掉整段**（讓某段變成空字串） | 「clean 文字非空」檢查 FAIL |
| **重新編號段號** | 段號比對 FAIL |
| 時間碼格式不是 `HH:MM:SS,mmm` | 格式檢查 FAIL。超過 99 小時、單位數小時、用 `.` 當毫秒分隔都算格式錯 |
| `start > end` 或與前段重疊 | FAIL |

**exit code 非 0 時的規矩：中止交付、回報差異、不得硬出成品。**

由此推導出**清字階段的五不可**（`references/cleanup-rules.md` 有完整版）：

1. 不可動時間碼
2. 不可合併段落（raw N 段 = clean N 段）
3. 不可拆分段落
4. 不可移動文字（第 5 段的話留在第 5 段）
5. 不可增刪語意（口頭禪除外）

> 這五條不是龜毛，是**讓字幕能對得上影片**的最低要求。
> 你可以把某段的錯字改對、補上標點、刪掉「那個那個」，但那句話必須留在原來的位置與時間。
> 遇到 Whisper 把一句話斷錯、資訊該屬上一段的情況 —— **不要動**。時間碼正確比斷句完美重要。

### 5-2 順序相依：改了會整條重來

| 規則 | 違反的後果 |
|---|---|
| **先剪片，再轉字幕** | 對原始檔轉字幕再剪片 → 時間碼全部錯位，**而且沒有任何程式會報錯** |
| 字幕鏈嚴格依序：`transcribe_groq → resegment → apply_vocab → 逐段清字 → find_dubious_terms → finalize_subtitles → validate_srt → srt_to_txt` | 跳過 `apply_vocab` 直接精修 → `validate_srt` 的比對基準錯位（`--raw` 必須是 `vocab.srt`） |
| 短片鏈不可調換：`clip_cut → add_end_card → burn_subtitles → make_vertical` | 字卡在燒字幕**之後**加 → 字卡上會被燒到字幕；直式版沒用已燒字幕版當輸入 → 字幕不會跟著等比縮放 |
| `resegment.py --audio` 必須是「送去轉錄的同一支檔案」 | silencedetect 的靜音點與字幕時間軸對不上，段界留白修正全錯 |
| `vocab.json` 是**陣列不是物件，順序即優先序** | 把 `["Cloud","Claude"]` 提到最前面 → 後面所有 `Cloud XXX` 的雙字詞規則全部失效 |
| 短片切點必須對齊字幕段落邊界 | 切到一句話中間，觀眾聽到半截話 |

### 5-3 純風格：隨便改

這些改壞了最多是「文案不好看」，不影響交付完整性：

| 可以隨便改 | 在哪 |
|---|---|
| 標題候選要幾個、四組策略怎麼分 | `references/marketing-spec.md` |
| 描述字數、社群貼文字數、要不要禁 Emoji | `references/marketing-spec.md` |
| SEO 關鍵字數量、標籤要怎麼分組 | `references/marketing-spec.md` |
| 封面色票、構圖、prompt 範本、要不要放人物 | `assets/style/cover-style.md` |
| 字卡文字、字卡秒數、字卡顏色 | `config/channel.json` + `add_end_card.py` 的 `--duration` / `--bg-color` / `--text-color` |
| 字幕字型、字級、外框樣式 | `burn_subtitles.py` 的 `--font-name` / `--font-size` / `--force-style` |
| 影片編碼品質 | `--crf`（數字越小畫質越好、檔案越大；20 是預設） |
| 直式影片尺寸 | `make_vertical.py` 的 `--width` / `--height`（必須是正偶數，H.264 限制） |
| 輸出資料夾命名規則 | `config/channel.json` 的 `AGENT_TAG` + SKILL.md 的 Step 5 |
| 交班檔格式 | `HANDOFF.md` |

### 5-4 改完怎麼確認沒改壞

```bash
# 1. 語法沒壞（改過 Python 腳本一定要跑）
python -m py_compile skills/youtube-video-workflow/scripts/*.py

# 2. 跨段替換引擎的行為契約還在
python skills/youtube-video-workflow/scripts/test_cross_segment.py

# 3. 環境、設定檔、字型、key 都到位
python scripts/check-env.py

# 4. SKILL.md 引用的腳本都存在、沒有個資殘留
python scripts/quick_validate.py
```

改動較大時，**用一支 2–3 分鐘的測試影片跑完整條流程**再拿真素材上，比事後除錯便宜太多。

---

## 6. 貢獻回來

改出好東西了？歡迎回饋。

### 開 issue 之前

先跑這兩支，把輸出貼進 issue —— 八成的問題可以直接從這裡看出來：

```bash
python scripts/check-env.py
python scripts/quick_validate.py
```

### 一份好的 issue 長這樣

```markdown
**環境**
- 作業系統：Windows 11 / macOS 15 / Ubuntu 24.04
- Python：3.12.3
- ffmpeg：7.1（`ffmpeg -version` 第一行）

**我做了什麼**
python skills/youtube-video-workflow/scripts/resegment.py ... （完整指令）

**我期待發生什麼**
輸出 raw.srt

**實際發生什麼**
（完整錯誤訊息，不要只寫「壞了」）

**check-env.py 輸出**
（貼上）
```

### 送 PR 之前

- [ ] `python -m py_compile` 全部腳本通過
- [ ] `python skills/youtube-video-workflow/scripts/test_cross_segment.py` 通過
- [ ] `python scripts/quick_validate.py` 通過（**個資掃描必須零命中**）
- [ ] 沒有把 `config/` 底下的個人設定檔一起提交（`.gitignore` 已擋，但請自己再確認一次 `git status`）
- [ ] 沒有把 `assets/persona/` 的人物照、`assets/style/reference-thumbnails.png` 提交上來
- [ ] 沒有把任何 API key、`.env`、OAuth 憑證提交上來
- [ ] 文件用繁體中文，程式碼變數名用英文

### 特別歡迎這幾類貢獻

| 類型 | 說明 |
|---|---|
| **其他語言的參數組** | 例如英文、日文的 `resegment.py` 切段常數建議值，實測過的最好 |
| **跨平台修正** | macOS / Linux 上的字型 fallback、路徑處理、ffmpeg build 差異 |
| **新的踩坑** | 你踩到但 `docs/TROUBLESHOOTING.md` 沒寫的，補一條「症狀 → 原因 → 解法」 |
| **替代路線** | 本地 Whisper 轉換腳本、其他生圖服務的相容包裝、上傳腳本 |

### 不會被接受的

- 把你的個人詞彙表、頻道設定、人物照加進 repo（那是 `config/` 與 `assets/` 的用途，而且它們預設不進版控）
- 移除三個 STOP 關卡或 `validate_srt.py` 硬關卡以「加快流程」
- 把 API key 硬編碼進腳本，或加入任何會把 key 印到主控台的程式碼

---

**相關文件**：`README.md`（這是什麼）｜ `SETUP.md`（怎麼裝）｜ `docs/TROUBLESHOOTING.md`（跑不動怎麼辦）｜ `config/README.md`（設定檔細節）
