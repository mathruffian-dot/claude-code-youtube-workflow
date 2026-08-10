# `config/` — 把「你的頻道專屬設定」跟「工作流程式」分開

這個資料夾放的是**你個人的設定**：你的頻道名稱、你的口音容易被 Whisper 聽錯的詞、
你要盯的專有名詞。這些東西每個人都不一樣，所以**程式裡一個字都沒有寫死**，全部外移到這裡。

repo 裡只放 `*.example.*` 範本。**範本本身不會生效**，要複製一份、拿掉 `.example` 才會被讀到：

```bash
cp config/vocab.example.json            config/vocab.json
cp config/dubious-terms.example.txt     config/dubious-terms.txt
cp config/replacements.example.tsv      config/replacements.tsv
cp config/channel.example.json          config/channel.json
```

```powershell
Copy-Item config\vocab.example.json        config\vocab.json
Copy-Item config\dubious-terms.example.txt config\dubious-terms.txt
Copy-Item config\replacements.example.tsv  config\replacements.tsv
Copy-Item config\channel.example.json      config\channel.json
```

> **最重要的一條規則：檔案不存在 = 該功能不啟用。**
> 所有腳本讀不到設定檔時，一律「印一行 `[INFO]` 提示後照常往下跑」，用空表（等於不做任何替換）、
> 或用內建預設值，**不會報錯、exit code 仍是 0**。
> 所以你可以先什麼都不設定就把整條工作流跑完，之後再回來慢慢養自己的字典。

---

## 四個設定檔一覽

| 檔案 | 誰讀它 | 格式 | 讀不到時的行為 |
|---|---|---|---|
| `vocab.json` | `apply_vocab.py`（字幕鏈 3-3） | JSON **array of pairs** | 空表 → 完全不替換 |
| `dubious-terms.txt` | `find_dubious_terms.py`（字幕鏈 3-5） | 純文字，一行一詞 | 空表 → 報表 0 筆 |
| `replacements.tsv` | `finalize_subtitles.py`（字幕鏈 3-6） | TSV，TAB 分隔 | 空表 → 只套用你在指令列給的 `--replace` |
| `channel.json` | Agent（寫封面 prompt、字卡、metadata 時） | JSON object | 用中性預設值 |

**尋找順序**（四個檔案共用同一套規則，先命中者勝出）：

```
指令列參數  →  環境變數 YTWF_*  →  <專案根>/config/<檔名>  →  空表／預設值
```

`<專案根>` 的判定方式是「從目前工作目錄往上找，再從腳本所在位置往上找，
第一個含有 `config/<檔名>` 的資料夾」。所以你在 repo 根目錄執行時一定找得到；
把 skill 複製到別的地方用時，也會優先採用**你目前專案**的設定。

---

## 1. `vocab.json` — 機械詞彙替換表

Whisper 轉出來的稿子，專有名詞幾乎一定會拼錯，而且**每次都錯得一模一樣**。
這張表就是把「固定會錯的詞」用程式一次換掉，省下逐段人工修的時間。

### 格式

```json
[
  ["Cloud Code", "Claude Code"],
  ["Notebook LM", "NotebookLM"]
]
```

- 最外層是**陣列**，每一筆是 `["舊字", "新字"]` 兩個元素的**陣列**。
- **不可以用 JSON object**（`{"舊字": "新字"}`）。程式會直接拒絕並要求你改成 array of pairs——
  理由見下一節。
- JSON **不支援註解**。想寫說明請寫在這份 README，或另外開一個 `.md` 筆記，
  不要在 `.json` 裡寫 `//`，那會讓整份檔案解析失敗。
- 解析失敗時腳本會印出**行號與欄號**並以 exit code 1 中止——這種情況屬於「設定檔壞了」，
  和「設定檔不存在」不同，不會被靜默略過。

### ⚠️ 陷阱一：順序即優先序

替換是**由上往下依序執行**的，前面換掉的字，後面就看不到了。所以：

> **長詞必須排在短詞前面。**

範本檔的群組順序是刻意的，改動前請先理解：

```
1. Codex 變體（含 GPT- 前綴的最長形式）
2. Claude 生態的雙字詞（Cloud Code、Cloud Sonnet…）
3. 其他 AI 工具名
4. 開發工具名
```

反例：如果你把 `["Cloud", "Claude"]` 加在最前面，那麼

- `Cloud Code` 會先被改成 `Claude Code`（剛好對）
- 但 `Cloud X` 會先被改成 `Claude X`，後面的 `["Cloud X", "Codex"]` 就再也命中不了，
  結果是一連串的誤判。

這就是為什麼**必須用陣列而不是 object**：object 的鍵順序在很多 JSON 工具、
很多語言的解析器裡不保證保留，一旦順序被打亂，這張表的行為就會變得無法預期。

### ⚠️ 陷阱二：`Cloud → Claude` 這種單字全域替換會把整份字幕改壞

範本檔**刻意沒有放** `["Cloud", "Claude"]`。

替換是**單純的字串比對，沒有詞界（word boundary）概念，而且區分大小寫**。
所以只要你的影片裡講過一次「雲端」「cloud storage」「多雲架構」，
`Cloud → Claude` 就會把它改成不知所云的東西，而且**整份字幕都會中招**。

**規則：**

- 你的頻道**只**講 AI 工具、確定不會提到雲端運算 → 你可以自己加上這兩行，
  但**一定要放在整張表的最後面**（在所有 `Cloud XXX` 雙字詞之後）：

  ```json
  ["Cloud", "Claude"],
  ["cloud", "Claude"]
  ```

- 你的頻道會講雲端、機房、SaaS、資安、基礎架構 → **絕對不要加**。
  改用雙字詞（`Cloud Code`、`Cloud Sonnet`）精準命中就好。

同樣的道理適用於任何**短詞**：`["AI", "人工智慧"]` 會把 `AIGC` 變成 `人工智慧GC`，
`["Gem", "Gems"]` 會把 `Gemini` 變成 `Gemsini`。
**寧可多寫幾條長詞，也不要圖方便寫一條短詞。**

### ⚠️ 陷阱三：跨段替換是有代價的

`apply_vocab.py` 有一個**跨段替換引擎**，專門解決 Whisper 把一個詞切在兩段邊界的情況：

```
段 12  ...我們打開 Cloud
段 13  Code 來示範
```

逐段替換的話，`Cloud Code` 永遠湊不齊、替換必定失效。
引擎的做法是把所有段落接成一條長字串做替換，再把結果**按各段原本貢獻的字數比例**分回去，
藉此保證**段數、段號、時間碼完全不變**（這是後面 `validate_srt.py` 硬關卡能過的前提）。

代價是：**當新舊字數差很多時，跨段詞的斷點會不自然。**
例如把 4 個字的詞換成 6 個字的詞，而它剛好被切成 3+1 字跨在兩段，
新的 6 個字會依 3:1 的比例拆成 4+2 分回兩段，斷點就不會落在你直覺的位置。

這是為了保住時間碼而付的代價，不是 bug。實務建議：

- 盡量讓**新舊字數接近**（`Notebook LM → NotebookLM` 這種只差空白的最安全）。
- 字數差很大、又很在意斷點的詞，別放進 `vocab.json`，
  留到後面用 `finalize_subtitles.py` 的**段號規則**（`390:舊->新`）逐段處理。

### 怎麼養這張表

這張表是**要自己養的**，不是抄來就完美的。建議流程：

1. 跑完一支影片，在逐段清字的時候，把「這次又錯了」的詞記下來。
2. 判斷它是不是**每次都會這樣錯**——是，才加進 `vocab.json`；只錯這一次的，
   用 `finalize_subtitles.py --replace` 處理掉就好。
3. 加進去的時候注意擺放位置（長詞在前）。
4. 每隔幾支影片回頭檢查一次，把已經不會再出現的詞刪掉。

---

## 2. `dubious-terms.txt` — 要人工確認的疑慮術語

一行一個關鍵字，`#` 開頭是註解，空行略過。

`find_dubious_terms.py` 會掃描字幕、把含有這些關鍵字的段落撈成一份報表，
讓你在 🛑 STOP 1 關卡逐一確認。**這裡放的是「我不確定 Whisper 有沒有聽對」的詞**，
例如產品名、人名、你自己頻道的固定用語。

和 `vocab.json` 的差別：

| | `vocab.json` | `dubious-terms.txt` |
|---|---|---|
| 用途 | **確定會錯**，直接改掉 | **可能會錯**，撈出來給人看 |
| 行為 | 自動替換 | 只產報表，不動字幕 |

> 注意 `--terms` 參數是「**完全取代**」而不是「附加」：一旦在指令列給了 `--terms`，
> 設定檔就整個作廢。

---

## 3. `replacements.tsv` — 每次都要套用的人工更正

TAB 分隔，一行一條，第一欄是舊字、第二欄是新字，`#` 開頭是註解：

```
舊字	新字
```

`finalize_subtitles.py` 會在套用你指令列給的 `--replace` 規則之前，先套用這張表。
用途是放「每支影片都要修、但不適合放進 `vocab.json`」的規則。

同樣要注意：這裡的全域規則是**大小寫不敏感、沒有詞界限制**的正規表示式替換，
會誤傷的詞請改用段號規則 `390:舊->新`（那是大小寫**敏感**的單段替換）。

---

## 4. `channel.json` — 你的頻道設定

給 Agent 在寫封面 prompt、產字卡、寫 metadata 時取用的常數。欄位說明見
`channel.example.json` 與 `SETUP.md`，其中比較容易誤會的是：

- **`AGENT_TAG`（預設空字串）**：輸出資料夾名稱的後綴。
  原始設計是為了把「同一支影片交給不同 AI 代理人做」的成果分開比較，
  才會在資料夾名尾巴加上一個標籤。**你如果不需要做這種比較，就讓它維持空字串。**
  留著它還會多一個副作用：方括號在 PowerShell 裡是萬用字元，
  之後用 `Get-ChildItem`、`Copy-Item` 操作這些資料夾時得記得加 `-LiteralPath`。
- **`FONT_PATH`**：產**結尾字卡**要用的中文字型絕對路徑（只影響 `add_end_card.py`）。
  留空時會走平台內建 fallback 清單，多數情況夠用；全部落空時腳本會**明確報錯**，不會靜默產出豆腐字。
  **燒字幕不吃這個欄位**，那是 `burn_subtitles.py` 的 `--font-name` / `--fonts-dir`，
  而燒字幕找不到中文字型時 ffmpeg **不會回非零 exit code**，會安靜地燒出一排方塊（□□□）。

---

## 要不要把設定檔加進版控？

**建議不要。** 模板的 `.gitignore` 已排除 `config/` 底下所有非 `.example.` 的檔案；
若你的 `.gitignore` 沒有這幾條，請自行補上：

```gitignore
config/*
!config/README.md
!config/*.example.*
```

理由：

- 這些是**你的**個人設定，通常沒必要跟別人分享。
- 更重要的是：`vocab.json` 跟 `dubious-terms.txt` 常常會累積人名、公司名、
  自己頻道的內部用語——**這些東西一旦推上公開 repo 就收不回來了。**
- 如果你是在私有 repo 裡工作、而且想跨電腦同步這些設定，再自行把它們從
  `.gitignore` 移除即可。

> **接手別人 repo 的人請注意**：clone 下來如果 `config/` 裡有非 `.example.` 的檔案，
> 那是**前一位使用者的字典**，裡面的詞對你的頻道多半沒有意義、甚至會改壞你的字幕。
> 先整份看過再決定要不要留。
