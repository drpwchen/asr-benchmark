# Results on one real corpus — a worked example of using this ruler

This is what the output of this repo looks like when you point it at a real problem.
It is included as an **example**, not as a recommendation: my corpus is Mandarin/English
code-switched physical-medicine-and-rehabilitation lectures. If yours is anything else,
build your own lexicon and run your own matrix — that is the entire point of the repo.

Narrative version, with the reasoning: <https://drpwchen.com/posts/my-data-my-benchmark/>

## Corpus

| | |
|---|---|
| clips | 15 × 8 min (6 didactic lectures + 9 case discussions), Mandarin with English medical terms |
| English subset | 6 clips (American / Hong Kong / Japanese speakers) |
| granularity re-test | 4 clips |
| lexicon | 187,227 English word-types from 100+ PMR textbooks (`lexicon/pmr-en.txt`, bundled) |
| hardware | RTX 3070 Ti, 8 GB |

## What the official benchmarks already told me

MediaTek publishes WER for Breeze-ASR-25 vs Whisper-large-v2 (lower is better):
CSZS-zh-en **13.01 vs 29.49**, ASCEND-MIX **16.38 vs 21.01**, CommonVoice16-zh-TW
**7.97 vs 9.84**. So "is Breeze-ASR-25 better than Whisper at Taiwanese Mandarin
code-switching" was **already answered** — I did not need to re-prove it.

**Breeze-ASR-26 publishes Taigi and nothing else — and on Taigi it is genuinely strong:**
CER 30.13%, beating the MOE Taigi input method (30.70), Yating (32.11) and **Google Gemini 3
Flash (32.52)**. That result stands; nothing below disputes it.

But that is the whole scorecard. No Mandarin benchmark. No English benchmark. No
code-switching benchmark. No timestamp or alignment data of any kind. Outside Taigi its
behaviour is simply undocumented — even though it is a sibling fine-tune of the same Whisper
base as ASR-25. Is it "ASR-25 plus Taigi", or did Taigi cost it something? Nobody had
published an answer. (It never *claimed* anything outside Taigi, so what follows is filling
a gap, not disputing a claim.)

That gap is what this repo was pointed at. Three questions official benchmarks could not
answer:

1. Does Breeze-ASR-25's advantage carry over to **my domain vocabulary**? (ASCEND and
   CommonVoice are everyday speech, not lectures full of `nucleus pulposus` and
   `spondylolisthesis`.)
2. Are the **timestamps** usable for aligning a transcript to slides? (Neither card says.)
3. **What does the Taigi model do outside Taigi?** (Undocumented, so: measure it.)

All three mattered, and the last two produced findings that are in no model card.

## Ruler #1 — term quality (`eval_asr.py`)

| model / variant | capture (real word-types) | garbage | precision | GPU min / audio hr |
|---|---|---|---|---|
| large-v3 / base (old default) | 435 | 51 | 89.2% | 3.4 |
| breeze25 / base | 587 | 29 | 94.5% | 3.4 |
| **breeze25 / novad_nocond (adopted)** | **649** | 37 | 93.7% | **3.0** |
| breeze25 / novad_b10 | 604 | **21** | **96.4%** | 5.1 |
| breeze26 / novad_nocond (Taigi model, for reference) | 182 | 8 | 81.6% | 3.0 |

**+49% real medical terms over the old default, and faster.** The official advantage does
extend to domain vocabulary. `beam10` buys precision at 1.7x the time and loses recall —
not worth it.

The last row is the Taigi model. On Mandarin/English medical lectures it captures **182 real
terms vs breeze25's 649**. But ==**that number does not mean what it looks like**==, and
reading it literally was a mistake — see below.

### What 182 actually measures — a ruler blind spot, not just a model failure

Breeze-ASR-26 is **designed to emit Han characters** ("outputs Mandarin Chinese characters
rather than native Taigi orthography"). It does that to English too: it **transliterates**
medical terms into Chinese. Same audio, same moment:

| what the speaker said | breeze25 | **breeze26** | large-v3 |
|---|---|---|---|
| interlamina | `interlamina` | **印特拉蜜拉** | 英特拉米拉 |
| facet | `phase` (misheard) | **防震 / 法西** | 發射 |

Volume tells the story (same 15 clips):

| | total chars | Han chars | English tokens |
|---|---|---|---|
| breeze25 | 31,537 | 18,514 | **1,293** |
| **breeze26** | 27,579 | **19,617** | **313** |
| large-v3 | 28,593 | 18,038 | 985 |

**Its output did not collapse — it has the MOST Han characters of the three. Only the English
collapsed.** It is not failing to speak; it is speaking in Han characters. (More Han chars is
not "better Chinese" either — 印特拉蜜拉 is itself 5 Han characters.)

So 182 conflates two different things: terms it **missed**, and terms it **heard but
transliterated**. An English lexicon can only see the second kind of failure. ==**It cannot
tell you whether the model understood.**==

**Does the conclusion change? No — but the reason does.** For this use case it is still a
failure: a note needs `interlamina`, not 印特拉蜜拉 (you cannot search it, cite it, or match
it to a slide). But the honest statement is **"it renders English terms as Han characters,
which is not the output form I need"** — *not* "it can't hear English terms." Those are very
different verdicts, and the first draft of this file got it wrong.

==**Generalise this before you reuse the ruler:** an English-only lexicon systematically
underrates any model that prefers Han output. Decide which question you are asking — "did it
understand?" or "did it write it the way I need?" This repo measures the second.==

### Settings mattered almost as much as the model

- **VAD off.** The voice-activity filter was silently eating quiet speech at segment edges
  (pauses, breaths, page turns). Turning it off is nearly free: more real terms, *fewer*
  invented ones, and it does **not** reintroduce silence hallucination or repetition loops
  (0 of each across 2,236 lines).
- **`condition_on_previous_text` off.** Feeding the previous segment back as context
  propagates a mishearing forward; at worst the decode locks into a repeating loop.

### Negative results (reproduce them yourself with the bundled variants)

| setup | capture | garbage | precision |
|---|---|---|---|
| **breeze25 (no prompt)** | **587** | **29** | **94.5%** |
| breeze25 + hotwords | 580 | 36 | 91.6% |
| large-v3 (no prompt) | 435 | **51** | **89.2%** |
| large-v3 + hotwords | 446 | 56 | 88.2% |

**Vocabulary injection buys you nothing, and costs precision.** Start with what it failed to
do: **capture barely moves** (587→580, 435→446). The entire selling point — that naming your
domain terms helps the model catch them — **does not happen**. Meanwhile garbage rises for
both models (29→36, 51→56) and precision drops for both.

The mechanism is worth more than the scores: **a prompt is a pull, not a dictionary.** It
drags what the model heard toward the terms you supplied, and when the pull misses it invents
new near-miss words. The added garbage is exactly that: breeze25 starts emitting `sacroilar`
and `buteroli`, large-v3 emits `paravertibone` — ==none of which appear in the un-prompted
runs==. And the two terms I most wanted rescued (`nucleus pulposus`, `prolotherapy`) stayed
wrong even when spelled out verbatim in the prompt.

**Two-model ensembling LOST**: union of large-v3 + breeze25 captured *fewer* real terms
(571 vs 587) with **5x the garbage** (147 vs 29) at 2x the GPU time. A union inherits the
weaker model's hallucinations. Deleted.

**English is a tie**: 1535 vs 1537 word-types (breeze25 vs large-v3), precision 98.6% vs
97.8%, and breeze25 hallucinated zero Chinese characters into English audio. So one model
covers everything — no language routing needed at the term level.

## Ruler #2 — segment granularity (`eval_segments.py`)

This is the gate most people skip, and it is the one that produced the novel finding.

Breeze-ASR-25's model card advertises *"Enhanced time alignment, suitable for automatic
captioning."* **Breeze-ASR-26's model card does not mention timestamps, alignment or
captioning at all.** Measured, that silence turns out to be meaningful:

| model (default decoding) | segs/min | median segment length | slide alignment |
|---|---|---|---|
| large-v3 | 24.4 | ~2 s | OK |
| breeze25 | 18.2 | ~2 s | OK |
| **breeze26** | **1.8 – 2.2** | **30.0 s** | **FAIL** |

A **flat 30.0-second median is the Whisper decode window.** Breeze-ASR-26 is not
segmenting at all — fine-tuning on synthetic Taigi degraded its timestamp-token
prediction, so it emits one block per window. On one 10-minute clip (a single example,
not the corpus average): breeze25 produced 253 segments, breeze26 produced 20.

### The fix (n=4 clips)

Whisper can produce timings a second way: **word-level timestamps via cross-attention
alignment**, which never touches the timestamp tokens.

| breeze26 | segs/min | passes gate (>=10)? |
|---|---|---|
| default decoding | 1.8 – 2.2 | no (0 of 4 clips) |
| **`novad_nocond_wts` + re-segmentation** | **10.0 – 10.7** | 3 of 4 clips |

Word timings come back healthy: monotonic, ~100% audio coverage, 1-4% zero-length words.
Cost: **1.29x decode time**.

> **If you use Breeze-ASR-26 for anything timestamp-dependent — Taigi subtitles, transcript
> alignment, clip location — pass `word_timestamps=True`. With default decoding its
> segmentation is unusable.** This is not documented anywhere upstream.

**"breeze26 cannot do timestamps" would have been a wrong conclusion**, and it was ours for
two days. The default decode config was the defect, not the model.

## Challenger: OpenASR (Qwen3-ASR-1.7B, Fun-ASR-Nano) — stopped early (2026-12-14)

[OpenASR](https://github.com/QuintinShaw/openasr) is a local ggml runtime with an
OpenAI-compatible `/v1/audio/transcriptions` server. It has no Breeze model, so the question
was whether `qwen3-asr-1.7b:q8` or `funasr-nano:q8` could replace `breeze25 / novad_nocond`.
The trial had a pre-agreed stop rule: **stop if only CPU is available and speed is worse than
10 min per audio hour.** It fired, so the full 15-clip matrix was **not** run.

**Why CPU only.** On Windows the GPU backends ship as separate signed packs. In the signed
catalog both the CUDA (`sm_86`) and the Vulkan pack are marked `published-inert`, and the
official install command refuses to activate them (`qualification_required`). The v0.2.1
Windows host found no compatible GPU pack at all. The default v0.2.1 `windows-x86_64.zip`
also failed its own DLL integrity check, so the `-neutral` zip had to be used. Treat this as a
statement about these releases (v0.2.0 / v0.2.1) on the day of testing, not about the models.

**One clip (C1a, 8 min, case discussion), CPU, n=1 — direction only, not a benchmark:**

| model | CPU min / audio hr | segs/min | median gap | capture / garbage | English tokens | Han chars | simplified chars converted by `s2twp` |
|---|---|---|---|---|---|---|---|
| **breeze25 / novad_nocond** (GPU, for reference) | 3.0 (GPU) | 16.7 | 2 s | 11 / 3 | 35 | 854 | 0 (already Traditional) |
| qwen3-asr-1.7b:q8 | **82** | **2.0** | **30 s** | 4 / 0 | 29 | 1166 | 28.6% |
| funasr-nano:q8 | **12** | **2.3** | **28 s** | 2 / 2 | 16 | 992 | 27.9% |

What the clip shows, beyond the speed:

- **Both emit ~30-second blocks** — the same failure pattern as breeze26 with default decoding.
  They would need OpenASR's forced-aligner pass (`--word-timestamps=aligned`, extra cost) to
  pass the granularity gate. Not tested, because the speed gate had already failed.
- **Transliteration again.** Where breeze25 writes `interlamina`, both write Han characters
  (Qwen 英特拉米拉, Fun-ASR 因特拉米亞). Qwen kept `facet` and `joint capsule`; Fun-ASR wrote
  `facet` as 法線 and `joint capsule` as `JOIN CAPTURE`.
- **Output is Simplified Chinese**; about 28% of Han characters change under OpenCC `s2twp`.
- **The API works.** The OpenAI Python SDK against `openasr serve` (loopback, CPU) returned
  `verbose_json` with `segments` and `words` for a 20-second clip in 5.2 s.

Verdict for this corpus: **keep breeze25.** On this hardware and these releases neither model
can be a GPU replacement. Fun-ASR-Nano behind the OpenAI-compatible endpoint is the only
plausible role (a CPU fallback), and even that is 12 min per audio hour (still over the 10-minute line) with 30-second blocks.
Worth re-running if a later release activates the Windows CUDA pack.

## Challenger: Cohere Transcribe 2.0 (2B and Nano) — 15 clips, plus a FLEURS CER (2026-12-16)

Question: can `cohere-transcribe-2.0` (2B) or `cohere-transcribe-2.0-nano` (450M) replace
`breeze25 / novad_nocond` on the 15 code-switched medical clips? Both were run on the same RTX
3070 Ti, bf16, `language="zh"`, greedy decoding, `trust_remote_code` off, one model per process.
They have two output modes (`verbatim`, the default, and `clean`); both were run, `verbatim`
is the headline. Scored with **this repo's own scripts**: breeze25 re-scored first as a ruler
check and reproduced 649 / 37 / 93.7% / 23, exactly the table above.

Cohere's raw output is Simplified Chinese (about 28% of its Han characters change under OpenCC
`s2twp`), so the CJK column below is computed after converting to Traditional; the English
columns are unaffected.

### Result in one paragraph

On term quality **breeze25 stays**: 649 real word-types vs 550 (2B) and 494 (Nano). 2B's
precision matches Breeze (93.9% vs 93.7%); Nano's does not (82.7%). On a *different* test —
100 sentences of read news, scored by CER against a human reference — **2B is clearly the
best of the three** (6.14% vs Breeze 8.80%). The two tests measure different things; see the
last subsection before quoting either one.

### 1. The 15 clips (same ruler; Cohere = `verbatim`, re-cut by token timestamps, Traditional)

| model | group | capture | garbage | precision | CJK✓ (of 23) | segs/min | median gap |
|---|---|---:|---:|---:|---:|---:|---:|
| **breeze25 / novad_nocond** | all 15 | **649** | 37 | **93.7%** | 23 | 19.4 | 2 s |
| | case discussions (9) | 225 | 15 | 92.8% | 13 | 19.3 | 2 s |
| | lectures (6) | 424 | 22 | 95.2% | 10 | 19.6 | 3 s |
| **Cohere 2B** | all 15 | **550** | 32 | **93.9%** | 21 | 17.0 | 3 s |
| | case discussions (9) | 165 | 7 | 93.7% | 13 | 17.7 | 2 s |
| | lectures (6) | 385 | 25 | 94.3% | 8 | 15.9 | 3 s |
| **Cohere Nano** | all 15 | **494** | 111 | **82.7%** | 16 | 17.1 | 3 s |
| | case discussions (9) | 138 | 33 | 83.0% | 11 | 17.8 | 2 s |
| | lectures (6) | 356 | 78 | 82.2% | 5 | 16.1 | 3 s |

`clean` mode changes almost nothing (2B 550 / 33 / 92.3%; Nano 511 / 109 / 82.8%). Without the
re-cut the models' own ≤35 s blocks give 1.9 segs/min and a 32 s median gap (see 4 below).

Per clip, capture (breeze25 / 2B / Nano). `C` = case discussions, `L` = lectures:

| clip | B / 2B / N | clip | B / 2B / N | clip | B / 2B / N |
|---|---|---|---|---|---|
| C1a | 11 / 5 / 11 | C4a | 80 / 67 / 43 | L1b | 52 / 64 / 57 |
| C1b | 22 / 18 / 8 | C4b | 25 / 15 / 16 | L1c | 72 / 71 / 71 |
| C2a | 14 / 7 / 12 | C5a | 8 / 4 / 4 | L2a | 79 / 72 / 67 |
| C2b | 2 / 1 / 1 | L1a | 57 / 58 / 48 | L2b | 53 / 44 / 46 |
| C3a | 33 / 24 / 20 | | | L2c | 111 / 76 / 67 |
| C3b | 30 / 24 / 23 | | | | |

2B beats Breeze on two lecture clips (L1a, L1b) and loses everywhere else; the gap is largest
on case discussions (165 vs 225, −27%).

English-word tokens (≥2 letters): breeze25 1,472, 2B 1,351 (−8%), Nano 1,160 (−21%); on the
9 case discussions 631 / 537 (−15%) / 388 (−38%). So the capture gap is mostly "writes fewer
English words", not "writes them in Han characters" (next section).

### 2. Transliteration spot check (the ruler cannot see this)

The ruler credits only English-spelled words, so a model that writes `edx` as 依列 scores 0.
To see how much of the 2B gap is that, I took every word Breeze wrote correctly and 2B did not
(259 word-types over the 15 clips) and drew 40 at random (fixed seed); and the same in the other
direction (160 → 40). I read each next to what the other model wrote in the same time window
and classified it by hand. **I did not play the audio back for each one**; "who was right" below
is my reading of context and domain knowledge, not ground truth.

| category | Breeze had it, 2B did not (40) | 2B had it, Breeze did not (40) |
|---|---:|---:|
| transliterated into Han characters | **3** (e.g. `linear` → 塞邊臉) | **1** (`allah` → 阿拉, on Breeze's side) |
| heard as a different English word or misspelt | 29 | 30 |
| dropped (nothing written in that window) | 3 | 0 |
| spelling / word-form variant (`disk`/`disc`) | 5 | 9 |

Transliteration is 3 of 40 (7.5%): **not** the main cause. Most differences are both models
mishearing in different ways. In 8 of the 29 misheard cases I judged **Breeze** to be the wrong
one (e.g. `inflammatory` → `informally`, `joint capsule` → `joint capture`), but both are
legal English words, so the ruler gives Breeze full credit for them. **This is the main caveat
on every `capture` number in this file: a mishearing that lands on another real English word
still counts.** n = 40 per direction cannot resolve a 3-vs-1 difference.

One more practical difference, not quantified (seen on one clip): Cohere writes numbers as
Chinese numerals more often than Breeze (三四 vs `3,4`), which matters if downstream code
looks for tokens like `L3/L4`.

### 3. Silence

60 s of input, characters written:

| input | breeze25 | Cohere 2B | Cohere Nano |
|---|---:|---:|---:|
| digital zero | 0 | 0 | 0 |
| white noise, RMS 0.003 (≈ −50 dBFS) | 0 | 0 | 0 |
| real room silence (cut from a clip, RMS ≈ 0.0002) | 0 | 0 | 0 |

None of the three wrote anything on these three samples. That is three samples, not a
hallucination benchmark; I draw no conclusion about silence in general.

### 4. Timestamps: can they meet `eval_segments.py`'s gate (≥10 segs/min, median gap ≤8 s)?

| cut | segs/min | median gap | gate |
|---|---:|---:|---|
| native (the processor's own ≤35 s blocks, one line each) | 2B 1.9 / Nano 1.9 | 32 s | **fail** (same shape as Breeze-26 default) |
| re-cut from per-token timestamps | 2B 17.0 / Nano 17.1 | 3 s | **pass** (still below Breeze's 19.4) |

Re-cut rule: map each transcript character back to the token that produced it (`difflib`;
about 6–8% of characters, mostly digits, cannot be mapped and carry no time); break where two
timed characters are ≥ 0.5 s apart or after `。？！`; split any piece longer than 15 s at its
largest pause. The 0.5 s was not tuned: 0.3 / 0.8 / 1.2 s give 24.6 / 12.4 / 10.4 segs/min
for 2B, all passing. Re-cutting does not change capture or precision.

### 5. Speed and VRAM

| | breeze25 | Cohere 2B | Cohere Nano |
|---|---:|---:|---:|
| GPU min per audio hour, 8-min clips (generation + alignment) | 4.3 | **0.85** | **0.45** |
| nvidia-smi whole-card peak (idle desktop baseline 0.94 GB) | 5.2 GB (+4.3) | **7.3 GB (+6.3)** | 4.5 GB (+3.6) |
| torch peak allocated | n/a (CTranslate2) | 5.8 GB | 2.6 GB |
| Simplified-Chinese share of Han characters | 0.2% | 28.5% | 28.0% |

- **Breeze's 4.3 is two clips only** (C1a and L2b, first one includes warm-up), measured the
  same day on the same machine; the 3.0 in the first table is the repo's earlier figure and
  differs because of the 2-clip sample and the warm-up. Treat 4.3 as an order of magnitude. Cohere's figures are the 15-clip run without the nvidia-smi poller.
- **2B's 7.3 GB was measured with the desktop using 0.94 GB.** With the ~2.5 GB the desktop
  normally takes here it would reach about 8.8 GB, over the card's 8 GB: that is arithmetic,
  **not a measurement**. Each 8-minute clip went in as ~15 chunks in one batch; smaller
  batches or Nano would be needed for day-to-day use.
- Speed depends heavily on how it is called: the 100 short FLEURS sentences below went in one
  per call (no batching), and there 2B was the *slowest* of the three (110 s vs Breeze 68 s).
  The "Cohere is 5–10× faster" figure is for long, batched clips only.

### 6. FLEURS: a CER on public read speech — and why it disagrees with section 1

The tests above need no human reference. A **character error rate (CER)** does, and my 15
medical clips have none: nobody has proof-read them, and using a model's own output as the
"correct answer" would only measure agreement. So **no CER can be computed on my corpus.**
What I *can* do is compute one on a public set with human references, with the same scorer
(`eval_cer.py`, unit-tested), to see how these models behave on ordinary Mandarin.

**Setup.** `google/fleurs`, config `cmn_hans_cn`, `test` split, the first 100 clips in the
order the Hugging Face loader yields them (file-name order). I checked this against a peer's
published figures for the same subset: 100 sentences, **1,104.84 s** of audio, **3,500**
reference characters. Those match exactly; the TSV's own row order does *not* (1,117.64 s,
3,803 characters), so I used file-name order. Language `zh`, greedy decoding, a warm-up clip
(not in the 100) excluded from timing. The data was downloaded from the dataset repository
and is not stored in this repo.

**Scoring** (`eval_cer.py`): hypothesis and reference are both converted Traditional →
Simplified with OpenCC `t2s`, lower-cased, and stripped of everything that is not a letter or
digit; CER = total character errors ÷ total reference characters (3,500), errors from
`jiwer`'s character alignment.

| system (CUDA, RTX 3070 Ti) | overall CER | errors / ref chars | per-sentence mean / median | sentences with 0 errors | 100 sentences, wall time |
|---|---:|---:|---:|---:|---:|
| breeze25 (faster-whisper fp16, greedy) | 8.80% | 308 / 3,500 | 7.48% / 3.64% | 40 | 67.5 s |
| breeze25, beam 5 (this repo's adopted decoding) | 7.94% | 278 / 3,500 | 6.78% / 3.23% | 41 | 77.4 s |
| **Cohere 2B** (bf16, `verbatim`) | **6.14%** | **215 / 3,500** | **4.85% / 0.00%** | **53** | 110.4 s |
| Cohere Nano (bf16, `verbatim`) | 8.03% | 281 / 3,500 | 6.58% / 3.45% | 38 | 64.2 s |

- **Cross-check against the peer's run** (Apple-silicon MLX builds; same 100 sentences, same
  normalisation): they reported Breeze 8.69% (304/3,500) and 2B 6.23% (218/3,500). Mine are
  8.80% (308) and 6.14% (215): within 4 and 3 characters. A different backend (CUDA, not
  MLX) and different Breeze packaging, so I did not tune anything to land closer.
- Sentence by sentence (fewer errors wins), 2B vs breeze25 greedy: **2B better on 37, Breeze
  on 13, tied on 50.** Paired bootstrap over sentences (10,000 resamples), CER difference
  Breeze − 2B: +2.66 points, 95% CI [+1.18, +4.36]; against beam 5: +1.80, [+0.77, +2.85].
  Nano vs Breeze greedy: +0.77 points, CI [−0.67, +2.48], i.e. not distinguishable.
- Decoding matters about as much as some of the differences: Breeze greedy → beam 5 is a
  0.86-point move (CI [−0.36, +2.44]). Don't read the third decimal.
- **English inside the sentences.** Only 15 of the 100 reference sentences contain Latin
  letters (732 of the 3,500 characters). On those, CER is about 20–23% for *every* system
  (Breeze 20.5%, 2B 20.8%, Nano 23.1%); on the other 85 sentences it is Breeze 5.7%, 2B 2.3%,
  Nano 4.0%. So 2B's FLEURS lead is on plain Mandarin, not on English.

**Why the two tests can point opposite ways.** FLEURS is read news: almost all Mandarin,
scored per character against a Simplified human reference, so a model that is simply more
accurate on Mandarin wins, and an English name written as Han characters costs little.
My corpus is spoken Mandarin with dense English medical terms, scored on whether the English
term was *written in English*. 2B writes fewer English words, so it loses there. Neither test
is wrong; they ask different questions. **For my use (notes that need `interlamina`, not
印特拉蜜拉), term quality decides, so breeze25 stays.** For someone who mainly transcribes
ordinary Mandarin and does not mind a Simplified→Traditional step, 2B's FLEURS result is
relevant and mine is not.

### Verdict and limits of this section

- **Keep breeze25.** Cohere 2B is a plausible fast, clean, quiet-on-silence backup if the
  output is converted to Traditional; Nano's precision (82.7%) rules it out here.
- The 15 clips come from one batch and one group of speakers; there is no second validation set.
- `capture` counts real **word-types**, including ordinary English words; **mishearing one
  legal English word as another legal English word is still scored as a hit** (section 2).
- The transliteration check is n = 40 per direction, by hand, **without replaying the audio**
  for each word.
- **Breeze's GPU speed was measured on only 2 clips**; 2B's VRAM peak was measured with a
  near-empty desktop (section 5).
- FLEURS is 100 sentences from one public set of read news. The normalisation is my own
  (the peer's, reproduced), so the values are not comparable to figures vendors publish for
  FLEURS. Only about 15% of the sentences contain English. Decoding setting alone moves
  Breeze by ~0.9 points.
- Cohere's model card documents no prompt or hotwords interface; I did not test this further.
- Results are for these releases on one Windows/CUDA machine; an MLX or CPU build can behave
  differently.

## Limits of these results

- **No Taigi audio was tested.** Zero Taigi clips exist in this corpus. Breeze-ASR-26's
  published CER of 30.13% is MediaTek's number, not mine. I am neither endorsing nor
  disputing its actual Taigi quality.
- **The granularity finding is measured on Mandarin audio, not Taigi.** The timestamp-token
  degradation lives in the weights, so it very likely reproduces on Taigi — but that is an
  inference, not a measurement.
- **`capture` counts real word-types, not curated terminology.** It is a hallucination
  detector plus a coverage proxy. See the README's honesty section.
- **My ruler is not your ruler.** If you care about latency, punctuation, diarisation or
  emotion, you need a different one.

## The discipline these numbers depend on

My first round was **n=1** and produced three confident conclusions that were *all* later
overturned:

| n=1 conclusion | what it actually was |
|---|---|
| "Breeze is 2x slower" | **instrument error** — two models loaded in one process, fighting over 8 GB of VRAM. Separated, they are the same speed. |
| "Breeze wins English terms 9:1" | **confirmation bias** — an LLM picked the examples. Programmatic counting over the full set: 2-3:1. |
| "The Taigi model can't do Mandarin" | **argument from absence** — inferred from the model card not listing a Mandarin score. Measured, it ties on one clip (and loses on lectures). |

Hence the three rules baked into this repo: **n >= 3, one model per process, and scoring
done by a script rather than by a model.**

And one more, learned while producing the breeze26 row above: **a scoring script is an
instrument too, and it can lie.** Our internal runner derived the model's label with
`'breeze25' if 'breeze' in path else 'large-v3'` — so breeze26's output was silently
labelled breeze25, collided with existing files, and was skipped. That single line is why
breeze26 had never been scored on the full corpus at all. The score you never see is more
dangerous than the score that is wrong.

MIT © 2026 [Po-Wei Chen](https://drpwchen.com)
