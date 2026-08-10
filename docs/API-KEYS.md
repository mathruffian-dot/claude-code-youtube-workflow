# API Key 設定指南

這條工作流最多需要 **兩把 API key**。這份文件同時寫給兩種讀者：

- **人**：照著章節三、四一步一步申請、設定、驗證。
- **AI Agent**：章節二是可以直接照著執行的引導流程，包含**不可跨越的行為紅線**。

> **先講最重要的一句**：這兩把 key **永遠不會被寫進這個 repo**。所有腳本只從
> 「環境變數」或「你家目錄底下的檔案」讀取；`scripts/check-env.py` 也只回報
> 「有／沒有」與「來源路徑」，**不會印出 key 的任何一個字元**。

---

## 一、兩把 key 總覽

| Key | 用途 | 哪個 repo 需要 | 免費嗎 | 沒有它會卡在哪一步 |
|---|---|---|---|---|
| `GROQ_API_KEY` | 語音轉字幕（Whisper 轉錄，產生 word-level 時間碼） | **兩個 repo 都必要**（`claude-code-youtube-workflow` 與 `chatgpt-codex-youtube-workflow`） | **有免費額度**，不必綁信用卡即可開始 | **長片 Step 3-1 `transcribe_groq.py`** 直接 exit 1。沒有字幕就沒有逐字稿，後面的標題、描述、SEO、短片亮點偵測**全部做不了** |
| `OPENAI_API_KEY` | 封面圖生成（`gpt-image-2`，走 `skills/cover-image/draw.py`） | **只有 Claude 版需要**（本 repo）。ChatGPT / Codex 版用 Agent 內建生圖，**不需要這把** | **要付費**：預付制，且必須先完成 Individual 組織驗證 | **長片 Step 6 / 短片封面**。`draw.py` 會 exit 1。**其餘流程照跑**——剪片、字幕、逐字稿、`metadata.md` 都不受影響，只是 `output/` 少一個 `cover.png` |

**優先順序建議**：先辦 Groq（免費、五分鐘、整條流程的命脈），封面可以晚一點再處理，
甚至可以先手動用其他工具做封面，等真的想自動化再辦 OpenAI。

---

## 二、給 AI Agent：帶使用者申請 key 的標準流程

> 這一節是寫給 Agent 執行的。如果你是人類讀者，可以跳到章節三。

### 步驟 0 — 先確認到底缺哪一把（不要憑空問）

在 repo 根目錄執行：

```bash
python scripts/check-env.py
```

```powershell
python scripts\check-env.py
```

看第 4 段「API Key（只檢查有無，不會印出內容）」的輸出：

| 你看到的行 | 判讀 | 你要做的事 |
|---|---|---|
| `[OK] GROQ_API_KEY：已設定（來源：環境變數）` | 有了 | 不要再問，直接往下跑 |
| `[OK] GROQ_API_KEY：已設定（來源：<家目錄>/.groq_api_key）` | 有了 | 同上 |
| `[WARN] 找不到 Groq API key -> ...` | **缺 Groq** | 走「步驟 1-A」 |
| `[OK] OPENAI_API_KEY：已設定（來源：...）` | 有了 | 直接往下跑 |
| `[WARN] 找不到 OpenAI API key -> ...` | **缺 OpenAI** | 走「步驟 1-B」；但**先問使用者要不要現在辦**，因為這把要花錢 |

`check-env.py` 的 exit code 規則：**只有 ERR 會回 1**（Python < 3.10、缺 ffmpeg / ffprobe、缺 auto-editor）。
**缺 key 只是 WARN，exit code 仍是 0** —— 因為剪片那段本來就不需要 key。
所以你不能只看 exit code 就宣稱「環境沒問題」，**必須實際讀第 4 段的內容**。

> ⚠️ **判「缺 Groq」之前先看一眼 `.env`。** `check-env.py` 檢查 Groq key 時只看環境變數與
> `~/.groq_api_key`，**不會讀 `.env`**；但真正轉字幕的 `transcribe_groq.py` 會讀（見章節三）。
> 所以使用者若把 key 寫在 repo 根目錄的 `.env` 裡，這裡照樣印 `[WARN]`，而流程其實跑得起來。
> 這種情況**不要去煩使用者重辦 key**，直接往下跑；若真的失敗，`transcribe_groq.py` 會自己報錯。

---

### 步驟 1-A — 缺 Groq key 時的引導腳本

逐條講給使用者聽，一次只講一步，等他回「好了」再講下一步：

1. 「請打開瀏覽器到 <https://console.groq.com>，用 Google 帳號登入或註冊，免費、不需要信用卡。」
2. 「登入後看左側選單，點 **API Keys**。」
3. 「點右上角的 **Create API Key**，名字隨便取一個你認得的，例如 `youtube-workflow`，然後 Submit。」
4. 「畫面會跳出一串以 `gsk_` 開頭的字串 —— **這就是 key，而且它只會顯示這一次**，關掉視窗就再也看不到，只能重新產生一把。請先按複製，貼到你自己的密碼管理器或安全的地方。」
5. 「**先不要貼給我。** 我等一下會給你一行指令，你在自己的終端機貼上、把 key 填進去、按 Enter 就好。」
6. 給使用者這行指令（依他的作業系統擇一，**你只給指令模板，key 的部分讓他自己填**）：

   ```powershell
   # Windows PowerShell（永久寫入你的使用者環境變數）
   [Environment]::SetEnvironmentVariable("GROQ_API_KEY", "把你的key貼在這裡", "User")
   ```

   ```bash
   # macOS / Linux（寫成家目錄的純 key 檔）
   printf '%s' '把你的key貼在這裡' > ~/.groq_api_key && chmod 600 ~/.groq_api_key
   ```

7. 「Windows 的環境變數要**重開一個新的終端機**才會生效，舊視窗讀不到。」

---

### 步驟 1-B — 缺 OpenAI key 時的引導腳本

**開場一定要先問**：

> 「封面自動生成需要 OpenAI 的 API key，這把是**要付費**的（預付制，先加值才能用），
> 而且必須先完成身分驗證。用最省的 `low` 品質，一張封面大約 US$0.015（約新台幣 0.5 元）。
> 要現在辦嗎？還是先跳過封面、其他都照跑？」

使用者說要辦，才往下：

1. 「到 <https://platform.openai.com> 註冊／登入。」
2. 「**這一步不能跳，而且要放在最前面**：**Settings → Organization → General → Verify Organization**，完成 **Individual 驗證**（需要身分證件與臉部驗證）。沒做這步，生圖會直接回 `403 Organization must be verified`，而且錯誤訊息看起來很像 key 打錯，會讓你白白 debug 很久。驗證送出後，通常幾分鐘到數小時才生效。」
3. 「**Billing → 加值**。API 是預付制，餘額 0 的話所有請求都會失敗（而且回的是 `429 insufficient_quota`，看起來像限流其實是沒錢）。先加最低金額試水溫就好。」
4. 「**API keys → Create new secret key**，複製那串 `sk-` 開頭的字串。**一樣只顯示一次。**」
5. 「**先不要貼給我。** 我給你指令，你自己在終端機執行。」
6. 給指令模板：

   ```powershell
   # Windows PowerShell（永久寫入使用者環境變數）
   [Environment]::SetEnvironmentVariable("OPENAI_API_KEY", "把你的key貼在這裡", "User")
   ```

   ```bash
   # macOS / Linux（寫進家目錄的 KEY=VALUE 檔）
   printf 'OPENAI_API_KEY=%s\n' '把你的key貼在這裡' > ~/.openai.env && chmod 600 ~/.openai.env
   ```

7. 「另外要裝一個 Python 套件：`pip install openai`（或 `pip install -r requirements.txt`）。」

---

### 🚧 Agent 行為紅線（違反即為嚴重事故）

以下每一條都是**絕對禁止**，沒有例外，使用者主動要求也不行：

1. **不准替使用者輸入、代填、代貼 key。** 你不執行任何「把 key 寫進去」的指令。
   你的角色是**產生一行指令模板交給使用者**，由他在**他自己的終端機**執行。
2. **不准把 key 寫進 repo 的任何檔案。** 不寫進 `.env`（就算 `.gitignore` 擋了也不行）、
   不寫進 `config/*.json`、不寫進 `CLAUDE.md`、不寫進交班檔、不寫進任何腳本或註解。
3. **不准在對話中複述 key 的內容**，包含「部分遮罩」的版本。
   `sk-abc...xyz` 這種也不行 —— 前後綴一樣是情報。
   要確認設定成功，**只看 `check-env.py` 印的「已設定（來源：...）」**。
4. **不准把 key 印進任何 log、錯誤訊息、截圖或 issue 內文。**
   若使用者貼了一段含 key 的錯誤訊息給你，你在回覆中**必須遮成 `<REDACTED>`**，不要原樣引用。
5. **主動提醒使用者不要把 key 貼進聊天視窗。** 在你給出指令模板的同一則訊息裡就要講。
   對話紀錄可能被保存、被同步、被分享，貼進來的那一刻就要當成已外洩。
6. **使用者若已經把 key 貼進對話** —— 立刻停下正在做的事，告訴他：
   「這把 key 現在要視為已外洩，請到 console 撤銷它並重新產生一把。」
   然後**不要使用那把 key 做任何事**，也不要把它寫到任何地方。撤銷步驟見章節六。
7. **不准為了「讓流程跑下去」而繞過缺 key**：不要去改腳本、不要塞假 key、
   不要建議使用者關掉驗證。缺 key 就是停在那一步、回報使用者，這是正確行為。

---

### 步驟 2 — 驗證（一定要做，不要用「應該好了」交差）

請使用者**開一個新的終端機**（環境變數需要新 session 才會載入），回到 repo 根目錄再跑一次：

```bash
python scripts/check-env.py
```

判定標準：第 4 段那兩行從 `[WARN]` 變成 `[OK]`，而且括號裡的來源路徑符合他剛才設定的方式。

**還是 WARN 的三個最常見原因**（照順序問）：

1. 沒有開新的終端機（Windows 尤其常見）。
2. `.env` 是靠**當前工作目錄**找的 —— 他有沒有在 repo 根目錄下指令？
   （另外提醒：Groq 那一行**本來就不看 `.env`**，key 只寫在 `.env` 時它一定是 `[WARN]`，那不是錯。）
3. 檔名打錯：`~/.groq_api_key` 開頭那個點不能漏；`~/.openai.env` 不是 `~/.openai_env`。

Groq 想做更硬的驗證（會實際打一次 API、消耗少量額度），可以拿一段幾秒鐘的音訊跑：

```bash
python skills/youtube-video-workflow/scripts/transcribe_groq.py test.mp4 --out /tmp/test.json
```

---

## 三、Groq API Key（字幕，必要）

### 申請步驟

1. 前往 <https://console.groq.com> 註冊／登入（可用 Google 帳號）。
2. 左側選單點 **API Keys**。
3. 點 **Create API Key**，取一個好認的名字（例如 `youtube-workflow`）。
4. **立刻複製產生的 key** —— 它**只會顯示這一次**，關掉視窗就再也看不到，只能刪掉重辦。
5. 不需要綁信用卡即可開始使用（有免費額度）。

### 存放方式（三選一，依讀取優先序排列）

> ⚠️ **先記住一件事：這一把 key 的兩種檔案格式完全不同。**
>
> | 放哪裡 | 格式 | 內容長這樣 |
> |---|---|---|
> | 專案的 `.env`（方式二） | **`KEY=VALUE`** | `GROQ_API_KEY=gsk_你的key內容` |
> | 家目錄 `~/.groq_api_key`（方式三） | **純 key**（整份檔案就是那串字） | `gsk_你的key內容` |
>
> 寫反了都不會有友善提示：純 key 檔寫成 `KEY=VALUE` 會把整串當 key 送出得到 `401`；
> `.env` 寫成純 key 則因為沒有 `=` 被整行跳過，變成「明明有檔案卻說找不到」。

#### 方式一：環境變數 `GROQ_API_KEY`（優先序最高）

```powershell
# Windows PowerShell — 只對「目前這個視窗」有效，關掉就沒了
$env:GROQ_API_KEY = "gsk_你的key內容"

# Windows — 永久寫入使用者環境變數（要重開終端機才生效）
[Environment]::SetEnvironmentVariable("GROQ_API_KEY", "gsk_你的key內容", "User")
```

```bash
# macOS / Linux — 當前 shell
export GROQ_API_KEY="gsk_你的key內容"

# macOS / Linux — 永久：寫進 ~/.zshrc 或 ~/.bashrc
echo 'export GROQ_API_KEY="gsk_你的key內容"' >> ~/.zshrc
```

#### 方式二：專案目錄的 `.env`（`KEY=VALUE` 格式）

從 `.env.example` 複製一份成 `.env`，填入：

```
GROQ_API_KEY=gsk_你的key內容
```

> ⚠️ 程式讀的是**「你執行指令時的當前工作目錄」的 `.env`**，不是 repo 根目錄。
> 你在 `working/` 底下下指令，它就去 `working/.env` 找、然後找不到。
> **請一律在 repo 根目錄執行指令。**
>
> ⚠️ 這個檔案跟 `OPENAI_API_KEY` **共用同一份 `.env`**，兩把 key 各寫一行即可。
>
> ⚠️ `scripts/check-env.py` 與 `preflight.py` **不會去讀 `.env` 找 Groq key**（它們只看環境變數與
> `~/.groq_api_key`）。所以 key 只寫在 `.env` 時，體檢報告仍會印 `[WARN]`，但
> `transcribe_groq.py` 實際上讀得到、轉字幕跑得起來。想讓體檢也變 `[OK]`，改用方式一或方式三。

#### 方式三：家目錄純 key 檔 `~/.groq_api_key`

```powershell
# Windows：實際路徑是 C:\Users\<你的帳號>\.groq_api_key
Set-Content -Path "$env:USERPROFILE\.groq_api_key" -Value "gsk_你的key內容" -NoNewline -Encoding utf8
```

```bash
# macOS / Linux
printf '%s' 'gsk_你的key內容' > ~/.groq_api_key
chmod 600 ~/.groq_api_key
```

> ⚠️ **這個檔案整份就是 key 本身**，不要寫成 `GROQ_API_KEY=...`、不要加引號、不要加換行。
> `KEY=VALUE` 那種寫法只出現在 `.env`（方式二）與家目錄的 `~/.openai.env` 裡 ——
> **這個純 key 檔是唯一的例外**，也是最常見的搞混點，見章節五。
>
> ⚠️ 用 PowerShell 寫檔時記得帶 `-NoNewline` 與 `-Encoding utf8`。
> 腳本雖然會 `.strip()` 掉頭尾空白，但若被存成 UTF-16（PowerShell 某些版本的預設）仍然會壞。

### 程式怎麼讀（`transcribe_groq.py` 的 `load_api_key()`）

```
1. 環境變數 GROQ_API_KEY（讀到後 .strip()）
2. 當前工作目錄的 .env（KEY=VALUE 格式，取第一個 = 之後的值，去掉外層引號）
3. 家目錄檔案 ~/.groq_api_key（以 utf-8 讀入後 .strip()，純 key）
4. 都沒有 → 印出申請指引後 exit 1
```

**環境變數優先於檔案。** 如果你改了 `.env` 或 `~/.groq_api_key` 卻沒生效，
先確認 shell 裡是不是還留著一個舊的 `GROQ_API_KEY` 蓋過去了。

這個優先序**和 `OPENAI_API_KEY` 是對稱的**（環境變數 → 當前工作目錄的 `.env` → 家目錄檔案），
差別只在**家目錄那個檔案的格式**：Groq 的 `~/.groq_api_key` 是純 key，
OpenAI 的 `~/.openai.env` 是 `KEY=VALUE`。見章節五。

`check-env.py` 找不到 Groq key 時**只印 `[WARN]`、不影響 exit code** ——
因為剪片步驟不需要 key，只有字幕會停。

### 費用概念

- 這條流程用的是 Groq 的 `whisper-large-v3-turbo`，是市面上最便宜的一檔語音轉文字之一。
- **按「音訊時長」計費，不是按檔案大小。** 把影片壓小不會省錢，把靜音剪掉才會。
- 免費層有每日額度；個人一週剪幾支影片通常用不完。
- **省錢技巧（效果最大的一招）**：先跑 `smart_cut.py` 去靜音再轉字幕。
  口播影片的靜音占比往往很高，去靜音後音訊時長常常直接砍掉 **30–80%**，費用同比下降。
  這也是工作流把「剪片」排在「轉字幕」前面的原因之一。
- **實際單價請以 <https://groq.com/pricing> 為準**，本文刻意不寫死數字，以免過時後誤導。

### 常見錯誤

| 訊息／症狀 | 真正的原因 | 解法 |
|---|---|---|
| `[ERR] 找不到 Groq API Key` | 環境變數沒設，或 `~/.groq_api_key` 路徑／檔名打錯 | 跑 `python scripts/check-env.py` 看它報告的來源；Windows 特別注意檔名開頭那個點不能漏 |
| **`.env` 裡明明有 key 卻讀不到** | 程式讀的是**你下指令時的當前工作目錄**的 `.env`，不是 repo 根目錄的。在 `working/` 或別的資料夾執行就找不到 | **回 repo 根目錄再執行**；或改用環境變數／`~/.groq_api_key`（那兩個與工作目錄無關） |
| `.env` 有 key，但 `check-env.py` 還是 `[WARN]` | 體檢腳本只看環境變數與 `~/.groq_api_key`，**不讀 `.env`** | 這是預期行為，`transcribe_groq.py` 讀得到、照樣能轉字幕；想讓體檢變 `[OK]` 就改用環境變數或家目錄檔 |
| `401 Unauthorized` | ① key 尾端夾帶換行或空白 ② key 已在 console 被撤銷／重新產生 ③ 環境變數蓋過了你剛更新的檔案 ④ `~/.groq_api_key` 寫成了 `GROQ_API_KEY=gsk_...`（整串被當 key 送出） | 重新複製貼上；寫檔用 `-NoNewline`；確認 `~/.groq_api_key` 裡沒有引號、沒有 `GROQ_API_KEY=` 前綴（那個前綴只該出現在 `.env` 裡） |
| **`502 Bad Gateway`（不是 413）** | **檔案超過 Groq 的 25 MB 上限，被前面的 Cloudflare 直接擋掉**，於是回一個看起來像伺服器壞掉的 502。**這不是伺服器問題，是你的檔案太大** | 腳本在超過 24 MB 時會自動壓成 16kHz / mono / 32kbps 的暫存 mp3 再上傳；若壓完仍超標，手動切段分批處理：`ffmpeg -i 來源.mp4 -vn -ac 1 -ar 16000 -b:a 32k 音訊.mp3` |
| `429 Too Many Requests` | 兩種可能：(a) 短時間內送太多請求 (b) 當日／當月免費額度用完 | 等一兩分鐘再跑；長片一次跑一支，不要平行送；到 console 查用量 |
| `403 Forbidden` | 這組 key 沒有 audio transcription 權限，或帳號被限制 | 到 console 重新產生一把完整權限的 key |
| key 檔放在雲端同步資料夾內 | 同步服務會把它上傳，其他裝置與共用者都可能讀到 | 移到本機家目錄，見章節六 |

---

## 四、OpenAI API Key（封面，僅本 repo 需要）

### ⚠️ 先講最大的坑：Individual 組織驗證

**`gpt-image-2` 硬性要求帳號完成組織驗證。沒做這一步，你的 key 完全正常也一定會失敗**，
而且回的是這則訊息：

```
403 Organization must be verified to use the model `gpt-image-2`
```

**新手九成會誤判成「key 打錯了」**，於是重新產生 key、重貼、重設環境變數，
浪費半小時卻永遠修不好 —— 因為問題根本不在 key。

**怎麼做**：`platform.openai.com` → **Settings → Organization → General → Verify Organization**
→ 完成 **Individual 驗證**（需要身分證件與臉部驗證）。
**送出後通常要等幾分鐘到數小時才生效**，不是按完馬上能用。

### 申請步驟

1. 前往 <https://platform.openai.com> 註冊／登入。
2. **先做組織驗證**（見上，這步不能跳、也不能放到最後）。
3. **Billing → 加值**。OpenAI API 是**預付制**，帳戶餘額為 0 時所有請求都會失敗。
4. **API keys → Create new secret key**，複製 key（一樣**只顯示一次**）。
5. 安裝 SDK：`pip install openai`（或 `pip install -r requirements.txt`）。
   `draw.py` 走的是官方 SDK，沒裝會 `ModuleNotFoundError: openai`。

### 存放方式（三選一，依讀取優先序排列）

```powershell
# 方式一：環境變數（優先序最高）
$env:OPENAI_API_KEY = "sk-你的key內容"                                        # 當前視窗
[Environment]::SetEnvironmentVariable("OPENAI_API_KEY", "sk-你的key內容", "User")  # 永久
```

```bash
# 方式一：環境變數
export OPENAI_API_KEY="sk-你的key內容"
```

**方式二：專案目錄的 `.env`** —— 從 `.env.example` 複製一份成 `.env`（repo 沒附這個範本的話直接自己建），內容：

```
OPENAI_API_KEY=sk-你的key內容
```

> ⚠️ 程式讀的是**「你執行指令時的當前工作目錄」的 `.env`**，不是 repo 根目錄。
> 你在 `working/` 底下下指令，它就去 `working/.env` 找、然後找不到。
> **請一律在 repo 根目錄執行指令。**

**方式三：家目錄 `~/.openai.env`**（跨專案共用的全域備援）：

```powershell
# Windows：實際路徑是 C:\Users\<你的帳號>\.openai.env
Set-Content -Path "$env:USERPROFILE\.openai.env" -Value "OPENAI_API_KEY=sk-你的key內容" -Encoding utf8
```

```bash
# macOS / Linux
printf 'OPENAI_API_KEY=%s\n' 'sk-你的key內容' > ~/.openai.env
chmod 600 ~/.openai.env

# 想在當前 shell 手動載入這個檔：
export $(grep -v '^#' ~/.openai.env | xargs)
```

> ⚠️ **`~/.openai.env` 是 `KEY=VALUE` 格式，和 `~/.groq_api_key` 的純 key 檔不一樣。**
> 寫成純 key 會**靜默失效**（解析時找不到 `=` 就整行跳過，不會報錯），最難查。

### 程式怎麼讀（`draw.py` 的 `load_env()`）

```
1. 目前 shell 的環境變數 OPENAI_API_KEY
2. 當前工作目錄的 .env
3. 家目錄的 ~/.openai.env
4. 都沒有 → 印「錯誤：找不到 OPENAI_API_KEY…」並 exit 1
```

底層用 `os.environ.setdefault()`，所以**已存在的環境變數不會被 `.env` 覆蓋**。
若你改了 `.env` 卻沒生效，先檢查 shell 裡是不是還留著舊的環境變數。

`.env` 的解析規則：略過空行與 `#` 開頭的行；用**第一個** `=` 切 key / value；
value 外層的 `"` 或 `'` 會被去掉。

### 費用概念（模型 `gpt-image-2`）

| quality | 1024×1024 每張 | **1536×1024（封面用）每張** | 使用時機 |
|---|---|---|---|
| `low` | 約 **US$0.01**（約 NT$0.3） | 約 **US$0.015**（約 NT$0.5） | **99% 的情境都用這個**：封面、教學插圖、過場、demo。而且比 medium/high 快 4–5 倍 |
| `medium` | 約 US$0.04（約 NT$1.3） | 約 US$0.06（約 NT$2） | low 明顯不夠時才用 |
| `high` | 約 US$0.17（約 NT$5.5） | 約 US$0.26（約 NT$8.3） | 只有實體印刷品、或密集跨語言文字要求零錯字時才值得 |

- `1536x1024` 相對 `1024x1024` 約 **×1.5**；`--n` 大於 1 時依張數**線性相乘**。
- **本模板一律預設 `--quality low`。** 要升 medium / high，**Agent 必須先停下來問使用者**，
  不要自作主張 —— 那是 4 倍與 17 倍的價差。
- 台幣為概算（以 US$1 ≒ NT$32 換算），**匯率與定價都會變動，實際請以
  <https://openai.com/api/pricing/> 為準**。

### 尺寸限制（沒有真正的 16:9）

`--size` 只支援四個值：

```
1024x1024   1536x1024（3:2）   1024x1536   auto
```

**沒有 1920×1080 這種真 16:9 的選項。** 封面實務用 `1536x1024`（3:2，最接近 16:9）；
若你要嚴格 16:9，請自行後製把 `1536x1024` 裁成 1280×720。

### 常見錯誤

| 訊息／症狀 | 真正的原因 | 解法 |
|---|---|---|
| **`403 Organization must be verified`** | **沒做 Individual 驗證** —— 最常見，且最容易被誤判成 key 打錯 | 回 platform → Settings → Organization → General 完成驗證，等生效 |
| `401 Incorrect API key provided` | key 貼錯、複製時少了字元，或已被撤銷 | 重新產生一把 |
| `429 insufficient_quota` | **帳戶餘額為 0**（不是 rate limit，訊息會誤導） | Billing 加值 |
| `429 Rate limit exceeded` | 短時間內請求過多 | `draw.py` 內建每分鐘上限節流（預設 18 IPM，可用 `--ipm` 或環境變數 `DRAW_IPM` 調整）與尊重 `Retry-After` 的指數退避，通常會自動重試成功。**不要為了規避限制去刪它的快取目錄** |
| 明明設了 key 卻說找不到 | `.env` 讀的是**當前工作目錄**，不是 repo 根 | 在 repo 根目錄執行，或改用環境變數 |
| `~/.openai.env` 完全沒生效 | 寫成純 key 而不是 `OPENAI_API_KEY=sk-...` | 改成 `KEY=VALUE` 格式 |
| `ModuleNotFoundError: openai` | 沒裝 SDK | `pip install openai` |
| 生完圖卻沒有 `cover.png` | `draw.py` 的輸出檔名一律是 `<name>_<時間戳>_<序號>_<亂碼>.png` | 事後改名／複製成 `cover.png`，並**刪掉帶時間戳的原始檔**（打包檢查清單有這一項） |

---

## 五、⚠️ 兩把 key 的讀取優先序一樣，但家目錄檔案格式不一樣

**相同的部分（不用分開記）**：兩把 key 的讀取優先序完全對稱 ——

```
環境變數  →  當前工作目錄的 .env  →  家目錄檔案  →  找不到就中止
```

而且**兩把 key 共用同一份 `.env`**（各寫一行 `GROQ_API_KEY=` 與 `OPENAI_API_KEY=`），
`.env` 一律是 `KEY=VALUE` 格式。這一段沒有陷阱。

**不同的部分**才是最容易踩、而且**踩了不會報錯**的地雷 —— 兩個**家目錄檔案**長得完全不同：

| | **Groq** | **OpenAI** |
|---|---|---|
| 家目錄檔名 | `~/.groq_api_key` | `~/.openai.env` |
| **家目錄檔案格式** | **純 key**（整份檔案就是那串字） | **`KEY=VALUE`** |
| 檔案內容長這樣 | `gsk_你的key內容` | `OPENAI_API_KEY=sk-你的key內容` |
| 寫錯成另一種格式的後果 | 會把 `GROQ_API_KEY=gsk_...` 整串當成 key 送出 → **`401`** | 找不到 `=` 就整行跳過 → **靜默失效，說「找不到 key」** |
| 專案內 `.env` | ✅ 支援（`GROQ_API_KEY=...`） | ✅ 支援（`OPENAI_API_KEY=...`） |
| `check-env.py` 會不會看 `.env` | **不會**（只看環境變數與家目錄檔） | 會 |
| key 前綴 | `gsk_` | `sk-` |

**一句話記法**：
**`.env` 兩把都「有名字也有值」；家目錄檔案則是 Groq「只有值」、OpenAI「有名字也有值」。**

---

## 六、安全與隱私

### 1. key 不要放在雲端同步資料夾

`~/.groq_api_key`、`~/.openai.env`、`.env` **都必須放在本機**。

不要放進任何會自動同步的資料夾（Google Drive、OneDrive、Dropbox、iCloud、同步的筆記庫……）。
一旦放進去：

- 檔案會被上傳到雲端服務商的伺服器。
- 你所有裝置都會有一份，其中任何一台被入侵就等於 key 外洩。
- 如果那個資料夾曾經分享給別人，對方**現在就已經拿到你的 key**。

**特別注意**：如果你把這個 repo 本身 clone 到雲端同步資料夾裡工作，
那 `.env`（方式二）也會被同步上去。這種情況請改用**環境變數**或**家目錄檔案**。

順手把權限收緊（macOS / Linux）：

```bash
chmod 600 ~/.groq_api_key ~/.openai.env
```

### 2. `.gitignore` 已經擋了 `.env`，但你仍然要自己檢查

repo 的 `.gitignore` 有擋 `.env`，**但 `.gitignore` 只對「尚未被追蹤」的檔案有效**。
如果某個 key 檔在加進 `.gitignore` 之前就已經 `git add` 過，它會繼續被追蹤，
`.gitignore` 完全攔不住。

**每次 commit 前的兩行自我檢查**：

```bash
git status --short          # 看有沒有不該出現的檔案
git check-ignore -v .env    # 有輸出 = 確實被擋住了；沒輸出 = 危險
```

```powershell
git status --short
git check-ignore -v .env
```

**萬一已經被追蹤了**：

```bash
git rm --cached .env
git commit -m "移除誤入版控的 .env"
```

⚠️ 這只讓它「從今以後」不再被追蹤，**歷史 commit 裡的內容還在**。
只要那把 key 曾經被 commit 過（尤其是已經 push 到公開 repo），
**就必須當成已外洩，立刻撤銷重辦** —— 清理 git 歷史（`git filter-repo`、BFG）是次要的，
**撤銷 key 才是唯一有效的處置**。

發布前另外跑一次 repo 自我健檢，它會掃描殘留的 key、絕對路徑與個人資訊：

```bash
python scripts/quick_validate.py
```

### 3. 隱私揭露（請務必讀完再開始）

**使用這條工作流，代表你的素材會離開你的電腦，上傳到第三方服務。**

| 步驟 | 誰會收到什麼 | 你該考慮的事 |
|---|---|---|
| **字幕轉錄**（`transcribe_groq.py`） | **Groq 會收到你的完整音訊內容** —— 整支影片說的每一句話，包含你以為之後會剪掉的部分 | 影片若涉及個資、未公開資料、學生／客戶資訊、健康或財務等敏感議題，請先評估是否可上傳 |
| **封面生成**（`draw.py --edit`） | **OpenAI 會收到你的人物基準照** `assets/persona/<YOUR_PERSONA>.png`，以及你寫的完整 prompt | 這是一張你（或影片主角）的真人照片。若不接受，見下方替代方案 |

**替代方案 A：不想把音訊上傳雲端 → 改用本地 Whisper**

```bash
pip install openai-whisper
whisper 你的影片.mp4 --model medium --language zh \
  --word_timestamps True --output_format json
```

這條路線**完全不需要任何 API key**，音訊也不會離開你的電腦。

代價只有兩個，都要講清楚：

1. **慢很多。** 沒有 GPU 時，大模型可能比影片本身還久。裝 CUDA 版 PyTorch 可以大幅改善。
2. **輸出格式不同。** `--word_timestamps True` 一樣**有** word-level 時間碼（所以 `resegment.py`
   的精準斷句**照樣能用**），但本地 Whisper 把 `words` 放在**每個 segment 裡面**，
   而 `resegment.py` 讀的是**頂層** `words` 陣列 —— 中間需要一支約 30 行的攤平轉換腳本。
   完整做法與可直接複製的腳本見 [`CUSTOMIZE.md` 的〈換用本地 Whisper〉](CUSTOMIZE.md#3-5-我要換掉-groq改用本地-whisper)。

真的拿不到 word-level 時間碼時（例如某些精簡實作），才需要**跳過 `resegment.py`**，
直接用 Whisper 自己切的段當 `raw.srt`；斷句品質會明顯下降（一段可能長達十幾秒），
但後面的 `apply_vocab.py` → `find_dubious_terms.py` → `finalize_subtitles.py` → `validate_srt.py`
仍然可以照跑。

**替代方案 B：不想上傳真人照 → 不放真人照**

- 完全不建 `assets/persona/<YOUR_PERSONA>.png`，改生**不含真人**的主題式封面
  （純文字 + 圖示 + 品牌色，這條工作流的封面規範本來就以「大字 + 強調色」為主體）。
- 或改用一張你的**插畫／虛擬形象**當基準照。
- 或整個跳過自動生封面，用你原本習慣的工具手動做。
  這只影響 `output/` 裡的 `cover.png`，其餘 4 個交付檔完全不受影響。

> 若沒有人物基準照，Agent **不得憑空聲稱封面「像本人」** —— 沒有輸入照片，模型畫出來的就不是你。

### 4. key 外洩了怎麼辦

**判定為外洩的情況**（只要中一項就算）：貼進聊天視窗、貼進 issue／PR、
commit 進 git、出現在截圖或錄影、放進雲端同步資料夾、傳給別人「幫忙看一下」。

**處置順序（先撤銷，再檢討，不要顛倒）**：

1. **立刻撤銷**
   - Groq：<https://console.groq.com> → **API Keys** → 找到那把 → **Delete / Revoke**。
   - OpenAI：<https://platform.openai.com> → **API keys** → 那把的右側 → **Revoke**。
   - 撤銷是即時生效的，被撤銷的 key 之後只會回 `401`。**不要猶豫，先砍再說。**
2. **產生一把新的**，用章節三／四的方式重新設定。
3. **檢查用量與帳單**：Groq console 的 usage、OpenAI 的 Usage / Billing。
   看有沒有你不認得的請求量。OpenAI 是預付制，最壞情況是餘額被用光（不會產生欠款）。
4. **清掉殘留**：
   - shell 設定檔裡的 `export OPENAI_API_KEY=...`（`~/.zshrc`、`~/.bashrc`）。
   - Windows 使用者環境變數：`[Environment]::SetEnvironmentVariable("OPENAI_API_KEY", $null, "User")`。
   - 已被 commit 的檔案：`git rm --cached`，必要時清理歷史（但**撤銷才是重點**）。
5. **如果是 Agent 在對話中看到了 key**：那份對話紀錄也要視為含機密，
   不要分享、不要貼進 issue。

---

## 七、快速查核表

開工前，這五項全部打勾就沒問題了：

- [ ] `python scripts/check-env.py` 的第 4 段，`GROQ_API_KEY` 是 `[OK]`
- [ ] （要自動生封面才需要）`OPENAI_API_KEY` 是 `[OK]`，且 **Individual 驗證已完成、帳戶有餘額**
- [ ] `~/.groq_api_key` 是**純 key**；`~/.openai.env` 是 **`KEY=VALUE`**（沒寫反）
- [ ] 這些檔案**都不在**任何雲端同步資料夾裡
- [ ] `git status --short` 乾淨，沒有 `.env` 之類的東西等著被 commit

有任何一項不確定，回到對應章節重看一次，不要「應該沒事」就開始跑。
