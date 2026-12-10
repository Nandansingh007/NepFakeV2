# NepFakeV2 datasheet (schema 2.0)

Structured after "Datasheets for Datasets" (Gebru et al.). Numbers are dated where they
are given; `data/stats.json` and the README statistics have the current counts.

## Motivation

- **Purpose.** A real, non-synthetic Nepali fact-checking dataset. Candidate
  tasks (the official one is fixed at the v2.0 freeze): tell **FALSE**
  (मिथ्या: nothing real behind the claim) from **MISLEADING** (भ्रामक:
  something real, twisted) from the claim and the evidence, or from the claim
  alone; claimant; explanation generation from `conclusion_text`.
- **Creator.** Nandan Singh. No funding.

## Data contract

Four layers, each with one written rule, checked by `tests/test_data_contract.py` on every weekly run:

| Layer | Rule | Where |
|---|---|---|
| Raw | A faithful copy of each fetch, never edited afterwards: one file per source per scrape day, with fetch metadata (`date_scraped`; TechPana also `badge_url` and `page_complete`). Older raw files are only ever added, never changed (tested). After a full re-scrape, the earlier files are moved byte for byte to `raw/archive/<source>/` (sha256 in `raw/archive/MANIFEST.csv`); the pipeline still reads them, and a row built from an archived copy says `snapshot_source = archive`. | `raw/<source>/<date>.json` (live), `raw/archive/<source>/<date>.json` |
| Normalized | One row per article. Every row passes the written rules (schema validator), and weaker rows are flagged: `verified` (`gold` = hand-checked, `silver` = rules only), `label_source` (`stored` = no verdict read from the text: an NFC tag line without exactly one tag, or a TechPana article whose conclusion and summary name no verdict, labelled from its cover-image file name or, for 26 rows, the September 2026 scraper's value), `snapshot_conflict` / `snapshot_other_label` (snapshots disagreed; see "Redundancy"). | `data/nepfakev2.csv` |
| Excluded | Every article left out, with one reason: `explainer`, `not_a_factcheck`, `verdict_unmappable` (no verdict found), `no_title_or_body`, `hand_checked_not_factcheck`, `validation_failed`. | `data/excluded.csv` |
| Benchmark | `in_main_benchmark = True` if and only if `benchmark_exclusion_reason` is empty. Otherwise that column lists every reason (joined by a vertical bar): `label_<LABEL>` (not FALSE or MISLEADING), `label_source_stored` (label not read from the article text), `label_source_nfc_conflict` / `label_source_tp_conflict` (the outlet names two verdicts), `language_en`, `page_cut` (TechPana page still cut short after the scraper's retries), `needs_review` (a field breaks a written rule; the row is listed in `data/verify_by_hand.json`). Every rule is in [FIELD_RULES.md](FIELD_RULES.md); every row's decisions are in `data/decisions.jsonl`. | `data/nepfakev2.csv` |

**Count rule:** unique articles in raw (by source and canonical URL, over all snapshots) = normalized rows + excluded rows, with no article in both. Nothing disappears silently. When an article has several snapshots, the snapshots that were not used are listed in `logs/snapshot_report.json`, not in `excluded.csv`, because the article itself is kept.

**Known limit of the raw layer:** pages the TechPana scraper recognises as *not a fact-check* while scraping (news on the same listing tab, 271 in the 28 Nov 2026 full re-scrape) are not saved to raw. They are only named in the run log (`logs/`, uploaded as an artifact). Raw is therefore "every fetched fact-check page", not "every fetched page".

## Composition

- **Instances.** One row = one fact-check article by TechPana or
  NepalFactCheck, from Mar 2020 to the latest weekly scrape (current counts:
  `data/stats.json`).
- **Labels.** The fact-checker's published verdict, not an annotator's
  opinion. Coarse `verdict_label` (REAL / FALSE_MISLEADING / UNVERIFIED) and
  fine `label_fine` (FALSE / MISLEADING / TRUE / UNVERIFIED; no MIXED label
  since 28 Nov 2026). `label_source` says where each verdict was read.
- **Main benchmark.** `in_main_benchmark` (counts published at the v2.0
  freeze). Left out: TRUE/UNVERIFIED (not the task), `stored` (badge only), `nfc_conflict` / `tp_conflict` (the outlet names two verdicts), rows with `needs_review`, English rows, pages still cut short. A hand entry (`data_validation/`) brings back a `stored`, conflict or `needs_review` row; English rows and cut pages stay out.
- **Model inputs.** `claim_text` and `evidence_text`. `headline` and
  `conclusion_text` state the verdict and must not be inputs.
- **Left out entirely.** `data/excluded.csv`, one reason per article: NFC
  explainers (`explainer`), TechPana pages that are not fact-checks
  (`not_a_factcheck`, or `hand_checked_not_factcheck` when a person decided),
  and articles with no readable verdict (`verdict_unmappable`); current counts
  are in the README statistics. An NFC article tagged both तथ्यजाँच
  and एक्सप्लेनर is a fact-check and is kept.
- **Splits.** Splits are provisional until the freeze; the official split and metric are not decided yet. The columns `split` and
  `split_random` hold provisional assignments that keep each claim group
  together; they are not a published benchmark split. At the freeze
  (`python -m pipeline.splitter freeze`), `data/splits_v2.0.csv` and its
  sha256 in the manifest fix them, and new rows get `new`.
- **Redundancy.** URL duplicates are removed: one row per article. When an article has several snapshots, one fixed rule picks the copy, and the chosen copy is used whole (fields are never mixed between snapshots):
  1. If the newer copy is not degraded, the newer copy is used. Degraded means a weaker label source, a claim from a fallback instead of the fact-checker's own text, or less than half the text.
  2. If the newer copy is degraded and both copies have the same label, the older (complete) copy is used.
  3. If the newer copy is degraded and the labels differ, the copy whose label comes from stronger evidence is used: hand check, then the NFC header or TechPana conclusion, then the TechPana summary, then the badge only. On equal strength, the newer copy is used.

  A row whose label differs from another snapshot's has `snapshot_conflict = True` and the other label in `snapshot_other_label`. Such rows stay in the dataset as `silver`. They leave the benchmark only by the usual rule (a badge-only label is never in the benchmark). Every case is listed in `logs/snapshot_report.json`, and conflicts never stop the weekly run.
  The same claim checked by both outlets is kept twice and shares a
  `claim_group_id`.

- **Personal and sensitive data.** Rows quote public fact-checks. They
  name public figures (mostly politicians) and link to the posts and
  accounts that spread a claim, some of them private people. No data was
  collected from people directly. Removal on request (GitHub issue with the
  `source_url`).
- **Who labelled.** The fact-checkers' editors (expert-generated); the
  pipeline only reads their published verdict. A hand check of the
  pipeline's reading is planned before the release (`data_validation/`).

## Field quality (benchmark rows, measured 28 Nov 2026)

How each key field is made, how often it is filled, and how well it matches
the fact-check article. "Matches the article" is not "the fact-checker is
right": only the hand check (`verified == "gold"`) speaks to that. Samples
were read by one reader (an AI assistant, not a human annotator; seeds
given), so the rates are rough and do not replace the human hand check.
Coverage and spot checks were measured on the benchmark rows of the 2026-11-23 data (before the full re-scrape); they have not been re-measured since. The rules have changed since then (Dec 2026): [FIELD_RULES.md](FIELD_RULES.md) is the current rule book, and the table is re-measured at the v2.0 freeze.

| Field | Rule (NepalFactCheck / TechPana) | Coverage | Measured | Known failures |
|---|---|---|---|---|
| `claim_text` | NFC summary box `दावी :`, else a `के … हो?` headline, else the lead / TechPana: the summary box line under `दाबी` (the box just before `निष्कर्ष`, at most 700 characters since Dec 2026), else the post's caption quoted in the `दाबी` section, else the lead. Hand-checked rows override | 100% | Not-a-claim in a 30-row sample (seed 99): 0/12 box, 0/3 question, 2/10 caption, 4/5 fallback | Captions sometimes quote a reply or a page name; fallbacks are mostly "a video went viral"; caption and fallback rows go to the hand pass |
| `evidence_text` | Body after the header, before the footer, without the conclusion and the summary box (TechPana `दाबी / दाबीकर्ता / तथ्य` box and `निष्कर्ष`, NFC summary box) and without any sentence that states the answer (verdict word, the desk's own result, a finding stated as a fact, the lead's result sentences; since Dec 2026, FIELD_RULES.md). Links removed, the outlet's name masked as `[OUTLET]` | 100% | 0 rows with a word starting मिथ्या / भ्रामक / अपुष्ट, or the words झुटो / असत्य (tested); word counter at the majority rate (tested) | Some boilerplate (comment prompts, "read also", old NFC footer with an email); manipulation-type words (पुरानो, एआई, सन्दर्भ) stay, because they are the investigation, and still predict the label: report a keyword baseline |
| `label_fine` | NFC header tag line / TechPana conclusion box naming one verdict, else the lead summary. Both मिथ्या and भ्रामक named: the claim sentence decides, else MISLEADING (`conclusion_mixed`). Badge-only rows are out of the benchmark | 100% | 20/20 match the article (seed 404). NFC header vs its own summary box: 460/464 agree | **TechPana's headline and conclusion sometimes name different verdicts** (e.g. headline झुटो, conclusion भ्रामक; the conclusion is used, the headline never). Since Dec 2026 a row whose own second statement (NFC box/lead, TechPana lead) names another verdict is `nfc_conflict` / `tp_conflict` and out of the benchmark. The FALSE/MISLEADING line is not drawn consistently by the outlets themselves |
| `verified` | `gold` if a person checked the label (`data_validation/reference_labels.csv`), else `silver` | 100% | — | 0 gold rows until the hand check is done |
| `source_name` | The scraper that fetched the page | 100% | Domain matches on 940/940 | — |
| `source_url` | The article URL, canonical (https, no query) | 100% | 0 duplicates | Not checked whether the pages are still online |
| `date_published` | NFC: the page's publish timestamp / TechPana: the article's own date line (BS, converted) | 100% | NFC: URL year-month 666/666, BS date line within 1 day 435/438. TechPana: URL year 274/274 | 3 NFC rows 2–6 days off (likely edit dates) |
| `claimant` | NFC: the `दावीकर्ता :` line / TechPana: the line under the `दाबीकर्ता` heading of the summary box | NFC 74%, TechPana 92% (254/277; the box exists from Feb 2025) | 25/25 exact copies of the line (seed 31) | 48 are only "social-media users"; 2020–22 NFC articles have no such line; names private accounts |
| `claim_platform` | Platform words in the claimant line (NFC) and the first 300 characters of the `दाबी` section (TechPana) | NFC 54%, TechPana 90% | 20/20 name a platform the text names (seed 77); 4 of them add an extra `news_media` (a Facebook page called "… TV" or "… news") | Page names that sound like media are tagged `news_media`; empty means "not stated", not "no platform" |

## Known problems (read before reporting results)

1. **The label prior moves over time.** The FALSE share falls steeply from
   2020 to 2026 (figures are published with the v2.0 freeze). Any
   split by date measures this shift as much as the task; report a
   majority-class baseline next to every score.
2. **Fact-checkers do not draw the FALSE / MISLEADING line consistently.**
   Some TechPana conclusions name both, even in the sentence about the claim
   (stored as MISLEADING, `label_source = conclusion_mixed`), and in some
   articles of both outlets the lead or the box names another verdict than
   the tag or conclusion (`nfc_conflict` / `tp_conflict`, out of the
   benchmark until hand-labelled).
   Treat inter-outlet disagreement as a ceiling on accuracy.
3. **Text is cleaned by rules.** Verdict words are removed from
   `claim_text` and `evidence_text`, and a word counter is at the majority
   baseline (tested). Content words that correlate with a label stay on
   purpose (for example "एआई" for FALSE, "पुरानो" for MISLEADING): they are the
   evidence. A character n-gram logistic regression (char_wb 2–5-grams,
   TF-IDF, C = 4, balanced class weights; stratified grouped 5-fold by
   label × outlet, groups = `claim_group_id`, seed 13) gets macro-F1 0.69 on
   `evidence_text` and 0.88 on the raw article body (majority baseline 0.37),
   data `e0b4cb1`. The code is outside this repository and the figure will be
   re-measured on the v2.0 release.
4. **`claim_text` comes from the fact-checker's own claim statement where
   there is one.** Benchmark rows: mostly the outlets' summary boxes
   (`claim_box`: NFC `दावी :`, TechPana `दाबी` box line since 1 Dec 2026),
   then TechPana post captions (`claim_caption`), NFC `के … हो?` headlines
   and fallbacks (lead, quote, claim section, headline). In a 30-row blind
   sample (28 Nov 2026, one reader), 0 of 12 `claim_box` and 0 of 3
   `headline_question` claims were "not a claim", against 2 of 10 captions
   and 4 of 5 fallbacks. The caption and fallback rows (257 before the TechPana
   box rule, far fewer after it) are checked by
   hand (`data_validation/claims_reference.csv`, `claim_source`
   `hand_checked`). Box claims are short editorial phrases (both outlets) and
   captions are raw social-media text, so claim style differs by
   `claim_source`: report claim-only scores per outlet and source.
5. **Claim groups are a heuristic** (rare shared words of the outlets'
   summary-box claims + headline, 30 days). 34 of 40 hand-matched
   cross-outlet pairs share a group; the 6 missed are paraphrases with few
   shared names. The largest group is one election-period chain.
6. **`stored` labels are the weakest**; they are out of the benchmark
   until hand-checked.
7. **`topic_category`** is a keyword match on the first 500 characters.
   Use it for description only.
8. **Known residual error: some evidence still states the answer.** The
   rules in [FIELD_RULES.md](FIELD_RULES.md) and the separate check
   (`pipeline/rule_checks.py`) catch every case they describe. An independent
   audit script finds no unflagged rule break. But articles state their answer
   in more ways than the rules list, so a random hand check still finds
   benchmark rows whose `evidence_text` gives the answer away.
   - *Method.* Two simple random samples of 60 benchmark rows each. The first
     drew from all benchmark rows (seed 20261211). The second excluded rows read
     before and rows where an opening-paragraph sentence after the check is
     named stays in the evidence (seed 20261212). The two are combined by
     stratum, weighted by stratum size. Each bound combines two 97.5% exact
     (Clopper-Pearson) bounds, which keeps it at 95% overall. One reader (not
     blind) did the check, 9 Dec 2026. Rows and notes:
     `hand_check_v3.csv`, `hand_check_v4.csv` (audit files, not in the repo).
   - *Rows that break a written rule, any field:* **5.7%**, one-sided 95% upper
     bound **16.9%**. The cases:
     - the outlet's own result with a word the check reads as a step or does
       not list ("… पायौँ", "… प्रष्ट भएको छ");
     - a finding stated as a fact about a post whose subject word the checks
       do not know;
     - a lead claim cut at a line break.
   - *Evidence that states the answer in any form:* **11.7%**, bound
     **24.5%**. This includes:
     - the outlet's first-person conclusion that does not name the check
       ("… निष्कर्षमा हामी पुग्यौँ", "… हामीले ठहर गर्‍यौँ");
     - sentences no rule covers ("तर यो सही थिएन।", an untagged 2020
       "निश्कर्ष : …" line, "… तस्बिर भने वास्तविक होइन।").

     Closing inferences ("यसरी … पुष्टि हुन्छ") and tool outputs stay by design
     and are not counted.

     These rates come from one person's hand reading (not blind, n = 120),
     not from code. A rule break is not always an answer leak: a cut claim is
     one but not the other.
   - *Where it sits.* The rate is about two to five times higher in rows where
     the opening paragraph keeps a sentence after the outlet names its check
     (only 15 of the reads fall there, so that figure is rough). Those rows are
     not flagged.
   - *What to do with it.* Report it as label noise in the evidence: give an
     evidence-only and a claim-only score, and the keyword baseline, next to
     every claim+evidence score.
   - *Hand entries are keyed by `example_id` (or `source_url`) only.* An entry
     records no fingerprint of the text that was read. If the article or the
     extraction changes later, the old entry still clears the row's flags.
     Re-read a row when its `evidence_text` changes.

## Collection

- Weekly GitHub Action (Mondays 00:15 UTC): scrapes new articles from both
  sites into `raw/<source>/<date>.json` (never edited afterwards), rebuilds
  `data/`, runs the tests, commits, then pushes to Hugging Face. A separate
  workflow runs the offline tests on every push.
- TechPana is behind Cloudflare and is fetched through FlareSolverr.
- Corrections are re-derived from the saved text, never by editing raw files.
  History: `CHANGELOG.md`.

## Preprocessing

- Raw article text is kept unchanged in `raw/`. `data/` is rebuilt from it
  by `python -m pipeline.rebuild`; a test checks that the rebuild gives the
  same bytes.
- Verdict read from the article's own header tag (NFC: a printed rating
  tag, copied one to one) or, for TechPana, which prints no rating tag,
  from the verdict word in its last "निष्कर्ष" paragraph, else its lead
  summary (rules in FIELD_RULES.md, "label_fine"); `label_source`
  records which. Verdict words are
  removed from the model inputs. Explainers and non-fact-checks are left out
  and listed in `data/excluded.csv`. Details: `CHANGELOG.md`.

## Uses

- Intended: research on Nepali misinformation, FALSE-vs-MISLEADING
  classification, evidence-based verification, temporal robustness.
- Not intended: judging the truth of new claims in production; profiling
  people named in the claims or linked in `external_evidence_urls`.

## Distribution and maintenance

- GitHub (raw + normalized) and Hugging Face `Nandan007/NepFakeV2`
  (normalized). Data CC BY 4.0 (the source articles belong to TechPana and
  NepalFactCheck; rows link to them), code MIT.
- **Versions** ([VERSIONING.md](VERSIONING.md)): the benchmark is the
  release tag `v2.0` (frozen, never edited); each weekly push is tagged
  `run-YYYY-MM-DD` on GitHub and Hugging Face. Cite the tag
  (`CITATION.cff`), not a download date. The official task, split and
  metric are fixed at the v2.0 freeze; always give the majority baseline
  (`python -m pipeline.evaluate`).
- **Licence scope.** CC BY 4.0 covers the labels, metadata and structure;
  the quoted article text stays the outlets' copyright.
- Errors: open an issue with the `source_url`. Hand-checked corrections go
  into `data_validation/reference_labels.csv` (labels) or
  `data_validation/claims_reference.csv` (claims); either clears the row's
  review flags (FIELD_RULES.md, "Hand entries clear flags").
