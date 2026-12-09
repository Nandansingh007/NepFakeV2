# How each field is built

This page explains, in plain words, how NepFakeV2 turns a fact-check article into one row of `data/nepfakev2.csv`. It covers both outlets, NepalFactCheck (NFC) and TechPana (TP). Every rule here is applied by code on every build. No person picks or edits a row, except through the hand-check files described at the end.

The raw article text (`raw/`) is never changed. Every field below is re-derived from it, so a rule change re-applies to every past article.

## The idea behind all the rules

Both outlets end a fact-check with the same kind of **summary box**:

| Box part | NFC writes | TechPana writes |
|---|---|---|
| the claim | `दावी : …` | a `दाबी` heading, then the claim |
| who spread it | `दावीकर्ता : …` | a `दाबीकर्ता` heading |
| the finding | `तथ्य : …` | a `तथ्य` heading, then `निष्कर्ष` (conclusion) |

So every field reads the box first and falls back to the article text only when there is no box. In short: **the claim and the claimant come from the box, the answer is kept out of the evidence, and each outlet's verdict is checked against the outlet's own second statement of it.**

NFC articles have the box from December 2020. Most earlier NFC articles have no box, so their claim comes from a fallback step (see `claim_source`).

---

## claim_text: the claim being checked

**Rule:** take the claim from the summary box. If there is no usable box claim, try the next step. The first step that gives a usable claim wins.

| Step | NFC | TechPana |
|---|---|---|
| 1 | Box `दावी : …` line (the last box in the article) | Box `दाबी` heading, read just before the last `तथ्य` heading |
| 2 | Headline asked as a question, "के … हो?", kept without "?" | The post's own text quoted in the article's "दाबी" section, next to a caption word ("क्याप्सनमा '…' लेखिएको छ"), 8 words or more |
| 3 | A quote of 5+ words in the first lead sentence that reports something viral (`lead_quote`) | same |
| 4 | That lead sentence itself, 20 to 400 characters (`lead`) | same |
| 5 | The first good sentence (among the first 4) under a "दाबी" / "के हो दाबी ?" heading (`claim_section`) | same |
| 6 | The headline with its verdict words removed (`headline`) | same |

**Step 1, the box claim, is refused when:**
- it contains a verdict word (मिथ्या, भ्रामक, अपुष्ट, झुटो, गलत, भ्रम … or English "false / misleading"), or
- it contains a word that states the finding (पुरानो, नक्कली, फेक, एडिट, एडिटेड, एआई-निर्मित, एआई सिर्जित), or
- it is under 15 characters, under 3 words, or only says "a video is going viral", or
- it is over 700 characters (then it is a long narrative section, not the box).

Negations such as छैन or होइन are **allowed in the box**, because the box quotes the person who made the claim: "नेपालमा मोबाइलको लोकेसन पत्ता लगाउने प्रविधि छैन" is the claim itself.

**Step 2 is stricter**, because it reads the outlet's own wording: a verdict word, a finding word **or a negation** (छैन, होइन, हैन) refuses it. TechPana's quote must also have a matching opening and closing mark, and it is refused when the sentence says the desk got it from someone it asked ("… ले टेकपानासँग भने").

**Steps 3 to 6** refuse only verdict words. They are the weakest steps.

**Hand-written claims** in `data_validation/claims_reference.csv` replace all of this.

## claim_source: where claim_text came from

| Value | Meaning |
|---|---|
| `claim_box` | the outlet's summary box (step 1) |
| `headline_question` | NFC "के … हो?" headline (step 2, NFC) |
| `claim_caption` | TechPana: the post's quoted text (step 2, TechPana) |
| `lead_quote`, `lead`, `claim_section` | steps 3 to 5 |
| `headline` | the cleaned headline, the weakest source (step 6). Flagged `claim_weak` |
| `hand_checked` | written by a person |

Report your results per `claim_source` when the claim matters.

## claimant: who spread the claim

**Rule:** read only the "who spread it" line of the box.

| NFC | TechPana |
|---|---|
| `दावीकर्ता : …` (also spelled `दाबीकर्ता`, `दावी कर्ता`, `दाविकर्ता`, `दावी गर्ने`) | the `दाबीकर्ता` heading, also with ":" or a hidden joiner, before or after the claim heading |

If the box has no such line, the field is **empty**, meaning "the outlet's box names nobody". It is never guessed from the article text. When NFC writes two `दावी :` headings in a row (the second by mistake for the claimant), the first is the claim and the claimant is empty.

The claimant can name private social-media users, as the outlet published them. It is not a model input.

## evidence_text: the investigation, without the answer

**Rule:** start from the article body and take out everything that states the answer.

1. **Where it starts.** NFC: after the second copy of the title (page menu, tag line, author and date come before it). TechPana: after the article's own date line.
2. **Where it ends.** NFC: at "प्रतिक्रिया दिनुहोस्". TechPana: at the "प्रतिक्रिया" line or the first sidebar heading. A sidebar heading counts only as a line of its own ("सम्बन्धित समाचार", "टिप्पणीहरू", "पछिल्लो अध्यावधिक: <date>" …). The same words inside a sentence do not cut the text.
3. **The box and the conclusion go out.** From the summary box to the end of the article, everything moves to `conclusion_text`. TechPana's box is found even when it is written `दाबी:`, when the claimant comes first, when there is no claimant line, or when there is no `निष्कर्ष` heading after `तथ्य`. A `तथ्यजाँच` / `तथ्य जाँच` heading line (with or without a colon) right above the box opens the box and goes with it; the same heading left alone at the end of the evidence, after the answer sentence that followed it was removed, goes too.
4. **Sentences that state the answer go out.** A sentence leaves the evidence when:
   - it contains a verdict word (मिथ्या, भ्रामक, अपुष्ट, झुटो, गलत, भ्रम, "… सूचना", or "सही/सत्य" in a sentence about the fact-check), or
   - the outlet reports its own result: "तर नेपालफ्याक्टचेकले गरेको तथ्य जाँचमा … पुष्टि भएको छ", "टेकपाना फ्याक्टचेक डेस्कको अनुसन्धानबाट … देखिएको छ", or
   - the outlet reports its result in another word order: the outlet's name (or "हाम्रो"), a word for checking (तथ्यजाँच, फ्याक्टचेक, अनुसन्धान, परीक्षण) and a result verb (पुष्टि, ठहर, निष्कर्ष, पाइएको/देखिएको/खुलेको छ) anywhere in one sentence: "तर [OUTLET] फ्याक्टचेकका क्रममा उक्त तस्विर एआईबाट तयार … पुष्टि भएको छ", or
   - it states the finding as a fact about the post: "उक्त भिडियो सात वर्ष पुरानो हो", "त्यो डिपफेक भिडियो हो", "उक्त भिडिओ पनि एआईले नै तयार पारेको हो" (the post or the claim as subject, a finding word such as पुरानो, नक्कली, डिपफेक, एडिट or एआई, and हो/हुन् at the end; a definition like "डिपफेक भनेको … हो" or a sentence about a tool, "… प्रयोग हुने प्रविधि हो", stays), or
   - it is one of the (at most two) sentences right after the outlet's result in the lead (that result sentence may also contain a verdict word) that state a result, before the first section heading: "भिडियो नेपालको नभई भारतको हो।", "वास्तविक फोटो पाँच वर्षअघि खिचेको पाइएको छ।". A result sentence ends in हो/हुन्/होइन, "पाइएको/देखिएको/खुलेको/रहेको/गरिएको छ", देखिन्छ or छैन. A step of the investigation ("हामीले … खोज्यौँ") or background ("… थियो") ends the block and stays.

   **Not removed, but flagged.** A sentence where the outlet reports its result in any other words stays in the evidence, and the separate check flags the row (`desk_result_open`). That means the outlet's name, "हाम्रो" or "हामीले गरेको", or an unmasked spelling of the outlet's name; the check named as where the result came from ("…तथ्यजाँचमा/बाट/ले/अनुसार", "…का क्रममा", "तथ्य-जाँच गर्दा"); and a result in any verb form (देखिन्छ, देखिएन, देखाएको छ, पत्ता लाग्यो, भेटियो, छैन, होइन …). Steps of the work (… गर्‍यौँ, … थाल्यो without a result), requests, reach counts ("… गर्दासम्म") and a source speaking (… बताए / भने) are not flagged. The same check flags a lead sentence after the outlet's result that has पुष्टि, ठहर or प्रमाणित with any ending, a finding word in any form (पुरानो/पुराना), and a tail of 5 words or fewer that starts with रहेको/भएको/गरेको … and has पुष्टि, ठहर or प्रमाणित (`orphan_result_tail`).

   The page puts bold or linked words on their own lines, so a verdict word can stand alone on a line. When a removed piece is 3 words or fewer, the unfinished line before it and the tail after it (3 words or fewer) go too. Otherwise a sentence with a hole where the verdict was would stay.
5. **Shortcuts are masked.** Links are removed (they are in `external_evidence_urls`), and the outlet's own name becomes `[OUTLET]` (टेकपाना, नेपाल फ्याक्टचेक, NFC's Nepali name नेपाल तथ्य जाँच in any spacing, and the Latin spellings).

**What is NOT removed:** the investigation itself, including words like "old", "AI", "edited" or "different context" when they describe what was checked. These words still tell a model a lot about the label, because each outlet's convention maps the type of manipulation to FALSE or MISLEADING. Report a keyword baseline next to any model.

## conclusion_text: the outlet's answer

**Rule:** everything taken out of the evidence in step 4, in page order, followed by the summary box and the `निष्कर्ष` section. The same definition applies to both outlets.

So evidence + conclusion together make the whole article. conclusion_text is empty only when the article states no answer anywhere. A published fact-check always states one, so an empty conclusion_text always goes to the hand check (`conclusion_empty`).

**conclusion_text states the verdict. It is never a model input.** Use it for annotation, audits or explanation generation.

## label_fine and verdict_label: the verdict

**Rule:** the verdict is the outlet's own published verdict, read from the article text. We do not judge claims ourselves.

| | NFC | TechPana |
|---|---|---|
| Where it is read | the rating tag on the line above the headline: मिथ्या सूचना, भ्रामक सूचना, सही सूचना, अपुष्ट सूचना | the last `निष्कर्ष` (conclusion) paragraph |
| How | the tag, one to one | (1) it names one verdict word → that one; (2) it names several → the sentence about the claim (दाबी) decides; if that names both मिथ्या and भ्रामक → MISLEADING; (3) none → the lead's finding sentence; (4) still none → the badge in the cover-image file name (`stored`) |
| Second reading (cross-check) | the box `तथ्य :` line(s), also headed `तथ्य/निष्कर्ष :` or `तथ्यजाँच :`, with the colon or the verdict on the next line ("आंशिक रूपमा सही", partly true, is not read as TRUE); and the lead "यो/उक्त दावी <verdict>", where "दावी गलत छ/हो/देखियो" counts as मिथ्या | the lead's finding sentence ("तर, … तथ्यजाँचमा यो दाबी झुटो पुष्टि भएको छ"), checked for every label read from the conclusion, `conclusion_mixed` included |

**Words:** मिथ्या, झुटो, असत्य → FALSE. भ्रामक, भ्रम → MISLEADING. सही, साँचो, सत्य → TRUE. अपुष्ट → UNVERIFIED. "सही होइन" (not true) and "… सत्य भए पनि" (although … is true) are not TRUE. गलत depends on the next word: "दाबी गलत हो" → FALSE, "गलत सन्दर्भ / अर्थ" → MISLEADING, "गलत सूचना" is not a verdict.

**The headline is never used.** TechPana's headline sometimes names a different verdict than its conclusion.

`verdict_label` (0 REAL, 1 FALSE_MISLEADING, 2 UNVERIFIED) is always derived from `label_fine`. It is never read from the page on its own.

**Where the FALSE / MISLEADING line falls is the outlet's call,** and it differs between the outlets and over the years. Treat `label_fine` as "what the outlet published".

## label_source: where the verdict was read

| Value | Meaning | In the benchmark? |
|---|---|---|
| `nfc_header` | NFC rating tag | yes |
| `conclusion` | TechPana conclusion names one verdict | yes |
| `conclusion_claim` | TechPana conclusion names several; the claim sentence names one | yes |
| `conclusion_mixed` | the claim sentence also names both मिथ्या and भ्रामक: MISLEADING by rule | yes (filter it out if you want single-verdict rows) |
| `summary` | TechPana lead finding sentence (no verdict in the conclusion) | yes |
| `nfc_conflict` | NFC tag, but NFC's own text names another verdict | **no**, until hand-checked |
| `tp_conflict` | TechPana conclusion (also a mixed one), but its lead names another verdict | **no**, until hand-checked |
| `stored` | no verdict found in the text (badge or old scraper value) | **no** |
| `hand_checked` | a person read the article (`data_validation/reference_labels.csv`) | yes |

In a conflict the label is kept as the primary reading (tag or conclusion). The row is only taken out of the benchmark.

---

## Rows that break a rule: needs_review

A row that breaks one of the rules above is **kept** in the dataset, gets `needs_review = True` with the reasons in `review_reasons`, is listed in `data/verify_by_hand.json`, and is **left out of the benchmark** until it is settled.

| `review_reasons` code | What it means | How it is settled |
|---|---|---|
| `label_conflict` | the outlet names two different verdicts | a hand label in `reference_labels.csv` |
| `label_stored` | no verdict read from the article text | a hand label in `reference_labels.csv` |
| `claim_weak` | claim_text is only the cleaned headline, or under 15 characters | a hand claim in `claims_reference.csv` |
| `contract_violation` | the evidence still contains a verdict word or phrase (also सही/सत्य in a sentence about the check), a box line, or (NFC) a `दावी :` line | read the row; a hand entry clears it |
| `evidence_short` | evidence under 300 characters | check the page and the rules; a hand entry clears it |
| `label_check` | the separate check reads the verdict differently from `label_fine` (tag, conclusion, second statement, an NFC closing sentence "… दावी <मिथ्या/भ्रामक/झुटो/असत्य/अपुष्ट>" before the box, or a TRUE label without a claim sentence) | a hand label in `reference_labels.csv` |
| `multi_claim` | the article checks several claims (numbered "दाबी २", or a numbered list in the box claim) and the row has one label | a hand label in `reference_labels.csv` for the claim in `claim_text` |
| `rule_check_failed` | a separate check found a field that breaks a rule on this page; `rules_broken` in `verify_by_hand.json` shows what it caught | read the row; a hand entry clears it |

**Hand entries clear flags.** A checked entry for the article in `data_validation/reference_labels.csv` or `data_validation/claims_reference.csv` (keyed by `source_url`, or by `example_id`) means a person has read the row: every review code on it is cleared, `needs_review` becomes false and the row can return to the benchmark. The checks still run; `decisions.jsonl` keeps `rules_broken` and records `hand_cleared` (which file, which codes).

**The separate check.** `pipeline/rule_checks.py` checks every finished row against this page with its own patterns, written from the text above. It never reuses the patterns of the code that applies the rules (a test fails if it does), so a sentence the cleaning code misses is not also missed by the check. It checks: no verdict word in the claim; a box claim that the rules would refuse; the claimant line glued into the claim; a claimant with no claimant line in the article; and in the evidence: page chrome, a box line, a verdict word, the outlet's own result, a finding stated as a fact, a link or the outlet's name.

A row is also left out of the benchmark, without `needs_review`, when its label is not FALSE or MISLEADING (`label_<LABEL>`), when headline and evidence are mostly not Devanagari (`language_en`), or when TechPana's page was still cut short after the scraper's retries (`page_cut`). `benchmark_exclusion_reason` lists every reason that applies.

**Checks that read the raw article** (same module, `check_page`): the NFC tag and the NFC second statements; the TechPana conclusion and every desk sentence in its lead; a TRUE label with no sentence about the claim (दाबी … सही/सत्य/साँचो, or the badge legend "दाबी सही हुँदा …"); a usable box claim that was skipped; a step-2 claim with a refused word; a lead claim outside 20–400 characters; an unknown `claim_source`; a claimant line that was ignored or a claimant not taken from it; evidence that starts in the page header; a lead result sentence (step 4, last bullet) still in the evidence; an article sentence of 40+ characters that is in neither evidence_text nor conclusion_text; an empty conclusion_text; several claims under one label. A hit changes no field. It only sends the row to `verify_by_hand.json`.

**Text the checks read.** Before any check runs, its copy of the text is normalised: "ो" and "ौ" typed as two signs (ा + े, ा + ै, e.g. "हाे") become one sign; zero-width joiners are removed; a danda (।) alone on a line joins the line before it; every evidence check reads the text twice, line by line and as a **joined view** in which a line that does not end in । ? ! or a colon is joined to the next line (the page splits one sentence when it puts bold or linked words on lines of their own); links (`http…`, `www.…`) are ignored. The fields themselves are stored as extracted.

## One row, one claim: multi_claim

A row has one label. When the article checks several claims (headings "दाबी २", "दाबी २ को तथ्य", or a numbered list "१) … २) …" in the box claim), one label cannot say which claim it is about. Such a row gets `multi_claim` and leaves the benchmark until a person writes the verdict for the claim in `claim_text` into `reference_labels.csv`. A TechPana conclusion that names both मिथ्या and भ्रामक for one claim stays `conclusion_mixed` (MISLEADING by rule) and is not `multi_claim` on that ground alone.

## Details the code applies

These are the exact tests behind the rules above.

- **"Only says viral"** (claim step 1): the box claim has fewer than 4 words outside this list: सामाजिक सञ्जाल सञ्जालमा फेसबुक फेसबुकमा टिकटक युट्युब एक एउटा केही दिन दिनदेखि दिनयता यता पछिल्ला पछिल्लो अहिले यतिबेला हिजोदेखि आजदेखि (and the weekday + देखि forms) भिडिओ भिडियो तस्बिर फोटो पोस्ट भाइरल भइरहेको भएको छ छन् हो गरिएको गर्दै भन्दै दाबी दावी सहित दाबीसहित.
- **TechPana, several verdicts in the conclusion:** if the claim sentences do not name exactly one of them, and the set is not exactly {मिथ्या, भ्रामक}, the label comes from the lead (`summary`). The separate check then compares it with the conclusion.
- **TRUE words:** सही, सत्य, साँचो count as TRUE unless negated (… होइन / हैन / छैन / होइनन् / नभएको / नरहेको / हुँदैन / ठहरिँदैन), concessive (… भए पनि / भए तापनि / भएता पनि / भएपनि) or "आंशिक रूपमा सही". In TechPana conclusions they count wherever they stand, so a TRUE label must also pass the check for a sentence about the claim.
- **गलत:** + सन्दर्भ / अर्थ / व्याख्या / तरिका / रूप / ढङ्ग / दिशा → MISLEADING; + हो / हुन् / रहेको / भएको / ठहरिएको / पाइएको / देखिएको / साबित → FALSE; "गलत सूचना" is not a verdict.
- **TechPana lead:** the text between the article's own date line and the first "दाबी" heading line. Only sentences with फ्याक्ट चेक, तथ्य जाँच, अनुसन्धान or पुष्टि count, and exactly one verdict is needed.
- **NFC tag line:** the line just above the first copy of the headline within the first 6 lines (otherwise line 3). A tag line naming two verdicts gives no label (`stored`).
- **Left out as `explainer`** (NFC): the tag line has "एक्सप्लेनर" and not "तथ्यजाँच".
- **Left out as `not_a_factcheck`** (TechPana): none of these holds: फ्याक्ट चेक / तथ्य जाँच / fact check in the title or URL; a "दाबी" heading line plus a तथ्य or निष्कर्ष heading line; भ्रामक / मिथ्या / झुटो / "भ्रम फैला" in the first 1500 characters.
- **Which copy of an article is used:** the newest copy, unless it is degraded compared with an older one: its label_source ranks lower (hand_checked > nfc_header, conclusion > conclusion_claim, conclusion_mixed, conflicts > summary > stored), its claim_source is no longer one of hand_checked / claim_box / headline_question / claim_caption, or evidence + conclusion shrank below half of an older copy of 300+ characters. Degraded with the same label → the older copy. Degraded with another label → the copy with the higher-ranked label_source (the newer one on a tie). A newer copy that is excluded (for example no verdict) while an older copy is kept does not remove the article. `decisions.jsonl` records the choice under `snapshot`.
- **date_published:** TechPana: the first Bikram Sambat date in the first 400 characters of the article (the date line under the author), converted to AD, otherwise the scraper's date. `date_precision` says day, month or year.
- **verified:** `gold` when `label_source` is `hand_checked`, otherwise `silver`.

## Decision log: data/decisions.jsonl

Every build also writes `data/decisions.jsonl`, one JSON line per row (sorted by `example_id`), so each row's decisions can be read without running the code:

| Key | What it records |
|---|---|
| `label` | `label_fine`, `label_source`; NFC: the tag line and the verdicts of NFC's second statements; TechPana: the verdicts named in the conclusion, in its claim sentences, and in the lead |
| `claim` | each claim step tried, in order: `step`, `text`, `refused` (the reason: `too_short`, `too_long`, `only_says_viral`, `verdict_word`, `finding_word`, …; empty for the step that was used) |
| `claimant_from` | `box`, `hand_checked` or `none` |
| `evidence_removed` | each piece taken out of the evidence, in page order, with its `reason`: `verdict`, `desk`, `finding`, `fragment` (a piece of 3 words or fewer next to a removed verdict word), `lead_answer`, and `box` (the summary box and the conclusion section, moved whole; first 200 characters) |
| `rules_broken` | what the separate check caught: `rule` and `text` (empty when the row follows every rule) |
| `hand_cleared` | `null`, or the hand entry that cleared the row's review codes: `by` (reference_labels / claims_reference) and the `codes` it cleared |
| `snapshot` | `used` (date of the copy the row is built from), `where` (live/archive), `normalized_copies` (dates of every copy that normalized), `rule` (why that copy) |
| `review_reasons`, `benchmark_exclusion_reason` | as in the CSV |

The build is deterministic: the same `raw/` and code give the same bytes (a test rebuilds and compares).

`data/verify_by_hand.json` is rewritten on every build, so it always lists exactly the rows still waiting.

## Hand-check files

- `data_validation/reference_labels.csv`: `source_url,label,note`. The label is one of FALSE / MISLEADING / TRUE / UNVERIFIED / BOTH (= MISLEADING) / NOT_A_FACTCHECK (the row is excluded).
- `data_validation/claims_reference.csv`: `source_url` (or `example_id`), `claim_text`, `claimant`, `claim_platform`, `checked`, `note`. Only rows with `checked = y` count, and a claim with a verdict word is refused. `python -m pipeline.claims_reference sheet` writes a draft sheet (`claims_to_check.csv`) to fill in and save under this name. The file does not exist until the first entry is written.

Both files are keyed by URL, or by `example_id` (add an `example_id` column and leave `source_url` empty). A checked entry clears every flag on the row (see "Hand entries clear flags"). The key is not a fingerprint of the text you read: if the article or the extraction changes later, the entry still applies, so re-read a row when its `evidence_text` changes. A TechPana article has the same key under its old address (`/2026/159798/<slug>`) and its new one (`/ne/articles/<slug>/`).

## Identity and duplicates

- `example_id`: TechPana `NF2_tp_<article number>`. An article that only exists under a new `/ne/articles/<slug>/` address gets `NF2_tp_s<hash>`, and an old article keeps its number when it is fetched under the new address. NFC: `NF2_nfc_<hash of the URL>`.
- One row per article. When an article was fetched several times, the newest copy is used unless it lost its verdict, its claim or most of its text.
- Two rows about the same claim (often both outlets checking one viral post) share `claim_group_id`, so the splits never separate them. This is a word-overlap heuristic and it misses some pairs.

## Other columns (heuristics, not checked)

- `claim_platform`: platform names found in the claimant line (and, for TechPana, the start of the "दाबी" section). Empty means "not named there", not "not named in the article".
- `topic_category`: keyword match on the headline and the start of the evidence.
- `external_evidence_urls`: links in the article body without share buttons and the outlet's own pages. Many are the fake post itself or its archive copy.
- `language`: `ne` if at least half the letters in the headline and evidence are Devanagari.

Do not analyse these four as findings without checking them first.

## Known residual error

The rules and the separate check catch what this page describes. They do not catch every way an article states its answer. A random hand check (9 Dec 2026) still finds the answer in the evidence of some benchmark rows. The measured rate, the method and what to report with it are in [DATASHEET.md](DATASHEET.md), "Known problems", item 8.
