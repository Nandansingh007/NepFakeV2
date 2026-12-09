# NepFakeV2 🇳🇵

[![NepFakeV2 Pipeline](https://github.com/Nandansingh007/NepFakeV2/actions/workflows/weekly_scrape.yml/badge.svg)](https://github.com/Nandansingh007/NepFakeV2/actions/workflows/weekly_scrape.yml)
![Language](https://img.shields.io/badge/language-Nepali-red)
![License](https://img.shields.io/badge/license-CC%20BY%204.0-green)
![Schema](https://img.shields.io/badge/schema-v2.0-blue)

**A live, weekly-updated dataset of real Nepali fact-checks.**

Every row is one fact-check published by a professional Nepali fact-checker (TechPana or NepalFactCheck) about a claim that circulated in Nepal. Nothing is machine-translated or LLM-generated. New fact-checks are scraped, rebuilt, tested and committed every week.

| Read this | For |
|---|---|
| [FIELD_RULES.md](FIELD_RULES.md) | **How every field is built**, per outlet, in plain words |
| [DATASHEET.md](DATASHEET.md) | Motivation, composition, known problems, intended uses |
| [CHANGELOG.md](CHANGELOG.md) | Every change to the data and the rules, with dates |
| [VERSIONING.md](VERSIONING.md) | Releases, tags and how to report results |

---

## Getting started

```python
import pandas as pd

df = pd.read_csv(
    "https://raw.githubusercontent.com/Nandansingh007/NepFakeV2/main/data/nepfakev2.csv"
)
main = df[df["in_main_benchmark"]]          # provisional until the v2.0 freeze
X, y = main["claim_text"] + " " + main["evidence_text"], main["label_fine"]
```

Also on Hugging Face: [`Nandan007/NepFakeV2`](https://huggingface.co/datasets/Nandan007/NepFakeV2) (normalized layer only).

**Model inputs are `claim_text` and `evidence_text` only.** `headline` and `conclusion_text` state the verdict.

### Raw layer

The raw article text is on GitHub only. Clone the repo, then:

```python
import json
from pathlib import Path
import pandas as pd

rows = []
# live files and older snapshots in raw/archive/; one record per fetch
for path in sorted(Path("raw").glob("*/*.json")) + sorted(Path("raw/archive").glob("*/*.json")):
    for rec in json.load(open(path, encoding="utf-8")):
        rows.append({**rec, "_source": path.parent.name, "_collected_on": path.stem,
                     "_archived": "archive" in path.parts})
raw = pd.DataFrame(rows)
```

A re-scraped article has one record per fetch; keep the newest per `source_url`. Use `body_text` as the source of truth: `raw_verdict_text` is what the scraper recorded at the time (files before 2026-11-23 contain the errors listed in [CHANGELOG.md](CHANGELOG.md)).

---

## The data in four layers

- **Raw** (`raw/<source>/YYYY-MM-DD.json`, older files in `raw/archive/`): a faithful copy of each fetch, never edited.
- **Normalized** (`data/nepfakev2.csv`, `.json`): one row per article, every field rebuilt from the raw text by the rules in [FIELD_RULES.md](FIELD_RULES.md).
- **Excluded** (`data/excluded.csv`): every article left out (explainers, non-fact-checks), with a reason.
- **Benchmark** (`in_main_benchmark`): the FALSE-vs-MISLEADING subset. Every row outside it says why in `benchmark_exclusion_reason`.

A test checks on every run that unique raw articles = normalized + excluded.

Rows that break a field rule stay in the dataset with `needs_review = True`, are listed in `data/verify_by_hand.json`, and stay out of the benchmark until a person settles them. See [FIELD_RULES.md](FIELD_RULES.md#rows-that-break-a-rule-needs_review).

Every decision the build makes for a row (where the label was read, which claim steps were tried and why they were refused, each piece of text taken out of the evidence and why) is in `data/decisions.jsonl`, one line per row. See [FIELD_RULES.md](FIELD_RULES.md#decision-log-datadecisionsjsonl).

## Labels

`label_fine` is **the outlet's own published verdict**, read from the article text. We do not judge claims ourselves.

| `label_fine` | Nepali verdict | `verdict_label` |
|---|---|---|
| FALSE | मिथ्या (also झुटो, असत्य) | 1 FALSE_MISLEADING |
| MISLEADING | भ्रामक (also भ्रम, "गलत सन्दर्भ") | 1 FALSE_MISLEADING |
| TRUE | सही (also साँचो, सत्य) | 0 REAL |
| UNVERIFIED | अपुष्ट | 2 UNVERIFIED |

- NepalFactCheck: the rating tag above the headline.
- TechPana: the verdict word in the last `निष्कर्ष` (conclusion) paragraph.
- Each is checked against the outlet's second statement of the verdict. A disagreement takes the row out of the benchmark.

The full reading rules and every `label_source` value: [FIELD_RULES.md](FIELD_RULES.md#label_fine-and-verdict_label-the-verdict).

Almost every row is a debunk, so the main task asks *how* a claim is wrong (FALSE vs MISLEADING), not *whether* it is. Where that line falls is the outlet's call. It differs between the outlets and over the years.

**The official task, split and metric are fixed at the v2.0 freeze.** Until then, `in_main_benchmark`, `split` and `split_random` are provisional and no score on them is official.

## Sources

| Source | Type | Coverage |
|--------|------|----------|
| [TechPana](https://techpana.com/factcheck/) | Fact-check desk of the Nepali tech news site TechPana | Feb 2025 → present (one article from Jul 2024) |
| [NepalFactCheck](https://nepalfactcheck.org) | Fact-checking project of CMR-Nepal | Mar 2020 → present |

Both publish in Nepali. IFCN status changes over time; check the [IFCN signatory list](https://ifcncodeofprinciples.poynter.org/signatories) before you cite it.

## Schema

How each text and label field is built: [FIELD_RULES.md](FIELD_RULES.md).

| Field | Type | What it holds |
|-------|------|---------------|
| `example_id` | str | Stable ID: `NF2_tp_<article number>` (TechPana), `NF2_tp_s<hash>` (TechPana article with no number), `NF2_nfc_<10 hex>` (NepalFactCheck). Old v1 IDs: `data/id_map_v1_to_v2.csv` |
| `claim_text` | str | The claim being checked, from the outlet's summary box where possible |
| `claim_source` | str | Where `claim_text` came from (`claim_box`, `headline_question`, `claim_caption`, `lead_quote`, `lead`, `claim_section`, `headline`, `hand_checked`) |
| `claimant` | str | Who spread the claim, from the box's claimant line. Empty if the box names nobody |
| `claim_platform` | str | Platforms named in the claimant line (TechPana: also the start of the "दाबी" section), `\|`-separated. Heuristic |
| `headline` | str | The outlet's headline. **States the verdict: not a model input** |
| `verdict_label` | int | 0 REAL / 1 FALSE_MISLEADING / 2 UNVERIFIED, derived from `label_fine` |
| `verdict_label_text` | str | REAL / FALSE_MISLEADING / UNVERIFIED |
| `label_fine` | str | FALSE / MISLEADING / TRUE / UNVERIFIED |
| `label_source` | str | Where the verdict was read (`nfc_header`, `conclusion`, `conclusion_claim`, `conclusion_mixed`, `summary`, `nfc_conflict`, `tp_conflict`, `stored`, `hand_checked`) |
| `verified` | str | `gold` (a person checked the label) or `silver` (rules only) |
| `snapshot_conflict` | bool | Another fetch of the same article had a different `label_fine` |
| `snapshot_other_label` | str | That other `label_fine` |
| `snapshot_source` | str | `live` (`raw/<source>/`) or `archive` (`raw/archive/`, used only when no live copy is usable) |
| `in_main_benchmark` | bool | Row is in the FALSE-vs-MISLEADING task |
| `benchmark_exclusion_reason` | str | Why not, `\|`-separated: `label_<LABEL>`, `label_source_<source>`, `language_en`, `page_cut`, `needs_review` |
| `needs_review` | bool | The row breaks a field rule and waits for a hand check |
| `review_reasons` | str | Which rule, `\|`-separated: `label_conflict`, `label_stored`, `claim_weak`, `contract_violation`, `evidence_short`, `label_check`, `multi_claim`, `rule_check_failed`. A checked hand entry clears them all |
| `evidence_text` | str | The article's investigation, with the summary box, the conclusion and the sentences the rules recognise as stating the answer taken out (some answer sentences remain: see Limitations). Links removed, outlet name → `[OUTLET]` |
| `conclusion_text` | str | Everything taken out of the evidence: the answer sentences, the box and the conclusion. **States the verdict: not a model input** |
| `external_evidence_urls` | str | Links in the article body, `" \| "`-separated |
| `source_name` | str | techpana / nepalfactcheck |
| `source_type` | str | fact_checker |
| `source_url` | str | Original article URL |
| `date_published` | str | ISO date YYYY-MM-DD (converted from Bikram Sambat where needed) |
| `date_precision` | str | day / month / year (a year-only date is stored as YYYY-01-01) |
| `date_scraped` | str | Date of the fetch this row was built from |
| `language` | str | `ne` or `en` (share of Devanagari letters) |
| `is_native_nepali` | bool | `language == "ne"` |
| `label_basis` | str | fact_checker_verdict |
| `topic_category` | str | Keyword heuristic: politics / health / technology / society / environment / economy / other |
| `annotator_notes` | str | Edge-case flags, empty if clean |
| `claim_group_id` | str | Rows about the same claim share this ID; splits never separate a group |
| `split` | str | Time split: train / dev / test (`new` for rows added after the freeze). Provisional |
| `split_random` | str | Random split by claim group. Provisional |
| `schema_version` | str | 2.0 |

---

## Pipeline

```mermaid
flowchart LR
    T["TechPana"] --> RAW
    N["NepalFactCheck"] --> RAW
    RAW["raw/\none file per fetch\n(never edited)"] --> NR["normalizer\nfield rules"]
    NR --> DD["deduplicator\none row per article"]
    DD --> EX["exporter"]
    EX --> CSV["data/nepfakev2.csv / .json"]
    EX --> XC["data/excluded.csv"]
    EX --> VB["data/verify_by_hand.json"]
    EX --> DL["data/decisions.jsonl"]
    EX --> ST["data/stats.json"]
```

GitHub Actions runs this weekly. A weekly run fetches only new articles. A full re-scrape (started by hand) fetches everything again and moves older raw files to `raw/archive/`. Outputs are committed and pushed to Hugging Face only if every test passes on the new data. TechPana blocks datacenter IPs and is fetched through FlareSolverr in CI.

To rebuild `data/` from `raw/` without scraping: `python -m pipeline.rebuild`.

---

<!-- STATS_START -->
## Dataset Statistics

| | |
|---|---|
| 🗃 Raw articles scraped (unique URLs) | **977** (1936 stored snapshots) |
| ✅ Normalized examples | **948** |
| 📅 Date range | 2020-03-13 → 2026-12-03 |
| 🕒 Last updated | 2026-12-09 12:15 UTC |

**Last run:** 2026-12-07 &nbsp;|&nbsp; ✓ TechPana: +0 new &nbsp;|&nbsp; ✓ NepalFactCheck: +3 new
> **29 articles left out** (explainer 23, not_a_factcheck 4, hand_checked_not_factcheck 1, verdict_unmappable 1). Each is listed with its reason in `data/excluded.csv`.

### Label Distribution (normalized)

| Label | Count | % |
|-------|------:|--:|
| REAL                 |    16 |   1.7% |
| FALSE_MISLEADING     |   905 |  95.5% |
| UNVERIFIED           |    27 |   2.8% |
| UNKNOWN              |     0 |   0.0% |

### Fine Labels (normalized, `label_fine`)

| Source | FALSE | MISLEADING | TRUE | UNVERIFIED |
|--------|------:|-----------:|-----:|-----------:|
| NepalFactCheck   |  275 |  367 |    8 |   22 |
| TechPana         |   80 |  183 |    8 |    5 |

Main benchmark (FALSE vs MISLEADING, `in_main_benchmark`): counts are published at the v2.0 freeze.

Splits are provisional until the freeze; the official split and metric are not decided yet.

### Source Breakdown (raw)

| Source | Articles | Verdict profile |
|--------|----------:|-----------------|
| TechPana         |  282 | भ्रामक: 62%  मिथ्या: 23%  unmapped: 10%  सही: 3%  अपुष्ट: 2%  ⚠ 27 unmapped |
| NepalFactCheck   |  695 | भ्रामक: 53%  मिथ्या: 40%  सही: 4%  अपुष्ट: 3% |

Nepali script coverage: **99.3%**
<!-- STATS_END -->

---

## Limitations

- **Mostly debunks.** Fact-checkers publish few TRUE verdicts, so almost every row is FALSE or MISLEADING. This is the source, not a collection error.
- **The evidence still hints at the label.** Verdict sentences are removed, but the investigation itself ("old video", "AI-made", "different context") stays, and each outlet's convention maps these types to FALSE or MISLEADING. Always report a keyword baseline and the majority baseline next to a model.
- **Some evidence still states the answer.** The rules and a separate check catch every case FIELD_RULES.md describes, but articles state their answer in more ways than the rules list. A random hand check (9 Dec 2026) found it in about 12% of benchmark rows (95% upper bound 25%). Report evidence-only and claim-only scores next to claim+evidence. Details: [DATASHEET.md](DATASHEET.md), Known problems, item 8.
- **One row, one verdict.** An article that checks several claims gets one row with the outlet's overall verdict.
- **Weaker claims.** `claim_text` from the fallback sources (`lead`, `claim_section`, `headline`; mostly NepalFactCheck 2020) is weaker than `claim_box`. Rows on `headline` are flagged `claim_weak`.
- **Claim groups are a heuristic** (shared rare words within 30 days). They miss some cross-outlet pairs and join some unrelated election claims into one large group, which is the safe direction for splits.
- **Provisional splits.** Do not report numbers before `data/splits_v2.0.csv` is frozen.
- **Cross-outlet duplicates are kept on purpose.** Both outlets sometimes check the same post. Both rows stay, with their own verdicts, and share `claim_group_id`.

## Versions and how to report results

- **Live data** (`main`, tagged `run-YYYY-MM-DD` every week): grows weekly. Do not report benchmark scores on it.
- **Benchmark `v2.0`**: frozen splits, released once after the hand check. Then: `load_dataset("Nandan007/NepFakeV2", "benchmark-v2.0", revision="v2.0")`.
- **Every score names the release and the split**, and comes with the majority baseline. Scorer: `python -m pipeline.evaluate predictions.csv`.
- Rows added after the freeze have `split = "new"`. Details: [VERSIONING.md](VERSIONING.md).

## Personal and sensitive information

Rows quote public fact-checks. They name public figures (mostly politicians) and link to the posts and accounts that spread a claim, some of them private people. `claimant` repeats the names the fact-checker gives. Do not use the data to profile or target anyone named or linked. To have a row removed, open a GitHub issue with its `source_url`.

## Citation

Cite the release tag you used (`v2.0`, or a `run-` tag for live data), not the download date. Metadata: [CITATION.cff](CITATION.cff).

```bibtex
@dataset{singh2026nepfakev2,
  author    = {Singh, Nandan},
  title     = {NepFakeV2: A Live, auto-updating Dataset for Nepali Misinformation Detection},
  version   = {v2.0},
  year      = {2026},
  publisher = {GitHub},
  url       = {https://github.com/Nandansingh007/NepFakeV2},
  note      = {Benchmark release v2.0. For live data, give the run-YYYY-MM-DD tag instead.}
}
```

## License

- **Data** (`data/`, `raw/`): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- **Code**: [MIT](LICENSE)

The CC BY 4.0 licence covers the labels, the metadata and the dataset's structure. The article text in `claim_text`, `evidence_text`, `headline` and `conclusion_text` is quoted from TechPana and NepalFactCheck, who keep its copyright; every row links to the original article. Rights holders can ask for removal through a GitHub issue.

---

*Built by [Nandan Singh](https://github.com/Nandansingh007) · 2026*
