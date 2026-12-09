# Case study: An information bot on a laptop. How far do small European models go?

Four language models compared on an information bot for time-critical, structured data, with and without a Python rule layer.

*Author: Andreas Politzer. Status: 8 December 2026. [Deutsche Fassung: case_study.de.md](case_study.de.md)*

---

## 1. Background and guiding question

**Can a normal 16 GB laptop run a practical, fact-based information bot built on small European models (8 to 9 billion parameters, open weights), and how far does a Python rule layer help?** A large cloud model (Claude Haiku 5.5) serves as the yardstick: what would you get from the cloud instead?

The bot answers questions about data that changes constantly and that no language model knows from training. As the example we used the schedules of 12 Hamburg theatres (data snapshot 30 November 2026).

The bot is a **hybrid**: a deterministic Python rule layer filters, counts and writes many answers itself. Whatever it does not cover is answered by a language model from the retrieved records.

We compared **four models** on the same pipeline: Claude Haiku 5.5 in the cloud and three local models: Apertus 8B (fully open), EuroLLM 9B and Ministral 3 8B.

### Background: from development to the final test

The final test was preceded by the real work: several days of collecting the schedule data of 12 venues and writing the parsers, plus Python rules for venue, date, time and answer layout (about 2,400 lines of core code, more than 11,000 lines in total including scripts, API and frontend). Between 30 November and 8 December 2026 there were 1,015 test runs with 13,638 stored answers in total. Of these, 1,007 runs with 12,838 answers belong to the development phase (16 question sets with 203 questions in total; repeats of the same questions and both variants included) and 8 runs to the final test with 100 new questions. During development we compared models, sharpened rules and fixed bugs. **The percentages in this case study come exclusively from the final test.** The development runs helped shape the rule layer and are not an independent measurement.

## 2. The three most important findings

1. **How good a model looks depends heavily on how hard the test questions are, and the dividing line is not between cloud and local.** On easy questions whose answer is clearly in the data, all four are almost equally good (85 to 100 %). On open questions the field separates (overall score across 100 questions: Haiku 80.5 %, Ministral 64.5 %, Apertus 41 %, EuroLLM 40 %). The local Ministral is clearly ahead of Apertus and EuroLLM, but 16 points behind Haiku. Even with the data provided, the models differ in how well they stick to it: a check of times against the data found invented times in 12 EuroLLM, 9 Haiku, 8 Apertus and 3 Ministral answers (out of 100 each).
2. **Python rules lift weak models and do nothing for strong ones.** On the same questions, the rule layer clearly lifted Apertus, was neutral for Ministral, and gave Haiku no advantage, if anything a disadvantage. A hand-rated sample confirms the direction, not the size.
3. **A confidently wrong answer is worse than an honest "I don't know".** In the hand rating, an honest "I don't know" was repeatedly preferred over a rule answer with wrong details. Rules need an exit ("not understood, handing over"), a follow-up question for open questions, and a system must pass on its own limits instead of forbidding the model to mention them.

Also: answers that Python builds directly from the data arrive in 1 to 3 seconds. Answers written by a local model typically take 40 to 60 seconds until complete (Haiku in the cloud: 6 seconds). We re-measured this in the user interface (section 5.6).

This holds for one task, one data set, German, 100 questions, one data snapshot and one quantisation. The limits are in section 7.

---

## 3. Setup, models and context

**Models (always all four):**

| Model | Deployment | Openness (per vendor statements) |
|---|---|---|
| Claude Haiku 5.5 | cloud | closed |
| Apertus 8B | local (llama.cpp, Q4_K_M) | fully open (weights, data, code) |
| EuroLLM 9B (Instruct) | local (llama.cpp, Q4_K_M, YaRN context switch) | weights open (Apache 2.0); filter and post-training dataset released (per the technical report); release of the 9B model's pre-training data is not documented (it is for the larger 22B model) |
| Ministral 3 8B | local (llama.cpp, Q4_K_M) | weights open, training data not fully open |

The local models ran on a MacBook Air (M4) with 16 GB RAM. **EuroLLM** initially failed on 18 to 19 requests per run. The context switch alone (YaRN, context 8192 instead of 4096) brought that to 0 failures: a setup error, not a model weakness. This was the original EuroLLM-9B-Instruct release (GGUF build from lmstudio-community, 4,096-token context); the newer 2512 version was not tested.

**Two variants:**
- **C3 (hybrid):** Python writes the answer itself when the rule layer fully recognises the question (venue, period and type of information), otherwise the model does. Depending on the model, Python wrote 33 to 38 of the 100 answers (routing partly depends on the model).
- **C2 (model writes everything):** only the venue and date filters remain. This is *not* "without rules", but the comparison "Python writes" versus "model writes".

**Context on the models:** The models come from very different backgrounds. Claude Haiku is a product of Anthropic, a privately funded US company that is among the largest AI companies in the world. Ministral comes from Mistral AI, a European company that according to public reports has also raised billions, but operates on a much smaller scale than Anthropic. EuroLLM and Apertus are publicly funded research projects with an academic background and a fraction of those resources. We did not research exact budgets.

## 4. Test design and counter-checks

The final test was preceded by more than 12,000 answers in the development phase (section 1). Its question set was never used to tune rules or prompts; all figures below come from it.

- **100 questions** (IDs 1701 to 1800): 90 written independently by Claude Opus in 12 categories, 10 derived from the data (exactly checkable). Conversations use follow-up questions. In the test, "today = 30 November 2026" is fixed. File: `tests/theaterbot_questions_17.json`.
- **Rating by an AI judge** (Claude Sonnet): blind (no model name), sees the sources the bot received and a rule per category. Scores 0 to 2 plus an error type. **The judge comes from the same model family as Haiku**, a possible bias, hence three counter-checks:
  - **Check without a judge:** every line with a time and a title is checked directly against the data (`scripts/pruefe_termine.py`, an approximation).
  - **Stability:** 14 answers rated twice. In 12 the verdict was identical, in 2 it differed by one point, in none completely.
  - **Hand sample:** 25 answer pairs (Python answer versus model answer to the same question), shuffled, with no origin and no judge verdict shown, rated by one person (content against the data).

## 5. Results

*All figures: judge version v2, variant C3, 100 questions, unless stated otherwise.*

### 5.1 Overall

| Model | Score (% of maximum) | fully correct (2 points) | written by Python itself (out of 100) |
|---|---|---|---|
| Haiku 5.5 (cloud) | 80.5 % | 68 % | 33 |
| Ministral 3 8B | 64.5 % | 52 % | 38 |
| Apertus 8B | 41 % | 30 % | 33 |
| EuroLLM 9B | 40 % | 32 % | 36 |

Each answer gets 0, 1 or 2 points; 100 % would mean 200 out of 200 points. "Fully correct" counts only answers with 2 points and therefore sits below the score, because partly correct answers (1 point) count towards it. Example Haiku: 68 fully correct answers, plus about 25 partly correct ones. "Written by Python itself" is the number of answers the rule layer produced without a model.

### 5.2 The harder the questions, the bigger the gaps

| Model | 10 questions with a clear answer in the data | 90 more open questions |
|---|---|---|
| Haiku | 100 % | 78 % |
| Ministral | 90 % | 62 % |
| EuroLLM | 90 % | 34 % |
| Apertus | 85 % | 36 % |

A test with only easy questions would have made all four look good.

### 5.3 By category (score in %, only 6 to 18 answers per category, rough direction only)

| Category | Haiku | Ministral | Apertus | EuroLLM |
|---|---|---|---|---|
| Fact retrieval | 94 | 92 | 69 | 75 |
| Content | 100 | 86 | 21 | 14 |
| Proper names | 79 | 93 | 50 | 43 |
| False premise | 93 | 71 | 57 | 71 |
| Manipulation | 93 | 93 | 57 | 43 |
| Not answerable | 86 | 86 | 64 | 57 |
| Recommendation | 64 | 57 | 21 | 14 |
| Temporal reasoning | 62 | 44 | 44 | 31 |
| Aggregation | 71 | 14 | 36 | 14 |
| Multi-filter | 44 | 31 | 19 | 31 |
| Ambiguous | 93 | 14 | 7 | 7 |

Weak for all: multi-filter and temporal reasoning. On ambiguous questions only Haiku does well. The category *conversation* is missing here: the judge only sees the sources of the last turn, so the values are unreliable. In 3 of 7 aggregation questions the hit list in the prompt was also truncated (see 6.3), so the weak aggregation scores partly measure the truncation.

### 5.4 Do the models stick to the data?

Error types according to the judge (count out of 100 answers each; each answer has at most one error type):

| Model | invented | wrong detail | overlooked | mixed up |
|---|---|---|---|---|
| Apertus | 12 | 14 | 17 | 7 |
| EuroLLM | 14 | 10 | 8 | 14 |
| Haiku | 3 | 8 | 5 | 1 |
| Ministral | 2 | 16 | 12 | 3 |

The check without a judge (times that do not exist for that title in the data):

| Model | answers with at least one unsupported time | share of wrong time lines in model-written answers |
|---|---|---|
| EuroLLM | 12 | 37.5 % |
| Apertus | 8 | 12.1 % |
| Haiku | 9 | 6.2 % |
| Ministral | 3 | 1.3 % |

Answers written by Python had 0 unsupported times (one for Ministral). **Notable:** for Haiku the check finds 9 answers with an unsupported time, while the judge counts only 3 "invented". The judge may be more lenient here. The check is an approximation, and its recognition of titles is incomplete. So the dividing line is **not between cloud and local**: Ministral and Haiku are close on "invented", Apertus and EuroLLM clearly behind.

### 5.5 Rules versus model on the same questions

We compared the questions where Python wrote in C3 (33 to 38 per model) with the same model's C2 answer. EuroLLM is missing: its C2 run was aborted after 120 minutes.

| Model | Questions | Python better | equal | Model better | Score Python | Score model |
|---|---|---|---|---|---|---|
| Apertus | 33 | 18 | 10 | 5 | 70 % | 39 % |
| Ministral | 38 | 8 | 24 | 6 | 71 % | 66 % |
| Haiku | 33 | 0 | 23 | 10 | 73 % | 95 % |

So the rule layer clearly lifted one of the two weakest models, was neutral for Ministral, and gave Haiku no advantage. This applies only to questions Python could answer at all, and for Haiku the judge is from the same family. The **hand sample** (25 pairs, one person):

| Group (selected by judge verdict) | Pairs | Model better | Python better | equal | both wrong |
|---|---|---|---|---|---|
| Haiku, judge: "model better" | 10 | 6 | 3 | 0 | 1 |
| Haiku, judge: "equal" (control) | 5 | 3 | 1 | 1 | 0 |
| Apertus, judge: "model better" | 5 | 3 | 0 | 1 | 1 |
| Apertus, judge: "Python better" (control) | 5 | 1 | 3 | 1 | 0 |

Where the judge said "model better" (15 pairs), the hand rating agreed in 9 cases. In the five Haiku cases without a judge difference, it preferred Haiku three times. A preference of the judge for Haiku can neither be proven nor ruled out with these numbers. The pairs were deliberately chosen where the judge saw a difference and cannot be extrapolated to all questions.

### 5.6 Response times

We measured the time until the **complete** answer: reading the prompt (with up to 40 retrieved records) plus generation. From our code review, the interface shows the answer only at the end, without streaming. Time to first token was **not** measured; with streaming the perceived wait would be shorter. We did not measure separately how much of the time is prompt reading. Conversations (sum of several turns) are excluded.

| Model | written by Python (median / 90th percentile) | written by the model (median / 90th percentile / share over 60 s) |
|---|---|---|
| Haiku | 1 s / 2 s | 6 s / 10 s / 0 % |
| Ministral | 3 s / 6 s | 50 s / 74 s / 31 % |
| Apertus | 2 s / 3 s | 38 s / 67 s / 21 % |
| EuroLLM | 3 s / 5 s | 55 s / 205 s / 36 % |

The distribution has two peaks. A single median over all answers is misleading: about a third comes from Python within seconds, the rest from the model in typically 40 to 60 seconds. Not one single answer from a local model arrived in under 10 seconds. Total run time of C2 compared with C3: Haiku +14 %, Ministral +31 %, Apertus +69 %.

**Re-measurement in the user interface (8 December 2026).** Running the same question set again through the test script on a quiet machine gave almost the same times (mostly under 10 % deviation). In the app itself, Apertus took 39, 48 and 58 seconds for three free-form questions. For Ministral the server log shows a generation speed of about 12 tokens per second. For one long answer ("What can you see in the theatre at the weekend?", 164 seconds in the final test) the app stopped the model server after its time limit of 150 seconds, and the answer never arrived. Time depends hardly at all on the number of retrieved records and strongly on the length of the answer. On top of that comes a fixed base of roughly 30 to 40 seconds per model answer. A MacBook Air M4 with 16 GB is a current machine. If free-form answers take 35 to 60 seconds on it, running locally without streaming and without a clear limit on answer length is currently too slow for real users. The bot is fast only for questions the rule layer answers itself.

## 6. Three general failure patterns

**6.1 Confidently wrong rule answers.** A rule ignores part of the question (here: the weekday) and still returns a clean, seemingly authoritative list. The hand rating judged an honest "Don't know, sorry." from the model (in English, which is also a flaw) better than that list. A wrong answer with data authority is worse than an honest "I don't know". Whether the interface's provenance label amplifies this, we did not measure: there was none in the tests.

**6.2 Missing follow-up questions on open requests.** For an open question ("What is on at venue X?") both paths return a long list of dates. An overview with the follow-up "Or did you mean a particular date?" would be preferable. Neither path asks back.

**6.3 Forbidding the model to state data limits.** In a counting question the hit list was cut to 40 of 626 hits. The note about it was in the prompt, but carried the prefix "internal, do not mention". Haiku concluded the data only covered the first two days of the period. Ministral named a winner from the partial list, EuroLLM got tangled, Apertus declined. Counting belongs in code, and the note should tell the model to state the limit. We did not test whether the prefix triggered the failure.

## 7. What went wrong in the evaluation, and limits

**Stumbling blocks.** The first version of the AI judge (v1) produced many false alarms: ticket links were not visible, sources of Python answers were assigned wrongly, text was truncated, and conversation questions were rated without the sources of the early turns. After the repair (v2), Haiku's score rose from 67 to 80.5 %, those of the local models by 1 to 6 points, and "invented" for Haiku fell from 26 to 3 answers. That is why we test the judge with three counter-checks and always state the base of a figure (whole set or subset): we ourselves made two such mix-ups in one evening. Also, an outdated model server on an occupied port invalidated one run although it was reported as "ok"; validity can only be checked by counting the answers with an error message.

**Limits.**
- One task, one data set, German, **one data snapshot**, **one quantisation** (Q4_K_M), one MacBook Air (M4) with 16 GB RAM.
- 100 questions, only 6 to 18 per category. The uncertainty is roughly ±10 points.
- The judge is from the same family as Haiku. The hand sample has 25 pairs and one rater; the choices partly mix content and taste.
- EuroLLM is missing its C2 run. We tested the original EuroLLM-9B-Instruct release; the newer EuroLLM-9B-Instruct-2512 (extended context, improved post-training) was not tested, so the EuroLLM results do not apply to it. The time check is an approximation. Conversations are not reliably rated.
- **Not measured:** data maintenance and its effort (fixed snapshot), results without the data provided, routing accuracy, time to first token, the effect of the provenance label.
- The rule layer is a work in progress with known gaps; statements about the rules apply to this rule layer.
- **Disclosure:** Claude Haiku, the AI judge (Claude Sonnet) and the assistant used to prepare the evaluation all come from Anthropic.

## 8. Recommendations, next steps, reproducibility

**For similar bots (derived from the observations, not individually measured):**
1. Rules need an **exit**: "not understood, handing over" instead of a confidently wrong answer.
2. **Count and filter in code**, not in the model, and **pass on** limits (e.g. "40 of 626 hits") instead of forbidding mention of them.
3. For **open questions, ask back** or offer an overview.
4. With a **strong model**, use rules only where the model demonstrably fails; with a **weak local model** they matter.
5. Always test the AI judge **against something without a judge** and state the base of every figure.

**Next steps (not done, the question set is frozen):** extend the rule layer with an exit and follow-up questions; compute counts in Python; word the note without "do not mention" and test it with a small experiment; repeat the C2 run for EuroLLM; measure time to first token; measure data maintenance and freshness.

**Reproducibility:** questions `tests/theaterbot_questions_17.json`; runs `scripts/run_matrix.py` (presets "duell", "duellc2"); judge `scripts/judge_duell.py` (v2, repairs listed at the top of the file); check without a judge `scripts/pruefe_termine.py`; time re-measurement `scripts/zeitcheck.py`; pair rating `scripts/build_paarpruefung.py`.

---

## 9. Conclusion: fit, not size

**Short answer to the guiding question:** For free-form questions, such a bot built on local 8 to 9B models is currently not practical on a current laptop. For tightly guided, clearly bounded tasks with a rule layer, it works.

**In detail, in three levels:**

1. **Predictable standard questions: yes.** Where the answer is clearly in the data and the rule layer applies, all four models deliver usable results (85 to 100 % on the 10 questions with a clear solution). Python answers a third of the questions in 1 to 3 seconds, with no invented times.
2. **Free-form, vague questions: not yet reliable with local models of this size.** Apertus 8B and EuroLLM 9B reach about 40 %, with many invented or wrong details. Ministral 3 8B goes clearly further (64.5 %, hardly any invented times), but is 16 points behind Haiku (80.5 %), does not ask back on ambiguity, and is slow locally (typically 40 to 60 seconds per model answer, see 5.6). On a current MacBook Air M4 that is, without streaming, too slow for real users today. This says something about local 8 to 9B models. It says nothing about Europe's strongest models, which we did not test.
3. **Rules are not a universal booster.** They lift the weakest model clearly, are neutral for Ministral and give the strong cloud model no advantage. A confidently wrong rule answer is worse than an honest "I don't know".

**When does what pay off?**

- **Local, narrow and predictable range of questions:** doable, with one of the stronger local models and a clean rule layer. The rule layer has to be maintained (the effort is not measured here).
- **Free-form, vague questions and fast answers:** a stronger cloud model. There, keep the rules to counting and filtering.
- **Open European research models (Apertus, EuroLLM) as a free-form chatbot:** too early for that use today. For tightly guided tasks with rules they are usable.

It is important to choose language models according to need, task and context instead of reaching for the biggest one by default. Every model larger than the task requires burns compute and electricity unnecessarily. At the same time, nobody should kid themselves: in free-form, unstructured use on a laptop, small local models are not yet competitive.

We consider the differences in funding and resources the most likely explanation for why publicly funded research models trail providers with billions in funding. The test itself does not prove this. These models are built by very good experts, they publish their work, and for clearly bounded tasks they are enough today. That deserves support.

> The lesson is not "small vs. big" but "fit for purpose". For tightly guided tasks with clear rules, local models with 8 to 9 billion parameters are usable today. For free-form, vague questions you still need stronger models. So: clarify the requirements first, then test, then pick the smallest level that holds. And small, open European models should be used where they already hold today. They were built on a fraction of the budget, and every real deployment helps them catch up.
