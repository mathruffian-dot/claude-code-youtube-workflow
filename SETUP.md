# SETUP — 從零裝到跑完第一支影片

這份文件假設你**完全沒看過這個專案**。照著從上往下做，最後你會得到一個可以直接上架的資料夾。

先看過 [`README.md`](README.md) 的「限制與誠實揭露」再開始——尤其是「音訊會上傳到 Groq」那一條。

**閱讀順序**

1. [1. 系統前置](#1-系統前置) — 裝工具
2. [2. 環境驗證](#2-環境驗證) — 確認裝對了
3. [3. API Key](#3-api-key) — 最短路徑
4. [4. 個人化必做三件事](#4-個人化必做三件事) — 不做的話第一支就會卡
5. [5. 第一次跑](#5-第一次跑一支-23-分鐘的測試影片) — 用測試影片走完全程
6. [6. 技能安裝方式](#6-技能安裝方式專案內-vs-全域) — 專案內 vs 全域
7. [7. 常見安裝問題](#7-常見安裝問題) — 卡住了看這裡

---

## 1. 系統前置

| 工具 | 用途 | 版本要求 |
|---|---|---|
| **Python** | 跑所有腳本 | **3.10 以上**（有腳本用到 `X \| None` 語法） |
| **ffmpeg / ffprobe** | 剪片、轉檔、字卡、燒字幕、9:16 直式 | 需含 `drawtext`（libfreetype）與 `subtitles`（libass）filter |
| **auto-editor** | 去靜音剪輯 | pip 安裝 |
| **openai**（Python 套件） | 生封面（`draw.py`） | pip 安裝；不生封面可不裝 |
| **中文字型** | 結尾字卡、燒字幕 | Windows 內建；macOS / Linux 通常要另外裝 |
| **Claude Code** | 執行整條工作流的 agent | — |

### Windows

```powershell
# Python：到 python.org 下載安裝，安裝時務必勾選 "Add python.exe to PATH"
# 或用 winget
winget install Python.Python.3.12

# ffmpeg（完整版，含 libfreetype / libass）
winget install Gyan.FFmpeg

# Python 套件
pip install auto-editor openai
```

中文字型 Windows 內建（微軟正黑體 `msjh.ttc`），不用另外裝。

> 裝完 `winget install` 後**要重開一個新的終端機**，PATH 才會生效。

### macOS

```bash
brew install python@3.12
brew install ffmpeg          # Homebrew 版預設帶 libfreetype / libass
pip3 install auto-editor openai
```

中文字型 macOS 內建（蘋方 `/System/Library/Fonts/PingFang.ttc`）。

### Linux（Debian / Ubuntu）

```bash
sudo apt update
sudo apt install -y python3 python3-pip ffmpeg fonts-noto-cjk
pip3 install auto-editor openai
```

> 發行版的 `ffmpeg` 套件通常有 libfreetype / libass；若你用的是自行下載的 static build，很可能**沒有** drawtext 或 subtitles filter，下一節的自檢會抓出來。
> `fonts-noto-cjk` 一定要裝，否則字卡與燒字幕會變成豆腐字（`□□□`）。

---

## 2. 環境驗證

一條一條跑，**全部通過再往下**。

```bash
python --version                 # 需要 3.10 以上
ffmpeg -version                  # 有版本號就對了
ffprobe -version
python -m auto_editor --version  # 印出版本號即可；exit code 255 是正常的，不是壞掉
```

然後跑總檢查：

```bash
python scripts/check-env.py
```

它會分五段報告：基礎環境 / ffmpeg 進階功能 / Python 套件 / API Key / 專案設定與素材。

| 標記 | 意思 | 要不要處理 |
|---|---|---|
| `[OK]` | 通過 | 不用 |
| `[INFO]` | 只是告知（例如你還沒複製 `config/` 設定檔） | 不用 |
| `[WARN]` | 少了某項功能會受限（例如還沒設 key） | 用到那個功能之前要補 |
| `[ERR]` | **一定跑不動** | 必須修，下方會直接給你修法 |

**只有 `[ERR]` 會讓 exit code 變 1**。看到 `[ERR]` 就照它印出來的 `-> 怎麼修` 那行處理，然後重跑一次。

想順便確認 repo 本身完整（技能檔在不在、腳本語法有沒有壞、有沒有殘留個資），跑：

```bash
python scripts/quick_validate.py
```

---

## 3. API Key

**完整說明在 [`docs/API-KEYS.md`](docs/API-KEYS.md)**（申請步驟、費用、每一種錯誤訊息的解法）。這裡只放最短路徑。

### Groq（字幕，必要）

到 <https://console.groq.com> 建一把 key，然後**擇一**存放：

```powershell
# Windows PowerShell — 永久寫入使用者環境變數
[Environment]::SetEnvironmentVariable("GROQ_API_KEY", "你的key", "User")
```
```bash
# macOS / Linux — 寫進 ~/.zshrc 或 ~/.bashrc
export GROQ_API_KEY="你的key"
```

或者存成家目錄的檔案 `~/.groq_api_key`。

> **這個檔案整份就是 key 本身**，不要寫成 `GROQ_API_KEY=...`。
> 這是最常見的搞混點——OpenAI 那把才用 `KEY=VALUE` 格式，兩者不同。

### OpenAI（封面，只有要生封面才需要）

到 <https://platform.openai.com>：

1. **先完成 Individual 驗證**（Settings → Organization → General → Verify Organization）。**這步不能跳**，否則 `gpt-image-2` 一律回 `403 Organization must be verified`，而錯誤訊息看起來很像 key 打錯。
2. Billing 加值（API 是預付制，餘額 0 一定失敗）。
3. 建 key，存成環境變數 `OPENAI_API_KEY`，或複製 `.env.example` 成 `.env` 填進去。

> `.env` 讀的是**目前工作目錄**，不是 repo 根目錄。請一律在 repo 根目錄下指令。

設定完重跑 `python scripts/check-env.py`，第 4 段應該顯示兩把 key 都 `[OK]`。
**自檢只會印「有沒有設定、從哪讀到的」，永遠不會印出 key 的內容。**

---

## 4. 個人化必做三件事

這三件事不做，第一支影片一定會卡在某一步。詳細做法（含配色、prompt 範本、詞彙表怎麼養）在 [`docs/CUSTOMIZE.md`](docs/CUSTOMIZE.md)。

### 4-1. 放一張你自己的人物照

**`assets/persona/` 是空的，clone 下來不會有任何照片**（`.gitignore` 刻意擋掉，避免有人不小心把肖像推上公開 repo）。

要生「有你本人的封面」，你必須自備一張：

- 半身、去背 PNG，短邊 ≥ 600px
- 打光均勻、穿著固定（模型會延續這張的臉、髮型、衣服）
- **只放一張**。放很多張只會讓每次生出來的人不一樣

放進 `assets/persona/`，然後把你的檔名記下來——文件裡所有 `<YOUR_PERSONA>.png` 佔位符都要換成它。

**不想放真人照？** 完全可以。生封面時把 `--edit` 那段整個拿掉，改走純文字／純圖形封面即可。詳見 `assets/persona/README.md`。

同一個道理：`assets/style/reference-thumbnails.png`（你頻道既有封面的拼圖）也不在 repo 裡。**新頻道還沒有既有封面，直接跳過那一步**，不影響流程。

### 4-2. 複製 `config/` 設定檔

`config/` 裡只有 `*.example.*` 範本，**範本本身不會生效**。

```bash
cp config/vocab.example.json        config/vocab.json
cp config/dubious-terms.example.txt config/dubious-terms.txt
cp config/replacements.example.tsv  config/replacements.tsv
cp config/channel.example.json      config/channel.json
```
```powershell
Copy-Item config\vocab.example.json        config\vocab.json
Copy-Item config\dubious-terms.example.txt config\dubious-terms.txt
Copy-Item config\replacements.example.tsv  config\replacements.tsv
Copy-Item config\channel.example.json      config\channel.json
```

至少把 `config/channel.json` 的頻道名稱、主色改成你自己的。其他三個是「字典」，可以先空著，跑幾支之後再慢慢養。

> **設定檔不存在 = 該功能不啟用。** 所有腳本讀不到設定檔時只會印一行 `[INFO]` 然後照常跑完，不會報錯。所以你可以什麼都不設定就先跑一遍。完整規則見 [`config/README.md`](config/README.md)。

### 4-3. 清空 `HANDOFF.md`

`HANDOFF.md` 是給「多台電腦或多個 agent 接力」用的交班檯。你 clone 下來拿到的是空骨架——**第一次跑之前先確認它是空的**，不要把別人的進度當成自己的。

如果你只有一台電腦、只有一個 agent，這個檔案可以完全不管。

---

## 5. 第一次跑：一支 2–3 分鐘的測試影片

**強烈建議先用短影片走完全程**，而不是直接上 40 分鐘的正片。理由：整條線有十幾個步驟，任何一步的環境問題（缺 filter、缺字型、key 沒生效）都會在跑到那一步才爆出來。用短片，錯了重跑只要幾分鐘。

### 準備

```bash
mkdir -p raw/demo-ep01
# 把測試影片放進去，命名成 source.mp4
```

### 開 Claude Code，說一句話

```
幫我跑 YouTube 工作流，素材在 raw/demo-ep01/source.mp4，影片代號 demo-ep01。
```

Agent 會讀 `CLAUDE.md` 找到工作流技能，接著自己往下跑。下面是**每一步你應該看到什麼**——拿來對照，跟預期不一樣就停下來查。

### 逐步驗收表

| # | 步驟 | 你應該看到 | 沒看到代表 |
|---|---|---|---|
| 0 | 環境自檢 | `check-env.py` 沒有 `[ERR]` | 回第 2 節 |
| 1 | 建工作空間 | 出現 `working/demo-ep01/` 與 `working/demo-ep01/_subtitles/`；agent 回報影片長度、解析度、幀率、有無音軌 | 目錄沒建起來（多數腳本會自己建上層目錄，但 `apply_vocab.py` 與 `srt_to_txt.py` 不會） |
| 2 | 去靜音剪輯 | 先剪一段 **45 秒樣本**給你試聽，你確認參數後才剪全片；主控台印「原長 MM:SS → 新長 MM:SS（剪掉 X.X%）」 | 剪到字尾／剪太鬆，見下方調參 |
| 3-1 | 轉錄 | `_subtitles/raw.json`，內含 word-level 時間碼 | 401 / 502 → 見 `docs/API-KEYS.md` |
| 3-2 | 重新斷句 | `_subtitles/raw.srt`，每段大約 15 字內、句子不會被切在奇怪的地方 | 段落過長或過碎 → 見下方調參 |
| 3-3 | 詞彙替換 | `_subtitles/vocab.srt`。**沒設定 `config/vocab.json` 時會印 `[INFO] 未載入詞彙表，略過機械替換`，這是正常的** | 印出紅字錯誤代表 JSON 格式壞了 |
| 3-4 | Agent 逐段清字 | Agent 明說它讀完整份字幕，修錯字、補標點、刪贅詞 | 它只看片段就往下跑 → 叫它重讀 |
| 3-5 | 撈疑慮術語 | `_subtitles/dubious-terms.md`，然後 **agent 停下來，把每個可疑段落列給你** | **這是 STOP 1。它沒停就是違規**，要求它停 |
| 3-6 | 套用你的更正 | `_subtitles/clean.srt` | — |
| 3-7 | **時間碼硬關卡** | `validate_srt.py` 回報段數一致、時間碼對齊，exit 0 | **非 0 就中止交付**。不准 agent 硬出成品 |
| 3-8 | 純文字稿 | `working/demo-ep01/demo-ep01.txt`，內容分成好幾段 | 整份變一大段 → 清字時沒補標點 |
| 4 | 標題候選 | 10 個標題，**agent 停下來等你選編號** | **這是 STOP 3** |
| 5 | 建輸出資料夾 | `output/<你選的標題>/`（檔名不合法字元已被清掉） | — |
| 6 | 封面 | `output/<標題>/cover.png`，人物延續你的基準照 | 403 → 沒做 Individual 驗證 |
| 7 | metadata | `output/<標題>/metadata.md`，含描述、三個平台貼文、SEO 標籤（有一份「全部一次貼」的整合版） | — |
| 8 | 打包 | 資料夾內剛好 **5 個檔案**：`.mp4` / `.srt` / `.txt` / `cover.png` / `metadata.md`，沒有殘留帶時間戳的封面檔 | — |

要繼續做短片，跟 agent 說「幫我從這支剪短片」。短片流程會在切片前給你 A / B / C 三個版本（**STOP 2**），最後交付 **7 個檔案**（16:9 乾淨版、字幕版、9:16 直式版、SRT、TXT、封面、metadata）。

### 兩個最常需要調的地方

**剪輯門檻**（步驟 2）——用 45 秒樣本試，滿意再剪全片：

| 症狀 | 怎麼調 |
|---|---|
| 起手值 | `--threshold 0.04 --margin "0.25sec,0.25sec"` |
| **剪到字**（句首句尾被吃掉） | `--threshold 0.02 --margin "0.5sec,0.5sec"` |
| **剪太鬆**（停頓還在） | `--threshold 0.05` → `0.06` |
| 要極俐落、開頭不留白 | `--threshold 0.06 --margin "0sec,0.1sec"` |

**斷句節奏**（步驟 3-2）——預設是為繁體中文口播調的，講話特別快或特別慢時調：

```bash
python skills/youtube-video-workflow/scripts/resegment.py <json> --out <srt> \
  --max-duration 3.0 --min-duration 0.6 --max-chars 15 --soft-chars 10
```

字幕太長讀不完 → 調小 `--max-chars` / `--max-duration`；字幕跳太快太碎 → 調大。

---

## 6. 技能安裝方式：專案內 vs 全域

**預設是「專案內」，clone 下來就是這個狀態，什麼都不用做。** 這一節只有在你想跨多個專案共用時才需要看。

| | 專案內（預設） | 全域 `~/.claude/skills/` |
|---|---|---|
| 位置 | `skills/youtube-video-workflow/` | `~/.claude/skills/youtube-video-workflow/` |
| 要做什麼 | 不用做 | 複製整個資料夾過去 |
| 優點 | clone 下來就能跑；每個專案可以有不同版本；升級只要 `git pull` | 開新專案不用再複製一份 |
| 缺點 | 每個專案各一份，改了要自己同步 | 升級時要手動覆蓋；改壞了每個專案都受影響 |
| 適合 | **絕大多數人** | 同時經營多個頻道／多個 repo |

### 改成全域安裝

```bash
cp -r skills/youtube-video-workflow ~/.claude/skills/
```
```powershell
Copy-Item -Recurse skills\youtube-video-workflow "$HOME\.claude\skills\"
```

**兩個注意事項**：

1. **腳本跟技能是同一包。** `scripts/` 就在技能資料夾裡面，整包複製過去就完整了，不會少東西。
2. **設定檔仍然以「你目前的專案」為準。** 所有腳本找 `config/` 的順序是「指令列參數 → 環境變數 → 目前工作目錄往上找 → 腳本位置往上找」，**目前工作目錄優先**。所以就算技能裝在全域，只要你在專案根目錄下指令，讀到的還是這個專案的 `config/`。

> 全域安裝後，**專案內那份 `skills/` 就不需要了**，但留著也不會壞（Claude Code 會找到其中一份）。要避免混淆的話刪掉專案內那份，並記得 `git pull` 之後它會回來。

---

## 7. 常見安裝問題

| 症狀 | 原因 | 解法 |
|---|---|---|
| `auto-editor --version` 回 **exit code 255** | **這是正常的**，不是安裝失敗 | 只要印得出版本號就是好的。自檢腳本已經把 255 視為通過 |
| 自檢說找不到 auto-editor，但你明明裝了 | 裝到**另一個 Python 環境**去了。自檢用的是 `目前這個 python -m auto_editor` | 用同一個直譯器重裝：`python -m pip install auto-editor` |
| `pip install` 成功但指令找不到 | Windows 的 `Scripts\` 不在 PATH | 不用修。剪輯腳本會自動退回 `python -m auto_editor`。真要修就把 Scripts 目錄加進 PATH |
| Windows 打 `python` 沒反應／開啟商店 | 安裝時沒勾 "Add python.exe to PATH" | 重裝並勾選，或改用 `py -3` 開頭下指令 |
| `No such filter: drawtext` | ffmpeg build 沒帶 libfreetype | 換完整版：Windows `winget install Gyan.FFmpeg`；macOS `brew install ffmpeg`；Linux 用發行版套件而非 static build |
| `No such filter: subtitles` | ffmpeg build 沒帶 libass | 同上 |
| 字卡／燒字幕出現豆腐字 `□□□` | 系統沒有中文字型，**而 ffmpeg 這時仍會回傳成功** | Linux 裝 `fonts-noto-cjk`；或用 `--font`（字卡，吃**檔案路徑**）與 `--font-name`（燒字幕，吃**字型名稱**）明確指定。修好之前請改交付外掛 SRT，**不要宣稱已燒錄** |
| 中文檔名／中文路徑亂碼 | Windows 主控台編碼 | **含中文路徑請用 PowerShell，不要用 Git Bash**。另外 `VAR=x 指令` 這種行內環境變數寫法在 PowerShell 不成立，要拆成 `$env:VAR='x'; python ...` |
| `python -m py_compile` 說某個腳本壞掉 | 檔案在傳輸中被改壞 | 重新 clone，或跑 `python scripts/quick_validate.py` 看它報哪一支哪一行 |
| Key 明明存在卻說找不到 | `.env` 讀的是**目前工作目錄**，不是 repo 根 | 在 repo 根目錄下指令，或改用環境變數 |
| `401 Unauthorized`（Groq） | key 尾端多了換行，或存成 UTF-16 | 用 `-NoNewline` 重寫一次；確認 `~/.groq_api_key` 是**純 key**、不是 `KEY=VALUE` |
| `403 Organization must be verified`（OpenAI） | 沒做 Individual 驗證 | 回 platform 完成驗證，等幾分鐘到數小時生效 |
| `502 Bad Gateway`（Groq） | 音訊檔太大被擋掉，**錯誤碼會誤導，不是 413** | 腳本超過 24 MB 會自動壓縮；壓完仍超標就手動切成兩段 |
| 輸出資料夾名含中括號時 PowerShell 找不到檔 | PowerShell 把 `[ ]` 當萬用字元 | 用 `-LiteralPath`，或在 `config/channel.json` 把 `AGENT_TAG` 設成空字串（**預設就是空的**） |
| 剪輯輸出檔莫名消失／變 0 byte | 把暫存目錄指到了雲端同步資料夾 | 不要用 `--temp-dir` 指向同步資料夾；預設用系統暫存區就是為了避開這件事 |

還是卡著 → [`docs/TROUBLESHOOTING.md`](docs/TROUBLESHOOTING.md) 有完整的錯誤訊息對照表。

---

## 下一步

跑通第一支之後：

- **把它變成你的頻道**：[`docs/CUSTOMIZE.md`](docs/CUSTOMIZE.md) — 頻道名、配色、封面風格、口吻、詞彙表
- **搞懂每一步在幹嘛**：[`docs/WORKFLOW.md`](docs/WORKFLOW.md) — 完整流程、參數表、順序為什麼不能換
- **公開分享你的改版之前**：跑 `python scripts/quick_validate.py`，確認沒有把自己的照片、詞彙表或家目錄路徑一起推出去
