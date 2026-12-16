# asr-benchmark

**用你自己的資料，測你自己該用哪個語音辨識模型。**

官方 benchmark 是官方的考卷，不一定考你在乎的東西。這個 repo 是一把尺：**不需要人工精修的黃金標準逐字稿**，就能比較不同 ASR 模型／設定在**你的**錄音上的表現。

📝 完整的實測過程與心得：[我的資料，我的 benchmark：幫演講筆記系統換一顆語音辨識引擎](https://drpwchen.com/posts/my-data-my-benchmark/)

![長條圖：在 15 段醫學演講上，Whisper large-v3 抓到 435 個真實詞彙，Breeze-ASR-25 為 587，調校後為 649；Breeze-ASR-26 為 182，因為它把英文音譯成漢字](docs/assets/asr-benchmark-results.png)

---

## 為什麼需要這個

我有一條把演講錄影變成筆記的流水線：**錄影 → 逐字稿 → 對應投影片 → 生成筆記**。

大家的注意力通常都在最後那一步（要用哪個 AI 整理），但整條線的天花板其實在第一步。**語音辨識聽錯多少，後面每一層筆記就錯多少。** 而且它不是聽不懂就留白，它會直接**發明一個不存在的字**給你：`motibra`、`grutius`、`idioma`。

要換掉這顆引擎，就得先有一把尺。

## 這把尺怎麼運作

最理想的標準是人工精修過的逐字稿。但大部分人沒有，也不會為了測試去精雕一份。

替代方案：**用你領域的文獻建一本字典**，然後問模型吐出來的每個字一個很基本的問題 ——

> 這個字在我的領域文獻裡真的存在，還是模型自己掰的？

由此得到兩個數字，**必須一起看**，因為它們往兩個相反的方向壞掉：

| 指標 | 意思 | 抓什麼失敗 |
|---|---|---|
| **precision** | 模型吐出的英文詞裡，有幾成是真的存在的字 | 抓幻覺：模型發明的垃圾字 |
| **capture** | 總共抓到幾個「不重複的真實詞彙」 | 抓漏聽：一個乾脆不聽英文的模型，precision 會是 100%，但什麼都沒抓到 |

外加一個中文的存活檢查：指定幾個「一定要完整出現」的詞，以及你**實際看過**的錯聽（例如「椎間盤突出」被聽成「最艱難突出」）。英文再好，中文糊掉一樣扣分。

### 誠實說明這把尺的限制

`capture` 數的是**真實詞彙的型別數（word types）**，不是策展過的專業術語。字典的建法是「凡是在這些書裡出現過三次以上的字就收」，所以裡面也有一般英文字（腳本會用一張停用詞表擋掉最常見的那些）。

**它是一個幻覺偵測器 + 覆蓋率的代理指標，不是術語正確率。** 知道它量的是什麼，這個分數才有意義。這正是判讀診斷性研究的第一課：先確立你的 reference standard。

⚠️ **最重要的一個盲點：這把尺看不見「音譯」。**

英文字典只能回答「模型有沒有用**英文**寫出這個術語」，它**無法**回答「模型到底有沒有聽懂」。實例：Breeze-ASR-26 設計上輸出漢字，它會把 `interlamina` 寫成「印特拉蜜拉」、`facet` 寫成「防震」——聽對了音，但這把尺記它 0 分。

所以**一個傾向輸出漢字的模型，會被這把尺系統性低估**。用之前先想清楚你要問哪個問題：

- 「它聽懂了沒有？」→ 這把尺答不了
- 「它有沒有寫成我需要的形式？」→ 這把尺就是為此而生

我要的是能查、能對投影片的英文原字，所以我量的是後者。你的需求可能不同。（完整證據見 [RESULTS.md](RESULTS.md)）

## 用法

```bash
pip install -r requirements.txt

# 1. 用你自己的語料建字典（純文字或 markdown 都可以）
python build_lexicon.py /path/to/your/corpus -o lexicon/mine.txt

# 2. 把每個模型 × 每組設定跑過你的音檔（一次一個模型，理由見下）
python transcribe_variants.py openai/whisper-large-v3          novad --clips clips/
python transcribe_variants.py MediaTek-Research/Breeze-ASR-25  novad --clips clips/

# 3. 評分
python eval_asr.py out/ --lexicon lexicon/mine.txt --domain domain.json
```

輸出長這樣：

```
model/variant                n  capture  garbage  precision   cjk✓   cjk✗
--------------------------------------------------------------------------
large-v3/novad              15      435      53      89.2%     8      2
breeze25/novad_nocond       15      649      44      93.7%     8      0

most-invented garbage per combo (this is where the hallucinations show):
  large-v3/novad            ['motibra', 'grutius', 'idioma', ...]
```

**有人工校對的參考稿時**（例如公開資料集 FLEURS），另有一把算字元錯誤率（CER）的尺：`eval_cer.py`。每個系統一個 TSV，每行 `id<Tab>參考稿<Tab>辨識結果`，先轉簡體、去標點與空白、英文轉小寫再算：

```bash
pip install -r requirements-cer.txt
python eval_cer.py system_a.tsv system_b.tsv      # 整體 CER、單句平均／中位數、逐句勝負
python -m unittest discover -s tests              # 單元測試
```

我自己的 15 段醫學錄音沒有人工校對的正確稿，所以**算不出 CER**，也不拿任何模型的輸出當答案；這把尺只用在有人工參考稿的資料上。

**需求與費用：** Python 3 與 `faster-whisper`（`pip install -r requirements.txt`）。`transcribe_variants.py` 的 `--device` 預設是 `cuda`，我是在 8GB NVIDIA 顯卡上跑；沒有 GPU 可傳 `--device cpu`，會慢很多。模型都是開源的，不需要 API key，沒有任何金錢成本，只有你自己的電費與時間。你要準備的是：一批你領域的文字語料（建字典用）、一批要測的音檔。

> 🧋 省了你時間的話，[請我喝杯飲料](https://drpwchen.com/support/)。

**一次只跑一個模型，這是刻意的。** 把兩個模型載進同一個 process，是這個專案第一個錯誤結論的來源：它們在一張 8GB 顯卡上互搶記憶體，於是第二個模型看起來「慢了兩倍」。壞掉的是量測工具，不是模型。

## 限制

- 它量的是「真實詞彙的型別數」與幻覺，不是術語正確率（見上面「誠實說明這把尺的限制」）。
- 結果來自我自己的 15 段醫學演講與一張 8GB 顯卡，你的音檔、口音與硬體可能得到不同的排名；請用你自己的資料重跑。
- 附的字典是復健科的，拿去測別的領域是不對的尺。
- Cohere 那一組：「英文術語數」算的是合法英文詞，聽錯成另一個真的英文詞也算分；Breeze 的 GPU 速度只重量 2 段；2B 的顯存峰值是在桌面低佔用時量的（日常使用可能超過 8 GB，未實測）；音譯抽查只有 40 個，沒有逐個回放音檔。
- FLEURS 只有 100 句朗讀、正規化是自訂的，不能直接和廠商公布的分數比；`eval_cer.py` 需要人工參考稿，我自己的醫學錄音沒有。

## 附的範例字典

`lexicon/pmr-en.txt` 是我自己在用的那一份：**187,227 個小寫英文單字**，從我私人研讀用的上百本復健醫學（PMR）教科書自動抽出來的。

放進來只是當**範例**，讓你不用先準備語料就能跑跑看，也讓復健科的同行可以直接用。

它是一份**去重、無序、無詞頻、無上下文**的單字清單，回推不出任何原文，本身不含任何來源書籍的表達性內容。原始語料不在這個 repo 裡，也不會提供。

**你自己的領域請用 `build_lexicon.py` 建自己的。** 一份復健科的字典拿去測心臟科的演講，是不對的尺。

## 我實測出來的結果

15 段醫學演講（6 段課堂 + 9 段案例討論），每段 8 分鐘：

| 設定 | 真實詞彙捕獲 | 精確度 | GPU 時間／每小時音訊 |
|---|---|---|---|
| Whisper large-v3（原本的預設） | 435 | 89.2% | 3.4 分鐘 |
| Breeze-ASR-25（純換模型） | 587 | 94.5% | 3.4 分鐘 |
| **Breeze-ASR-25 ＋ 設定調校** | **649** | 93.7% | **3.0 分鐘** |

[Breeze-ASR-25](https://huggingface.co/MediaTek-Research/Breeze-ASR-25) 是聯發科針對**台灣華語與中英夾雜**微調的開源模型（Apache 2.0）。醫學演講正好是中英夾雜的重災區。

### Cohere Transcribe 2：兩種測試，兩個相反的結論（2026-12-16）

![手機直式結果圖：Breeze-ASR-25、Cohere Transcribe 2（2B）、Nano 在中英夾雜醫學錄音與 FLEURS 新聞朗讀兩種測試的比較表](docs/assets/cohere-transcribe-2.png)

同一張 RTX 3070 Ti 上測 [Cohere Transcribe 2.0](https://huggingface.co/CohereLabs/cohere-transcribe-2.0)（2B）與 Nano（450M），Cohere 用 bf16、Breeze 用 faster-whisper fp16、語言 `zh`、貪婪解碼：

| | Breeze-ASR-25 | Cohere 2B | Cohere Nano |
|---|---|---|---|
| 英文術語數（15 段，病例 9／演講 6） | **649**（225／424） | 550（165／385） | 494（138／356） |
| 英文詞為真字比例 | 93.7% | 93.9% | 82.7% |
| FLEURS 中文 100 句 CER | 8.80%（308／3,500 字） | **6.14%**（215／3,500 字） | 8.03%（281／3,500 字） |
| 輸出字形 | 繁體 | 簡體（需再轉繁） | 簡體（需再轉繁） |

- **兩種測試結論相反**：新聞朗讀幾乎是純中文，2B 錯字最少；中英夾雜的醫學錄音要看英文術語有沒有寫成英文原字，Breeze 抓得比較多。FLEURS 裡只有 15 句含英文，那 15 句三個模型的 CER 約 20–23%。
- **我的用途維持 Breeze-ASR-25**；若錄音以純中文為主、可接受另做簡轉繁，2B 的 FLEURS 結果比我的醫學錄音結果更有參考價值。
- FLEURS 的做法（前 100 句、1,104.84 秒、3,500 字）與另一位測試者相同；他在 Apple MLX 版得到 Breeze 304、2B 218 個錯字，我這邊是 308、215。
- 靜音、重切時間戳、速度與顯存、音譯抽查、逐段數字：見 [RESULTS.md](RESULTS.md)。

### 負結果也是結果

- **兩個模型並用取聯集**：輸給單用 Breeze-ASR-25。
- **餵 hotwords / initial_prompt 提示術語**：兩個模型都變**更糟**。它會拿提示詞去發明新的錯字。`transcribe_variants.py` 裡保留了這些變體，你可以自己重現，不用相信我。
- **關掉 VAD**（語音活動偵測）：反而全面變好。VAD 在吃掉句子邊緣的真實語音。

### 還有一個教訓：不要只測一次

第一輪我只拿一段 10 分鐘的錄音試水溫（n=1），得到三個看起來很有道理的結論。擴大到 15 段、每個模型分開跑之後，**三個全部被推翻**：一個是量測工具壞掉（顯卡搶記憶體），一個是讓 LLM 自己挑證據造成的確認偏誤，一個是拿「文件沒寫」當「做不到」的缺席證據推論。

n=1 不是 benchmark。

## License

MIT. 作者 [陳柏威 Po-Wei Chen](https://drpwchen.com)（復健科醫師）。

## Support 支持

如果這個工具幫你省下了時間，歡迎[請我喝杯飲料](https://drpwchen.com/support/) 🧋 ／ If this saved you time, you can [buy me a drink](https://drpwchen.com/en/support/).

---

# asr-benchmark (English)

**Pick your ASR model with your own data, not someone else's leaderboard.**

A ruler for comparing ASR models and decoding settings on **your** recordings, with **no hand-corrected reference transcript required**.

📝 Full write-up (Traditional Chinese): [my-data-my-benchmark](https://drpwchen.com/posts/my-data-my-benchmark/)

## The idea

Build a lexicon from your field's literature, then ask one basic question of every word the model emits: **does this word exist in my field at all, or did the model invent it?** (`motibra`, `grutius`, `idioma` are real examples of what Whisper produced on medical lectures.)

That yields two numbers you must read together:

- **precision** — share of emitted latin word-types that are real words. Catches hallucination.
- **capture** — how many distinct real word-types it emitted at all. Catches the opposite failure: a model that just doesn't hear English scores 100% precision while capturing nothing.

Plus an optional CJK survival check for terms that must appear intact.

**Be honest about what this measures.** `capture` counts real *word-types*, not curated domain terminology, because the lexicon is "every word appearing in my field's books" (a short stoplist removes the most common ones). It is a hallucination detector and a coverage proxy, not a terminology accuracy score.

## Usage

```bash
pip install -r requirements.txt
python build_lexicon.py /path/to/corpus -o lexicon/mine.txt
python transcribe_variants.py MediaTek-Research/Breeze-ASR-25 novad --clips clips/
python eval_asr.py out/ --lexicon lexicon/mine.txt --domain domain.json
```

**If you do have a human-checked reference** (for example the public FLEURS set), a third script computes character error rate: `eval_cer.py`. One TSV per system, each line `id<Tab>reference<Tab>hypothesis`; text is converted to Simplified, stripped of punctuation and spaces, and lower-cased before scoring:

```bash
pip install -r requirements-cer.txt
python eval_cer.py system_a.tsv system_b.tsv      # overall CER, per-sentence mean/median, head-to-head
python -m unittest discover -s tests              # unit tests
```

My own 15 medical clips have no proof-read reference, so **no CER can be computed on them**, and no model's output is used as the answer key.

**Requirements & cost:** Python 3 and `faster-whisper` (`pip install -r requirements.txt`). `transcribe_variants.py` defaults to `--device cuda`; I ran it on an 8 GB NVIDIA card, and `--device cpu` works but is much slower. The models are open source: no API key and no money cost beyond your own electricity and time. You bring a text corpus from your field (for the lexicon) and the audio you want to test.

> 🧋 Saved you some time? [Buy me a drink](https://drpwchen.com/en/support/).

Run **one model per process**. Loading two models into one process on an 8 GB card made the second look "2x slower". The instrument was broken, not the model.

## Bundled example lexicon

`lexicon/pmr-en.txt`: 187,227 lowercase English words auto-extracted from 100+ physical-medicine-and-rehabilitation textbooks used for my own study. It is a deduplicated, unordered word list with no frequencies and no context; the source corpus is not included and is not distributed. Included as a runnable example. **Build your own for your own field.**

## Two rulers, not one — a model must clear BOTH gates

| ruler | script | question it answers |
|---|---|---|
| **terms** | `eval_asr.py` | Are the words it emitted real, and did it catch the ones that matter? |
| **granularity** | `eval_segments.py` | Can you locate those words **in time**? |

The second gate is the one people skip, and it is where this repo found something that is
in no model card. A model can transcribe every word correctly and still be useless: if it
emits 30-second blocks, you cannot tell which sentence belongs to which slide (or subtitle
frame, or moment in the recording).

```bash
python eval_segments.py out/     # segs/min + median gap, per model/variant
```

Gate: **>=10 segments/min with a median gap <=8s.**

### The finding: Breeze-ASR-26's timestamps are broken by default (and fixable)

Breeze-ASR-25's model card advertises *"Enhanced time alignment, suitable for automatic
captioning."* The Taigi model **Breeze-ASR-26's card does not mention timestamps at all** —
and measured, that silence means something:

| model (default decoding) | segs/min | median segment | verdict |
|---|---|---|---|
| Whisper large-v3 | 24.4 | ~2s | OK |
| Breeze-ASR-25 | 18.2 | ~2s | OK |
| **Breeze-ASR-26** | **1.8 – 2.2** | **30.0s** | FAIL |

That flat **30.0s median is exactly the Whisper decode window**: fine-tuning on synthetic
Taigi degraded its timestamp-token prediction, so it is not segmenting at all — it dumps
one block per window.

**It is fixable, and the fix is not documented upstream.** Word-level timestamps come from
cross-attention alignment and never touch the timestamp tokens:

```bash
python transcribe_variants.py MediaTek-Research/Breeze-ASR-26 novad_nocond_wts --clips clips/
```

That variant re-cuts segments from the word timings and restores **10.0–10.7 segs/min**
(n=4) at ~1.3x decode time. So if you use Breeze-ASR-26 for **Taigi subtitles or any
timestamp-dependent job, pass `word_timestamps=True`.**

## Results on my data (15 medical lectures, 8 min each)

| Setup | Real word-types captured | Precision | GPU min / audio hour |
|---|---|---|---|
| Whisper large-v3 | 435 | 89.2% | 3.4 |
| Breeze-ASR-25 | 587 | 94.5% | 3.4 |
| **Breeze-ASR-25 + tuned** | **649** | 93.7% | **3.0** |

MediaTek's own benchmarks already showed Breeze-ASR-25 beats Whisper on Taiwanese Mandarin
(CSZS-zh-en WER 13.01 vs 29.49). What they could not tell me is whether that carries over
to **my** domain vocabulary. It does: **+49%** real medical terms, and faster.

### Cohere Transcribe 2: two tests, opposite verdicts (2026-12-16)

![Phone-format result card: Breeze-ASR-25, Cohere Transcribe 2 (2B) and Nano compared on code-switched medical recordings and on FLEURS read news](docs/assets/cohere-transcribe-2.png)

Same RTX 3070 Ti; Cohere in bf16, Breeze via faster-whisper fp16, language `zh`, greedy decoding:

| | Breeze-ASR-25 | Cohere 2B | Cohere Nano |
|---|---|---|---|
| English terms captured (15 clips; 9 case / 6 lecture) | **649** (225 / 424) | 550 (165 / 385) | 494 (138 / 356) |
| Share of English words that are real | 93.7% | 93.9% | 82.7% |
| FLEURS Mandarin CER, first 100 sentences | 8.80% (308 / 3,500 chars) | **6.14%** (215 / 3,500) | 8.03% (281 / 3,500) |
| Output script | Traditional | Simplified (convert) | Simplified (convert) |

- **The two tests disagree.** Read news is almost pure Mandarin, where 2B makes the fewest character errors. Code-switched medical speech is judged on whether English terms are written in English, where Breeze captures more. Only 15 of the 100 FLEURS sentences contain English, and on those all three models score about 20–23% CER.
- **For my use Breeze-ASR-25 stays.** If your audio is mostly plain Mandarin and a Simplified-to-Traditional step is fine, 2B's FLEURS result is the more relevant one.
- The FLEURS subset (first 100 sentences, 1,104.84 s, 3,500 reference characters) matches a peer's run; on Apple MLX builds they got 304 (Breeze) and 218 (2B) errors, I got 308 and 215.
- Silence, re-cut timestamps, speed and VRAM, transliteration spot check, per-clip numbers: [RESULTS.md](RESULTS.md).

Negative results, so you don't repeat them: ensembling both models lost to Breeze alone;
`hotwords` / `initial_prompt` made **both** models worse (they recycle the prompt into new
wrong words); turning VAD **off** improved everything (it was eating real speech).

And: my first round was n=1, and produced three confident conclusions that were **all**
later overturned. n=1 is not a benchmark.

📊 **Full worked example, with every number and every limitation: [RESULTS.md](RESULTS.md)**

## Limitations

- It measures real word-types and hallucination, not terminology accuracy (see "Be honest about what this measures" above).
- Results come from my own 15 medical lectures and one 8 GB GPU; your audio, accents and hardware may rank the models differently, so rerun it on your own data.
- The bundled lexicon is PMR (rehabilitation medicine); it is the wrong ruler for other fields.
- Cohere comparison: `capture` counts real English words, so mishearing one legal English word as another still scores; Breeze's GPU speed was measured on only 2 clips; 2B's VRAM peak was measured with a near-empty desktop (it may exceed 8 GB in daily use, not measured); the transliteration check covers 40 words per direction and I did not replay the audio for each.
- FLEURS is 100 read sentences and the normalisation is my own, so the numbers are not comparable to vendor-published scores. `eval_cer.py` needs a human reference, which my medical clips do not have.

## Related

[**ytscribe**](https://github.com/drpwchen/ytscribe) — pull transcripts for a whole
YouTube channel: existing subtitles first, local faster-whisper only for videos that
have none. A convenient way to generate the kind of domain audio you would then measure
with this tool — and its defaults (VAD off, batch-size 4) are the ones this benchmark
picked.

MIT © 2026 [Po-Wei Chen](https://drpwchen.com), physiatrist.

---

## 🌱 Start here if you're new to AI agents ／ AI agent 新手起點

This tool is one piece of my personal AI workflow. If you want to learn how to use AI agents like Claude Code from zero (no programming background needed), I wrote a beginner series (in Traditional Chinese):

這個工具是我個人 AI 工作流的一部分。想從零開始學怎麼用 Claude Code 這類 AI agent（不需要程式背景），可以從我的入門系列開始：

1. [從零開始：安裝、看懂 GitHub、跑起你的第一個工具](https://drpwchen.com/posts/getting-started/)
2. [怎麼跟 AI agent 講話：心法、元技能與規則檔](https://drpwchen.com/posts/talking-to-agents/)
3. [自動化流程不是設計出來的，是長出來的](https://drpwchen.com/posts/growing-your-workflow/)

Full map of my tools and posts ／ 所有工具與文章的全貌 → [drpwchen.com/map](https://drpwchen.com/map/)
