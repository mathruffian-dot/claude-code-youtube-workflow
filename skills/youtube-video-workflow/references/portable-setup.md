# 安裝到別的專案 / 分享給別人

這份文件回答兩個問題：

- **「我想在另一個資料夾也用這條工作流，怎麼裝？」**
- **「我想把它分享給朋友，要先檢查什麼？」**

## 目錄

1. 三種安裝方式
2. 系統需求
3. API key 與優先序
4. 最小專案結構
5. 個人化清單
6. 分享前檢查

---

## 1. 三種安裝方式

### 方式 A：整個 repo 就是你的專案（最簡單，推薦新手）

clone 下來直接用，所有影片都在這個資料夾裡做：

```
<repo 根>/
├── raw/           ← 原始影片丟這裡
├── working/       ← 中間產物
├── output/        ← 交付成品
├── config/        ← 你的設定
├── assets/        ← 人物照與視覺規範
├── scripts/       ← 環境自檢與健檢
└── skills/        ← 工作流本體
```

不需要任何額外設定，路徑全部是相對的，開箱即用。

### 方式 B：把技能複製到別的專案

已經有自己的專案資料夾、想在裡面用這條工作流：

```bash
# 複製「整個技能資料夾」，不要只複製 SKILL.md
cp -r skills/youtube-video-workflow  <你的專案>/skills/
cp -r skills/cover-image             <你的專案>/skills/   # 要產封面才需要
cp -r config                         <你的專案>/          # 設定範本
mkdir -p <你的專案>/raw <你的專案>/working <你的專案>/output
```

```powershell
Copy-Item -Recurse skills\youtube-video-workflow "<你的專案>\skills\"
Copy-Item -Recurse skills\cover-image            "<你的專案>\skills\"
Copy-Item -Recurse config                        "<你的專案>\"
New-Item -ItemType Directory -Force "<你的專案>\raw","<你的專案>\working","<你的專案>\output"
```

> ⚠️ **只複製 `SKILL.md` 一定跑不動。**
> 工作流的實作全在 `scripts/` 底下的那十幾支 Python，
> `SKILL.md` 只是叫用它們的說明書。

### 方式 C：安裝到全域技能目錄（多專案共用）

裝一次，所有專案都能用：

```
macOS / Linux   ~/.claude/skills/youtube-video-workflow/
Windows         C:\Users\<你的帳號>\.claude\skills\youtube-video-workflow\
```

```bash
mkdir -p ~/.claude/skills
cp -r skills/youtube-video-workflow ~/.claude/skills/
cp -r skills/cover-image            ~/.claude/skills/
```

```powershell
$dest = "$env:USERPROFILE\.claude\skills"
New-Item -ItemType Directory -Force $dest | Out-Null
Copy-Item -Recurse skills\youtube-video-workflow $dest
Copy-Item -Recurse skills\cover-image            $dest
```

全域安裝之後，**工作專案不必再放一份技能**，但仍然需要在專案裡準備
`raw/` `working/` `output/`（以及選用的 `config/` `assets/`）。

**三個必須知道的全域安裝細節：**

1. **技能把「目前工作目錄」視為專案根。**
   所以執行指令前務必 `cd` 到你的專案資料夾，
   不然產出會跑到你意想不到的地方。

2. **設定檔以「你目前的專案」為優先。**
   腳本找 `config/*` 的順序是：指令列參數 → 環境變數 → **從 cwd 往上找** →
   從腳本所在位置往上找。也就是同一份全域技能，在 A 專案用 A 的字典、
   在 B 專案用 B 的字典，不會互相污染。

3. **`$SKILL_DIR` 要自己指。**
   專案內安裝時可以直接寫相對路徑 `skills/youtube-video-workflow`；
   全域安裝時那個相對路徑不存在，要改成：

   ```bash
   SKILL_DIR="$HOME/.claude/skills/youtube-video-workflow"
   ```
   ```powershell
   $SkillDir = "$env:USERPROFILE\.claude\skills\youtube-video-workflow"
   ```

4. **`scripts/check-env.py` 與 `scripts/quick_validate.py` 是 repo 層級的工具**，
   不在技能資料夾內。全域安裝時它們不會跟著過去——需要的話另外複製，
   或回到 repo 目錄執行。

---

## 2. 系統需求

| 項目 | 需求 | 安裝方式 |
|---|---|---|
| Python | **3.10 以上** | <https://www.python.org/downloads/> |
| ffmpeg / ffprobe | 需在 PATH 中；且要含 **libfreetype**（drawtext）與 **libass**（subtitles） | Windows `winget install Gyan.FFmpeg`／macOS `brew install ffmpeg`／Linux `apt install ffmpeg` |
| auto-editor | 去靜音剪輯 | `python -m pip install auto-editor` |
| openai（Python 套件） | **只有產封面需要** | `python -m pip install openai` |
| 中文字型 | 燒字幕與結尾字卡需要 | Windows 內建微軟正黑體；macOS 內建蘋方；Linux 裝 Noto Sans CJK |

字幕轉錄**不需要**安裝任何 SDK——Groq 的呼叫是用 Python 標準函式庫
手刻 HTTP 請求，`groq` 套件不必裝。

一次檢查完所有項目：

```bash
python scripts/check-env.py
```

它會分五段報告（基礎環境／ffmpeg 進階功能／Python 套件／API key／專案設定），
每個沒過的項目底下都會附「怎麼修」。

**只有 `[ERR]` 會讓它回傳非 0**（Python 版本過低、缺 ffmpeg／ffprobe、缺 auto-editor）；
`[WARN]` 與 `[INFO]` 不擋——沒有 key 一樣可以剪片，只是跑到字幕那一步會停。

### ffmpeg 兩個容易漏掉的功能

一般發行版都有，但自己編譯或用精簡版的話可能缺：

```bash
ffmpeg -filters | grep -E "drawtext|subtitles"
```

- **缺 `drawtext`** → 產不出短片的結尾字卡
- **缺 `subtitles`** → 燒不了硬字幕

缺哪個就換一個完整版的 ffmpeg build，不要試圖繞過。

---

## 3. API key 與優先序

| Key | 用途 | 需要嗎 |
|---|---|---|
| `GROQ_API_KEY` | 語音轉字幕 | **必要**（沒有就跑不了字幕） |
| `OPENAI_API_KEY` | 產封面圖 | **必要**（除非你自己畫封面） |

**兩把 key 都絕不會被寫進 repo，也不會出現在任何輸出檔或對話裡**——
腳本只從環境變數或你家目錄的檔案讀，自檢工具也只回報「有／沒有」與來源路徑。

### Groq

讀取優先序：

```
1. 環境變數 GROQ_API_KEY
2. 家目錄純文字檔 ~/.groq_api_key
3. 都沒有 → 中止，並印出設定指引
```

> ⚠️ `~/.groq_api_key` 這個檔案**整份就是 key 本身**，
> 不要寫成 `GROQ_API_KEY=...` 的格式。這是最常見的搞混點
> （OpenAI 那把才用 `KEY=VALUE` 格式，兩者不同）。

### OpenAI

讀取優先序：

```
1. 環境變數 OPENAI_API_KEY
2. 目前工作目錄的 .env          ← 注意是 cwd，不是 repo 根目錄
3. 家目錄 ~/.openai.env         ← 格式是 KEY=VALUE
4. 都沒有 → 報錯並中止
```

> ⚠️ 用的是「已存在的環境變數優先」策略——
> 改了 `.env` 卻沒生效時，先檢查 shell 裡是不是還留著舊的環境變數。
>
> ⚠️ 產封面用的圖片模型要求帳號完成 **Individual 驗證**，
> 沒做這步會直接被擋下來（錯誤訊息看起來像是 key 有問題，其實不是）。

### 共通安全規則

- key **不要**放在專案資料夾、技能資料夾、git、對話內容或螢幕截圖裡
- key 檔**不要**放在雲端同步資料夾（Google Drive／OneDrive／Dropbox）內
- 寫檔時避免尾端多出換行或存成 UTF-16（腳本雖然會 `strip()`，編碼錯了救不回來）

---

## 4. 最小專案結構

真正跑起來，最少只需要這些：

```text
<專案>/
├── raw/
├── working/
├── output/
└── skills/
    └── youtube-video-workflow/
```

其餘全部是**選用**，存在就會被讀取，不存在也不會報錯：

| 選用項目 | 沒有的話會怎樣 |
|---|---|
| `config/vocab.json` | 完全不做機械詞彙替換 |
| `config/dubious-terms.txt` | 疑慮術語報表會是 0 筆 |
| `config/replacements.tsv` | 只套用你在指令列給的更正 |
| `config/channel.json` | 用中性預設值（字卡文字、輸出標籤等） |
| `assets/persona/` | 產不了有真人的封面 → 走無真人封面路線 |
| `assets/style/` | 封面風格每次都不一樣，需要你多給幾次回饋 |
| `skills/cover-image/` | 完全不能產封面（其他步驟不受影響） |
| `HANDOFF.md` | 沒有跨對話的交班紀錄 |

也就是說：**剪片、轉字幕、清字、產標題與 metadata 這條主線，
在什麼都沒設定的情況下就能跑完。** 設定是拿來讓成品更貼近你的頻道，不是前置條件。

---

## 5. 個人化清單

分享給別人之前，或者你自己接手別人的 repo 時，這幾項一定要重看一遍：

| 項目 | 要做什麼 | 不做的後果 |
|---|---|---|
| `config/channel.json` | 填你的頻道名、標籤、字卡文字、字型路徑 | 封面與 metadata 會掛著預設值 |
| `config/vocab.json` | 換成**你自己**的誤聽修正 | 別人的字典會改壞你的字幕 |
| `config/dubious-terms.txt` | 換成你要盯的專有名詞 | 報表撈出一堆與你無關的詞 |
| `references/vocabulary.md` | 填你的頻道用語與領域專名 | Agent 清字時沒有判讀依據 |
| `references/marketing-spec.md` | 定義 `{TONE_OF_VOICE}`、`{{CHANNEL_TAG}}` | 貼文會是標準 AI 腔 |
| `assets/persona/` | 放你自己的人物基準照（或決定不放） | 封面步驟找不到檔案而失敗 |
| `assets/style/cover-style.md` | 換成你的色票、構圖、禁止事項 | 封面長得像別人的頻道 |
| `assets/style/reference-thumbnails.png` | 有既有封面就自備一張拼圖 | 沒有也行，只是風格收斂較慢 |

> **接手別人 repo 的人特別注意**：
> `config/` 裡如果有非 `.example.` 的檔案，那是**前一位使用者的字典**。
> 先整份看過再決定要不要留——那些詞對你的內容多半沒有意義，甚至會改壞你的字幕。

不做個人化也能跑，只是：機械替換不符合你的內容、封面不像你的頻道、
貼文語氣不是你的語氣。**沒有任何一項會讓工作流壞掉。**

---

## 6. 分享前檢查

### 第一步：跑健檢

```bash
python scripts/quick_validate.py
```

它會一次檢查六件事：

1. `SKILL.md` 的 frontmatter 完整、`name` 與資料夾名一致
2. `SKILL.md` 提到的腳本都真的存在（也會反向列出沒被提到的腳本）
3. 全 repo 的 `.py` 都能編譯（語法錯誤會附行號）
4. `config/*.example.*` 四份範本齊全
5. **個人資訊殘留掃描**：私人絕對路徑、家目錄路徑、疑似 API key、疑似真實 email
6. `.gitignore` 存在且擋住該擋的東西

有任何 `[ERR]` 就會回傳非 0。**修到全綠再分享。**

預設會略過 `raw/` `working/` `output/`（那是你的素材與成品，不該進 git，
掃了也只是浪費時間）。要連它們一起掃：

```bash
python scripts/quick_validate.py --all
```

想加入你自己的敏感關鍵字（自己的名字、公司名、專案代號）：

```bash
python scripts/quick_validate.py --add-keyword <你的關鍵字>
```

它會印出對應的雜湊值讓你貼進清單——**清單裡存的是雜湊不是明文**，
所以掃描器本身不會變成一份「敏感詞大全」，也才有辦法掃描自己。

### 第二步：人工確認清單

- [ ] 資料夾內沒有 `.groq_api_key`、`.env`、`.openai.env` 或任何 key 檔
- [ ] 沒有影片、音訊、字幕、逐字稿等素材殘留
- [ ] `assets/persona/` 裡沒有任何照片
- [ ] `assets/style/` 裡沒有含人像的封面拼圖
- [ ] `config/` 裡只剩 `*.example.*` 與 `README.md`
- [ ] 沒有 `__pycache__/`、`.pyc`、暫存檔
- [ ] `output/` 是空的（只有 `.gitkeep`）
- [ ] 交班檔（`HANDOFF.md`）裡沒有真實影片標題、私有 repo 名稱、個人裝置路徑

用 git 確認一次「實際會被提交的東西」——這比肉眼看資料夾可靠：

```bash
git status --porcelain
git ls-files | grep -Ei "\.(png|jpg|jpeg|mp4|wav|srt|env)$"
```

第二行**應該什麼都不吐**（除了你刻意要納入的檔案）。有東西跑出來就先處理掉。

### 第三步：在乾淨環境試裝一次

最有效的一步，也是最多人跳過的一步：

```bash
# 換一個空資料夾，模擬別人 clone 下來的狀態
git clone <你的 repo> /tmp/try-it && cd /tmp/try-it
python scripts/check-env.py
```

看它的錯誤訊息**是不是一個陌生人看得懂**。
「找不到人物基準照」這種訊息，要能讓對方知道「喔我要自己放一張」，
而不是以為程式壞了。

### 第四步：誠實告知對方

分享時要明講的三件事：

- **Groq 會收到完整音訊內容**——影片若涉及個資、未公開資料或敏感議題，請先評估
- **產封面時，人物基準照會上傳到 OpenAI**
- **兩把 key 都要對方自己申請**，其中封面那把還需要完成帳號驗證，不是裝完就能用

把這三件事寫在你分享出去的說明裡。對方裝到一半才發現要付費或要上傳自己的照片，
比一開始就講清楚糟糕得多。
