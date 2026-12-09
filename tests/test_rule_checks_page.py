"""
The page-level checks (pipeline/rule_checks.check_page, Dec 2026): every
rule in FIELD_RULES.md that needs the raw article has a check, and a hit
changes no field, it only sends the row to verify_by_hand.json.
"""
import json
from pathlib import Path

import pytest

from pipeline.rule_checks import check_page, normalise, review_code, verdicts

T = "के यो भिडियो नेपालको हो?"


def nfc_body(lead, box_fact="भ्रामक सूचना। भिडियो भारतको हो।", tag="भ्रामक सूचना"):
    return (f"☰\n×\n{tag}   तथ्यजाँच   बागमती\n{T}\nHome\nलेखक\nपुस ४, २०८२\n{T}\n"
            f"{lead}\nके हो दावी ?\nफेसबुकमा एउटा भिडियो राखिएको छ जसलाई धेरैले हेरेका छन्।\n"
            f"तथ्यजाँच\nदावी :\nभिडियो नेपालको पहिरोको हो भन्ने दावी गरिएको छ।\n"
            f"दावीकर्ता :\nफेसबुक पेज।\nतथ्य :\n{box_fact}\nप्रतिक्रिया दिनुहोस्")


def row(**kw):
    r = {"claim_text": "भिडियो नेपालको पहिरोको हो भन्ने दावी गरिएको छ", "claim_source": "claim_box",
         "claimant": "फेसबुक पेज", "evidence_text": "", "conclusion_text": "तथ्य : भ्रामक",
         "label_fine": "MISLEADING", "label_source": "nfc_header", "source_name": "nepalfactcheck"}
    r.update(kw)
    return r


def rules(r, body):
    return {h["rule"] for h in check_page(r, T, body)}


def test_normalise_two_sign_o_and_lone_danda():
    assert normalise("भिडियो भारतकाे हाे\n।") == "भिडियो भारतको हो।"


@pytest.mark.parametrize("text, want", [
    ("यो दाबी मिथ्या हो", {"FALSE"}), ("दाबी गलत हो", {"FALSE"}),
    ("गलत व्याख्या गरिएको", {"MISLEADING"}), ("घटना सत्य भए तापनि", set()),
    ("दाबी सही होइन", set()), ("गलत सूचना फैलियो", set()),
])
def test_verdict_words(text, want):
    assert verdicts(text) == want


def test_lead_answer_left_in_evidence_is_caught():
    lead = "फेसबुकमा भिडियो भाइरल भएको छ।\nतर, हाम्रो तथ्यजाँचमा उक्त भिडियो भ्रामक पाइयो। भिडियो नेपालको नभई भारतको हो।"
    ev = "फेसबुकमा भिडियो भाइरल भएको छ।\nभिडियो नेपालको नभई भारतको हो।\nके हो दावी ?\nफेसबुकमा एउटा भिडियो राखिएको छ जसलाई धेरैले हेरेका छन्।"
    assert "lead_answer_in_evidence" in rules(row(evidence_text=ev), nfc_body(lead))
    ev_ok = ev.replace("भिडियो नेपालको नभई भारतको हो।\n", "")
    assert "lead_answer_in_evidence" not in rules(row(evidence_text=ev_ok), nfc_body(lead))


def test_second_reading_and_tag():
    body = nfc_body("फेसबुकमा भिडियो भाइरल भएको छ।", box_fact="मिथ्या सूचना। भिडियो भारतको हो।")
    assert "second_reading_differs" in rules(row(), body)
    assert "label_not_tag" in rules(row(label_fine="FALSE"), body)
    assert review_code("label_not_tag") == "label_check"


def test_empty_conclusion_and_multi_claim():
    body = nfc_body("फेसबुकमा भिडियो भाइरल भएको छ।")
    assert "conclusion_empty" in rules(row(conclusion_text=""), body)
    multi = body.replace("तथ्य :\n", "दाबी २ को तथ्य:\nअर्को भिडियो पनि पुरानो हो।\nतथ्य :\n")
    assert "multi_claim" in rules(row(), multi)
    assert review_code("multi_claim") == "multi_claim"


def test_true_label_needs_a_claim_sentence():
    body = ("फ्याक्टचेक: प्रचण्ड\nलेखक\nभदौ २१, २०८३ १५:५५\nतर, टेकपानाको तथ्यजाँचमा फोटो एआई निर्मित पाइयो।\n"
            "दाबी\nप्रचण्ड लडेको फोटो सार्वजनिक भयो।\nतथ्य\nफोटो एआई हो।\nनिष्कर्ष\nलडेको समाचार सत्य हो। "
            "तर भाइरल फोटो एआईले बनाएको हो।\nप्रतिक्रिया")
    r = row(source_name="techpana", label_fine="TRUE", label_source="conclusion",
            claim_text="प्रचण्ड लडेको फोटो सार्वजनिक भयो", claimant="")
    assert "true_label_unsupported" in {h["rule"] for h in check_page(r, "फ्याक्टचेक: प्रचण्ड", body)}


def test_a_hand_label_settles_label_and_multi_claim_checks():
    body = nfc_body("x", box_fact="मिथ्या सूचना।").replace("तथ्य :\n", "दाबी २ को तथ्य:\nअर्को।\nतथ्य :\n")
    got = rules(row(label_source="hand_checked"), body)
    assert not got & {"second_reading_differs", "label_not_tag", "multi_claim"}


@pytest.mark.data
def test_decision_log_has_snapshot_for_every_row():
    for line in Path("data/decisions.jsonl").read_text(encoding="utf-8").splitlines():
        snap = json.loads(line)["snapshot"]
        assert snap["used"] in snap["normalized_copies"] and snap["rule"]


def test_lead_naming_a_second_verdict_is_a_conflict():
    body = ("फ्याक्टचेक: हिमानी\nलेखक\nचैत १०, २०८१ १०:१०\nपोस्ट भाइरल छ।\n"
            "तर, टेकपाना फ्याक्टचेकले सो दाबी भ्रामक भएको निष्कर्ष निकालेको छ। "
            "उनले आह्वान गरेको दाबी मिथ्या भएको टेकपानाको फ्याक्टचेकबाट पुष्टि भएको छ।\n"
            "दाबी\nहिमानीले सहयोग मागिन्।\nतथ्य\nपेज नक्कली हो।\nनिष्कर्ष\nजानकारी भ्रामक हो।\nप्रतिक्रिया")
    r = row(source_name="techpana", label_fine="MISLEADING", label_source="conclusion",
            claim_text="हिमानीले सहयोग मागिन् भन्ने पोस्ट", claimant="")
    assert "second_reading_differs" in {h["rule"] for h in check_page(r, "फ्याक्टचेक: हिमानी", body)}


# ---- round 3 (flag only): open outlet-result check, joined view, closing sentence ----
from pipeline.rule_checks import check_row, joined


def ev_rules(ev, source="nepalfactcheck"):
    return {h["rule"] for h in check_row({"claim_text": "भिडियो नेपालको हो", "claim_source": "claim_box",
                                          "claimant": "", "evidence_text": ev, "source_name": source})}


@pytest.mark.parametrize("sentence", [
    "तर हाम्रो तथ्य जाँचका क्रममा यस्तो पोस्ट अनलाइनखबरमा प्रकाशन भएको देखिएन।",
    "तर, हाम्रो तथ्य जाँचले भने देशभर हिमपातको सम्भावना नरहेको देखाएको छ।",
    "तर [OUTLET]ले गरेको तथ्यजाँचमा उक्त दावी तोडमोड गरेर प्रस्तुत गरिएको देखिन्छ।",
    "तर [OUTLET]ले तथ्य-जाँच गर्दा किसानको मृत्यु बेहोस भएर भएको पत्ता लागेको छ ।",
    "टेकपामा फ्याक्टचेकले उक्त भिडिओ भारतको भएको पत्ता लगाएको छ ।",
])
def test_outlet_result_in_any_words_is_flagged(sentence):
    assert "desk_result_open" in ev_rules(f"फेसबुकमा भिडियो भाइरल छ।\n{sentence}")


@pytest.mark.parametrize("sentence", [
    "[OUTLET] फ्याक्टचेक डेस्कले यस विषयमा अनुसन्धान गर्न किवर्ड सर्च गर्यो ।",
    "यो तथ्यजाँच गर्ने समयसम्म भिडिओमा २ हजार प्रतिक्रिया भएको छ।",
    "यो विषयको तथ्यजाँच गर्न अनुरोध आएकाले हामीले तथ्यजाँच गरेका छौँ।",
    "तथ्य जाँचको क्रममा हामीले कुनै समाचार फेला पार्न सकेनौँ।",
])
def test_steps_and_counts_are_not_flagged(sentence):
    assert "desk_result_open" not in ev_rules(f"फेसबुकमा भिडियो भाइरल छ।\n{sentence}")


def test_sentence_split_over_lines_is_read_whole():
    ev = "अनुरोध आयो।\nहाम्रो तथ्य जाँचले\nयो वेबसाइट आधिकारिक नभएको ठहर गरेको छ।"
    assert joined(ev).endswith("हाम्रो तथ्य जाँचले यो वेबसाइट आधिकारिक नभएको ठहर गरेको छ।")
    assert "desk_result_in_evidence" in ev_rules(ev)


def test_orphan_tail_and_inflected_finding_word():
    assert "orphan_result_tail" in ev_rules("भिडियो भाइरल छ।\nरहेको पुष्टि भएको छ।")
    assert "finding_as_fact_in_evidence" in ev_rules(
        "यसरी भाइरल बनाइएका दुवै भिडिओ नेपालका नभई भियतनामका पुराना भिडिओहरू हुन् ।")


def test_nfc_closing_sentence_names_another_verdict():
    co = "तर हामीले तथ्य जाँच गर्दा यो दावी मिथ्या देखिएको छ।\nतसर्थ प्रयोगकर्ताले गरेको दावी भ्रामक छ।\nतथ्यजाँच\nदावी :\nx"
    r = row(label_fine="FALSE", conclusion_text=co)
    hits = {h["rule"] for h in check_page(r, T, nfc_body("लेख", box_fact="मिथ्या सूचना। भिडियो भारतको हो।",
                                                         tag="मिथ्या सूचना"))}
    assert "closing_verdict_differs" in hits and review_code("closing_verdict_differs") == "label_check"
    ok = row(label_fine="FALSE", conclusion_text="यो दावी मिथ्या छ।\nतथ्यजाँच\nदावी :\nx")
    assert "closing_verdict_differs" not in {h["rule"] for h in check_page(
        ok, T, nfc_body("लेख", box_fact="मिथ्या सूचना। भिडियो भारतको हो।", tag="मिथ्या सूचना"))}


# ---- NFC's Nepali name masked ----
def test_nfc_nepali_name_is_masked():
    from pipeline.evidence_cleaner import mask_shortcuts
    for name in ("नेपाल तथ्य जाँच", "नेपाल तथ्यजाँच", "नेपालतथ्यजाँच", "नेपाल तथ्य-जाँच"):
        assert mask_shortcuts(f"यसबारे {name}ले सोध्यो।") == "यसबारे [OUTLET]ले सोध्यो।"
