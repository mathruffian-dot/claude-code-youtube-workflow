# claude-code-youtube-workflow

**把一支原始口播影片丟進 `raw/`，讓 Claude Code 接力做完剪片、字幕、標題、封面、文案、短片，最後交出一個可以直接上架的資料夾。**

這不是「一鍵全自動」的黑箱。它是一條**有停點的生產線**：機械工作全部交給程式，需要判斷的地方停下來等你決定。

---

## 這條線長什麼樣

```mermaid
flowchart TD
    A["raw/ 原始影片"] --> B["去靜音剪輯<br/>auto-editor"]
    B --> C["語音轉字幕<br/>Groq Whisper"]
    C --> D{{"STOP 1<br/>你勘誤專有名詞"}}
    D --> E["時間碼硬關卡<br/>validate_srt"]
    E --> F{{"STOP 3<br/>你從 10 個標題挑 1 個"}}
    F --> G["封面 + 描述 + 社群貼文 + SEO 標籤"]
    G --> H["output/ 完整上架包"]
    E -.->|要做短片才跑| I{{"STOP 2<br/>你選 A、B、C 三版之一"}}
    I --> J["2 分鐘內短片<br/>16:9 乾淨版 + 字幕版 + 9:16 直式版"]
    J --> H
```

完整版流程圖與每一步的參數、輸入輸出，見 [`docs/WORKFLOW.md`](docs/WORKFLOW.md)。

---

## 能做什麼

給它一支**沒剪過的口播影片**，它會產出：

| 產物 | 怎麼來的 |
|---|---|
| 剪掉停頓的影片 | `auto-editor` 依音量門檻去靜音；自動偵測 VFR 來源先轉 CFR，避免剪完中途變全黑 |
| SRT 字幕 | Groq Whisper 取 word-level 時間碼，再依**中文語感**重新斷句（不是照 Whisper 原始分段硬切） |
| 純文字逐字稿 | 由清字後的 SRT 轉出，只在句號問號驚嘆號處換段 |
| 10 個標題候選 | 讀完整逐字稿後產出，四種策略各 2–3 個，**等你挑** |
| YouTube 封面 | `gpt-image-2` 以你的人物基準照做 image edit，延續臉、髮型、穿著 |
| 影片描述 / FB / IG / Threads 貼文 / SEO 關鍵字 | 一份 `metadata.md`，含可以直接複製貼進 YouTube 後台的標籤欄位 |
| ≤2 分鐘短片 | 從長片字幕挑亮點 → 切片組片 → 加結尾字卡 → 燒字幕 → 轉 9:16 直式 |

長片交付 5 個檔案、短片交付 7 個檔案，各自有一份自我檢查清單。

---

## 實際省下的是什麼

講白一點——**省的是機械工，不是判斷力**：

- **不用在時間軸上手動刪停頓**：去靜音由程式做，剪掉的比例會直接印出來。
- **不用聽打、不用對時間碼**：Whisper 給 word-level 時間碼，斷句由 `resegment.py` 依標點與靜音點決定。
- **不用手動整理逐字稿**：字幕直接轉成純文字稿，可以拿去寫文章或餵給別的工具。
- **不用從零寫上架文案**：描述、三個平台的社群貼文、SEO 標籤一次產出初稿。
- **不用開剪輯軟體做短片**：切片、字卡、燒字幕、直式轉檔四個步驟各是一行指令。
- **字幕改動不會偷偷破壞時間碼**：`validate_srt.py` 會逐段比對段數與時間碼，對不上就中止交付。

**不會幫你省掉的**：內容本身、專有名詞怎麼寫、標題定案、封面好不好看、文案要不要潤。這些是 STOP 關卡的存在理由。

---

## 你需要準備什麼

| 項目 | 說明 | 必要性 |
|---|---|---|
| [Claude Code](https://claude.com/claude-code) | 讀 `CLAUDE.md` 並執行整條工作流的 agent | 必要 |
| Python **3.10 以上** | 所有腳本只用標準庫（除了 `auto-editor` 與 `openai`） | 必要 |
| `ffmpeg` + `ffprobe` | 需要含 `drawtext`（libfreetype）與 `subtitles`（libass）filter | 必要 |
| `auto-editor` | `pip install auto-editor` | 必要 |
| **Groq API Key** | 語音轉字幕。有免費額度，不必綁卡就能開始 | 必要 |
| **OpenAI API Key** | 只有「生封面」用得到。**帳號需先完成 Individual 驗證**，否則 `gpt-image-2` 會回 403 | 生封面才需要 |
| 一張你自己的人物照 | 半身去背 PNG，放進 `assets/persona/`。**repo 裡不會有，你必須自備** | 生真人封面才需要 |

不想辦 OpenAI 也可以用：跳過封面步驟自己做圖，或改走不含真人的純文字封面。

---

## 5 分鐘快速開始

```bash
# 1. 取得專案
git clone https://github.com/mathruffian-dot/claude-code-youtube-workflow.git my-youtube-workflow
cd my-youtube-workflow

# 2. 裝依賴（ffmpeg 請依作業系統另外裝，見 SETUP.md）
pip install auto-editor openai

# 3. 環境自檢：全綠才往下
python scripts/check-env.py

# 4. 設定 Groq key（擇一；細節見 docs/API-KEYS.md）
export GROQ_API_KEY="你的key"            # macOS / Linux
# $env:GROQ_API_KEY = "你的key"          # Windows PowerShell

# 5. 把影片放進來
mkdir -p raw/demo-ep01
cp ~/Desktop/你的影片.mp4 raw/demo-ep01/source.mp4

# 6. 開 Claude Code，說一句話
claude
```

進到 Claude Code 之後，直接說：

> 幫我跑 YouTube 工作流，素材在 `raw/demo-ep01/source.mp4`，影片代號 `demo-ep01`。

Agent 會讀 `CLAUDE.md` 找到工作流技能，然後從環境自檢一路往下跑，到 STOP 關卡自己停下來問你。

> **第一次跑建議用一支 2–3 分鐘的短影片**完整走一遍，確認每一步都通了再上正片。逐步驗收清單在 [`SETUP.md`](SETUP.md)。

---

## 這條工作流的核心設計：為什麼不是全自動

整條線只有四個地方會停，但這四個地方決定了成品能不能用。

| 關卡 | 位置 | 停下來做什麼 | 不停的後果 |
|---|---|---|---|
| **STOP 1** | 字幕清完、進最終修正之前 | 程式撈出可疑的專有名詞，**列給你勘誤** | Agent 自己猜人名、產品名、機構名 → 字幕錯了沒人發現 |
| **STOP 2** | 短片流程，切片之前 | 給你 A 痛點型 / B 好奇型 / C 承諾型三個版本，**等你選** | 剪出你不要的短片，白燒一次編碼時間 |
| **STOP 3** | 長片 10 個標題、短片 3 個標題 | **等你選編號** | 資料夾名一旦建立，後面所有檔名跟著錯 |
| **硬關卡** | 字幕交付前 | `validate_srt.py` 比對清字前後的段數與時間碼 | 字幕與畫面對不上，而且沒有任何錯誤提示 |

前三個是**行為契約**——寫在 `CLAUDE.md` 與技能說明裡，靠 agent 遵守，程式不強制。
第四個是**程式強制**：exit code 非 0 就中止交付，不得硬出成品。

設計理由很簡單：**時間碼與名詞是「錯了也看不出來」的東西**，必須有人看過；剪輯與轉檔是「錯了立刻看得出來」的東西，交給程式沒問題。

---

## 文件導覽

| 文件 | 什麼時候讀 |
|---|---|
| **README.md**（本檔） | 現在。決定要不要用這套東西 |
| [`SETUP.md`](SETUP.md) | 決定要用之後。從零裝到跑完第一支影片 |
| [`docs/API-KEYS.md`](docs/API-KEYS.md) | 設 key 的時候。申請步驟、存放位置、費用、401/403/429 怎麼解 |
| [`docs/WORKFLOW.md`](docs/WORKFLOW.md) | 想知道每一步在做什麼、參數怎麼調、順序為什麼不能換 |
| [`docs/CUSTOMIZE.md`](docs/CUSTOMIZE.md) | 跑通之後。換成你自己的頻道名、配色、人物照、詞彙表 |
| [`docs/TROUBLESHOOTING.md`](docs/TROUBLESHOOTING.md) | 卡住的時候。錯誤訊息對照表 |
| [`config/README.md`](config/README.md) | 要養自己的詞彙表、疑慮術語表時 |
| `CLAUDE.md` | 你不必讀，那是給 Claude Code 讀的專案契約 |
| `HANDOFF.md` | 多台機器或多個 agent 接力時的交班檯 |

---

## 姊妹專案

同一條工作流也有 **ChatGPT App / Codex 版**：https://github.com/mathruffian-dot/chatgpt-codex-youtube-workflow

兩邊的 `skills/youtube-video-workflow/scripts/` 是**同一份腳本**，差別只有三處：

| | 本 repo（Claude Code） | 姊妹 repo（ChatGPT / Codex） |
|---|---|---|
| 入口文件 | `CLAUDE.md` | `AGENTS.md` |
| 封面生成 | `skills/cover-image/draw.py`（`gpt-image-2` image edit） | agent 內建生圖 |
| API key | Groq + OpenAI | **只要 Groq** |

**封面的人物一致性，本 repo 明顯較強**——`--edit` 是真正的 image edit，模型會延續基準照的臉與穿著；姊妹 repo 只能靠參考圖或文字約束，臉會不太像。想要封面像本人，用這個版本。

---

## 限制與誠實揭露

請在開始之前看完這一段。

**資料會離開你的電腦**
- **轉字幕時，你的完整音訊會上傳到 Groq。** 影片內容涉及個資、未公開資料或敏感議題，請先自行評估。不接受的話可以改走**本地 Whisper**——不需要任何 API key、音訊完全不出你的電腦，精準斷句也照樣能用（`openai-whisper` 與 `faster-whisper` 都支援 word-level 時間碼）。代價是速度，以及要寫一支約 30 行的格式轉換腳本。做法見 [`docs/CUSTOMIZE.md`](docs/CUSTOMIZE.md#3-5-我要換掉-groq改用本地-whisper)。
- **生封面時，你的人物基準照會上傳到 OpenAI。** 不接受就不要用封面步驟。

**語言與環境**
- 斷句規則（每段秒數、字數上限、標點集、發語詞白名單）是**針對繁體中文口播調校**的。換語言或換講話節奏，字幕會過長或過碎，必須自己重調參數（`resegment.py` 四個參數都可以從指令列改）。
- **主要測試環境是 Windows。** macOS / Linux 的腳本本身沒有平台相依，但字型路徑、燒字幕的字型名稱需要自己指定，`check-env.py` 會告訴你缺什麼。

**已知的取捨，不是 bug**
- 短片一律**重新編碼**，不能 stream copy——切點通常不在 keyframe，直接複製會開頭黑畫面。代價是慢。
- 短片切片會**自動依起始時間排序**，做不到「把後面的段搬到前面當 hook」的非線性重組。
- 跨段詞彙替換是**依原字數比例**分回各段。新舊字數差很多時斷點會不自然——這是為了保住段數與時間碼不變（讓硬關卡能過）付的代價。
- 燒中文字幕時，若系統沒有指定的字型，**ffmpeg 會照樣回傳成功但畫面是豆腐字**。燒完務必實際看一眼；壞了就改交付外掛 SRT，不要宣稱已燒錄。
- 封面每次都必須**重新讀原始人物基準照**，不能拿上一張生成的封面當輸入——模型會放大誤差，越生越不像。這條規則只寫在文件裡，程式不會擋。

**成本**
- Groq 按音訊時長計費，有免費額度。先剪片再轉字幕，音訊時長常常直接砍掉三到八成，費用同比下降。
- OpenAI `gpt-image-2` 本模板一律預設 `--quality low`（封面尺寸每張約 US$0.015）。要升 medium / high 請自己評估。
- 兩邊的實際單價都以官方定價頁為準，本文不寫死數字以免過時。

---

## 授權

MIT，見 [`LICENSE`](LICENSE)。

腳本、文件、設定範本都可以自由使用與修改。`config/` 底下你自己的詞彙表、`assets/` 底下你自己的照片與風格素材，本來就是你的東西——記得**別把它們推上公開 repo**（`.gitignore` 已經擋掉大部分，但公開前請跑一次 `python scripts/quick_validate.py`）。
