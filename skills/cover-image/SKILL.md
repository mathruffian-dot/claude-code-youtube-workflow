---
name: cover-image
description: 用 OpenAI gpt-image-2 生圖或改圖，本 repo 主要用來產 YouTube 封面。當使用者說「做封面」「生封面」「畫一張封面」「重生封面」「換個封面試試」「畫插圖／示意圖／分鏡」「生一張圖」「產生圖片」「改這張圖」「把背景換成 XX」時使用；youtube-video-workflow 的 Step 6（長片封面）與短片封面也會呼叫本技能。支援以人物基準照 --edit 延續同一個人物、多張候選、失敗續做，預設 low 品質省錢。
---

# cover-image — gpt-image-2 生圖／改圖

呼叫 `skills/cover-image/draw.py`，用 OpenAI `gpt-image-2` 生圖或改圖。
在這條工作流裡，它的主要任務是產出 `output/<標題><AGENT_TAG>/cover.png`。

**這份文件是給 AI Agent 讀的作業說明。** API key 怎麼申請、怎麼存放、費用怎麼算，
完整版在 `docs/API-KEYS.md`；這裡只寫「要怎麼用」與「哪裡會踩雷」。

---

## 前置需求

| 項目 | 說明 | 沒有的話 |
|---|---|---|
| `OPENAI_API_KEY` | 讀取順序：環境變數 → **目前工作目錄**的 `.env` → `~/.openai.env` | 腳本 exit 1 並印出設定指引 |
| OpenAI 組織 **Individual 驗證** | gpt-image-2 的硬性要求 | 回 `403 Organization must be verified`，**這不是 key 打錯** |
| 帳戶餘額 > 0 | API 是預付制 | 回 `429 insufficient_quota` |
| `openai` Python 套件 | `pip install openai` | `ModuleNotFoundError: openai` |

`~/.openai.env` 的格式是 `OPENAI_API_KEY=sk-...` 的 **KEY=VALUE**，
和 Groq 那把「純 key 一行」的 `~/.groq_api_key` 不一樣，很容易寫錯。

**封面失敗不是整條工作流失敗。** key 沒設或驗證沒過時，剪片、字幕、逐字稿、`metadata.md`
全部照跑，只是 `output/` 少一個 `cover.png`。跟使用者說清楚缺的是哪一項就好，不要停掉整個任務。

---

## 腳本位置

```
skills/cover-image/draw.py
```

**一律在 repo 根目錄執行，或給絕對路徑。** 這支腳本對「目前工作目錄」很敏感：

- `.env` 讀的是 **cwd 的 `.env`**，不是 repo 根的
- `--outdir` 的相對路徑也是相對 cwd
- 不給 `--outdir` 時，會看 cwd 有沒有 `slides/` 來決定預設丟到 `slides/generated/` 還是 `./generated/`

在別的目錄下執行，最常見的症狀就是「明明有 key 卻說找不到」，以及「圖生出來了但找不到在哪」。

---

## 使用方式

### A. 產封面（最常用，直接得到 `cover.png`）

```bash
python skills/cover-image/draw.py "<你寫好的 prompt>" \
  --edit "assets/persona/<YOUR_PERSONA>.png" \
  --size 1536x1024 \
  --quality low \
  --name cover --exact-name \
  --outdir "output/<標題><AGENT_TAG>"
```

```powershell
python skills/cover-image/draw.py "<你寫好的 prompt>" `
  --edit "assets/persona/<YOUR_PERSONA>.png" `
  --size 1536x1024 `
  --quality low `
  --name cover --exact-name `
  --outdir "output/<標題><AGENT_TAG>"
```

`--exact-name` 讓輸出直接是 `cover.png`，**不用再手動改名、也不會留下時間戳殘檔**。

### B. 沒有人物基準照時（純文字／純主視覺封面）

把整段 `--edit` 拿掉即可：

```bash
python skills/cover-image/draw.py "<不含真人的封面 prompt>" \
  --size 1536x1024 --quality low \
  --name cover --exact-name \
  --outdir "output/<標題><AGENT_TAG>"
```

**這種情況下絕對不可以宣稱封面「像本人」或「延續了人物形象」。**
明確告訴使用者這是無真人版本，之後補上基準照可以重生。

### C. 一次生多張候選讓使用者挑

```bash
python skills/cover-image/draw.py "<prompt>" \
  --edit "assets/persona/<YOUR_PERSONA>.png" \
  --n 4 --size 1536x1024 --quality low \
  --name cover-candidate \
  --outdir "output/<標題><AGENT_TAG>"
```

**候選模式不要加 `--exact-name`**——多張會全部寫到同一個檔名互相覆蓋
（腳本會直接擋下來並告訴你原因）。選定後再把選中的那張複製成 `cover.png`，
其餘候選刪掉，不要留在交付資料夾裡。

### D. 只完成一半時續做

上一輪如果只成功幾張，最後一行會印 `MANIFEST=<路徑>`：

```bash
python skills/cover-image/draw.py --resume "output/<標題><AGENT_TAG>/cover-candidate_20260101_120000_ab12cd34.json"
```

續做只補沒完成的張數，**不會重畫已經成功的**，也不會多花錢。

### E. 一般改圖

```bash
python skills/cover-image/draw.py "保留主體，只把背景換成深色漸層" \
  --edit "<來源圖路徑>" --name edited --outdir "<輸出目錄>"
```

---

## 參數

| 參數 | 預設 | 說明 |
|---|---|---|
| `prompt`（位置參數） | — | 要畫什麼／要怎麼改。`--resume` 時可省略 |
| `--edit IMAGE_PATH` | 無 | 改圖／延續人物模式的來源圖。**一次只能吃一張** |
| `--mask MASK_PATH` | 無 | 遮罩，必須搭配 `--edit` |
| `--size` | `1024x1024` | 只有 `1024x1024` / `1536x1024` / `1024x1536` / `auto`。**封面用 `1536x1024`** |
| `--quality` | `low` | `low` / `medium` / `high` / `auto`。**維持 low** |
| `--n` | 1 | 1–8 張 |
| `--concurrency` | 2 | 同時請求數 1–3 |
| `--ipm` | 18 | 本機共用的「每分鐘張數」上限，可用環境變數 `DRAW_IPM` 改 |
| `--max-retries` | 5 | 暫時性錯誤的最多重試次數 |
| `--name` | `image` | 輸出檔名前綴 |
| `--exact-name` | 關 | 直接輸出 `<name>.png`，不加時間戳。**只能搭配 `--n 1`**，同名檔會被覆寫 |
| `--outdir` | 見上文 | 輸出目錄。相對路徑相對於 cwd，建議給絕對路徑 |
| `--resume MANIFEST_PATH` | 無 | 讀先前的 manifest，只補未完成的張數 |

---

## 尺寸：沒有真正的 16:9

`gpt-image-2` 只接受這四個值：

| `--size` | 比例 | 用途 |
|---|---|---|
| `1024x1024` | 1:1 | 社群方圖、圖示 |
| **`1536x1024`** | **3:2** | **YouTube 封面就用這個**（最接近 16:9） |
| `1024x1536` | 2:3 | 直式素材（注意：**這不是 9:16**，短片直式封面仍要後製） |
| `auto` | 由模型決定 | 不建議，結果不可預期 |

YouTube 封面官方建議是 1280×720（16:9）。`1536x1024` 上傳後 YouTube 會自行縮放，
實務上可以直接用；**若要嚴格 16:9，自行後製裁成 1280×720**（上下各裁掉一些）。
所以寫 prompt 時，重要元素不要貼著上下邊緣擺，留裁切餘裕。

---

## `--edit` 的三條硬規則

這三條**程式不會強制，全靠你遵守**，違反了也不會報錯，只會默默產出爛封面。

1. **一次只能吃一張輸入圖。**
   `--edit` 沒辦法同時餵「人物基準照 + 風格參考圖」。所以風格要靠你先用 Read 工具
   看過參考資料，再把觀察寫進 prompt 文字裡，`--edit` 那一格留給人物基準照。

2. **每一次都要重新用「原始基準照」，不可拿上一張生成的封面當輸入。**
   拿生成圖當輸入，模型會把上一輪的誤差當成事實再放大一次，人物會逐代漂移，
   幾輪之後就不像本人了——而且全程不會有任何錯誤訊息。重生封面時，
   `--edit` 後面永遠是 `assets/persona/<YOUR_PERSONA>.png`。

3. **prompt 不要重新描述五官／髮型／穿著。**
   只描述「位置、姿勢、光線、場景」。一旦文字描述和基準照打架
   （例如寫「藍色上衣」但照片是深色外套），模型會折衷，產出四不像。
   人物那段照這個寫法就好：
   「畫面右側放置輸入基準照中的人物，姿勢為 {POSE}，表情自信看向鏡頭。
   人物樣貌、五官、髮型、服裝全部延續輸入的基準照，不要更動。」

---

## 品質與費用

**預設一律 `low`。** 封面、教學插圖、示意圖、過場、demo，甚至帶中文大標的封面，
low 都能勝任，而且速度快 4–5 倍。

| `--quality` | 1024×1024 每張 | 1536×1024（封面）每張 | 什麼時候用 |
|---|---|---|---|
| **`low`** | 約 **US$0.01**（約 NT$0.3） | 約 **US$0.015**（約 NT$0.45） | **99% 的情境**。維持這個 |
| `medium` | 約 US$0.04（約 NT$1.3） | 約 US$0.06（約 NT$2.0） | 確認 low 明顯不夠時 |
| `high` | 約 US$0.17（約 NT$5.5） | 約 US$0.26（約 NT$8.3） | 只有實體印刷品，或密集跨語言文字要求零錯 |

- `--n > 1` 依張數**線性相乘**（生 4 張候選 ≈ 4 倍）
- 台幣是以 US$1 ≈ NT$30 粗估的參考值；**匯率與官方定價都會變動，
  一切以 <https://openai.com/api/pricing/> 為準**
- **要升 `medium` 或 `high`，先停下來問使用者**，不要自作主張。費用差 4～17 倍
- 執行後不必主動回報「用的是 low，約 NT$0.3」這種行，直接呈現結果就好

---

## 輸出檔名

| 情況 | 檔名 |
|---|---|
| 預設 | `<name>_<YYYYMMDD_HHMMSS_mmm>_<序號>_<亂碼>.png`（永不覆蓋既有檔案） |
| 加 `--exact-name` | `<name>.png`（同名直接覆寫，會印一行 `[覆蓋]` 提示） |

每個工作另存一份 `.json` manifest 在同一個目錄，記錄完成張數、檔案清單與續做資訊。

**交付前記得清乾淨**：`output/<標題><AGENT_TAG>/` 裡應該只留 `cover.png`，
manifest `.json`、落選的候選圖、帶時間戳的舊版本都要刪掉。

---

## 跑完必做

1. **用 Read 工具看一眼成品**——確認人物延續基準照、文字沒有錯字、主色正確、
   重要元素沒被邊緣裁掉。生成式模型的文字渲染仍會出錯，**不看就交付等於沒做**。
2. 不滿意就重生，**重生一樣餵原始基準照**。
3. 確認檔案真的落在 `output/<標題><AGENT_TAG>/cover.png`，且沒有殘留檔。

---

## 錯誤處理

腳本已經把下列狀況翻成中文說明並印在 stderr，照著它說的做即可。

| 訊息 | 真正原因 | 解法 |
|---|---|---|
| `403 Organization must be verified` | **組織沒完成 Individual 驗證**——最常見，也最常被誤判成 key 打錯 | platform.openai.com → Settings → Organization → General → Verify Organization。生效可能要等幾分鐘到數小時 |
| `401 Incorrect API key` | key 複製時多了空白／換行、已被撤銷，或 shell 裡還留著舊環境變數蓋過 `.env` | 重新產生並依 `docs/API-KEYS.md` 存放 |
| `429 insufficient_quota` | **餘額為 0**，不是速率限制 | Billing 加值。腳本判定為額度用盡時會**立刻放棄不重試**，因為重試也不會過 |
| `429 Rate limit exceeded` | 短時間內請求太多 | 腳本會自動節流與退避，通常會自己過。真的太頻繁就加 `--ipm` 調低 |
| 內容政策被擋 | prompt 或輸入圖片踩到安全機制 | 改寫 prompt 或換輸入圖。**重試同一份內容不會成功** |
| `ModuleNotFoundError: openai` | 沒裝 SDK | `pip install openai` |
| 有 key 卻說找不到 | `.env` 讀的是 cwd | 回 repo 根目錄執行 |
| 只完成一部分就結束 | 部分張數失敗 | 用印出來的 `MANIFEST=` 路徑 `--resume` 續做 |

---

## 節流機制（不要繞過）

速率狀態寫在 `~/.cache/draw-skill/`（`rate-limit.json` 與 `rate-limit.lock`），
**同一台機器上所有並行的生圖程序共用同一份速率預算**，避免多開時一起撞 API 上限。

- 看起來卡住通常只是在排隊，等它就好
- 程序被強制中斷時鎖目錄最多殘留 5 分鐘，之後自動視為過期並清掉
- **不要為了規避 API 限制去刪這個目錄**

---

## 隱私告知

使用 `--edit` 時，**你的輸入圖片會連同 prompt 一起上傳到 OpenAI**。
用真人照片（例如頻道主持人的形象照）前請先確認當事人同意。

不接受的話，改走「B. 沒有人物基準照」那條路線，生不含真人的主題封面。
