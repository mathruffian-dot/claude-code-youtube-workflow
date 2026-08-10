# WORKFLOW —— 這條剪輯工作流到底在做什麼

> 這份文件有兩個目的：
>
> 1. **讓你讀完就懂整條流程在幹嘛** —— 從一支沒剪過的原始影片，到一包可以直接上架 YouTube 的成品，中間發生了什麼、為什麼要這樣排。
> 2. **讓你讀完知道每一步可以怎麼換成自己的** —— 每個小節最後都有「你可以怎麼改」，末尾還有一張「換掉某一步要動哪些檔案」的對照表。
>
> 你**不需要**先看懂任何一支腳本的原始碼才能開始跑。但如果你打算改造這條流程，這份文件是唯一該先讀完的東西。

---

## 目錄

- [0. 先設定 `$SKILL_DIR`](#0-先設定-skill_dir)
- [1. 流程全景圖](#1-流程全景圖)
- [2. 設計哲學：三分法與 STOP 關卡](#2-設計哲學三分法與-stop-關卡)
- [3. 三個 STOP 關卡 + 一個硬關卡](#3-三個-stop-關卡--一個硬關卡)
- [4. 長片流程 Step 0 ～ Step 9](#4-長片流程-step-0--step-9)
- [5. 短片流程 S1 ～ S10](#5-短片流程-s1--s10)
- [6. 四階段字幕檔命名慣例](#6-四階段字幕檔命名慣例)
- [7. 交付物清單與自我檢查](#7-交付物清單與自我檢查)
- [8. 「換掉某一步」對照表](#8-換掉某一步對照表)
- [9. 詞彙表](#9-詞彙表)

---

## 0. 先設定 `$SKILL_DIR`

整份文件的指令範例，一律寫成 `$SKILL_DIR/scripts/<name>.py` 的完整形式，不用「反正你知道我在說哪支」的省略寫法。所以開始之前，先在你的 shell 裡定義它一次。

**bash / zsh（macOS、Linux、Git Bash）**

```bash
cd ~/claude-code-youtube-workflow          # 改成你 clone 下來的實際位置
export SKILL_DIR="$PWD/skills/youtube-video-workflow"
```

**PowerShell（Windows）**

```powershell
Set-Location $HOME/claude-code-youtube-workflow   # 改成你 clone 下來的實際位置
$SkillDir = (Resolve-Path "./skills/youtube-video-workflow").Path
```

> PowerShell 的變數是 `$SkillDir`（沒有底線），bash 是 `$SKILL_DIR`。下面每段指令都會兩種都給，照你的環境挑一份複製。

### 三個必須先講清楚的環境慣例

| 慣例 | 說明 |
|---|---|
| **一律在 repo 根目錄執行** | 幾支腳本會「從目前工作目錄往上找 `config/`」，`draw.py` 與 `transcribe_groq.py` 也會讀「目前工作目錄的 `.env`」。跑到別的目錄去執行，會出現「檔案明明在、程式卻說找不到」「key 明明設了、程式卻說沒有」的鬼打牆。 |
| **路徑一律用正斜線 `/`** | Windows 的 Python 與 ffmpeg 都吃正斜線。反斜線在 bash 是跳脫字元，複製過去就壞。 |
| **資料夾名含 `[` `]` 時，PowerShell 要用 `-LiteralPath`** | 如果你在 `config/channel.json` 把 `AGENT_TAG` 設成 `[Claude]` 之類的值，輸出資料夾就會叫 `output/某某標題 [Claude]/`。**方括號在 PowerShell 是萬用字元**，`Copy-Item`／`Move-Item`／`Remove-Item`／`Test-Path` 不加 `-LiteralPath` 會**靜默找不到檔案**（不報錯，就是什麼事都沒發生）。`AGENT_TAG` 預設是空字串，就是為了避開這個坑。 |

### 每一步用到的路徑長什麼樣

```
<repo 根>/
├── raw/<video-id>/source.mp4          ← 你丟進來的原始檔
├── working/<video-id>/                ← 所有中間產物
│   ├── <video-id>.cut.mp4
│   ├── <video-id>.srt
│   ├── <video-id>.txt
│   ├── titles.md
│   ├── _subtitles/                    ← 四階段字幕檔都住這裡
│   └── short-tmp/A|B|C/               ← 短片中間檔
└── output/<標題><AGENT_TAG>/           ← 最終交付
```

`<video-id>` 是**你自己取的工作代號**，只用來當中間檔的資料夾名，跟最後的影片標題無關。取一個好認的就行，例如 `demo-ep01`。

---

## 1. 流程全景圖

```mermaid
flowchart TD
    subgraph LONG["階段 1 · 長片（必跑）"]
    direction TB
        S0["Step 0 環境自檢<br/>scripts/check-env.py"]
        S1["Step 1 建工作空間<br/>working/ + _subtitles/"]
        S2["Step 2 智能剪口播<br/>smart_cut.py<br/>產出 cut.mp4"]
        S31["Step 3-1 轉錄<br/>transcribe_groq.py<br/>產出 raw.json"]
        S32["Step 3-2 精準斷句<br/>resegment.py<br/>產出 raw.srt"]
        S33["Step 3-3 機械詞彙替換<br/>apply_vocab.py<br/>產出 vocab.srt"]
        S34["Step 3-4 AI 逐段清字<br/>不寫檔，只在對話中判讀"]
        S35["Step 3-5 撈疑慮術語<br/>find_dubious_terms.py<br/>產出 dubious-terms.md"]
        STOP1{{"STOP 1<br/>停下等使用者勘誤"}}
        S36["Step 3-6 套用更正<br/>finalize_subtitles.py<br/>產出 clean.srt"]
        GATE{{"硬關卡<br/>validate_srt.py<br/>非 0 就中止交付"}}
        S38["Step 3-8 純文字稿<br/>srt_to_txt.py<br/>產出 .txt 與 .srt"]
        S4["Step 4 產 10 個標題候選"]
        STOP3{{"STOP 3<br/>停下等使用者選編號"}}
        S5["Step 5 建立輸出資料夾"]
        S6["Step 6 產封面<br/>cover-image/draw.py"]
        S7["Step 7 寫 metadata.md"]
        S8["Step 8 打包 5 檔 + 自我檢查"]
        S9["Step 9 更新 HANDOFF.md"]
    end

    subgraph SHORT["階段 2 · 短片（選跑）"]
    direction TB
        T1["S1 完整讀過長片 SRT"]
        T2["S2 亮點偵測<br/>7 類檢核表評分"]
        T3["S3 組 A/B/C 三個候選版本"]
        STOP2{{"STOP 2<br/>停下等使用者選 A/B/C"}}
        T4["S4 切片組片<br/>clip_cut.py<br/>產出 short.mp4/.srt/.txt"]
        T5["S5 加結尾字卡<br/>add_end_card.py<br/>產出 16:9 乾淨版"]
        T6["S6 燒字幕<br/>burn_subtitles.py<br/>產出 16:9 字幕版"]
        T7["S7 轉 9:16 直式<br/>make_vertical.py<br/>產出直式版"]
        T8["S8 產 3 個短片標題"]
        STOP3B{{"STOP 3<br/>停下等使用者選編號"}}
        T9["S9 寫短片 metadata.md"]
        T10["S10 打包 7 檔 + 自我檢查"]
    end

    SRC(["原始影片<br/>raw/video-id/source.mp4"]) --> S0
    S0 --> S1 --> S2 --> S31 --> S32 --> S33 --> S34 --> S35 --> STOP1 --> S36 --> GATE
    GATE -->|"exit 0"| S38
    GATE -->|"非 0"| ABORT(["中止交付<br/>回報差異，不得硬出"])
    S38 --> S4 --> STOP3 --> S5 --> S6 --> S7 --> S8 --> S9

    T1 --> T2 --> T3 --> STOP2 --> T4 --> T5 --> T6 --> T7 --> T8 --> STOP3B --> T9 --> T10

    S9 -.->|"使用者要求才跑"| T1
    S2 -.->|"cut.mp4"| T4
    S38 -.->|"clean.srt"| T1

    S8 --> OUT1(["交付 5 檔<br/>mp4 / srt / txt / cover.png / metadata.md"])
    T10 --> OUT2(["交付 7 檔<br/>3 版 mp4 + srt / txt / cover.png / metadata.md"])
```

**看圖要抓的三件事：**

1. **主幹只有一條線，沒有分支**。這不是一個「可以跳著做」的流程，順序是有物理原因的（見每一步的「這一步在做什麼」）。
2. **有三個六角形的 STOP 是「人」的位置**。程式跑到那裡不會自己停 —— 是 AI Agent 依照行為契約必須停下來問你。
3. **短片線吃的是長片線的產物**（`cut.mp4` + `clean.srt`），所以長片沒跑完，短片不能開始。

---

## 2. 設計哲學：三分法與 STOP 關卡

### 2-1 為什麼是「腳本做機械工、AI 做判斷工、人做決策工」

做影片這件事，裡面混了三種性質完全不同的工作。把它們混在一起做，就是所有自動化剪輯工具最後都變成「還是要重做一遍」的原因。

| 分工 | 做什麼 | 為什麼由它做 | 這條流程裡的例子 |
|---|---|---|---|
| **腳本（確定性）** | 有標準答案、每次結果都要一樣、錯了看得出來 | 機器做零成本、零疲勞、可重跑、可驗證。**同樣的輸入必須得到同樣的輸出**，否則整條流程不可稽核 | 去靜音、切段、詞彙替換、時間碼驗證、編碼、轉直式 |
| **AI（語意判斷）** | 沒有標準答案但有明顯好壞、需要理解內容 | 這些事寫不出規則。「這句話是不是亮點」「這個標題有沒有吸引力」「這個『在』應該是『再』嗎」都要理解語意 | 逐段清字、抓亮點、寫標題、寫描述與社群貼文 |
| **人（不可逆決策）** | 一旦錯了，後面全部要重做；或只有本人知道答案 | 這些是**成本不對稱**的決策。AI 猜錯一個人名，你要等到影片上架被留言指正才發現 | 挑標題、挑短片版本、確認專有名詞、決定要不要上架 |

**判斷一件事該歸哪一類的簡單標準：**

- 如果同一個輸入應該永遠得到同一個輸出 → **腳本**。
- 如果需要「讀懂內容才知道怎麼做」，而且做錯了容易看出來、改起來便宜 → **AI**。
- 如果做錯了要**整條重跑**，或者**只有你知道正確答案** → **人**。

這條流程的每一步都被明確歸過類。腳本不會去猜語意，AI 不會去改時間碼，人只在三個地方被打擾。

### 2-2 為什麼要有 STOP 關卡

一個全自動的流程聽起來很美，但它有一個致命特性：**錯誤會沉默地往下游傳播，而且越傳越貴。**

舉個具體的例子。假設你的影片裡提到一個產品名，語音辨識聽成了另一個發音相近的詞：

```
沒有 STOP：
  聽錯 → 字幕錯 → 逐字稿錯 → AI 讀逐字稿寫標題（標題也錯）
       → 你選了那個錯標題 → 資料夾名用錯字建立
       → 封面上印了錯字 → metadata 的 SEO 關鍵字全錯
       → 上架 → 被留言指正 → 全部重做
```

一個字的錯誤，在流程末端變成七個檔案要重做，而且封面要重新花錢生一次。

```
有 STOP 1：
  聽錯 → 字幕錯 → find_dubious_terms 撈出來 → 你花 30 秒說「那個字是 XXX」
       → 後面全對
```

**STOP 關卡的本質，是把「錯誤修正成本」壓在最低的那個時間點。** 三個 STOP 分別卡在三個「再往下走就會擴散」的位置：

- **STOP 1**：字幕定稿前。字幕是後面所有文字產物的來源，這裡錯了全部都錯。
- **STOP 2**：短片編碼前。編碼很慢，剪出你不要的版本等於白燒一次。
- **STOP 3**：資料夾建立前。資料夾名一旦定了，五到七個檔名全部跟著它。

### 2-3 STOP 關卡是「行為契約」，不是程式強制

這一點必須講白：**沒有任何一支腳本會在 STOP 關卡阻止你往下跑。**

它們是寫在 `CLAUDE.md` 與 `SKILL.md` 裡、要求 AI Agent 遵守的**行為契約**。如果你自己手動跑指令，沒有人會攔你；如果你的 Agent 偷懶或誤解，它也可能一路衝到底。

所以：

- 如果你在改寫這條流程給自己用，**請保留這三個關卡的措辭強度**（「不准自己猜」「停下等使用者」這種寫法是刻意的）。
- 唯一有程式強制力的是 **`validate_srt.py` 這個硬關卡**，它會回傳非 0 的 exit code。這也是為什麼它被獨立標成「硬關卡」而不是 STOP。

---

## 3. 三個 STOP 關卡 + 一個硬關卡

| 關卡 | 位置 | 等什麼 | 為什麼不能省 | 違反的後果 |
|---|---|---|---|---|
| **🛑 STOP 1** | 長片 Step 3-5 之後、3-6 之前 | 使用者逐一確認 `dubious-terms.md` 裡的疑慮術語（人名、產品名、機構名、專業術語）該是哪幾個字 | 這些詞**只有你知道正確答案**。語音辨識對專有名詞的錯誤是系統性的 —— 同一個詞每次都錯得一模一樣，AI 從上下文也推不出來 | Agent 自己猜人名／產品名 → 字幕、逐字稿、標題、封面、SEO 全部帶著同一個錯字，而且沒有任何一個環節會發現 |
| **🛑 STOP 2** | 短片 S3 之後、S4 之前 | 使用者從 A（痛點型）／B（好奇型）／C（承諾型）三個候選版本中選一個 | 短片要不要成立，取決於**你想對觀眾說什麼**，這是內容策略不是技術判斷。而且 S4 之後的每一步都是全片重新編碼，很慢 | 剪出你不要的短片，白燒一次完整的四步編碼；發現不對還要從 S4 重跑 |
| **🛑 STOP 3** | 長片 Step 4 之後（10 個候選）／短片 S8 之後（3 個候選） | 使用者選一個標題編號 | 標題是**資料夾名與所有檔名的來源**。而且標題是內容行銷決策，AI 可以生得很好但不該替你拍板 | 資料夾一旦用錯標題建立，裡面 5～7 個檔案的檔名全部要改；封面上印的字也要重生 |
| **⛔ 硬關卡** | 長片 Step 3-7 | `validate_srt.py` 回傳 exit code 0 | 這是整條流程**唯一有程式強制力**的檢查點。它比對 `vocab.srt` 與 `clean.srt` 的段數、段號、時間碼字串是否完全一致 —— 也就是驗證「AI 清字時真的只改了文字，沒有動時間軸」 | **中止交付、回報差異、不得硬出成品。** 時間碼歪掉的字幕燒進影片會整支對不上嘴，而且看起來像是影片壞了不是字幕壞了，除錯極痛苦 |

> **硬關卡的一個已知除錯陷阱**：如果段數不一致，`validate_srt.py` 會**立刻**回傳 1 而不再往下檢查。所以你只會看到「段數不對」這一則訊息，看不到後續還有哪些段有問題。先把段數修對，再重跑一次看完整報告。

---

## 4. 長片流程 Step 0 ～ Step 9

---

### Step 0 — 環境自檢

| 輸入 | 動作 | 輸出 |
|---|---|---|
| 無 | 跑一次環境檢查腳本 | 主控台檢查報告；exit 0 = 可以開工 |

**bash**

```bash
python "./scripts/check-env.py"
```

**PowerShell**

```powershell
python "./scripts/check-env.py"
```

**這一步在做什麼**

分五段檢查十二項：基礎環境（Python ≥ 3.10、`ffmpeg`、`ffprobe`、`auto-editor`）、ffmpeg 進階功能（`drawtext` 與 `subtitles` 兩個 filter，缺了會在後面才炸）、Python 套件、API key（**只印「有／沒有」與來源路徑，絕不印出 key 的任何片段**）、專案設定與素材（`config/` 四個檔、中文字型）。

輸出用 `[OK] [INFO] [WARN] [ERR]` 四級標示，**只有 `[ERR]` 會讓 exit code 變成 1**。`[WARN]` 一律不擋 —— 例如你還沒設 Groq key，但今天只想先剪片不轉字幕，那完全沒問題。

有幾個容易誤判的點值得先知道：

- `auto-editor --version` **回傳 exit code 255 是正常的**，不是安裝失敗。腳本已經處理了。
- `auto-editor` 的執行檔不在 PATH 也沒關係，`smart_cut.py` 會 fallback 到 `python -m auto_editor`。但它必須裝在「你跑這個腳本的那個 Python 環境」裡。
- `skills/youtube-video-workflow/scripts/preflight.py` 是同類型的精簡版檢查，只驗基礎四項。兩支都可以跑，`check-env.py` 比較完整。

**你可以怎麼改**

- **想加檢查項**：直接編輯 `scripts/check-env.py`，照現有的 `check_xxx()` 函式模式加一個，並在 `main()` 裡呼叫。回傳 `[ERR]` 的項目才會擋住 exit code。
- **不想要 OpenAI 相關檢查**（例如你不用 `draw.py` 生封面）：檔案裡有三段用 `# --- 僅 Claude 版需要 ---` … `# --- 僅 Claude 版需要（結束）---` 夾起來的區塊，整段刪掉即可。
- **想把它接進 CI**：`check-env.py` 的 exit code 契約（只有 ERR 回 1）就是為了這件事設計的。另外 `scripts/quick_validate.py` 會編譯全 repo 的 `.py`、檢查 SKILL.md 引用的腳本是否存在、掃描個資殘留 —— 那支比較適合當 pre-commit 或 CI 的守門員。

---

### Step 1 — 收件與建工作空間

| 輸入 | 動作 | 輸出 |
|---|---|---|
| 使用者把原始影片放進 `raw/<video-id>/source.mp4` | 建 `working/<video-id>/_subtitles/`；用 `ffprobe` 讀影片規格並回報 | 空的工作資料夾 + 一份影片規格報告 |

**bash**

```bash
VIDEO_ID="demo-ep01"
mkdir -p "working/$VIDEO_ID/_subtitles"

ffprobe -v error \
  -show_entries format=duration \
  -show_entries stream=width,height,r_frame_rate,avg_frame_rate,codec_type \
  -of json "raw/$VIDEO_ID/source.mp4"
```

**PowerShell**

```powershell
$VideoId = "demo-ep01"
New-Item -ItemType Directory -Force "working/$VideoId/_subtitles" | Out-Null

ffprobe -v error `
  -show_entries format=duration `
  -show_entries stream=width,height,r_frame_rate,avg_frame_rate,codec_type `
  -of json "raw/$VideoId/source.mp4"
```

**這一步在做什麼**

兩件事，都是為了避免後面才發現問題。

第一，**先把 `_subtitles/` 建好**。這已經不是硬性前提 —— 字幕鏈裡的 `transcribe_groq.py`、`resegment.py`、`find_dubious_terms.py`、`finalize_subtitles.py` 在寫檔前都會 `mkdir(parents=True, exist_ok=True)` 自動補上層目錄，所以單獨重跑 `resegment.py` 不會炸。**真正不會自動建目錄的只有 `apply_vocab.py` 與 `srt_to_txt.py`** —— 輸出資料夾不存在時，是這兩支會失敗。一次建好，後面每一步都順，也方便你在裡面放筆記。

第二，**先看一眼影片規格**。你要在這裡知道四件事：

- **時長** → 決定 Step 2 的取樣位置，也讓你對轉字幕的花費有概念。
- **解析度** → 短片線的字卡會依來源解析度產生，不是 1080p 也沒關係，但你要知道。
- **`r_frame_rate` 和 `avg_frame_rate` 是否相等** → 不相等就是 VFR（可變幀率），螢幕錄影幾乎必然是。`smart_cut.py` 會自動處理，但你會發現剪片時間變長，那是正常的。
- **有沒有音軌** → 沒有音軌，整條字幕線都不用跑了。

**你可以怎麼改**

- **想換資料夾結構**：`raw/` `working/` `output/` 這三個名字沒有寫進任何腳本，全都是你在指令列傳的路徑。想改成 `01-source/` `02-wip/` `03-deliver/` 都可以，改的是 `CLAUDE.md`／`SKILL.md` 裡的路徑約定，不是程式。
- **想讓收件自動化**：這一步完全是 shell 操作，寫成一支自己的 `scripts/intake.sh` 或 `intake.ps1`，把 `ffprobe` 的判讀結果直接印成人話（「這是 VFR，剪片會比較久」），是很划算的改造。
- **想讓建目錄這件事徹底消失**：`apply_vocab.py` 與 `srt_to_txt.py` 是僅剩的兩個例外，在它們寫檔前補一行 `out_path.parent.mkdir(parents=True, exist_ok=True)`（其他腳本都已經是這樣寫的），整條流程就完全不需要事先建目錄了。但先建好仍然是好習慣，因為你會想在裡面放筆記。

---

### Step 2 — 智能剪口播（去靜音）

| 輸入 | 動作 | 輸出 |
|---|---|---|
| `raw/<video-id>/source.mp4` | **先剪 45 秒樣本試聽 → 確認參數 → 再剪全片** | `working/<video-id>/<video-id>.cut.mp4` |

**bash**

```bash
# 2-1 從全片約 1/3 處擷 45 秒當樣本
#     -ss 後面填「全片秒數 ÷ 3」的整數。例如 20 分鐘（1200 秒）的片就填 400
ffmpeg -ss 400 -t 45 -i "raw/$VIDEO_ID/source.mp4" \
  -c copy "working/$VIDEO_ID/sample.mp4"

python "$SKILL_DIR/scripts/smart_cut.py" "working/$VIDEO_ID/sample.mp4" \
  --out "working/$VIDEO_ID/sample.cut.mp4" \
  --threshold 0.04 --margin "0.25sec,0.25sec"

# 2-2 試聽滿意後，用同一組參數剪全片
python "$SKILL_DIR/scripts/smart_cut.py" "raw/$VIDEO_ID/source.mp4" \
  --out "working/$VIDEO_ID/$VIDEO_ID.cut.mp4" \
  --threshold 0.04 --margin "0.25sec,0.25sec"
```

**PowerShell**

```powershell
# 2-1 取樣試剪（-ss 填「全片秒數 ÷ 3」的整數，20 分鐘的片就填 400）
ffmpeg -ss 400 -t 45 -i "raw/$VideoId/source.mp4" `
  -c copy "working/$VideoId/sample.mp4"

python "$SkillDir/scripts/smart_cut.py" "working/$VideoId/sample.mp4" `
  --out "working/$VideoId/sample.cut.mp4" `
  --threshold 0.04 --margin "0.25sec,0.25sec"

# 2-2 剪全片
python "$SkillDir/scripts/smart_cut.py" "raw/$VideoId/source.mp4" `
  --out "working/$VideoId/$VideoId.cut.mp4" `
  --threshold 0.04 --margin "0.25sec,0.25sec"
```

**參數**

| 參數 | 必填 | 預設 | 說明 |
|---|---|---|---|
| `input` | ✅ 位置參數 | — | 輸入影片 |
| `--out` | ✅ | — | 輸出路徑（會自動建上層資料夾） |
| `--threshold` | ✖ | `0.04` | 音量門檻，會餵給 auto-editor 的 `--edit audio:threshold=` |
| `--margin` | ✖ | `"0.25sec,0.25sec"` | 每段語音前後保留的長度，支援前後不對稱寫法 |
| `--temp-dir` | ✖ | 系統暫存區 | 中間產物位置。**絕對不要指到雲端同步資料夾** |

**調參方向**

| 症狀 | 怎麼調 |
|---|---|
| 起手就用這組 | `--threshold 0.04 --margin "0.25sec,0.25sec"` |
| **剪到字**（句首句尾被吃掉） | 降門檻 + 加大留白：`--threshold 0.02 --margin "0.5sec,0.5sec"` |
| **剪太鬆**（停頓還留著） | 提高門檻：`0.05` → `0.06` |
| 要極俐落、開頭不留白 | `--threshold 0.06 --margin "0sec,0.1sec"` |

**這一步在做什麼**

去掉口播裡所有「沒在說話」的段落。一支自然錄的口播，靜音（思考、換氣、看講稿、講錯重來的空白）通常佔 30%～80%。剪掉之後：

- 影片節奏變緊，觀眾留存率上升。
- **音訊時長變短，Step 3 的轉字幕費用同比下降**（Groq 按時長計費）。
- 後面所有時間碼都以剪好的版本為準，所以這一步必須在轉字幕**之前**。

底層是 `auto-editor` 的音量門檻剪輯，但腳本在外面包了兩層保護：

**保護一：VFR → CFR 強制轉換。** 用 `ffprobe` 讀 `avg_frame_rate` 與 `r_frame_rate`，以 `Fraction`（分數）做**精確不等於**比對 —— 只要不完全相等就判定為可變幀率，先用 `ffmpeg -fps_mode cfr -r 30 -c:v libx264 -preset veryfast -crf 18 -c:a copy` 轉成固定幀率再交給 auto-editor。

為什麼要這麼嚴格？因為螢幕錄影軟體常常錄出 29.99999 fps 這種數字。如果用「差距小於 0.01 fps 就當作相同」的容差判定，這種檔案會被漏判，然後 auto-editor 會在片子中段之後**輸出全黑畫面但聲音正常** —— 而且不報錯。代價是每次剪片都多一次全片重新編碼，比較慢。這是刻意的取捨：**寧可慢，不要交出一支後半段全黑的影片。**

**保護二：全程在系統暫存區作業，成功才複製回目標路徑。** 雲端同步資料夾（Google Drive、OneDrive、Dropbox）在長時間寫入時，可能讓輸出檔「脫水」消失。所以腳本先在本機暫存區完成所有工作，用 `shutil.copy2` 搬回去。**如果你把 `--temp-dir` 指到同步資料夾裡，這層保護就失效了。**

跑完會印一行 `原長 HH:MM:SS → 新長 HH:MM:SS（剪掉 X.X%）`。

**你可以怎麼改**

- **調參數就好**：99% 的情況你只需要調 `--threshold` 和 `--margin`。先剪 45 秒樣本再剪全片這個習慣值得保留 —— 一支 40 分鐘的影片剪錯參數，重跑是 10 分鐘的事。
- **想換剪輯引擎**（例如改用 ffmpeg `silenceremove` filter、或 `unsilence`、或商業 API）：只要改 `smart_cut.py` 裡實際呼叫 auto-editor 的那個函式，**保持「吃一支 mp4、吐一支 mp4、路徑由 `--out` 決定」的介面不變**，後面所有步驟都不用動。同時記得改 `scripts/check-env.py` 裡的 auto-editor 檢查。
- **想加剪輯以外的處理**（降噪、音量正規化、去掉「呃」「那個」）：最乾淨的做法是**新增一支腳本插在 Step 2 之後**，而不是把它塞進 `smart_cut.py`。這條流程的每一步都是「吃檔案、吐檔案」，所以插隊很容易。
- **完全不想自動剪**：跳過這一步，直接把你手剪好的影片放成 `working/<video-id>/<video-id>.cut.mp4`。後面全部照跑。**但檔名要對**，因為後面所有步驟都吃這個檔。

---

### Step 3 — 轉字幕（8 個子步驟，順序不可調換）

這是整條流程最長也最關鍵的一段。先看全貌：

```
3-1 transcribe_groq.py     → _subtitles/raw.json        （word-level 時間碼）
3-2 resegment.py           → _subtitles/raw.srt         （中文語感精準斷句）
3-3 apply_vocab.py         → _subtitles/vocab.srt       （機械詞彙替換）
3-4 AI 逐段清字             →（不寫檔，在對話中判讀）
3-5 find_dubious_terms.py  → _subtitles/dubious-terms.md
    🛑 STOP 1 ─────────────── 停下等使用者勘誤
3-6 finalize_subtitles.py  → _subtitles/clean.srt       （套用使用者更正）
3-7 validate_srt.py        ⛔ 硬關卡
3-8 srt_to_txt.py          → <video-id>.txt
    + 複製 clean.srt       → <video-id>.srt
```

> **⚠️ 這條流程最致命的錯誤：對「原始檔」轉字幕，然後才剪片。**
> 一定要 **先剪片、再轉字幕**。順序反過來的話，字幕時間碼是對著原始檔算的，套到剪好的影片上會全部錯位，而且沒有任何自動化方法可以救回來，只能整條重跑。

---

#### Step 3-1 — 語音轉錄

| 輸入 | 動作 | 輸出 |
|---|---|---|
| `working/<video-id>/<video-id>.cut.mp4` | 送 Groq Whisper 轉錄，取得 word-level 時間碼 | `_subtitles/raw.json` |

**bash**

```bash
python "$SKILL_DIR/scripts/transcribe_groq.py" \
  "working/$VIDEO_ID/$VIDEO_ID.cut.mp4" \
  --out "working/$VIDEO_ID/_subtitles/raw.json"
```

**PowerShell**

```powershell
python "$SkillDir/scripts/transcribe_groq.py" `
  "working/$VideoId/$VideoId.cut.mp4" `
  --out "working/$VideoId/_subtitles/raw.json"
```

**參數**

| 參數 | 必填 | 預設 | 說明 |
|---|---|---|---|
| `audio` | ✅ 位置參數 | — | 音訊或影片檔（**mp4 可以直接餵，不必先抽音訊**） |
| `--out` | ✖ | 與輸入同名的 `.groq.json` | 輸出 JSON 路徑 |
| `--model` | ✖ | `whisper-large-v3-turbo` | Groq 模型名稱 |
| `--language` | ✖ | `zh` | ISO-639-1 語言代碼。傳空字串則讓 Groq 自動偵測 |
| `--prompt` | ✖ | 中性繁中提示 | 餵給 Whisper 的提示詞，用來提高專有名詞辨識率 |
| `--prompt-file` | ✖ | 無 | 從文字檔讀 prompt。優先序：`--prompt` > `--prompt-file` > 預設值 |
| `--temp-dir` | ✖ | 系統暫存目錄 | 檔案超過 24 MB 需要壓縮時，暫存檔要寫到哪裡。受限環境或暫存空間不足時指到專案內 |

**這一步在做什麼**

把聲音變成「每一個字都帶時間戳」的 JSON。注意輸出**不是** SRT —— 是一份 `verbose_json`，同時含 `segments`（Whisper 自己切的段）與 `words`（每個字的起訖秒數）。下一步的精準斷句要用到 word-level 時間碼，所以這裡不能只拿現成的段。

實作上有幾個值得知道的細節：

- **不需要 `groq` 這個 pip 套件**。整個 HTTP 請求是用標準庫 `urllib` 手刻 multipart 組出來的。這是刻意的可攜性取捨：少一個依賴，clone 下來就能跑。代價是換 SDK 要自己改。
- **超過 24 MB 會自動壓縮**。Groq 的上限是 25 MB，腳本設 24 MB 留緩衝，超過就用 `ffmpeg -ac 1 -ar 16000 -b:a 32k` 壓成暫存 mp3 再上傳。壓完仍超標就中止，請你手動切段。
- **壓縮的暫存檔預設寫在系統暫存目錄**，這對絕大多數人是對的。但如果你的執行環境只允許寫專案目錄內（受限沙箱），或系統暫存空間不足，就會在這一步失敗 —— 用 `--temp-dir "working/<video-id>/_tmp"` 把暫存指到專案內即可。
- **檔案太大時 Groq 回的是 `502 Bad Gateway` 不是 `413`**（被 Cloudflare 擋掉）。這個錯誤訊息極度誤導，腳本的錯誤提示已經幫你翻譯過了。
- **上傳檔名一律改寫成 `audio.<副檔名>`**，避開中文檔名的編碼問題。
- **API key 分三層尋找**：環境變數 `GROQ_API_KEY` → **目前工作目錄的 `.env`**（`GROQ_API_KEY=xxx`，`KEY=VALUE` 格式）→ `~/.groq_api_key`（**整份檔案就是那串 key**，沒有等號也沒有引號）。兩種檔案格式不一樣，別互相照抄。另外 `.env` 讀的是**目前工作目錄**的那一份，不是 repo 根目錄的 —— 從別的資料夾執行就會讀不到 key，這也是「一律在 repo 根目錄執行」這條慣例的原因之一。
- 你的 **API key 從頭到尾只會出現在 HTTP header**，任何 print 或錯誤訊息都不會含 key 值。

**🔒 隱私告知（必讀）**：使用這一步，**你的完整音訊會上傳到 Groq 的雲端服務**。如果影片內容涉及個資、未公開資料或敏感議題，請先評估。不接受的話可以改用本地 Whisper（見「你可以怎麼改」）。

**你可以怎麼改**

- **提高專有名詞辨識率**：把你的頻道常用詞寫進一個文字檔，用 `--prompt-file` 傳進去。這是**在辨識階段就修正**，比事後替換乾淨。
- **換語言**：`--language en` 之類。但要注意：**下一棒 `resegment.py` 的斷句常數是為繁體中文口播調校的**（每段秒數、字數上限、標點集、發語詞白名單），換語言必須一併重調，否則字幕會過長或過碎。
- **換掉整個語音辨識服務**（改用 OpenAI Whisper API、Azure Speech、本地 `faster-whisper`、AssemblyAI…）：改寫 `transcribe_groq.py`，**唯一的硬性要求是輸出 JSON 的結構要維持** —— 至少要有 `segments`（含 `start`/`end`/`text`）與 `words`（含 `word`/`start`/`end`）。`resegment.py` 只認這兩個欄位。
- **不想上傳到任何雲端**：本地 Whisper 完全可行，而且**不需要任何 API key**（`pip install openai-whisper` 或 `faster-whisper`）。兩者都支援 word-level 時間碼（要明確開啟 `word_timestamps=True`），所以 `resegment.py` 的精準斷句**照樣能用**。唯二的代價是：(1) 速度——沒有 GPU 的話大模型會跑得比實時還慢；(2) 輸出格式不同——本地 Whisper 把 `words` 放在**每個 segment 裡面**，而 `resegment.py` 讀的是**頂層** `words` 陣列，需要一支約 30 行的攤平轉換腳本。完整做法見 [`CUSTOMIZE.md` 的〈換用本地 Whisper〉](CUSTOMIZE.md#3-5-我要換掉-groq改用本地-whisper)。
  若你用的實作真的拿不到 word-level 時間碼，那就跳過 `resegment.py`，直接用 Whisper 自己切的段當 `raw.srt` —— 斷句會差一點，但整條流程仍然跑得動。

---

#### Step 3-2 — 精準斷句

| 輸入 | 動作 | 輸出 |
|---|---|---|
| `_subtitles/raw.json`（可選 `--audio`） | 依中文語感重新切段 | `_subtitles/raw.srt` |

**bash**

```bash
python "$SKILL_DIR/scripts/resegment.py" \
  "working/$VIDEO_ID/_subtitles/raw.json" \
  --audio "working/$VIDEO_ID/$VIDEO_ID.cut.mp4" \
  --out "working/$VIDEO_ID/_subtitles/raw.srt"
```

**PowerShell**

```powershell
python "$SkillDir/scripts/resegment.py" `
  "working/$VideoId/_subtitles/raw.json" `
  --audio "working/$VideoId/$VideoId.cut.mp4" `
  --out "working/$VideoId/_subtitles/raw.srt"
```

**參數**

| 參數 | 必填 | 預設 | 說明 |
|---|---|---|---|
| `json_file` | ✅ 位置參數 | — | Step 3-1 的 JSON |
| `--out` | ✅ | — | 輸出 SRT |
| `--audio` | ✖ | 無 | 給了才會跑 ffmpeg `silencedetect` 修正段界留白 |
| `--silence-db` | ✖ | `-35` | 靜音判定分貝 |
| `--silence-dur` | ✖ | `0.25` | 靜音判定最短秒數 |
| `--max-duration` | ✖ | `3.0` | 單段最長秒數 |
| `--min-duration` | ✖ | `0.6` | 單段最短秒數 |
| `--max-chars` | ✖ | `15` | 單段字寬上限（硬上限） |
| `--soft-chars` | ✖ | `10` | 單段字寬軟上限（超過就開始找機會斷） |

> **`--audio` 必須是「送去轉錄的那一支同一個檔案」**（也就是 `cut.mp4`，不是原始檔）。否則 silencedetect 找到的靜音點跟字幕時間軸對不上，修出來的段界會更糟。

**這一步在做什麼**

Whisper 自己切的段落，是照「聲學上的停頓」切的，不是照「中文讀起來順不順」切的。結果就是一堆這樣的字幕：

```
所以我們今天要講的
                        ← 斷在這裡讀起來很怪
是這個工具怎麼用
```

這支腳本把 word-level 時間碼拿回來，用**中文語感規則**重新切。切點的優先序是：

```
1. 強標點  。！？!?…        ← 最想切這裡
2. segment 邊界（容差 0.25 秒）
3. 弱標點  ，、；：
4. 硬切（往回最多 4 個詞找標點）  ← 走投無路才用
```

字寬計算是 ASCII 記 0.5、非 ASCII 記 1.0，所以中英夾雜的句子長度估得準。

還有兩層「孤兒殘尾」防護。孤兒殘尾是指切完之後留下一小截沒有意義的字（例如單獨一段只有「的」或「然後」）：

- **前瞻守衛**：切之前先看後面還剩多少，如果切下去會留一個殘尾就不切。
- **事後救援**：切完再掃一遍，把已經產生的殘尾併回去。
- 另有一個**發語詞白名單**（好、嗯、欸、誒、對、來、喔、哦、OK、ok），用來辨識「這一小段其實是發語詞，是正常的，不是殘尾」。

**一個必須知道的行為**：`write_srt()` 會對時間碼做**單調化**（保證後一段不早於前一段），並把短於 0.3 秒的段拉長到 0.3 秒。所以**輸出的時間碼不完全等於 Whisper 的原始值**。這不影響後面（硬關卡比的是 `vocab.srt` vs `clean.srt`，兩邊都是這一步之後的產物），但不要在文件裡宣稱「時間碼 100% 等於 Whisper 原值」。

**你可以怎麼改**

- **字幕太長／太碎**：調 `--max-chars` 與 `--soft-chars`。手機直式看短片時，13～15 字寬大約是一行的極限。
- **換語言**：四個切段常數與腳本內的標點集、發語詞白名單全都要重調。英文口播的合理值跟中文差很多（英文按單字數而非字寬算比較合理）。
- **想改切點優先序**：`resegment()` 函式裡的優先序是這支腳本的核心價值，改之前先在幾支真實影片上跑 A/B 比較。**建議的改法是先複製一份腳本改，兩份輸出都燒進影片看哪個順。**
- **完全不想要這一步**：可以。直接把 Whisper 的 `segments` 寫成 SRT 當 `raw.srt` 用，後面全部照跑。字幕會比較不順，但流程不會壞。

---

#### Step 3-3 — 機械詞彙替換

| 輸入 | 動作 | 輸出 |
|---|---|---|
| `_subtitles/raw.srt` | 套用 `config/vocab.json` 的固定替換表 | `_subtitles/vocab.srt` |

**bash**

```bash
python "$SKILL_DIR/scripts/apply_vocab.py" \
  "working/$VIDEO_ID/_subtitles/raw.srt" \
  --out "working/$VIDEO_ID/_subtitles/vocab.srt"
```

**PowerShell**

```powershell
python "$SkillDir/scripts/apply_vocab.py" `
  "working/$VideoId/_subtitles/raw.srt" `
  --out "working/$VideoId/_subtitles/vocab.srt"
```

**參數**

| 參數 | 必填 | 預設 | 說明 |
|---|---|---|---|
| `src` | ✅ 位置參數 | — | 輸入 SRT |
| `--out` | ✅ | — | 輸出 SRT |
| `--vocab` | ✖ | 自動尋找 | 詞彙表 JSON 路徑 |

**詞彙表的尋找順序**：`--vocab` → 環境變數 `YTWF_VOCAB` → 工作目錄往上的 `config/vocab.json` → 腳本位置往上的 `config/vocab.json` → **空表**。

找不到就印一行 `[INFO] 未載入詞彙表，略過機械替換` 然後 **exit 0**。所以你可以完全不設定就把流程跑完。（但如果設定檔存在卻是壞的 JSON，那會 exit 1 並印出行號欄號 —— 「不存在」和「壞掉」是兩回事。）

**這一步在做什麼**

語音辨識對專有名詞的錯誤是**系統性**的：同一個詞，每支影片都錯得一模一樣。與其每次人工修，不如把「固定會錯的詞」列成一張表，用程式一次換掉。

真正的技術難點在**跨段替換**。Whisper 常常把一個詞切在兩段的邊界：

```
段 12  ...我們打開Cloud
段 13  Code 來示範
```

逐段替換的話，`Cloud Code` 這一條規則永遠湊不齊、必定失效。這支腳本的做法是：

1. 把所有段落的文字接成一條長字串，同時記錄每個字元原本屬於哪一段。
2. 在長字串上做替換。
3. 用**最大餘數法**，按各段原本貢獻的字數**比例**把結果分回去。

這樣可以保證 **段數、段號、時間碼完全不變，也不會產生空段** —— 這是後面硬關卡能過的前提。

**代價**：新舊字數差很多時，跨段詞的斷點會不自然。例如一個 4 字詞換成 6 字詞、而它剛好被切成 3+1 跨在兩段，新的 6 個字會依 3:1 拆成 4+2 分回去，斷點不會落在你直覺的位置。這是為了保住時間碼付的代價，不是 bug。

**設定這張表的三個陷阱**（完整說明見 `config/README.md`）：

1. **順序即優先序**。這是陣列不是物件，由上往下執行，前面換掉的字後面就看不到了。**長詞必須排在短詞前面。**
2. **短詞的全域替換會把整份字幕改壞**。替換是純字串比對，**沒有詞界概念、區分大小寫**。`["Gem", "Gems"]` 會把 `Gemini` 變成 `Gemsini`；`["AI", "人工智慧"]` 會把 `AIGC` 變成 `人工智慧GC`。寧可多寫幾條長詞。
3. **字數差很大的詞不要放進來**，留給下一階段的段號規則處理。

**你可以怎麼改**

- **養你自己的表**：`cp config/vocab.example.json config/vocab.json` 然後開始加。建議流程是「跑完一支影片 → 把這次又錯的詞記下來 → 判斷它是不是每次都這樣錯 → 是才加進表」。只錯這一次的用 Step 3-6 的 `--replace` 處理就好。
- **多個頻道／多種主題共用一個 repo**：用 `--vocab` 指到不同的表，或用環境變數 `YTWF_VOCAB` 切換。
- **想加詞界判斷**（讓 `Gem` 不會命中 `Gemini`）：改 `apply_vocab.py` 的 `_apply_pairs()`，把字串比對換成帶 `\b` 的正則。但要注意**中文沒有詞界**，`\b` 在中文上幾乎無效，這個改法只對英文詞有用。
- **不需要這一步**：不建立 `config/vocab.json` 就好，腳本會直接原樣複製過去。**但不要跳過這個指令** —— 硬關卡的 `--raw` 參數必須是 `vocab.srt`，跳過會讓比對基準錯位。

---

#### Step 3-4 — AI 逐段清字

| 輸入 | 動作 | 輸出 |
|---|---|---|
| `_subtitles/vocab.srt` | AI **完整讀過整份**，修錯字、補標點、刪贅詞 | 無檔案輸出；更正意見帶到 Step 3-6 |

這一步沒有指令 —— 它是這條流程裡「AI 做判斷工」的主戰場。

**這一步在做什麼**

語音辨識的輸出有三類問題是機械規則解不掉的，必須理解語意才能修：

- **同音錯字**：在／再、的／得／地、做／作、以／已。
- **缺標點**：Whisper 的中文標點很不穩定，而下游的 `srt_to_txt.py` **只在強標點處換段**，沒補標點的話整份逐字稿會變成一大坨。
- **贅詞**：「那個那個」刪掉一個、「對對對」留一個就好。

**清字五不可（違反即失敗）**

| # | 規則 | 為什麼 |
|---|---|---|
| 1 | **不可動時間碼** | 硬關卡逐字元比對時間碼字串 |
| 2 | **不可合併段落** | 進來 N 段就要出去 N 段 |
| 3 | **不可拆分段落** | 同上 |
| 4 | **不可移動文字** | 第 5 段的話要留在第 5 段。搬到第 6 段，字幕就會比嘴晚一拍 |
| 5 | **不可增刪語意** | 只能修錯字、補標點、刪口頭禪。不可以「順一下句子」 |

**兩個常見的判斷題：**

- 刪掉贅詞之後那一段會變成空的 → **保留原樣**，不要留空段。
- 發現 Whisper 斷句斷錯了，某個資訊應該屬於上一段或下一段 → **不要動**。**時間碼正確比斷句完美重要。**

完整規則見 `skills/youtube-video-workflow/references/cleanup-rules.md`。

**你可以怎麼改**

- **調整清字的鬆緊**：改 `references/cleanup-rules.md`。這份文件是 AI 清字時唯一的行為依據，改它就等於改 AI 的行為。例如你想要更口語的字幕（保留所有語助詞），把「刪贅詞」那條改掉就行。
- **完全不要 AI 清字**：跳過 3-4，`vocab.srt` 直接當 `clean.srt` 用（複製一份即可，硬關卡會過因為兩份完全一樣）。字幕會保留所有語音辨識的原始錯誤，但流程不會壞。
- **改用別的方式清字**（例如自己寫一支規則腳本，或送另一個 LLM）：只要輸出仍然遵守「五不可」，硬關卡就會放行。

---

#### Step 3-5 — 撈疑慮術語（🛑 STOP 1）

| 輸入 | 動作 | 輸出 |
|---|---|---|
| `_subtitles/vocab.srt` | 掃描字幕，把含有疑慮術語的段落撈成報表 | `_subtitles/dubious-terms.md` |

**bash**

```bash
python "$SKILL_DIR/scripts/find_dubious_terms.py" \
  "working/$VIDEO_ID/_subtitles/vocab.srt" \
  --out "working/$VIDEO_ID/_subtitles/dubious-terms.md"
```

**PowerShell**

```powershell
python "$SkillDir/scripts/find_dubious_terms.py" `
  "working/$VideoId/_subtitles/vocab.srt" `
  --out "working/$VideoId/_subtitles/dubious-terms.md"
```

**參數**

| 參數 | 必填 | 預設 | 說明 |
|---|---|---|---|
| `src` | ✅ 位置參數 | — | 輸入 SRT |
| `--out` | ✅ | — | 輸出 Markdown 報表 |
| `--terms "a,b,c"` | ✖ | 自動尋找 | 自訂關鍵字，逗號分隔 |
| `--terms-file` | ✖ | 自動尋找 | 術語表檔案（一行一詞，`#` 開頭是註解） |

**優先序**：`--terms` → `--terms-file` → 環境變數 `YTWF_DUBIOUS_TERMS` → `config/dubious-terms.txt` → 空表。

> ⚠️ **`--terms` 是「完全取代」而不是「附加」。** 一旦你在指令列給了它，設定檔就整個作廢。這是最容易誤會的地方。

**這一步在做什麼**

`vocab.json` 處理的是「**確定會錯**」的詞（直接改掉），這一步處理的是「**可能會錯**」的詞（撈出來給人看）。

| | `vocab.json` | `dubious-terms.txt` |
|---|---|---|
| 用途 | 確定會錯，自動改掉 | 可能會錯，撈出來給人確認 |
| 行為 | 修改字幕 | **只產報表，完全不動字幕** |

報表會列出每個命中段落的**段號 + 時間碼 + 原文**，讓你可以直接跳到影片那個時間點聽一次。

設計原則是**寧可多撈不可漏撈** —— 多撈幾段你只是多看幾行，漏撈一個就是錯字上架。所以術語表放寬一點沒關係。

**🛑 STOP 1 在這裡**

Agent 讀完 `dubious-terms.md` 之後，必須把每個疑慮段落（段號、時間碼、原文）**列在對話中**，然後**停下來問你怎麼改，不准自己猜**。

為什麼不准猜？因為這些詞的正確答案**只存在於你的腦袋裡**。人名怎麼寫、產品的官方大小寫是什麼、某個機構的正式名稱 —— 從上下文推不出來，而且推錯了不會有任何錯誤訊息。

**你可以怎麼改**

- **養你自己的術語表**：`cp config/dubious-terms.example.txt config/dubious-terms.txt`，把你頻道會提到的人名、產品名、機構名、專業術語一行一個放進去。
- **想改報表格式**：改 `find_dubious_terms.py` 的 `scan_srt()`。例如你想輸出成 CSV 讓非技術的協作者用試算表勾選，這是很小的改動。
- **想把 STOP 1 變成程式強制**：可以讓這支腳本在「有命中且沒有對應的更正檔」時 exit 1。但要想清楚 —— 那會讓「這次真的沒有需要改的詞」也變成錯誤狀態。
- **不需要這一步**：不建立術語表，報表就會是 0 筆，STOP 1 自然沒東西可停。但**強烈建議至少放五到十個你頻道的核心專有名詞**，這是投報率最高的一張表。

---

#### Step 3-6 — 套用更正

| 輸入 | 動作 | 輸出 |
|---|---|---|
| `_subtitles/vocab.srt` + 使用者在 STOP 1 給的更正 | 套用替換規則 | `_subtitles/clean.srt` |

**bash**

```bash
python "$SKILL_DIR/scripts/finalize_subtitles.py" \
  "working/$VIDEO_ID/_subtitles/vocab.srt" \
  --out "working/$VIDEO_ID/_subtitles/clean.srt" \
  --replace "舊字->新字" \
  --replace "390:AGE->Agent"
```

**PowerShell**

```powershell
python "$SkillDir/scripts/finalize_subtitles.py" `
  "working/$VideoId/_subtitles/vocab.srt" `
  --out "working/$VideoId/_subtitles/clean.srt" `
  --replace "舊字->新字" `
  --replace "390:AGE->Agent"
```

**參數**

| 參數 | 必填 | 說明 |
|---|---|---|
| `src` | ✅ 位置參數 | 輸入 SRT |
| `--out` | ✅ | 輸出 SRT |
| `--replace` | ✖ | 替換規則，**可重複給多次** |
| `--replacements-file` | ✖ | 內建替換表（TSV）。不給則找 `YTWF_REPLACEMENTS` → `config/replacements.tsv` → 空表 |

**⚠️ 兩種 `--replace` 規則的行為不一樣，這是最容易踩的坑**

| 寫法 | 名稱 | 作用範圍 | 大小寫 | 詞界 | 執行順序 |
|---|---|---|---|---|---|
| `"舊字->新字"` | **全域規則** | 全部段落 | **不敏感** | **無詞界限制** | 後 |
| `"390:舊字->新字"` | **段號規則** | **只有第 390 段** | **敏感** | 字面替換 | 先 |

具體差別：

- 全域規則 `"Gem->Gems"` 會把 `Gemini` 改成 `Gemsini`（無詞界 + 不敏感）。
- 段號規則 `"390:AGE->Agent"` 只動第 390 段，而且不會誤傷同段裡的 `age`（大小寫敏感）。

**規則：只要那個字有可能誤傷別的地方，一律用段號規則。**

還有一個例外要注意：**全域規則有跨段替換引擎，段號規則沒有**。所以如果那個要修的詞剛好被切在兩段的邊界，你只能用全域規則，或者拆成兩條段號規則分別收拾。

**這一步在做什麼**

把 STOP 1 的人工判斷，轉成可重跑、可版控的**確定性操作**。這一點很重要：更正不是「AI 手動編輯了 SRT 檔」，而是「一組明確的替換規則被套用了」。所以你隨時可以重跑，結果一樣；也可以把常用規則沉澱進 `config/replacements.tsv`，下次自動套用。

`config/replacements.tsv` 用 TAB 分隔，一行一條，`#` 開頭是註解：

```
舊字	新字
```

它會在你指令列給的 `--replace` **之前**套用。用途是放「每支影片都要修、但不適合放進 `vocab.json`」的規則。

**你可以怎麼改**

- **把重複出現的更正沉澱下來**：同一條 `--replace` 你打了三次以上，就該把它移進 `config/replacements.tsv`。
- **改成吃 YAML／JSON 設定檔**：`--replace` 給多次在 shell 裡有點囉嗦。改成吃一個結構化檔案是很自然的改造，動的是 `main()` 的參數解析，替換引擎本身不用碰。
- **不需要這一步**：如果 STOP 1 沒有任何要改的，直接 `--out` 不帶任何 `--replace` 跑一次（等於複製），或直接複製 `vocab.srt` 成 `clean.srt`。**不要跳過**，硬關卡需要這個檔存在。

---

#### Step 3-7 — 時間碼硬關卡 ⛔

| 輸入 | 動作 | 輸出 |
|---|---|---|
| `_subtitles/vocab.srt` + `_subtitles/clean.srt` | 逐段比對結構是否完全一致 | exit code（0 = 放行） |

**bash**

```bash
python "$SKILL_DIR/scripts/validate_srt.py" \
  --raw   "working/$VIDEO_ID/_subtitles/vocab.srt" \
  --clean "working/$VIDEO_ID/_subtitles/clean.srt"
```

**PowerShell**

```powershell
python "$SkillDir/scripts/validate_srt.py" `
  --raw   "working/$VideoId/_subtitles/vocab.srt" `
  --clean "working/$VideoId/_subtitles/clean.srt"
```

> `--raw` 與 `--clean` **兩個都是必填的具名參數**，沒有位置參數寫法。
> 而且 `--raw` 必須是 `vocab.srt`（不是 `raw.srt`）。比對基準是「AI 清字前 vs 清字後」，不是「最原始 vs 最終」。

**檢查什麼**

```
1. 段數一致？      ← 不一致立刻 return 1，不再往下檢查
2. 逐段：段號吻合、時間碼字串完全相同、clean 的文字非空
3. clean 的時間碼格式是 \d{2}:\d{2}:\d{2},\d{3}
4. 每段 start ≤ end
5. 每段不與前一段重疊
```

**exit code 非 0 → 中止交付、回報差異、不得硬出成品。**

**這一步在做什麼**

這是整條流程唯一有**程式強制力**的檢查點，它的存在理由只有一個：**AI 清字的時候可能會不小心動到時間碼或段落結構，而這種錯誤在影片燒出來之前完全看不出來。**

字幕時間碼歪掉的影片，症狀是「字幕跟嘴對不上」，但看起來像是影片壞了、像是編碼有問題、像是播放器的鍋 —— 你會往完全錯誤的方向除錯很久。所以在字幕還是純文字的階段就把它擋下來。

**兩個已知的格式陷阱**：時間碼 regex 強制 `\d{2}:\d{2}:\d{2},\d{3}`，所以（a）超過 99 小時、（b）小時只有一位數、（c）用 `.` 而不是 `,` 當毫秒分隔（部分字幕工具的輸出）都會被判格式錯誤。如果你用外部工具編輯過 SRT，這是第一個要檢查的地方。

**你可以怎麼改**

- **想加更多檢查**：例如「單段字數不得超過 N」「不得有連續兩段完全相同的文字」。加在 `validate_srt.py` 裡，回傳非 0 即可。
- **想放寬時間碼格式**：改那條 regex。但**不要放寬「段數一致」與「時間碼字串完全相同」這兩條** —— 那是這支腳本存在的全部意義。
- **想接進 CI／pre-commit**：它的 exit code 契約很乾淨，可以直接用。
- **不要拿掉它。** 如果你覺得它擋住你了，那通常代表清字階段真的動到了不該動的東西。

---

#### Step 3-8 — 產出純文字稿

| 輸入 | 動作 | 輸出 |
|---|---|---|
| `_subtitles/clean.srt` | 去掉時間碼、依標點合併成段落；並把 clean.srt 複製一份出來 | `<video-id>.txt` + `<video-id>.srt` |

**bash**

```bash
python "$SKILL_DIR/scripts/srt_to_txt.py" \
  "working/$VIDEO_ID/_subtitles/clean.srt" \
  --out "working/$VIDEO_ID/$VIDEO_ID.txt"

cp "working/$VIDEO_ID/_subtitles/clean.srt" "working/$VIDEO_ID/$VIDEO_ID.srt"
```

**PowerShell**

```powershell
python "$SkillDir/scripts/srt_to_txt.py" `
  "working/$VideoId/_subtitles/clean.srt" `
  --out "working/$VideoId/$VideoId.txt"

Copy-Item -LiteralPath "working/$VideoId/_subtitles/clean.srt" `
  -Destination "working/$VideoId/$VideoId.srt"
```

**這一步在做什麼**

把字幕變回「可以讀的文章」。規則很簡單：**只在強標點 `。！？!?…` 處換段**；ASCII 字元相鄰時補一個空白，中文則直接相接。

⚠️ **這就是為什麼 Step 3-4 一定要補標點。** 如果清字階段沒補，整份逐字稿會變成一大段沒有換行的文字牆 —— 而且後面 Step 4 的標題生成、Step 7 的描述撰寫都是讀這份 `.txt`，讀起來吃力就寫得差。

`_subtitles/` 裡的中間檔全部留在原地不刪（理由見[第 6 節](#6-四階段字幕檔命名慣例)），只有 `.srt` 和 `.txt` 被複製到 `working/<video-id>/` 根層供後續使用。

**你可以怎麼改**

- **換段規則太嚴／太鬆**：改 `srt_to_txt.py` 的標點集。例如加入 `；` 讓段落短一點。
- **想要帶時間碼的逐字稿**（方便寫章節時間碼）：改成每段開頭加上 `[HH:MM:SS]`。這是很小的改動，但對寫 metadata 幫助很大。
- **想同時輸出 Markdown**：例如每段前面加 `> ` 變引用格式，方便貼進筆記軟體。

---

### Step 4 — 產 10 個標題候選（🛑 STOP 3）

| 輸入 | 動作 | 輸出 |
|---|---|---|
| `working/<video-id>/<video-id>.txt` | 依 `references/marketing-spec.md` 產 10 個標題 | `working/<video-id>/titles.md`；**停下等使用者選編號** |

這一步沒有腳本 —— 是 AI 讀逐字稿之後生成。

**這一步在做什麼**

標題是 YouTube 上唯一決定「有沒有人點進來」的東西，而 AI 生標題有兩個真實優勢：（a）它剛好完整讀過逐字稿，知道影片真的講了什麼；（b）它可以一次生十個不同角度的，讓你比較。

10 個候選要**四組策略各 2～3 個**：

| 策略 | 抓什麼 |
|---|---|
| **痛點／解放型** | 觀眾現在正在受什麼苦 |
| **教學／Know-how 型** | 看完能學會做什麼 |
| **對比／反問型** | 用衝突或問句製造好奇 |
| **具體／案例型** | 用數字、時間、真實情境當錨點 |

**硬性要求：必須讀完 `.txt` 再生，不可以憑影片主題憑空想像。** 憑空想的標題會出現「影片裡根本沒講的東西」，那是 YouTube 上最傷留存率的一種標題。

**🛑 STOP 3 在這裡**：把 10 個標題列在對話中，**停下等使用者選一個編號**。不准自己挑一個往下跑。

**你可以怎麼改**

- **改標題策略**：`skills/youtube-video-workflow/references/marketing-spec.md` 是所有文案產出的**唯一真實來源**（標題、描述、社群貼文、SEO 全都依它）。改那份文件，不要改 SKILL.md 裡的零星描述。
- **改數量**：10 個是個平衡點（夠比較但不會看到累）。想要 5 個或 15 個，改 marketing-spec.md。
- **想要標題 A/B 測試**：這條流程沒有這個機制，但你可以在 `metadata.md` 裡多留一個「備用標題」欄位，上架一週後換掉再看數據。

---

### Step 5 — 建立輸出資料夾

| 輸入 | 動作 | 輸出 |
|---|---|---|
| 使用者選定的標題 | 清洗成合法資料夾名，建立資料夾 | `output/<清洗後標題><AGENT_TAG>/` |

**清洗規則（以 Windows 為最嚴格基準）**

| 要處理的 | 怎麼做 |
|---|---|
| `? ! : / \ < > \| " *` | 移除，或換成全形等價字元（`？ ！ ：`…） |
| 結尾的空白或句點 | **一定要去掉**。Windows 會產生無法刪除的資料夾 |
| `AGENT_TAG` | 讀 `config/channel.json` 的 `AGENT_TAG`，**預設空字串** |

> macOS/Linux 其實只需要處理 `/` 和 NUL，但**照 Windows 的規則做，三個平台都安全**。

**關於 `AGENT_TAG`**：這個欄位的原始設計，是為了把「同一支影片交給不同 AI 代理人處理」的成果分開比較（例如 `output/某標題 [Claude]/` 和 `output/某標題 [Codex]/`）。**如果你不做這種比較，讓它維持空字串就好。** 留著它有一個副作用：方括號在 PowerShell 裡是萬用字元，之後所有檔案操作都要記得加 `-LiteralPath`。

**資料夾名加 tag，裡面的檔名不加。**

**你可以怎麼改**

- **改命名慣例**：例如加日期前綴 `2026-08-10_標題/`，或用集數編號 `EP12_標題/`。這純粹是文件約定，改 `CLAUDE.md`／`SKILL.md` 就好。
- **想按年月分層**：`output/2026-08/標題/`。同樣只是約定。
- **關掉 tag**：`config/channel.json` 裡 `"AGENT_TAG": ""`。

---

### Step 6 — 產封面

| 輸入 | 動作 | 輸出 |
|---|---|---|
| 選定的標題 + `assets/style/*` + `assets/persona/<YOUR_PERSONA>.png` | 用 gpt-image-2 的 edit 模式生圖 | `output/<標題><TAG>/cover.png` |

**bash**

```bash
python "./skills/cover-image/draw.py" "<你的封面 prompt>" \
  --edit "assets/persona/<YOUR_PERSONA>.png" \
  --size 1536x1024 --quality low \
  --name cover \
  --outdir "output/<標題><AGENT_TAG>"
```

**PowerShell**

```powershell
python "./skills/cover-image/draw.py" "<你的封面 prompt>" `
  --edit "assets/persona/<YOUR_PERSONA>.png" `
  --size 1536x1024 --quality low `
  --name cover `
  --outdir "output/<標題><AGENT_TAG>"
```

**生封面前的 SOP（缺一不可，而且每一次都要重做）**

1. **讀 `assets/style/reference-thumbnails.png`** —— 你自己頻道既有封面的拼圖，讓 AI 先「看過」你的視覺語言。（新頻道還沒有封面 → **跳過這步**，不會壞。）
2. **讀 `assets/style/cover-style.md`** —— 色票、構圖、prompt 範本。
3. **重新讀 `assets/persona/<YOUR_PERSONA>.png`** —— 見下方的紅字警告。
4. **依主題決定強調色** —— 對照 `cover-style.md` 的「主題 → 主色」表。
5. **寫 prompt，然後才呼叫。**

> **🔴 每一次都必須重新讀「原始」人物基準照，絕對不可以拿上一張生成的封面當 `--edit` 的輸入。**
> 模型每生成一次都會放大一點誤差。拿生成結果再去生成，人物會**逐代漂移**，五代之後就完全不像本人了 —— 而且過程中不會有任何錯誤訊息，你只會覺得「最近的封面怎麼怪怪的」。
> 這條規則**只寫在文件裡，程式不會強制**。

**寫 prompt 的兩條鐵律**

1. **只描述位置與場景，不要重新描述五官或穿著。** 如果你在 prompt 裡寫「穿藍色襯衫」但基準照是黑外套，模型會在兩者之間妥協，產生一個四不像的人。正確寫法是「畫面右側放置輸入基準照中的人物，姿勢為 XXX，人物樣貌、五官、髮型、服裝全部延續輸入的基準照」。
2. **`--edit` 一次只吃一張圖。** 所以人物基準照跟風格參考圖**不能同時傳**。風格參考只能靠 AI 先用 Read「看過」再寫進 prompt 文字裡。

**你必須知道的四個坑**

| 坑 | 說明 |
|---|---|
| **`draw.py` 一定會輸出帶時間戳的檔名** | 產出的是 `cover_<YYYYMMDD_HHMMSS>.png`，**跑完要手動改名成 `cover.png` 並刪掉時間戳版本**。忘了刪，交付資料夾裡就會多一個殘檔 |
| **`403 Organization must be verified`** | 這**不是** key 錯。gpt-image-2 硬性要求 OpenAI 帳號完成 Individual 驗證（需身分證件與臉部驗證）。新手最常誤判的一個錯誤 |
| **cwd 敏感度極高** | `.env` 是從**目前工作目錄**讀的、`--outdir` 的相對路徑也相對於 cwd。**務必在 repo 根目錄執行**，或一律給絕對路徑 |
| **品質預設 low 是刻意的** | `low` 每張約 US$0.015（1536×1024），`medium` 約 4 倍、`high` 約 17 倍。封面用 low 完全夠。**要升級請先問過使用者**，不要自作主張 |

**🔒 隱私告知**：使用 `--edit` 生封面時，**你的人物基準照會上傳到 OpenAI**。

**沒有人物照怎麼辦**：`assets/persona/` 在 clone 下來時是**空的**（`.gitignore` 擋掉了所有照片，這是刻意的）。你有兩個選擇：（a）自備一張半身去背 PNG 放進去；（b）**把 `--edit` 整段拿掉**，改生不含真人的主題封面。後者完全可行，只是風格會不一樣。**不要在沒有基準照的情況下宣稱封面「像本人」。**

**你可以怎麼改**

- **換生圖服務**（Midjourney、Stable Diffusion、本地 ComfyUI、或你的 Agent 內建生圖）：改寫或取代 `skills/cover-image/draw.py`。**唯一的介面要求是「最後在 `output/<標題>/` 產出一個 `cover.png`」**，其他都可以換。同時記得改 `.env.example`、`requirements.txt`、`scripts/check-env.py` 裡的 OpenAI 相關段落。
- **換視覺風格**：改 `assets/style/cover-style.md`。那份文件是封面風格的唯一真實來源，色票、構圖比例、prompt 範本全在裡面。
- **不要封面自動化**：跳過這一步，自己用 Canva／Figma 做完丟進資料夾。後面的打包步驟只檢查「有沒有 `cover.png`」。
- **想批次生多個候選封面**：`draw.py` 支援 `--n`（1～8），費用線性相乘。

---

### Step 7 — 寫 metadata

| 輸入 | 動作 | 輸出 |
|---|---|---|
| `<video-id>.txt` + `references/marketing-spec.md` | 產出六大區塊的上架素材 | `output/<標題><TAG>/metadata.md` |

**六大區塊（長片版）**

| # | 區塊 | 規格重點 |
|---|---|---|
| 1 | **10 個標題候選** | 三種風格穿插；**標註使用者最後選定的是哪一個** |
| 2 | **影片描述 ≤ 300 字** | Hook（前兩行必須吸睛，因為 YouTube 只顯示這麼多）+ 3 個關鍵知識點列點 + CTA。第一段的情緒要呼應選定標題的類型 |
| 3 | **社群貼文（FB / IG / Threads 各一）** | **嚴禁任何 Emoji**、每段 ≤ 3 行、**嚴格 150～200 字**、誠摯口吻、結尾放一個引發思考的互動問題 |
| 4 | **SEO 關鍵字 15～20 個** | 而且**必須含「YouTube 標籤欄位（直接複製）」段落**：主關鍵字、次關鍵字、長尾關鍵字、競品搜尋詞各做一份半形逗號分隔的純文字版，**外加一份「全部一次貼」的整合版** |
| 5 | **章節時間碼** | 依字幕段落抓，建議性質 |
| 6 | **上架前 checklist** | 標題／封面／字幕／描述前 100 字含主關鍵字／章節時間碼／標籤／播放清單／社群同步 |

**這一步在做什麼**

把一支剪好的影片，變成「可以直接複製貼上到 YouTube 後台」的東西。第 4 項的「全部一次貼」整合版特別值得說明：YouTube 的標籤欄位是一個純文字輸入框，你不會想一個一個貼。所以 metadata 裡直接準備好一份可以整段複製的字串。

**必須先 Read `references/marketing-spec.md`，一律以它為準。** 上面的表格只是摘要，真正的規格（字數、語氣、禁用元素）都在那份文件裡。

**你可以怎麼改**

這一步幾乎所有東西都在 `references/marketing-spec.md` 一個檔案裡：

- **改語氣**：那份文件裡有 `{TONE_OF_VOICE}` 之類的佔位符可以填。
- **解禁 Emoji**：「嚴禁 Emoji」是原作者的頻道偏好，不是硬規則。改掉就好。
- **改字數**：150～200 字、≤300 字都是可調的。
- **加平台**（LinkedIn、X、小紅書、Bluesky）：在 marketing-spec.md 的社群貼文段加一節。
- **改欄位結構**：例如你要的是可以直接餵給 YouTube API 的 JSON 而不是 Markdown —— 改 marketing-spec.md 的輸出格式描述即可，這一步本來就是 AI 寫的，沒有腳本要改。

---

### Step 8 — 打包與自我檢查

| 輸入 | 動作 | 輸出 |
|---|---|---|
| `working/<video-id>/` 的產物 + Step 6/7 的產出 | 複製、改名、逐項自我檢查 | `output/<標題><AGENT_TAG>/` 裡的 5 個檔 |

**bash**

```bash
OUT="output/<標題><AGENT_TAG>"
cp "working/$VIDEO_ID/$VIDEO_ID.cut.mp4" "$OUT/<標題>.mp4"
cp "working/$VIDEO_ID/$VIDEO_ID.srt"     "$OUT/<標題>.srt"
cp "working/$VIDEO_ID/$VIDEO_ID.txt"     "$OUT/<標題>.txt"
# cover.png 與 metadata.md 已由 Step 6 / 7 直接產在 $OUT
ls -la "$OUT"
```

**PowerShell**

```powershell
$Out = "output/<標題><AGENT_TAG>"
Copy-Item -LiteralPath "working/$VideoId/$VideoId.cut.mp4" -Destination "$Out/<標題>.mp4"
Copy-Item -LiteralPath "working/$VideoId/$VideoId.srt"     -Destination "$Out/<標題>.srt"
Copy-Item -LiteralPath "working/$VideoId/$VideoId.txt"     -Destination "$Out/<標題>.txt"
Get-ChildItem -LiteralPath $Out
```

> ⚠️ `AGENT_TAG` 若含 `[` `]`，PowerShell 的每一個 `Copy-Item`／`Get-ChildItem`／`Test-Path` **都要加 `-LiteralPath`**，否則會靜默找不到路徑。

詳細的交付物清單與自我檢查表見 [第 7 節](#7-交付物清單與自我檢查)。

**你可以怎麼改**

- **改交付結構**：例如把字幕放進 `subs/` 子資料夾。純約定，改文件即可。
- **加壓縮包**：打包完順手 `zip` 一份，方便丟給協作者。
- **加自動上傳**：這條流程刻意**停在「產出檔案」**，不碰上傳。要接 YouTube Data API 的話，這裡是最自然的接點 —— 但強烈建議保留「上傳前人工確認」這一關。

---

### Step 9 — 更新交班紀錄

| 輸入 | 動作 | 輸出 |
|---|---|---|
| 本次工作的結果 | 更新 `HANDOFF.md` | 更新後的 `HANDOFF.md` |

寫進去的東西：完成了哪些項目、輸出在哪個資料夾、封面狀態、還有什麼待審、下一步是什麼。

**這一步在做什麼**

`HANDOFF.md` 是「交班檯」。這條流程假設你可能：（a）今天做一半明天繼續、（b）在兩台電腦之間切換、（c）讓不同的 AI Agent 接力。這三種情況共同的問題是**下一個接手的人（或 AI）不知道上次做到哪**。

寫交班紀錄的唯一原則：**寫得像給陌生人看。** 不要假設下一個接手的知道你做了什麼。

建議加一條維護規則：**只保留最近 3 個狀態，更舊的搬到 `HANDOFF-archive.md`。** 否則它會無止盡地長，長到沒有人願意讀。

**你可以怎麼改**

- **不需要交班**（你自己一個人、一次做完）：跳過，或把它降級成一行日期紀錄。
- **改成結構化格式**：例如 YAML frontmatter 或 JSON，方便程式讀。
- **接到別的地方**：換成 GitHub Issue、專案管理工具、你的筆記軟體都可以。這一步沒有任何程式依賴。

---

## 5. 短片流程 S1 ～ S10

**前置條件（硬性）**：

```
working/<video-id>/<video-id>.cut.mp4   ← 剪好的長片
working/<video-id>/<video-id>.srt       ← 時間碼對齊 cut.mp4 的字幕
```

**注意是 `cut.mp4` 對應的字幕，不是原始檔的。** 短片的所有切點都是照字幕時間碼算的，用錯了整支短片會對不上。

所以：**長片流程沒跑完，短片不能開始。**

---

### S1 — 完整讀過長片字幕

| 輸入 | 動作 | 輸出 |
|---|---|---|
| `working/<video-id>/<video-id>.srt` | AI **強制完整讀過整份**，建立對時間碼分布的理解 | 無（內部理解） |

**這一步在做什麼**

短片的價值來自「從 20 分鐘裡挑出最好的 60 秒」。這件事**不能只看片段就做** —— 只讀開頭 50 段就下判斷，你會系統性地錯過影片後半段的高潮（而口播影片的高潮通常在後半）。

「完整讀過」是行為契約的一部分，跟 STOP 關卡同一個性質：程式不會強制，但省掉它，後面的所有判斷都建立在殘缺的資訊上。

**你可以怎麼改**

- **字幕太長讀不完**（超長影片）：可以先分段摘要再統合，但**不要只讀前面就下判斷**。
- **改成先用程式預篩**：例如寫一支腳本抓出所有含問號、數字、「其實」「但是」的段落，縮小 AI 要細讀的範圍。這是很好的改造方向，尤其對超過一小時的影片。

---

### S2 — 亮點偵測

| 輸入 | 動作 | 輸出 |
|---|---|---|
| 完整 SRT | 用 7 類檢核表逐段評 0～3 分 | 內部評分表 |

**7 類檢核表**

| 類型 | 在找什麼 |
|---|---|
| **痛點宣告** | 「你是不是也常常⋯⋯」 |
| **反問句** | 製造好奇缺口的問題 |
| **數字承諾** | 「三個步驟」「省下 80%」 |
| **強斷言** | 「這件事其實只有一個關鍵」 |
| **轉折揭密** | 「但是⋯⋯」「後來我才發現⋯⋯」 |
| **價值結算** | 「所以整件事的重點是⋯⋯」 |
| **行動指令** | 「你今天就可以試試看⋯⋯」 |

**這一步在做什麼**

把「什麼叫做亮點」這個模糊的直覺，變成**七個可以逐段打分的具體特徵**。這樣做有兩個好處：（a）AI 的判斷變得可解釋、可爭論（「你覺得第 47 段是亮點？它符合哪一類？」）；（b）不同影片之間的判斷標準一致。

**你可以怎麼改**

- **改檢核表**：這七類是為「教學／知識型口播」設計的。如果你的頻道是 Vlog、開箱、遊戲實況，該找的東西完全不同（情緒高點、意外、笑點、成果揭曉）。**這張表值得你花時間改成自己的。**
- **改權重**：現在七類等權重。你可以讓「反問句」加倍計分（如果你的觀眾吃這一套）。
- **完全人工挑**：直接跳到 S3，自己給時間碼。程式不在乎那些時間碼是誰決定的。

---

### S3 — 組三個候選版本（🛑 STOP 2）

| 輸入 | 動作 | 輸出 |
|---|---|---|
| S2 的評分表 | 組出 A/B/C 三個不同策略的版本 | `working/<video-id>/shorts-candidates.md`；**停下等使用者選 A/B/C** |

**三個版本的策略分工**

| 版本 | 策略 | 開頭抓什麼 |
|---|---|---|
| **A** | 痛點型 | 「你是不是也遇過⋯⋯」 |
| **B** | 好奇型 | 「有一件事我一直沒說⋯⋯」 |
| **C** | 承諾型 | 「三分鐘讓你學會⋯⋯」 |

**每一版的三幕結構**

| 幕 | 長度 | 內容 |
|---|---|---|
| **Hook** | **≤ 5 秒** | 第一句就要抓住人。滑手機的人給你的時間就這麼多 |
| **Body** | 60～100 秒 | 3～6 段，**不超過 8 段**。段落太多會顯得跳 |
| **CTA** | 5～15 秒 | 引導看完整影片／訂閱 |

**兩條硬性規則**

1. **先以 60 秒為目標，上限 120 秒。** 短片的完播率隨長度斷崖式下降。
2. **每一個切點都必須對齊字幕段落邊界，不准切到一句話中間。** 切在句中的短片，聽起來就是「被硬切」，而且觀眾會在第一秒就知道這是剪出來的。

`shorts-candidates.md` 要寫進：三版各自的時間碼、三幕劇本、預估命中率與理由。

**🛑 STOP 2 在這裡**：停下等使用者選 A/B/C。

**你可以怎麼改**

- **改三種策略**：A/B/C 的分工是為了讓你「比較不同角度」，不是這三個角度有什麼神聖性。換成「教學型／故事型／爭議型」都可以。
- **改長度目標**：60 秒是 YouTube Shorts 的甜蜜點。如果你主攻 TikTok 或 Reels，數字不一樣。
- **改成生更多候選**：三個是「夠選但不會選擇困難」的數字。
- **想做非線性重組**（把後面的段落拉到前面當 Hook）：⚠️ **`clip_cut.py` 會自動依起始時間排序段落，做不到這件事。** 要非線性重組，得先分別切出片段再自己 concat，或改寫 `clip_cut.py` 拿掉排序。

---

### ⛓ S4 → S5 → S6 → S7：這四步的順序不可調換

在講細節之前，先把這四步為什麼是這個順序講清楚。這是整個短片流程最容易做錯、而且做錯了看不出原因的地方。

```
S4 clip_cut       切片組片      → short.mp4          （16:9，無字卡，無燒字幕）
S5 add_end_card   加結尾字卡    → short_with_card.mp4（16:9 乾淨版）★交付
S6 burn_subtitles 燒字幕        → short_subtitled.mp4（16:9 字幕版）★交付
S7 make_vertical  轉 9:16       → short_916.mp4      （直式版）★交付
```

**先看關鍵事實：這條鏈上有三個中間產物剛好就是三個交付物。**

| 交付物 | 有字卡？ | 有燒字幕？ | 由哪一步產生 |
|---|---|---|---|
| 16:9 乾淨版 | ✅ | ❌ | **S5 的輸出** |
| 16:9 字幕版 | ✅ | ✅ | **S6 的輸出** |
| 9:16 直式版 | ✅ | ✅ | **S7 的輸出** |

這張表就是順序的答案 —— 這條鏈是**逐步加東西**的，每加一層剛好停下來留一個成品。

**為什麼字卡必須在燒字幕「之前」加（S5 早於 S6）**

三個理由，任何一個都足以定案：

1. **交付物結構決定的。** 「16:9 乾淨版」的定義就是**有字卡、沒有燒字幕**。它只可能是「加完字卡、還沒燒字幕」那個瞬間的產物。如果你先燒字幕，就再也做不出這個版本了 —— 除非你把 `add_end_card` 跑第二次（拿原始的 `short.mp4` 再接一次字卡），等於多一整輪編碼。
2. **每多一次編碼就多一次畫質損失，而燒進去的文字最禁不起壓。** 文字邊緣是高頻細節，是 H.264 最先犧牲的東西。順序正確時，燒好的字只會再被編碼一次（S7 轉直式）；順序顛倒的話，字要先被 `burn_subtitles` 編一次、再被 `add_end_card` 編一次、再被 `make_vertical` 編一次。
3. **「卡片一律在燒字幕之前加」這條規則對片頭卡也成立。** 如果你哪天想改成加**片頭**卡而不是片尾卡：先加卡再燒字幕的話，你只要把 SRT 時間碼整體往後推卡片長度就好；先燒字幕再加片頭卡的話，**畫面上的字幕已經定死在錯誤的位置，救不回來**。養成「先加卡、後燒字」的習慣，你永遠不會踩到這個坑。

順帶一提，這也是為什麼字卡的解析度、fps、pixel format、取樣率、聲道數全部都用 `ffprobe` 從來源影片讀出來 —— 任何一項跟來源不一致，`concat` 就會失敗或產生錯亂的畫面。

**為什麼直式版必須用「已燒字幕版」當輸入（S7 晚於 S6）**

`make_vertical.py` 做的是：把 16:9 的內容等比縮小放在畫面中間，上下用模糊放大的同一畫面填滿。**內容完全不裁切。**

因為字幕已經燒在畫面裡了，它會**跟著前景一起等比縮放**，位置與比例自動正確。你不需要為直式版重燒一次字幕 —— 而重燒是一整套額外的工作：直式的畫面寬度只有 1080，字型大小、邊界、換行策略全都要重新設定一次。

而且因為字卡在 S5 就加好了，**直式版自帶字卡**，不用另外處理。

**如果你調換順序會發生什麼**

| 錯誤順序 | 症狀 |
|---|---|
| S6 → S5（先燒字幕再加字卡） | **做不出「16:9 乾淨版」這個交付物**；燒好的字多被編碼一次，邊緣糊掉；日後改片頭卡必定錯位 |
| S7 → S6（先轉直式再燒字幕） | 要為 1080 寬的直式畫面重調字型大小與邊界；字幕還可能壓到上下的模糊背景區 |
| S5 → S7 跳過 S6 | 直式版沒有字幕，而且**做不出「16:9 字幕版」**。Shorts 有很大比例的觀眾是靜音觀看的，沒字幕等於沒訊息 |

---

### S4 — 切片組片

| 輸入 | 動作 | 輸出 |
|---|---|---|
| `cut.mp4` + `.srt` + 選定版本的時間碼 | 切多段、串接、重編 SRT | `short-tmp/<版本>/short.mp4` + `.srt` + `.txt` |

**bash**

```bash
python "$SKILL_DIR/scripts/clip_cut.py" \
  --input-mp4 "working/$VIDEO_ID/$VIDEO_ID.cut.mp4" \
  --input-srt "working/$VIDEO_ID/$VIDEO_ID.srt" \
  --segments "00:00:08.500-00:00:13.200,00:00:45.100-00:01:30.800" \
  --out-dir "working/$VIDEO_ID/short-tmp/A" \
  --max-duration 120.0
```

**PowerShell**

```powershell
python "$SkillDir/scripts/clip_cut.py" `
  --input-mp4 "working/$VideoId/$VideoId.cut.mp4" `
  --input-srt "working/$VideoId/$VideoId.srt" `
  --segments "00:00:08.500-00:00:13.200,00:00:45.100-00:01:30.800" `
  --out-dir "working/$VideoId/short-tmp/A" `
  --max-duration 120.0
```

**參數**

| 參數 | 必填 | 預設 | 說明 |
|---|---|---|---|
| `--input-mp4` | ✅ | — | 來源長片（`cut.mp4`） |
| `--input-srt` | ✅ | — | 來源字幕 |
| `--segments` | ✅ | — | `起-迄` 用逗號分隔多段 |
| `--out-dir` | ✅ | — | 輸出資料夾 |
| `--basename` | ✖ | `short` | 輸出檔名前綴 |
| `--audio-fade` | ✖ | `0.0`（關閉） | 每段切點的音訊淡入淡出秒數 |
| `--max-duration` | ✖ | `120.0` | **只警告不阻擋** |

**時間格式**支援 `HH:MM:SS`、`HH:MM:SS.mmm`、`HH:MM:SS,mmm`、`MM:SS`、`SS`。

**這一步在做什麼**

從長片切出你選的那幾段、串成一支，同時**把 SRT 重新編號並平移時間碼**，讓字幕跟新影片對得上。第三個輸出 `.txt` 是短片的純文字稿，寫 metadata 時會用到。

**為什麼一律重新編碼、不能用 `-c copy`**：`-c copy` 是 stream copy（不重新編碼，很快），但它只能在**關鍵幀（keyframe）**上切。你選的切點幾乎不可能剛好落在關鍵幀上，結果就是開頭出現一段黑畫面或殘影，而且各段的時間戳接不起來。所以這裡固定走 `filter_complex trim + concat` 重新編碼（`libx264 -preset medium -crf 20` / `aac -b:a 192k` / `+faststart`）。慢，但正確。

**三個已知限制**

| 限制 | 說明 |
|---|---|
| **會自動依起始時間排序** | 做不到非線性重組（把後面的段放前面當 Hook） |
| **`--max-duration` 只警告不阻擋** | 超過 120 秒仍然會照跑，靠你自己在 checklist 把關 |
| **同一個 `--out-dir` 跑第二次會直接覆蓋** | 做 A/B/C 三候選時，**要用不同的 `--out-dir` 或不同的 `--basename`** |

**小技巧**：切點有「喀」的爆音時，`--audio-fade 0.05` 通常就夠了。這個值會自動夾限在該段長度的一半以內，不用擔心設太大。

**你可以怎麼改**

- **要非線性重組**：改 `clip_cut.py` 拿掉排序邏輯。但要注意排序在那裡也有防呆作用（避免你不小心給了重疊的段落）。
- **要不同的編碼參數**：`-crf`、`-preset` 都寫在腳本裡，直接改。注意 `make_vertical.py` 的音訊位元率預設也是 192k，跟這裡一致 —— 如果你改了這裡，記得兩邊一起改，否則直式版音質會掉一階。
- **要加轉場效果**：這是最常見的改造需求。`filter_complex` 的 concat 前面加 `xfade` 就可以做交叉溶接，但要自己算時間。

---

### S5 — 加結尾字卡

| 輸入 | 動作 | 輸出 |
|---|---|---|
| `short-tmp/<版本>/short.mp4` | 程式生成一張字卡畫面接在片尾 | `short_with_card.mp4`（**＝16:9 乾淨版，交付物之一**） |

**bash**

```bash
python "$SKILL_DIR/scripts/add_end_card.py" \
  --input-mp4  "working/$VIDEO_ID/short-tmp/A/short.mp4" \
  --output-mp4 "working/$VIDEO_ID/short-tmp/A/short_with_card.mp4" \
  --duration 3.0 \
  --text "完整影片請見說明欄"
```

**PowerShell**

```powershell
python "$SkillDir/scripts/add_end_card.py" `
  --input-mp4  "working/$VideoId/short-tmp/A/short.mp4" `
  --output-mp4 "working/$VideoId/short-tmp/A/short_with_card.mp4" `
  --duration 3.0 `
  --text "完整影片請見說明欄"
```

**參數**

| 參數 | 必填 | 預設 | 說明 |
|---|---|---|---|
| `--input-mp4` / `--output-mp4` | ✅ | — | 輸入／輸出 |
| `--duration` | ✖ | `3.0` | 字卡秒數 |
| `--text` | ✖ | `完整影片請見說明欄` | 字卡文字（可被 `config/channel.json` 的 `END_CARD_TEXT` 覆寫） |
| `--font` | ✖ | 自動尋找 | 中文字型檔路徑 |
| `--font-size` | ✖ | `0`（自動） | 0 = 依畫面高度自動算（1080p 約 72） |
| `--bg-color` | ✖ | `0x000000` | 底色。支援 `#RRGGBB` 寫法 |
| `--text-color` | ✖ | `0xFFFFFF` | 字色 |
| `--border-color` / `--border-width` | ✖ | 黑 / `0` | 文字描邊 |

**字型尋找順序**：`--font` → 環境變數 `YTWF_FONT`（相容別名 `END_CARD_FONT`）→ `config/channel.json` 的 `FONT_PATH` → 平台內建 fallback 清單（Windows msjh／macOS PingFang／Linux Noto CJK）→ 全部落空就**明確報錯 exit 1**（不會靜默產出豆腐字）。

**這一步在做什麼**

短片的最後放一張「完整影片在說明欄」的字卡，把 Shorts 的流量導到長片。這張字卡是**純程式生成的**（ffmpeg `drawtext`），不需要任何圖檔素材 —— 換句話說，clone 下來就能用，不用先做圖。

技術上的關鍵是：字卡的**解析度、fps、pixel format、取樣率、聲道數全部從來源影片用 `ffprobe` 讀出來**，不是寫死 1920×1080。這是必要的，因為只要有任何一項跟來源不一致，`concat` 就會失敗或產生錯亂的畫面。（來源影片沒有音軌時，腳本會自動走無音訊分支。）

**需要 ffmpeg 支援 `drawtext` filter**（也就是 build 時要帶 `--enable-libfreetype`）。很多精簡版或 static build 沒有，會報 `No such filter: drawtext`。`scripts/check-env.py` 會事先檢查這一項。

**你可以怎麼改**

- **換文案／顏色**：`--text`、`--bg-color`、`--text-color`。想要品牌色的話寫進 `config/channel.json` 一勞永逸。
- **換成圖片字卡**（有設計好的片尾卡 PNG）：改 `add_end_card.py`，把 `drawtext` 換成 `-loop 1 -i endcard.png`。這樣就能放 logo、QR code、訂閱按鈕。
- **要片頭而不是片尾**：把 concat 的順序調換。但**注意這樣做會讓整份 SRT 時間碼錯位** —— 你得同時把 `short.srt` 的所有時間碼往後推字卡的長度。
- **不要字卡**：跳過這一步，把 `short.mp4` 直接當作「16:9 乾淨版」交付。後面 S6 的輸入改成 `short.mp4` 就行。

---

### S6 — 燒字幕

| 輸入 | 動作 | 輸出 |
|---|---|---|
| `short_with_card.mp4` + `short.srt` | 把字幕燒進畫面 | `short_subtitled.mp4`（**＝16:9 字幕版，交付物之一**） |

**bash**

```bash
python "$SKILL_DIR/scripts/burn_subtitles.py" \
  "working/$VIDEO_ID/short-tmp/A/short_with_card.mp4" \
  "working/$VIDEO_ID/short-tmp/A/short.srt" \
  "working/$VIDEO_ID/short-tmp/A/short_subtitled.mp4"
```

**PowerShell**

```powershell
python "$SkillDir/scripts/burn_subtitles.py" `
  "working/$VideoId/short-tmp/A/short_with_card.mp4" `
  "working/$VideoId/short-tmp/A/short.srt" `
  "working/$VideoId/short-tmp/A/short_subtitled.mp4"
```

**參數**

| 參數 | 必填 | 預設 | 說明 |
|---|---|---|---|
| `input_mp4` `srt` `output_mp4` | ✅ 三個位置參數 | — | **順序固定** |
| `--font-name` | ✖ | 依平台 | Windows `Microsoft JhengHei`／macOS `PingFang TC`／Linux `Noto Sans CJK TC`。**這是系統字型「名稱」不是檔名** |
| `--font-size` | ✖ | `0`（不指定） | 0 = 不寫入 force_style，維持與既有成品一致的視覺 |
| `--fonts-dir` | ✖ | 無 | 額外的字型搜尋目錄 |
| `--force-style` | ✖ | 無 | 自訂 ASS style 字串，串接在最後（同名項以你的為準） |
| `--crf` | ✖ | `20` | x264 品質 |

**這一步在做什麼**

把 SRT 的文字**燒進影片畫面裡**（hard sub），而不是當作可開關的字幕軌。Shorts 平台大多不支援外掛字幕，而且有很大比例的觀眾是靜音滑手機的 —— 沒有燒進去的字幕等於不存在。

實作上有一個 Windows 專屬的細節：ffmpeg 的 `subtitles` filter 對路徑跳脫非常敏感（尤其是 Windows 的磁碟機代號那個冒號）。腳本的解法是 **`os.chdir()` 切到 SRT 所在的目錄再跑 ffmpeg**，只傳檔名不傳路徑。這個 `chdir` 有包 `try/finally`，例外時工作目錄會還原。但也因此，**這支腳本不適合在多執行緒或需要維持 cwd 的情境裡呼叫**。

**⚠️ 最重要的降級規則：豆腐字時 ffmpeg 仍然會回 exit 0。**

中文能不能正確顯示，取決於 ffmpeg 的 libass 有沒有找到中文字型。Windows 上通常剛好 fallback 到有中文的字型所以「看起來能用」；Linux／macOS／Docker 上很可能燒出一整排豆腐方塊 `□□□` —— **而 ffmpeg 完全不會報錯**。

所以：**跑完一定要自己開來看一眼。** 如果是豆腐字：

1. 用 `--font-name` 指定一個系統實際存在的中文字型名稱（不是檔名）。
2. 修不好的話，**改交付外掛 SRT，並且明確告知使用者「字幕沒有燒進去」**。
3. **絕對不可以在燒失敗的情況下宣稱「已燒錄字幕」。**

腳本跑完會印一行 `[CHECK]` 提醒你這件事。

**你可以怎麼改**

- **改字幕樣式**：`--force-style` 吃的是 ASS 的 style 字串，可以調位置、描邊、陰影、背景框。例如：`--force-style "OutlineColour=&H80000000,BorderStyle=3,MarginV=30"`。
- **改字型大小**：`--font-size` 用的是 ASS 的 384×288 座標單位，不是像素。**預設 0（不指定）是刻意的** —— 貿然給值會讓字幕比你既有的成品大一截，前後不一致。
- **想做動態字幕**（逐字高亮、跳動效果）：這超出 `subtitles` filter 的能力，要改用 ASS 格式手寫特效，或改接 `ffmpeg` 以外的工具。
- **不要燒字幕**：跳過這一步，S7 的輸入改成 `short_with_card.mp4`，交付時附外掛 SRT。

---

### S7 — 轉 9:16 直式

| 輸入 | 動作 | 輸出 |
|---|---|---|
| `short_subtitled.mp4`（**必須是已燒字幕版**） | 模糊背景填充轉直式 | `short_916.mp4`（**＝直式版，交付物之一**） |

**bash**

```bash
python "$SKILL_DIR/scripts/make_vertical.py" \
  "working/$VIDEO_ID/short-tmp/A/short_subtitled.mp4" \
  --out "working/$VIDEO_ID/short-tmp/A/short_916.mp4" \
  --crf 20
```

**PowerShell**

```powershell
python "$SkillDir/scripts/make_vertical.py" `
  "working/$VideoId/short-tmp/A/short_subtitled.mp4" `
  --out "working/$VideoId/short-tmp/A/short_916.mp4" `
  --crf 20
```

**參數**

| 參數 | 必填 | 預設 | 說明 |
|---|---|---|---|
| `input` | ✅ 位置參數 | — | 建議用已燒字幕版 |
| `--out` | ✅ | — | 輸出 mp4 |
| `--crf` | ✖ | `20` | x264 品質（數字愈小畫質愈好） |
| `--audio-bitrate` | ✖ | `192k` | 音訊位元率 |
| `--width` / `--height` | ✖ | `1080` / `1920` | 輸出尺寸，**必須是正偶數**（H.264 限制） |
| `-v` / `--verbose` | ✖ | 關 | 印出完整 ffmpeg 指令與完整 stderr |

**這一步在做什麼**

把 16:9 的影片變成手機直式的 9:16，而且**內容完全不裁切**。做法是：

```
背景：同一支影片放大到填滿 1080×1920，然後高斯模糊（sigma=25）
前景：同一支影片等比縮到寬 1080，置中疊在背景上
```

上下的空白就被自己的模糊放大版填滿了。這比「上下補黑邊」好看很多，也比「裁掉左右」安全 —— 裁切會把畫面兩側的內容切掉，而口播影片的人物常常不在正中央。

音訊用 `-map 0:a?`（問號代表可以沒有音軌）。轉完之後腳本會用 `ffprobe` **硬性驗證輸出必須是 1080×1920**，不對就報錯。

**你可以怎麼改**

- **換尺寸**：`--width` / `--height`。例如做 1:1 方形版就 `--width 1080 --height 1080`。
- **換背景效果**：改 `build_filter()` 裡的 `gblur=sigma=25`。改成純色底就把整段背景 filter 換成 `color=`；想要更模糊就調高 sigma。
- **要裁切而不是填充**：把前景的 `scale=W:-2` 改成 `scale=...:force_original_aspect_ratio=increase,crop=W:H`。**但要小心人物被切掉。**
- **要調整前景的垂直位置**（例如把畫面往上移，下方留空間放大字）：改 overlay 的 y 座標。這是很實用的改造。

---

### S8 — 產 3 個短片標題（🛑 STOP 3）

| 輸入 | 動作 | 輸出 |
|---|---|---|
| 短片的 `.txt` | 產 3 個更短更聳動的標題 | `working/<video-id>/short-titles.md`；**停下等使用者選** |

**這一步在做什麼**

短片標題跟長片標題的邏輯不一樣：更短、更直接、更聳動。**建議 ≤ 40 字** —— Shorts 的標題在手機上顯示空間極小，長標題會被截斷，而被截掉的往往剛好是重點。

3 個（不是 10 個）是因為短片的內容範圍窄，能寫的角度本來就少；生 10 個只會得到 10 個換句話說。

**🛑 STOP 3 在這裡**：跟長片 Step 4 同一個關卡、同一個理由 —— 資料夾名與 7 個檔名都跟著這個標題走。

**你可以怎麼改**

- **改字數上限與語氣**：`references/marketing-spec.md` 的「短片差異」段。
- **想跟長片標題連動**（例如統一加系列前綴）：把規則寫進 marketing-spec.md，不要靠每次臨場記得。

---

### S9 — 寫短片 metadata

| 輸入 | 動作 | 輸出 |
|---|---|---|
| 短片 `.txt` + `references/marketing-spec.md` 的「短片差異」段 | 產出短片版素材 | `output/<短片標題><TAG> (Short)/metadata.md` |

**相對長片的覆寫規則**

| 項目 | 短片版 |
|---|---|
| 標題候選 | **3 個**（長片是 10 個） |
| 描述 | **≤ 150 字**，**前 50 字最關鍵**（手機上只看得到這麼多） |
| Hashtag | 開頭放 3 個，**`#Shorts` 與 `#{{CHANNEL_TAG}}` 必備** |
| YouTube 標籤整合版 | 結尾必加 `Shorts,短影片`（繁中頻道慣例，非中文頻道請調整） |
| 社群貼文 | 更短、更挑釁，用 IG Reels／TikTok 的口吻。**仍然禁用 Emoji** |
| 章節時間碼 | **不需要** |

**這一步在做什麼**

短片的 metadata **不是長片 metadata 的縮小版，是另一套規格**。差別的根源是觀看情境：Shorts 的觀眾在無限滑動的動態流裡，描述只會露出前一兩行、標籤決定它被塞進哪個推薦池、而觀眾幾乎不會展開說明欄。所以字數、資訊密度、CTA 的位置全部要重新調。

`marketing-spec.md` 用「C. 短片差異」一節**覆寫**長片規格，而不是另寫一份完整規格 —— 這樣共通的部分（禁 Emoji、標籤要有整合版）只會維護一次。

**你可以怎麼改**

- **改覆寫規則**：`references/marketing-spec.md` 的「短片差異」段。
- **主攻別的平台**：TikTok／Reels 的 hashtag 生態與字數限制跟 Shorts 不同，在同一節加一個平台子區塊即可。
- **`#Shorts` 與 `Shorts,短影片`**：前者是 YouTube 判定為 Shorts 的慣例、後者是繁中頻道的搜尋詞。**非中文頻道請把後者換成對應語言的詞。**

---

### S10 — 打包短片（7 檔）

| 輸入 | 動作 | 輸出 |
|---|---|---|
| `short-tmp/<版本>/` 的三支 mp4 + `.srt` / `.txt` + 封面 + metadata | 複製、改名、逐項自我檢查 | `output/<短片標題><TAG> (Short)/` 裡的 7 個檔 |

**bash**

```bash
SOUT="output/<短片標題><AGENT_TAG> (Short)"
SRC="working/$VIDEO_ID/short-tmp/A"
mkdir -p "$SOUT"
cp "$SRC/short_with_card.mp4" "$SOUT/<短片標題>.mp4"
cp "$SRC/short_subtitled.mp4" "$SOUT/<短片標題>_字幕版.mp4"
cp "$SRC/short_916.mp4"       "$SOUT/<短片標題>_直式9x16.mp4"
cp "$SRC/short.srt"           "$SOUT/<短片標題>.srt"
cp "$SRC/short.txt"           "$SOUT/<短片標題>.txt"
# cover.png 與 metadata.md 另外產在 $SOUT
ls -la "$SOUT"
```

**PowerShell**

```powershell
$SOut = "output/<短片標題><AGENT_TAG> (Short)"
$Src  = "working/$VideoId/short-tmp/A"
New-Item -ItemType Directory -Force -LiteralPath $SOut | Out-Null
Copy-Item -LiteralPath "$Src/short_with_card.mp4" -Destination "$SOut/<短片標題>.mp4"
Copy-Item -LiteralPath "$Src/short_subtitled.mp4" -Destination "$SOut/<短片標題>_字幕版.mp4"
Copy-Item -LiteralPath "$Src/short_916.mp4"       -Destination "$SOut/<短片標題>_直式9x16.mp4"
Copy-Item -LiteralPath "$Src/short.srt"           -Destination "$SOut/<短片標題>.srt"
Copy-Item -LiteralPath "$Src/short.txt"           -Destination "$SOut/<短片標題>.txt"
Get-ChildItem -LiteralPath $SOut
```

> 短片資料夾名的結構是 `<標題><AGENT_TAG> (Short)`，**`(Short)` 在最後面**。`AGENT_TAG` 預設空字串時就只剩 `<標題> (Short)`。

詳細的交付物清單與自我檢查表見 [第 7 節](#7-交付物清單與自我檢查)。

**你可以怎麼改**

- **只交付直式版**：如果你只發 Shorts、不發橫式平台，S5 與 S6 的兩支 16:9 就不用交付（但**還是要跑**，因為 S7 吃的是 S6 的輸出）。
- **改檔名後綴**：`_字幕版` / `_直式9x16` 是給人看的標記，改成 `_sub` / `_vertical` 之類都可以。
- **A/B/C 三版都想留**：把三個 `--out-dir` 各自跑完四步，交付三份。編碼時間乘三，但有時候值得。

---

## 6. 四階段字幕檔命名慣例

```
working/<video-id>/_subtitles/
├── raw.json            ← 3-1 語音辨識的原始輸出（word-level 時間碼）
├── raw.srt             ← 3-2 精準斷句之後
├── vocab.srt           ← 3-3 機械詞彙替換之後
├── clean.srt           ← 3-6 人工更正之後（最終版）
└── dubious-terms.md    ← 3-5 的疑慮術語報表
```

### 為什麼要留四個檔，而不是一路覆蓋同一個

因為這條流程有**四種完全不同性質的變更**混在一起，而它們的可信度、可重跑性、除錯難度都不一樣。分開存檔，你才有辦法回答「這個錯字是誰弄的」。

| 檔案 | 誰改的 | 性質 | 出錯時怎麼查 |
|---|---|---|---|
| `raw.json` | 語音辨識服務 | **外部黑箱**，不可重現（同一個檔重跑結果可能微幅不同） | 錯在這裡 → 是辨識問題，用 `--prompt` 或換服務 |
| `raw.srt` | `resegment.py` | **確定性**，同輸入必同輸出 | 對比 `raw.json`，就知道是斷句規則的問題 |
| `vocab.srt` | `apply_vocab.py` | **確定性**，且完全由 `config/vocab.json` 決定 | 對比 `raw.srt`，diff 出來的每一處都應該對應到表裡的一條規則 |
| `clean.srt` | AI + 使用者 | **人為判斷**，唯一不可自動重現的一步 | 對比 `vocab.srt`，diff 出來的就是「清字階段改了什麼」 |

**這就是「可稽核」的意思**：任何一個字出了問題，你用 `diff` 比對相鄰兩個檔，三十秒內就能定位到是哪一個環節造成的。如果全部覆蓋在同一個檔案上，你只會知道「最後的結果錯了」，然後從頭猜。

### 三個附帶好處

1. **可以從中間重跑。** 語音辨識是最貴、最慢的一步。詞彙表改了想重跑？從 `raw.srt` 開始就好，不用重新轉錄。
2. **硬關卡有比對基準。** `validate_srt.py` 比的是 `vocab.srt` vs `clean.srt` —— 也就是「AI 動手前」和「AI 動手後」。沒有 `vocab.srt` 這個中間狀態，就沒有東西可以比。
3. **編碼慣例統一**：所有 SRT **讀取時用 `utf-8-sig`**（容忍 BOM）、**寫出時用 `utf-8`**（不帶 BOM）。所以你用 Windows 記事本編輯過再存回去，也不會壞。

### 為什麼 `_subtitles/` 前面有底線

排序時會排在最前面，一眼就看得到。而且它是「中間產物」的意思 —— `working/<video-id>/` 根層放的才是要往下游走的檔案。

**你可以怎麼改**

- **改檔名**：全部都是指令列傳的路徑，改名不會壞任何東西。但**建議保留「四階段」這個結構**，那是這套設計最有價值的部分。
- **想把中間檔納入版控**：`.gitignore` 預設擋掉 `working/**`。如果你想追蹤字幕的演變歷程，把 `_subtitles/*.srt` 加進白名單是合理的（純文字，很小）。
- **想加第五階段**（例如翻譯成英文字幕）：接在 `clean.srt` 後面產 `clean.en.srt`。這個命名結構天生支援擴充。

---

## 7. 交付物清單與自我檢查

### 7-1 長片：5 個檔

```
output/<標題><AGENT_TAG>/
├── <標題>.mp4          ← 從 working/ 的 cut.mp4 複製改名
├── <標題>.srt          ← 字幕（外掛用）
├── <標題>.txt          ← 純文字逐字稿
├── cover.png           ← 封面
└── metadata.md         ← 描述 + 社群貼文 + SEO
```

**自我檢查清單**

- [ ] 資料夾名結尾有 `AGENT_TAG`（若你有啟用），**裡面的檔名沒有**
- [ ] 5 個檔案齊全，沒有多也沒有少
- [ ] 影片檔名等於選定的 YouTube 標題（不含 tag）
- [ ] `cover.png` 可以正常開啟、**已經用眼睛看過**、人物延續基準照、主色正確
- [ ] **沒有殘留 `cover_<時間戳>.png`**（`draw.py` 一定會產一個，記得刪）
- [ ] `metadata.md` 含「YouTube 標籤欄位（直接複製）」段落，且有「全部一次貼」整合版
- [ ] `metadata.md` 的社群貼文**沒有任何 Emoji**（如果你保留這條規則）
- [ ] 影片可以正常播放，長度與 Step 2 印出的「新長」一致
- [ ] 字幕檔通過了 `validate_srt.py`
- [ ] `HANDOFF.md` 已更新

### 7-2 短片：7 個檔

```
output/<短片標題><AGENT_TAG> (Short)/
├── <短片標題>.mp4              ← short_with_card.mp4（16:9 乾淨版）
├── <短片標題>_字幕版.mp4        ← short_subtitled.mp4（16:9 燒字幕版）
├── <短片標題>_直式9x16.mp4      ← short_916.mp4（直式版，Shorts 發布用）
├── <短片標題>.srt
├── <短片標題>.txt
├── cover.png                   ← 16:9，與長片共用樣板與人物基準照
└── metadata.md
```

**為什麼要交付三個版本的 mp4**

| 版本 | 拿來做什麼 |
|---|---|
| **16:9 乾淨版** | 給你自己二次剪輯用（例如要重新配字幕、換片尾） |
| **16:9 字幕版** | 發到 FB／LinkedIn 這類橫式為主的平台 |
| **直式 9:16 版** | YouTube Shorts、IG Reels、TikTok |

**自我檢查清單**

- [ ] 7 個檔案齊全
- [ ] **總長 ≤ 120 秒**（`clip_cut.py` 只警告不阻擋，這裡要自己確認）
- [ ] **Hook ≤ 5 秒**
- [ ] 每一個切點都對齊字幕段落邊界，**沒有切在句子中間**
- [ ] 直式版解析度確實是 **1080×1920**（用 `ffprobe` 驗一次）
- [ ] **燒字幕版已經開來看過，中文不是豆腐字 `□□□`**
- [ ] 結尾字卡有出現，文字正確、可讀
- [ ] `metadata.md` 的 Hashtag 含 `#Shorts`
- [ ] 短片標題 ≤ 40 字
- [ ] `HANDOFF.md` 已更新

**快速驗證直式版解析度**

```bash
ffprobe -v error -select_streams v:0 -show_entries stream=width,height \
  -of csv=p=0 "output/<短片標題> (Short)/<短片標題>_直式9x16.mp4"
```

```powershell
ffprobe -v error -select_streams v:0 -show_entries stream=width,height `
  -of csv=p=0 "output/<短片標題> (Short)/<短片標題>_直式9x16.mp4"
```

---

## 8. 「換掉某一步」對照表

這一節回答的是：「我想把這條流程改成我自己的，那我到底要動哪些檔案？」

### 8-0 先看懂這條流程的可替換性設計

整條流程的每一步都是**「吃檔案、吐檔案」**，步驟之間唯一的耦合就是檔案路徑與格式。所以換掉任何一步，只要**維持輸入輸出的介面不變**，其他步驟完全不用動。

```
smart_cut            mp4        →  mp4
transcribe_groq      mp4        →  json（要有 segments 與 words）
resegment            json       →  srt
apply_vocab          srt        →  srt（段數／時間碼不變）
find_dubious_terms   srt        →  md （唯讀，完全不動字幕）
finalize_subtitles   srt        →  srt（段數／時間碼不變）
validate_srt         srt + srt  →  exit code
srt_to_txt           srt        →  txt
clip_cut             mp4 + srt  →  mp4 + srt + txt
add_end_card         mp4        →  mp4
burn_subtitles       mp4 + srt  →  mp4
make_vertical        mp4        →  mp4
draw                 prompt + png → png
```

**這張表就是這條流程真正的架構。** 記住它，改造就不會出錯。

---

### 8-1 換掉剪片引擎

例如：不用 auto-editor，改用 ffmpeg 的 `silenceremove`、`unsilence`、Descript、或商業 API。

| 要動的檔案 | 動什麼 |
|---|---|
| `skills/youtube-video-workflow/scripts/smart_cut.py` | 改實際呼叫 auto-editor 的那一段。**保持「吃 mp4、吐 mp4、路徑由 `--out` 決定」** |
| `scripts/check-env.py` | 拿掉 auto-editor 檢查，換成新工具的檢查 |
| `skills/youtube-video-workflow/SKILL.md` | Step 2 的指令範例與參數說明 |
| `docs/WORKFLOW.md`（本檔） | Step 2 那一節 |
| `README.md` / `SETUP.md` | 安裝依賴那一段 |

**要保留什麼**：`smart_cut.py` 裡的 **VFR → CFR 轉換**與**暫存區寫入保護**這兩層，跟剪輯引擎無關，是通用的防護。換引擎時建議整段留著。

**要注意什麼**：不管換成什麼，輸出**必須是可以再次被 ffprobe 正確讀取的標準 mp4**。有些工具輸出的檔案時間戳不連續，後面轉字幕會出怪事。

---

### 8-2 換掉語音辨識

例如：改用 OpenAI Whisper API、Azure Speech、AssemblyAI、Deepgram、或本地 `faster-whisper`。

| 要動的檔案 | 動什麼 |
|---|---|
| `skills/youtube-video-workflow/scripts/transcribe_groq.py` | 換 API 呼叫。**輸出 JSON 必須有 `segments`（含 `start`/`end`/`text`）與 `words`（含 `word`/`start`/`end`）** |
| `scripts/check-env.py` | 換 API key 的檢查 |
| `.env.example` | 換 key 名稱 |
| `SETUP.md` | API key 申請步驟、費用說明、隱私告知 |
| `skills/youtube-video-workflow/SKILL.md` | Step 3-1 的指令 |
| `docs/WORKFLOW.md`（本檔） | Step 3-1 那一節 |

**不用動的**：`resegment.py` 以後的整條字幕鏈。它只認 JSON 的欄位結構，不在乎那份 JSON 是誰產的。

**如果新的服務沒有 word-level 時間碼**：那就跳過 `resegment.py`，把 `segments` 直接寫成 SRT 當 `raw.srt`。斷句品質會下降，但流程仍然完整（`apply_vocab` → 清字 → `finalize` → `validate` → `srt_to_txt` 全部照跑）。

**如果要完全離線**：本地 Whisper 可行。Windows 上記得處理編碼 —— 在 PowerShell 裡要寫成 `$env:PYTHONUTF8='1'; python ...`（bash 的 `VAR=x cmd` 行內前綴語法在 PowerShell 不成立），否則 cp950 會寫不出繁體中文。

---

### 8-3 換掉生圖

例如：改用 Midjourney、Stable Diffusion、本地 ComfyUI、Canva API、或你的 AI Agent 內建生圖能力。

| 要動的檔案 | 動什麼 |
|---|---|
| `skills/cover-image/draw.py` | 整支改寫或換掉。**唯一要求是最後在 `output/<標題>/` 產出 `cover.png`** |
| `assets/style/cover-style.md` | 風格指南。不同的生圖模型吃的 prompt 語法差很多 |
| `.env.example` | 拿掉 `OPENAI_API_KEY`（如果不再需要） |
| `requirements.txt` | 拿掉 `openai`（如果不再需要） |
| `scripts/check-env.py` | 那三段用 `# --- 僅 Claude 版需要 ---` 夾起來的區塊整段刪掉 |
| `CLAUDE.md` + `skills/youtube-video-workflow/SKILL.md` | Step 6 的指令與 SOP |
| `docs/WORKFLOW.md`（本檔） | Step 6 那一節 |

**要保留什麼**：那三條封面規則跟用哪個模型無關，值得留著 ——

1. 每次都重新讀**原始**人物基準照，不要拿生成結果再生成。
2. prompt 只描述位置與場景，**不要重述五官與穿著**。
3. 品質預設用最便宜的那一檔，要升級先問使用者。

**如果你的 Agent 有內建生圖**（例如 ChatGPT App）：那就完全不需要 `draw.py`，也不需要 OpenAI API key。但要誠實面對一個限制：**部分內建生圖工具沒有「參考圖」欄位**，只能靠文字約束人物外觀，做出來的臉不會像本人。這種情況建議改用不含真人的主題封面。

---

### 8-4 換掉文案生成

例如：改語氣、改字數、換平台、改成餵給 YouTube API 的 JSON。

| 要動的檔案 | 動什麼 |
|---|---|
| `skills/youtube-video-workflow/references/marketing-spec.md` | **99% 的改動都在這一個檔案裡。** 標題策略、描述字數、社群平台、Emoji 政策、SEO 欄位結構、短片覆寫規則，全部都在這份文件 |
| `config/channel.json` | `CHANNEL_NAME`、`CHANNEL_TAG` 這些會被填進文案的常數 |
| `docs/WORKFLOW.md`（本檔） | Step 7 與 S9 的摘要表 |

**這一步沒有任何腳本要改**，因為它從頭到尾都是 AI 讀規格文件之後寫出來的。

**幾個常見的改動**

| 想要 | 怎麼改 |
|---|---|
| 解禁 Emoji | marketing-spec.md 的「嚴禁 Emoji」那條刪掉 |
| 加平台（LinkedIn／X／小紅書） | 社群貼文那一節加一個子項，寫清楚該平台的字數與語氣 |
| 換語氣（專業／幽默／權威） | 找 `{TONE_OF_VOICE}` 之類的佔位符填掉 |
| 輸出 JSON 而不是 Markdown | 在 marketing-spec.md 描述你要的 JSON schema |
| 不同語言的頻道 | 「`Shorts,短影片`」這種繁中慣例要換掉 |

**一個原則**：所有文案規格**只寫在 marketing-spec.md 一個地方**。不要在 SKILL.md、CLAUDE.md、WORKFLOW.md 裡也寫一份細節 —— 那會變成兩份規格互相打架，改了一邊忘了另一邊。這三份文件只該摘要並指向 marketing-spec.md。

---

### 8-5 完全不用 AI Agent，純手動跑

**完全可行。** 這條流程裡只有四個步驟是 AI 做的，其他全部都是你剛剛在上面讀過的指令。

| 步驟 | AI 在做什麼 | 你手動怎麼做 |
|---|---|---|
| **Step 3-4** 逐段清字 | 修錯字、補標點、刪贅詞 | 用任何文字編輯器開 `vocab.srt`，另存成 `clean.srt`。**遵守「五不可」**，尤其是不動時間碼、不改段數。然後跑 `validate_srt.py` 驗一次 |
| **Step 4** 產 10 個標題 | 讀逐字稿生標題 | 自己讀 `.txt` 自己想。或跳過候選階段直接定一個 |
| **Step 7 / S9** 寫 metadata | 產出描述、社群、SEO | 照 `marketing-spec.md` 的欄位自己寫，或用任何你習慣的工具 |
| **S2 / S3** 亮點偵測與組候選 | 抓亮點、組三個版本 | 自己看字幕挑時間碼，直接填進 `clip_cut.py --segments` |

其他所有步驟都是照這份文件的指令列複製貼上。

**手動跑的建議做法**

1. 把本節的所有指令抄成一支你自己的 `run-long.sh` / `run-long.ps1`，把 `$VIDEO_ID` 拉成參數。
2. 在 Step 3-4、Step 4、Step 7 三個地方讓腳本停下來（`read -p` / `Read-Host`），提示你去做那件事。
3. **三個 STOP 關卡就自然變成腳本裡的三個暫停點** —— 這其實比靠 AI 遵守行為契約更可靠。

**手動跑的時候特別要記得的三件事**

- **先剪片再轉字幕。** 順序反了整條要重來。
- **`validate_srt.py` 一定要跑**，而且 `--raw` 要指 `vocab.srt` 不是 `raw.srt`。
- **短片四步的順序不可調換**（S4 → S5 → S6 → S7）。

---

### 8-6 其他常見改造

| 想做的事 | 動哪裡 |
|---|---|
| **換介面語言**（做英文頻道） | `transcribe_groq.py --language en`；`resegment.py` 的四個切段常數與標點集要重調；`marketing-spec.md` 整份翻譯；`add_end_card` 的 `--text`；`burn_subtitles` 的 `--font-name` |
| **同一個 repo 服務多個頻道** | 用 `--vocab` / `--terms-file` / `--replacements-file` 指到不同的設定檔，或用環境變數 `YTWF_VOCAB` / `YTWF_DUBIOUS_TERMS` / `YTWF_REPLACEMENTS` 切換 |
| **加自動上傳 YouTube** | 在 Step 8 之後接 YouTube Data API。**強烈建議保留上傳前的人工確認** |
| **接 CI 自動驗證** | `scripts/quick_validate.py`（編譯全部 `.py`、驗 SKILL.md 引用、掃個資殘留）+ `skills/youtube-video-workflow/scripts/test_cross_segment.py`（跨段替換引擎的單元測試，24 項） |
| **加浮水印／片頭** | 新增一支腳本插在 S5 前後。這條流程的「吃檔案吐檔案」結構讓插隊很容易 |
| **改成處理 Podcast（純音訊）** | 跳過 Step 2 與整條短片線，直接從 Step 3-1 開始。字幕鏈完全不用改 |

---

## 9. 詞彙表

| 詞 | 意思 |
|---|---|
| `<video-id>` | 你自己取的工作代號，只用來當中間檔資料夾名（例：`demo-ep01`）。跟最終標題無關 |
| `$SKILL_DIR` / `$SkillDir` | `<repo 根>/skills/youtube-video-workflow`。所有工作流腳本都在它的 `scripts/` 底下 |
| `AGENT_TAG` | 輸出資料夾名的後綴，讀自 `config/channel.json`。**預設空字串** |
| **STOP 關卡** | 需要人做決策的暫停點。**行為契約，程式不強制** |
| **硬關卡** | `validate_srt.py`。**唯一有程式強制力**的檢查點，exit code 非 0 就中止交付 |
| **cut.mp4** | 去靜音之後的長片。**後面所有時間碼都以它為基準** |
| **四階段字幕** | `raw.json → raw.srt → vocab.srt → clean.srt`。分階段存檔是為了可稽核、可從中間重跑 |
| **跨段替換** | 一個詞被字幕切在兩段邊界時的替換技術。用比例分配把結果分回各段，保證段數與時間碼不變 |
| **孤兒殘尾** | 斷句之後留下的一小截無意義文字（例如單獨一段只有「的」）。`resegment.py` 有兩層防護 |
| **VFR / CFR** | 可變幀率／固定幀率。螢幕錄影常是 VFR，直接剪會產生中途全黑畫面，所以要先轉 CFR |
| **豆腐字** | `□□□`。ffmpeg 找不到中文字型時燒出來的方塊，**而且不會報錯** |

---

## 附錄：一頁速查

```
# 設定（每個 session 一次）
export SKILL_DIR="$PWD/skills/youtube-video-workflow"   # bash
$SkillDir = (Resolve-Path "./skills/youtube-video-workflow").Path   # PowerShell

# ── 長片 ──────────────────────────────────────────
python scripts/check-env.py                                    # Step 0
mkdir -p working/$VIDEO_ID/_subtitles                           # Step 1
python $SKILL_DIR/scripts/smart_cut.py         <in.mp4>  --out <cut.mp4>          # Step 2
python $SKILL_DIR/scripts/transcribe_groq.py   <cut.mp4> --out <raw.json>         # 3-1
python $SKILL_DIR/scripts/resegment.py         <raw.json> --audio <cut.mp4> --out <raw.srt>   # 3-2
python $SKILL_DIR/scripts/apply_vocab.py       <raw.srt>  --out <vocab.srt>       # 3-3
#                                                                                  3-4 AI 清字
python $SKILL_DIR/scripts/find_dubious_terms.py <vocab.srt> --out <dubious.md>    # 3-5 🛑STOP 1
python $SKILL_DIR/scripts/finalize_subtitles.py <vocab.srt> --out <clean.srt> --replace "舊->新"   # 3-6
python $SKILL_DIR/scripts/validate_srt.py --raw <vocab.srt> --clean <clean.srt>   # 3-7 ⛔硬關卡
python $SKILL_DIR/scripts/srt_to_txt.py        <clean.srt> --out <.txt>           # 3-8
#                                                                                  Step 4 🛑STOP 3
#                                                                                  Step 5 建資料夾
python skills/cover-image/draw.py "<prompt>" --edit <persona.png> --size 1536x1024 --quality low --name cover --outdir <out>   # Step 6
#                                                                                  Step 7 metadata
#                                                                                  Step 8 打包 5 檔
#                                                                                  Step 9 HANDOFF

# ── 短片（順序不可調換）────────────────────────────
#                                                                                  S1-S3 🛑STOP 2
python $SKILL_DIR/scripts/clip_cut.py       --input-mp4 <cut.mp4> --input-srt <.srt> --segments "..." --out-dir <dir>   # S4
python $SKILL_DIR/scripts/add_end_card.py   --input-mp4 <short.mp4> --output-mp4 <short_with_card.mp4>                  # S5
python $SKILL_DIR/scripts/burn_subtitles.py <short_with_card.mp4> <short.srt> <short_subtitled.mp4>                     # S6
python $SKILL_DIR/scripts/make_vertical.py  <short_subtitled.mp4> --out <short_916.mp4>                                 # S7
#                                                                                  S8 🛑STOP 3
#                                                                                  S9 metadata
#                                                                                  S10 打包 7 檔
```
