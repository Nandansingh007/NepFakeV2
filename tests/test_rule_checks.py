"""
The separate check against FIELD_RULES.md (pipeline/rule_checks.py).
A row it catches is sent to data/verify_by_hand.json (rule_check_failed).
"""
import ast
import json
from pathlib import Path

import pandas as pd
import pytest

from pipeline import rule_checks
from pipeline.rule_checks import check_row

APPLYING_CODE = {"pipeline.text_rules", "pipeline.evidence_cleaner", "pipeline.claim_extractor",
                 "pipeline.normalizer", "scrapers", "scrapers.nepalfactcheck", "scrapers.techpana"}


def test_check_shares_no_code_with_the_pipeline():
    tree = ast.parse(Path(rule_checks.__file__).read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported |= {node.module or ""} | {f"{node.module}.{a.name}" for a in node.names}
    assert not imported & APPLYING_CODE


def _ev(sentence, source="nepalfactcheck"):
    row = {"evidence_text": "अनुसन्धानको सुरुवात।\n" + sentence + "\nअर्को वाक्य।",
           "source_name": source, "claim_text": "एउटा लामो दाबी यहाँ लेखिएको छ",
           "claim_source": "claim_box"}
    return {h["rule"] for h in check_row(row)}


# FIELD_RULES.md's own examples of what must leave the evidence
@pytest.mark.parametrize("sentence, rule", [
    ("यो दाबी मिथ्या रहेको छ।", "verdict_word_in_evidence"),
    ("तर [OUTLET] फ्याक्टचेकका क्रममा उक्त तस्विर एआईबाट तयार भएको पुष्टि भएको छ।",
     "desk_result_in_evidence"),
    ("हाम्रो अनुसन्धानमा उक्त फोटो एडिट गरिएको पाइएको छ।", "desk_result_in_evidence"),
    ("उक्त भिडियो सात वर्ष पुरानो हो।", "finding_as_fact_in_evidence"),
    ("उक्त भिडिओ पनि एआईले नै तयार पारेको हो।", "finding_as_fact_in_evidence"),
    ("तथ्य : मिथ्या सूचना", "box_line_in_evidence"),
    ("तथ्यजाँचः", "box_line_in_evidence"),
    ("सम्बन्धित समाचार", "page_chrome_in_evidence"),
    ("नेपालफ्याक्टचेकले खोज्यो।", "link_or_outlet_in_evidence"),
])
def test_rule_examples_are_caught(sentence, rule):
    assert rule in _ev(sentence)


# ... and of what stays
@pytest.mark.parametrize("sentence", [
    "डिपफेक भनेको एआईबाट बनाइएको नक्कली भिडियो हो।",
    "यो फोटो एआई प्रयोग हुने प्रविधि हो।",
    "दाबीकर्ताहरूले फोटो सेयर गरेका छन्।",
    "गलत सूचना फैलाउनु अपराध हो।",
    "के हो\nतथ्य\n?",
])
def test_what_stays_is_not_caught(sentence):
    assert not _ev(sentence)


@pytest.mark.parametrize("claim, source, rule", [
    ("यो भिडियो मिथ्या हो भन्दै सेयर", "lead", "claim_verdict_word"),
    ("पुरानो फोटो सेयर गरिएको", "claim_box", "box_claim_refused"),
    ("भिडियो भाइरल। दावी कर्ता : फेसबुक पेज", "claim_box", "claimant_in_claim"),
    ("भिडियो भाइरल । दाबी : Rai_राई नामक फेसबुक पेज", "claim_box", "claimant_in_claim"),
])
def test_claim_rules(claim, source, rule):
    row = {"claim_text": claim, "claim_source": source, "evidence_text": "",
           "source_name": "nepalfactcheck"}
    assert rule in {h["rule"] for h in check_row(row)}


@pytest.mark.data
def test_every_caught_row_is_sent_to_hand_check():
    d = pd.read_csv("data/nepfakev2.csv", keep_default_na=False)
    log = {json.loads(l)["example_id"]: json.loads(l)
           for l in Path("data/decisions.jsonl").read_text(encoding="utf-8").splitlines()}
    listed = {r["example_id"] for r in
              json.loads(Path("data/verify_by_hand.json").read_text(encoding="utf-8"))}
    for r in d.to_dict("records"):
        broken = log[r["example_id"]]["rules_broken"]
        if check_row(r):                    # field-only rules: always in the log
            assert broken, r["example_id"]
        for h in broken:                    # every hit, field or page, reaches the hand list
            assert rule_checks.review_code(h["rule"]) in r["review_reasons"], r["example_id"]
            assert r["example_id"] in listed and r["in_main_benchmark"] is not True


# --- the heading that opens the box (rule check, 9 Dec 2026) -------------------
@pytest.mark.parametrize("heading", ["तथ्यजाँचः", "तथ्यजाँच", "तथ्य जाँच :"])
def test_box_opening_heading_goes_with_the_box(heading):
    from pipeline.evidence_cleaner import clean_evidence_logged
    title = "के यो भिडियो नेपालको हो?"
    body = (f"मेनु\n{title}\nलेखक\n{title}\n"
            "हामीले उक्त भिडियोको किफ्रेम रिभर्स इमेज सर्च गर्‍यौँ र धेरै स्रोतहरू हेर्‍यौँ।\n"
            f"{heading}\nदावी :\nभिडियो नेपालको हो।\nदावीकर्ता :\nफेसबुक पेज\n"
            "तथ्य : मिथ्या सूचना।\nप्रतिक्रिया दिनुहोस्")
    evidence, conclusion, _ = clean_evidence_logged("nepalfactcheck", title, body)
    assert "जाँच" not in evidence
    assert conclusion.startswith(heading)


@pytest.mark.parametrize("heading", ["तथ्यजाँच", "तथ्य जाँच :"])
def test_box_opening_heading_left_at_the_end_is_caught(heading):
    assert "box_line_in_evidence" in {h["rule"] for h in check_row(
        {"evidence_text": "हामीले खोज्यौँ।\n" + heading, "source_name": "techpana"})}


@pytest.mark.data
def test_no_evidence_ends_with_the_box_heading():
    d = pd.read_csv("data/nepfakev2.csv", keep_default_na=False)
    bad = d[d.evidence_text.str.contains(r"(?:^|\n)[ \t]*तथ्य\s*जाँच[ \t]*[:ः]?[ \t]*$", regex=True)]
    assert bad.empty, list(bad.example_id)
