# tests/test_audit_9dec.py
# Rules added after the independent audit of 9 Dec 2026 (FIELD_RULES.md):
# desk sentences in any word order, the lead's answer sentences, NFC
# claimant spellings, the NFC/TechPana verdict cross-checks, decisions.jsonl.
import json
from pathlib import Path

import pytest


# --- evidence: the answer leaves -------------------------------------------

@pytest.mark.parametrize("sentence", [
    "तर टेकपाना फ्याक्टचेकका क्रममा उक्त तस्विर एआईबाट तयार गरी भाइरल बनाइएको पुष्टि भएको छ ।",
    "तर टेकपानाले तथ्यजाँच गर्ने क्रममा उक्त भिडिओ डिपफेक भएको पाइएको छ ।",
    "ती भिडिओहरूको टेकपाना फ्याक्टचेक डेस्कले अनुसन्धान गर्ने क्रममा एउटा भिडिओ अमेरिकाको भएको पुष्टि भयो ।",
    "तर, हाम्रो तथ्य यो भिडियो नेपालको नभई भारतको भएको पुष्टि गरेको छ।",
])
def test_desk_sentence_in_any_word_order(sentence):
    from pipeline.text_rules import states_finding
    assert states_finding(sentence) == "desk"


@pytest.mark.parametrize("sentence", [
    "उक्त भिडिओ पनि एआईले नै तयार पारेको हो ।",
    "यस भिडियोका दृश्यहरू गुगल एआई (Google AI) को प्रयोग गरेर परिमार्जन गरिएका वा बनाइएका हुन्।",
    "जेमिनाईका अनुसार यो तस्बिरको अधिकांश हिस्सा गुगल एआईबाट तयार भएको हो ।",
])
def test_made_by_ai_is_a_finding(sentence):
    from pipeline.text_rules import states_finding
    assert states_finding(sentence) == "finding"


@pytest.mark.parametrize("sentence", [
    "हामीले उक्त तस्बिर एआई डिटेक्सन टुलमा जाँच गर्‍यौँ ।",     # a step, no copula
    "एआई भनेको कृत्रिम बुद्धिमत्ता हो ।",                       # a definition
    "भिओ गुगलको जेनेरेटिभ एआई भिडिओ मोडेल हो ।",               # describes a tool
])
def test_ai_step_or_definition_stays(sentence):
    from pipeline.text_rules import states_finding
    assert states_finding(sentence) == ""


@pytest.mark.parametrize("sentence", [
    "टेकपानाले उक्त दाबीको सत्यता जाँच गरेको छ ।",          # no result
    "हामीले भिडिओका फ्रेमहरू रिभर्स इमेज सर्चमा खोज्यौँ ।",   # a step
])
def test_not_a_desk_sentence(sentence):
    from pipeline.text_rules import states_finding
    assert states_finding(sentence) == ""


def _nfc_body(lead_after_desk: str) -> tuple[str, str]:
    title = "भाइरल भिडियोको तथ्य"
    body = (f"मेनु\nतथ्यजाँच भ्रामक सूचना\n{title}\nलेखक\nमंसिर १५, २०८३\n{title}\n"
            "सामाजिक सञ्जालमा एउटा भिडिओ भाइरल छ ।\n"
            "तर नेपालफ्याक्टचेकको तथ्यजाँचमा उक्त भिडिओ पुरानो भएको पुष्टि भएको छ ।\n"
            f"{lead_after_desk}\n"
            "के हो दाबी ?\n"
            "फेसबुक प्रयोगकर्ताले भिडिओ राखेका छन् ।\n"
            "प्रतिक्रिया दिनुहोस्\n")
    return title, body


def test_lead_answer_sentence_goes_to_conclusion():
    from pipeline.evidence_cleaner import clean_evidence_logged
    title, body = _nfc_body("भिडियो नेपालको नभई भारतको हो।")
    ev, concl, log = clean_evidence_logged("nepalfactcheck", title, body)
    assert "भारतको हो" not in ev and "भारतको हो" in concl
    assert "फेसबुक प्रयोगकर्ताले" in ev                      # after the heading: kept
    assert [r["reason"] for r in log if "भारतको" in r["text"]] == ["lead_answer"]


def test_lead_background_sentence_stays():
    from pipeline.evidence_cleaner import clean_evidence_logged
    title, body = _nfc_body("उक्त घटनामा प्रहरीले दुई जनालाई पक्राउ गरेको थियो ।")
    ev, _, _ = clean_evidence_logged("nepalfactcheck", title, body)
    assert "पक्राउ गरेको थियो" in ev


# --- NFC box: claim and claimant --------------------------------------------

@pytest.mark.parametrize("label", ["दावी कर्ता", "दाविकर्ताः", "दावी गर्ने :", "दावीकर्ता :"])
def test_nfc_claimant_spellings(label):
    from pipeline.claim_extractor import nfc_claim_box, nfc_claimant
    sep = "" if label.rstrip().endswith((":", "ः")) else "\n:"
    body = (f"\nदावी :\nबालेनको घरमा रुपैयाँ ओसारपसार भएको भन्दै भाइरल फोटो।\n"
            f"{label}{sep} देब बहादुर थापा नामक फेसबुक पेज।\nतथ्य :\nमिथ्या सूचना । …\n")
    assert nfc_claim_box(body) == "बालेनको घरमा रुपैयाँ ओसारपसार भएको भन्दै भाइरल फोटो"
    assert nfc_claimant(body) == "देब बहादुर थापा नामक फेसबुक पेज"


def test_nfc_two_claim_headings_in_a_row():
    """b113593a4a: the claimant written under a second "दाबी :"."""
    from pipeline.claim_extractor import nfc_claim_box
    body = ("\nदाबी :\nनुवाकोटमा रास्वपा लखेटिएको भन्दै भाइरल भिडियो ।\n"
            "दाबी :\nRai_राई नामक फेसबुक पेज\nतथ्य :\nभ्रामक । …\n")
    assert nfc_claim_box(body) == "नुवाकोटमा रास्वपा लखेटिएको भन्दै भाइरल भिडियो"


# --- verdict cross-checks ---------------------------------------------------

@pytest.mark.parametrize("text, expected", [
    ("\nतथ्य/निष्कर्ष :\nमिथ्या सूचना (False)। …", {"मिथ्या सूचना"}),
    ("\nतथ्यजाँच :\nभ्रामक (Misleading) । …", {"भ्रामक सूचना"}),
    ("\nतथ्य\n: भ्रामक सूचना। …", {"भ्रामक सूचना"}),
    ("\nतथ्य/निष्कर्ष :\nआंशिक रूपमा सही तर सन्दर्भ अपूर्ण।", set()),
    ("तर प्रधानमन्त्री ओलीको यो दावी गलत छ।", {"मिथ्या सूचना"}),
    ("उक्त दावी गलत सन्दर्भमा फैलाइएको हो।", set()),
])
def test_nfc_second_statement(text, expected):
    from scrapers.nepalfactcheck import text_verdicts
    assert text_verdicts(text) == expected


def test_tp_mixed_conclusion_checked_against_lead():
    from scrapers.techpana import lead_conflicts_with_conclusion
    body = ("शीर्षक\nलेखक\nफागुन ५, २०८२ १६:५२\nकाठमाडौँ । भिडिओ भाइरल छ ।\n"
            "तर टेकपाना फ्याक्टचेक डेस्कको अनुसन्धानबाट उक्त दाबी मिथ्या रहेको पुष्टि भएको छ ।\n"
            "दाबी\nफेसबुकमा …\nनिष्कर्ष\nउक्त दाबी भ्रामक तथा मिथ्या हो ।\n")
    assert lead_conflicts_with_conclusion(body, "भ्रामक", "conclusion_mixed")
    assert not lead_conflicts_with_conclusion(body, "मिथ्या", "conclusion")


# --- data: the rules hold on every row --------------------------------------

@pytest.fixture(scope="module")
def rows():
    path = Path("data/nepfakev2.json")
    if not path.exists():
        pytest.skip("no data")
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.data
def test_no_desk_sentence_in_benchmark_evidence(rows):
    from pipeline.text_rules import split_sentences, states_finding
    bad = [(r["example_id"], s) for r in rows if r["in_main_benchmark"]
           for s in split_sentences(r["evidence_text"]) if states_finding(s) == "desk"]
    assert not bad, bad[:5]


@pytest.mark.data
def test_no_claimant_label_in_claim_text(rows):
    import re
    bad = [r["example_id"] for r in rows
           if re.search(r"दा[वब][ीि]\s*कर्ता|दा[वब]ी\s*गर्ने\s*[:ः]|(?:^|\s)दा[वब]ी\s*[:ः]", r["claim_text"])]
    assert not bad, bad


@pytest.mark.data
def test_decisions_log_has_one_line_per_row(rows):
    path = Path("data/decisions.jsonl")
    log = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert [x["example_id"] for x in log] == sorted(r["example_id"] for r in rows)
    by_id = {r["example_id"]: r for r in rows}
    reasons = {"verdict", "desk", "finding", "fragment", "lead_answer", "box"}
    for x in log:
        r = by_id[x["example_id"]]
        assert x["label"]["label_source"] == r["label_source"]
        assert x["claim"] and x["claim"][-1]["refused"] == ""
        assert x["claim"][-1]["step"] == r["claim_source"]
        assert {e["reason"] for e in x["evidence_removed"]} <= reasons
        assert x["review_reasons"] == r["review_reasons"]
        assert x["benchmark_exclusion_reason"] == r["benchmark_exclusion_reason"]
