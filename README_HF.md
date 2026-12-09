---
license: cc-by-4.0
task_categories:
- text-classification
task_ids:
- fact-checking
annotations_creators:
- found
language_creators:
- found
language:
- ne
tags:
- fact-checking
- misinformation
- fake-news
- nepali
- low-resource
- nlp
pretty_name: NepFakeV2
size_categories:
- 1K<n<10K
source_datasets:
- original
multilinguality:
- monolingual
configs:
- config_name: default
  default: true
  data_files:
  - split: all
    path: data/nepfakev2.csv
# RELEASE_CONFIGS_START (written by pipeline/versioning.py; empty until the first release)
# RELEASE_CONFIGS_END
---

# NepFakeV2 🇳🇵

A live, weekly-updated dataset of real Nepali fact-checks, taken directly from the articles of two professional Nepali fact-checkers (TechPana and NepalFactCheck). Nothing is machine-translated or LLM-generated.

| Read this (GitHub) | For |
|---|---|
| [FIELD_RULES.md](https://github.com/Nandansingh007/NepFakeV2/blob/main/FIELD_RULES.md) | **How every field is built**, per outlet, in plain words |
| [DATASHEET.md](https://github.com/Nandansingh007/NepFakeV2/blob/main/DATASHEET.md) | Motivation, composition, known problems, intended uses |
| [CHANGELOG.md](https://github.com/Nandansingh007/NepFakeV2/blob/main/CHANGELOG.md) | Every change to the data and the rules, with dates |
| [VERSIONING.md](https://github.com/Nandansingh007/NepFakeV2/blob/main/VERSIONING.md) | Releases, tags and how to report results |

## Why this dataset exists

- **Machine-translated data** (often US political content) brings topic and translation artifacts: models can learn to detect translation, not misinformation.
- **LLM-generated examples** do not reflect the misinformation that actually circulates in Nepal.

Every row here is a claim that circulated in Nepal and was checked by a professional fact-checker.

## Load the dataset

```python
from datasets import load_dataset

rows = load_dataset("Nandan007/NepFakeV2")["all"]          # every row
bench = rows.filter(lambda r: r["in_main_benchmark"])      # provisional until the v2.0 freeze
```

Or as a DataFrame:

```python
import pandas as pd

df = pd.read_csv(
    "https://huggingface.co/datasets/Nandan007/NepFakeV2/resolve/main/data/nepfakev2.csv"
)
```

**Model inputs are `claim_text` and `evidence_text` only.** `headline` and `conclusion_text` state the verdict.

## Summary

| | |
|---|---|
| Language | Nepali (Devanagari script) |
| Task | FALSE vs MISLEADING verdict prediction (official task, split and metric fixed at the v2.0 freeze) |
| Labels | `label_fine`: FALSE, MISLEADING, TRUE, UNVERIFIED; `verdict_label`: REAL, FALSE_MISLEADING, UNVERIFIED |
| Size | Live counts: [stats.json](https://huggingface.co/datasets/Nandan007/NepFakeV2/resolve/main/data/stats.json). Benchmark counts are published at the v2.0 freeze |
| Sources | TechPana (Feb 2025 →), NepalFactCheck (Mar 2020 →) |
| Updates | Weekly, synced from GitHub after every test passes |
| Raw article text | GitHub repository only (`raw/`) |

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

Full reading rules and every `label_source` value: [FIELD_RULES.md](https://github.com/Nandansingh007/NepFakeV2/blob/main/FIELD_RULES.md#label_fine-and-verdict_label-the-verdict).

Almost every row is a debunk, so the main task asks *how* a claim is wrong, not *whether* it is. Where the FALSE / MISLEADING line falls is the outlet's call, and it differs between the outlets and over the years.

Rows that break a field rule stay in the data with `needs_review = True` and stay out of the benchmark until a person settles them (list: `data/verify_by_hand.json` in the GitHub repo). Every row's build decisions are in `data/decisions.jsonl` in the GitHub repo.

## Data contract

- **Raw** (`raw/`, GitHub only): a faithful copy of each fetch, never edited.
- **Normalized** (`data/nepfakev2.csv`): one row per article, every field rebuilt from the raw text by the rules in FIELD_RULES.md.
- **Excluded** (`data/excluded.csv`): every article left out, with a reason.
- **Benchmark** (`in_main_benchmark`): the FALSE-vs-MISLEADING subset. Every row outside it says why in `benchmark_exclusion_reason`.

## Data fields

| Field | Type | What it holds |
|-------|------|---------------|
| `example_id` | string | Stable ID: `NF2_tp_<article number>` (TechPana), `NF2_tp_s<hash>` (TechPana article with no number), `NF2_nfc_<10 hex>` (NepalFactCheck). Old v1 IDs: `data/id_map_v1_to_v2.csv` (GitHub repo) |
| `claim_text` | string | The claim being checked, from the outlet's summary box where possible |
| `claim_source` | string | Where `claim_text` came from (`claim_box`, `headline_question`, `claim_caption`, `lead_quote`, `lead`, `claim_section`, `headline`, `hand_checked`) |
| `claimant` | string | Who spread the claim, from the box's claimant line. Empty if the box names nobody |
| `claim_platform` | string | Platforms named in the claimant line (TechPana: also the start of the "दाबी" section), `\|`-separated. Heuristic |
| `headline` | string | The outlet's headline. **States the verdict: not a model input** |
| `verdict_label` | int | 0 REAL / 1 FALSE_MISLEADING / 2 UNVERIFIED, derived from `label_fine` |
| `verdict_label_text` | string | REAL / FALSE_MISLEADING / UNVERIFIED |
| `label_fine` | string | FALSE / MISLEADING / TRUE / UNVERIFIED |
| `label_source` | string | Where the verdict was read (`nfc_header`, `conclusion`, `conclusion_claim`, `conclusion_mixed`, `summary`, `nfc_conflict`, `tp_conflict`, `stored`, `hand_checked`) |
| `verified` | string | `gold` (a person checked the label) or `silver` (rules only) |
| `snapshot_conflict` | bool | Another fetch of the same article had a different `label_fine` |
| `snapshot_other_label` | string | That other `label_fine` |
| `snapshot_source` | string | `live` (`raw/<source>/`) or `archive` (`raw/archive/`, used only when no live copy is usable) |
| `in_main_benchmark` | bool | Row is in the FALSE-vs-MISLEADING task |
| `benchmark_exclusion_reason` | string | Why not, `\|`-separated: `label_<LABEL>`, `label_source_<source>`, `language_en`, `page_cut`, `needs_review` |
| `needs_review` | bool | The row breaks a field rule and waits for a hand check |
| `review_reasons` | string | Which rule, `\|`-separated: `label_conflict`, `label_stored`, `claim_weak`, `contract_violation`, `evidence_short`, `label_check`, `multi_claim`, `rule_check_failed`. A checked hand entry clears them all |
| `evidence_text` | string | The article's investigation, with the summary box, the conclusion and the sentences the rules recognise as stating the answer taken out (some answer sentences remain: see Limitations). Links removed, outlet name → `[OUTLET]` |
| `conclusion_text` | string | Everything taken out of the evidence: the answer sentences, the box and the conclusion. **States the verdict: not a model input** |
| `external_evidence_urls` | string | Links in the article body, `" \| "`-separated |
| `source_name` | string | techpana / nepalfactcheck |
| `source_type` | string | fact_checker |
| `source_url` | string | Original article URL |
| `date_published` | string | ISO date YYYY-MM-DD (converted from Bikram Sambat where needed) |
| `date_precision` | string | day / month / year (a year-only date is stored as YYYY-01-01) |
| `date_scraped` | string | Date of the fetch this row was built from |
| `language` | string | `ne` or `en` (share of Devanagari letters) |
| `is_native_nepali` | bool | `language == "ne"` |
| `label_basis` | string | fact_checker_verdict |
| `topic_category` | string | Keyword heuristic: politics / health / technology / society / environment / economy / other |
| `annotator_notes` | string | Edge-case flags, empty if clean |
| `claim_group_id` | string | Rows about the same claim share this ID; splits never separate a group |
| `split` | string | Time split: train / dev / test (`new` for rows added after the freeze). Provisional |
| `split_random` | string | Random split by claim group. Provisional |
| `schema_version` | string | 2.0 |

## Limitations

- **Mostly debunks.** Fact-checkers publish few TRUE verdicts, so almost every row is FALSE or MISLEADING. This is the source, not a collection error.
- **The evidence still hints at the label.** Verdict sentences are removed, but the investigation itself ("old video", "AI-made", "different context") stays, and each outlet's convention maps these types to FALSE or MISLEADING. Always report a keyword baseline and the majority baseline next to a model.
- **Some evidence still states the answer.** The rules and a separate check catch every case FIELD_RULES.md describes, but articles state their answer in more ways than the rules list. A random hand check (9 Dec 2026) found it in about 12% of benchmark rows (95% upper bound 25%). Report evidence-only and claim-only scores next to claim+evidence. Details: [DATASHEET.md](https://github.com/Nandansingh007/NepFakeV2/blob/main/DATASHEET.md), Known problems, item 8.
- **One row, one verdict.** An article that checks several claims gets one row with the outlet's overall verdict.
- **Weaker claims.** `claim_text` from the fallback sources (`lead`, `claim_section`, `headline`; mostly NepalFactCheck 2020) is weaker than `claim_box`.
- **Claim groups are a heuristic** (shared rare words within 30 days). They miss some cross-outlet pairs and join some unrelated claims.
- **Provisional splits.** Do not report numbers before the v2.0 freeze.

## Versions and how to report results

- **Live data** (`default` config, tagged `run-YYYY-MM-DD` every week): grows weekly. Do not report benchmark scores on it.
- **Benchmark `v2.0`**: frozen splits, released once after the hand check. Then: `load_dataset("Nandan007/NepFakeV2", "benchmark-v2.0", revision="v2.0")`. Until then that config does not exist.
- **Every score names the release and the split**, and comes with the majority baseline. Scorer: `python -m pipeline.evaluate` in the GitHub repo.
- Rows added after the freeze have `split = "new"`. Details: [VERSIONING.md](https://github.com/Nandansingh007/NepFakeV2/blob/main/VERSIONING.md).

## Personal and sensitive information

Rows quote public fact-checks. They name public figures (mostly politicians) and link to the posts and accounts that spread a claim, some of them private people. `claimant` repeats the names the fact-checker gives. Do not use the data to profile or target anyone named or linked. To have a row removed, open a GitHub issue with its `source_url`.

## Citation

Cite the release tag you used (`v2.0`, or a `run-` tag for live data), not the download date.

```bibtex
@dataset{singh2026nepfakev2,
  author    = {Singh, Nandan},
  title     = {NepFakeV2: A Live, auto-updating Dataset for Nepali Misinformation Detection},
  version   = {v2.0},
  year      = {2026},
  publisher = {Hugging Face},
  url       = {https://huggingface.co/datasets/Nandan007/NepFakeV2},
  note      = {Benchmark release v2.0. For live data, give the run-YYYY-MM-DD tag instead.}
}
```

## License

- **Data**: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- **Code**: [MIT](https://github.com/Nandansingh007/NepFakeV2/blob/main/LICENSE)

The CC BY 4.0 licence covers the labels, the metadata and the dataset's structure. The article text in `claim_text`, `evidence_text`, `headline` and `conclusion_text` is quoted from TechPana and NepalFactCheck, who keep its copyright; every row links to the original article. Rights holders can ask for removal through a GitHub issue.

GitHub: [github.com/Nandansingh007/NepFakeV2](https://github.com/Nandansingh007/NepFakeV2)
