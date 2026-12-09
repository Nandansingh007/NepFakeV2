"""
Test: the field rules of Dec 2026 (audit_8dec/FIELD_RULES.md).

  1. TechPana's new URLs (/ne/articles/<slug>/) are scraped, and an article
     seen under its old and new address is one article with its old ID
  2. the summary-box claim keeps negations (छैन, होइन) and may be 700 chars
  3. the sidebar is cut only at a heading line; TechPana box variants
  4. sentences that state the answer leave the evidence for conclusion_text
  5. an outlet naming two verdicts -> nfc_conflict / tp_conflict, out of
     the benchmark
  6. needs_review / review_reasons and data/verify_by_hand.json
"""
import json

import pytest


# -----------------------------------------------------------------------------
# 1. TechPana URLs
# -----------------------------------------------------------------------------

def test_old_and_new_techpana_url_are_one_article():
    from utils.helpers import canonical_url, techpana_slug
    old = "https://techpana.com/2026/159798/rabi-lamichhane-fake-ai-video"
    new = "https://techpana.com/ne/articles/rabi-lamichhane-fake-ai-video/"
    assert techpana_slug(old) == techpana_slug(new) == "rabi-lamichhane-fake-ai-video"
    assert canonical_url(old) == canonical_url(new)


def test_example_id_old_url_unchanged_new_url_stable():
    from schema.schema import make_example_id
    assert make_example_id("techpana", "https://techpana.com/2026/159798/slug") == "NF2_tp_159798"
    a = make_example_id("techpana", "https://techpana.com/ne/articles/new-slug/")
    b = make_example_id("techpana", "https://www.techpana.com/ne/articles/new-slug")
    assert a == b and a.startswith("NF2_tp_") and a != "NF2_tp_159798"


def test_dedup_keeps_old_numeric_id_for_new_url_copy():
    from schema.schema import NepFakeV2Example, make_example_id
    from pipeline.deduplicator import deduplicate

    def ex(url, scraped):
        return NepFakeV2Example(example_id=make_example_id("techpana", url), claim_text="c",
                                headline="h", verdict_label=1, verdict_label_text="FAKE",
                                label_fine="FALSE", label_source="conclusion",
                                evidence_text="e" * 400, conclusion_text="x",
                                source_name="techpana", source_url=url, date_scraped=scraped)
    kept = deduplicate([ex("https://techpana.com/2026/159798/slug", "2026-11-28"),
                        ex("https://techpana.com/ne/articles/slug/", "2026-12-14")])
    assert len(kept) == 1
    assert kept[0].example_id == "NF2_tp_159798"
    assert kept[0].source_url.endswith("/ne/articles/slug/")      # the newer copy


def test_listing_filter_accepts_new_urls(monkeypatch):
    from scrapers import techpana
    html = ('<div class="single_row"><div class="single_row-title">'
            '<a href="/ne/articles/fact-check-x/">x</a></div></div>'
            '<div class="single_row"><div class="single_row-title">'
            '<a href="https://techpana.com/2026/159000/old-y">y</a></div></div>')
    s = techpana.TechpanaScraper.__new__(techpana.TechpanaScraper)
    import logging
    s.logger = logging.getLogger("test")
    monkeypatch.setattr(s, "fetch_page", lambda url: html, raising=False)
    urls = [u for u, _ in s.get_article_links("p1")]
    assert "https://techpana.com/ne/articles/fact-check-x/" in urls
    assert "https://techpana.com/2026/159000/old-y" in urls


# -----------------------------------------------------------------------------
# 2. box claim
# -----------------------------------------------------------------------------

def test_box_claim_keeps_negation():
    from pipeline.claim_extractor import extract_claim
    body = ("x\nदावी :\nनेपालमा मोबाइलको लोकेसन पत्ता लगाउने प्रविधि छैन\n"
            "दावीकर्ता :\nगृहमन्त्री\nतथ्य :\nमिथ्या सूचना\n")
    assert extract_claim("nepalfactcheck", "शीर्षक", "", "", body) == \
        ("नेपालमा मोबाइलको लोकेसन पत्ता लगाउने प्रविधि छैन", "claim_box")


@pytest.mark.parametrize("claim", ["भाइरल भिडियो सात वर्ष पुरानो हो भन्ने दाबी गरियो",
                                   "नेताको भ्रामक भिडियो सामाजिक सञ्जालमा फैलियो"])
def test_box_claim_still_rejects_finding_and_verdict_words(claim):
    from pipeline.claim_extractor import box_claim_usable
    assert not box_claim_usable(claim)


def test_caption_quote_is_a_matched_pair():
    from pipeline.claim_extractor import TP_QUOTE
    text = "क्याप्सनमा ‘बालेनको पोस्टमा क-कसले 'लाइक, लभ...' रियाक्ट गरेछ भनेर हेर्नुहोस्’ लेखिएको"
    m = TP_QUOTE.search(text)
    assert next(g for g in m.groups() if g).endswith("भनेर हेर्नुहोस्")


# -----------------------------------------------------------------------------
# 3. sidebar and box variants
# -----------------------------------------------------------------------------

def test_sidebar_cut_only_at_heading_line():
    from scrapers.techpana import strip_sidebar
    text = ("लेख ।\nहामीले सम्बन्धित समाचारहरू खोज्ने प्रयास गर्‍यौँ ।\nविभिन्न टिप्पणीहरू भइरहेका छन् ।\n"
            "अनुसन्धान जारी ।\nपछिल्लो अध्यावधिक: फागुन २७, २०८२ २०:८\nसम्बन्धित समाचार\nअर्को लेख")
    out = strip_sidebar(text)
    assert "अनुसन्धान जारी" in out and "अर्को लेख" not in out and "अध्यावधिक" not in out


@pytest.mark.parametrize("box", [
    "दाबी:\nदाबीको वाक्य यहाँ लेखिएको छ नेताले भने\nदाबीकर्ता\nराम\nतथ्य\nफेला परेको तथ्य\nनिष्कर्ष\n",
    "दाबीकर्ता\nराम\nदाबी\nदाबीको वाक्य यहाँ लेखिएको छ नेताले भने\nतथ्य\nफेला परेको तथ्य\nनिष्कर्ष\n",
    "दाबी\nदाबीको वाक्य यहाँ लेखिएको छ नेताले भने\nदाबी‍कर्ता\nराम\nतथ्य\nफेला परेको तथ्य\nनिष्कर्ष\n",
])
def test_tp_box_variants(box):
    from pipeline.claim_extractor import tp_box
    body = "लिड ।\nदाबी\n" + "कथाको लामो भाग । " * 60 + "\n" + box
    b = tp_box(body)
    assert b["claim"] == "दाबीको वाक्य यहाँ लेखिएको छ नेताले भने"
    assert b["claimant"] == "राम"
    assert b["fact"] == "फेला परेको तथ्य"


def test_tp_fact_without_conclusion_heading_leaves_evidence():
    from pipeline.evidence_cleaner import clean_evidence
    body = ("काठमाडौँ । एउटा भिडिओ भाइरल छ ।\nदाबी\n" + "कथाको भाग । " * 40 +
            "\nदाबी\nनेताले भाषण गरेको भिडिओ\nदाबीकर्ता\nराम\nतथ्य\nभिडिओ अर्कै ठाउँको दृश्य देखिन्छ ।\n")
    ev, concl = clean_evidence("techpana", "फ्याक्टचेक: x", body)
    assert "अर्कै ठाउँको" not in ev and "अर्कै ठाउँको" in concl


# -----------------------------------------------------------------------------
# 4. the answer leaves the evidence
# -----------------------------------------------------------------------------

@pytest.mark.parametrize("sentence, kind", [
    ("तर नेपालफ्याक्टचेकले गरेको तथ्य जाँचका क्रममा उक्त भिडिओ एआई जेनेरेटेड भएको पुष्टि भएको छ ।", "desk"),
    ("तर, टेकपाना फ्याक्टचेक डेस्कको अनुसन्धानबाट उक्त तस्बिर सम्पादित रहेको पुष्टि भएको छ ।", "desk"),
    ("त्यो फेक, डिपफेक भिडियो हो।", "finding"),
    ("भाइरल भिडियो सात वर्ष पुरानो हो ।", "finding"),
    ("डिपफेक भनेको नक्कली भिडियो बनाउने प्रविधि हो।", ""),          # a definition
    ("प्रहरीले घटनाबारे थप अनुसन्धान गरिरहेको बताएको छ ।", ""),
])
def test_states_finding(sentence, kind):
    from pipeline.text_rules import states_finding
    assert states_finding(sentence) == kind


def test_answer_sentences_go_to_conclusion_text():
    from pipeline.evidence_cleaner import clean_evidence
    title = "शीर्षक"
    body = (f"मेनु\nतथ्यजाँच मिथ्या सूचना\n{title}\nलेखक\nमंसिर १५, २०८३\n{title}\n"
            "सामाजिक सञ्जालमा एउटा भिडिओ भाइरल छ ।\n"
            "तर नेपालफ्याक्टचेकले गरेको तथ्य जाँचमा उक्त भिडिओ एआई जेनेरेटेड भएको पुष्टि भएको छ ।\n"
            "हामीले भिडिओका फ्रेमहरू रिभर्स इमेज सर्चमा खोज्यौँ ।\n"
            "त्यसैले यस्तो प्रविधि उपलब्ध नभएको भन्ने दाबी\nमिथ्या\nछ।\n"
            "प्रतिक्रिया दिनुहोस्\n")
    ev, concl = clean_evidence("nepalfactcheck", title, body)
    assert "रिभर्स इमेज" in ev
    assert "एआई जेनेरेटेड" not in ev and "एआई जेनेरेटेड" in concl
    assert "भन्ने दाबी" not in ev and "मिथ्या" in concl          # whole broken sentence


# -----------------------------------------------------------------------------
# 5. label cross-check
# -----------------------------------------------------------------------------

def test_nfc_tag_vs_text():
    from scrapers.nepalfactcheck import tag_conflicts_with_text
    assert tag_conflicts_with_text("मिथ्या सूचना", "x\nतथ्यः भ्रामक सूचना\n")
    assert tag_conflicts_with_text("मिथ्या सूचना", "लिड। यो दावी भ्रामक देखिएको छ।")
    assert not tag_conflicts_with_text("मिथ्या सूचना", "x\nतथ्य : मिथ्या सूचना। …\n")
    assert not tag_conflicts_with_text("मिथ्या सूचना", "के यो दावी सही हो ? …")       # a question
    assert not tag_conflicts_with_text("मिथ्या सूचना", "त्यसैले उक्त दावी सही होइन।")  # negated


def test_tp_lead_vs_conclusion():
    from scrapers.techpana import lead_conflicts_with_conclusion
    body = ("मंसिर १, २०८३ १०:००\nतर, टेकपाना फ्याक्टचेक डेस्कको तथ्यजाँचमा यो दाबी झुटो पुष्टि भएको छ ।\n"
            "दाबी\nपोस्ट\nनिष्कर्ष\nभिडिओ भ्रामक हो ।\n")
    assert lead_conflicts_with_conclusion(body, "भ्रामक", "conclusion")
    assert not lead_conflicts_with_conclusion(body, "मिथ्या", "conclusion")
    assert not lead_conflicts_with_conclusion(body, "मिथ्या", "summary")


@pytest.mark.data
def test_conflict_rows_are_out_of_the_benchmark(normalized):
    rows = [e for e in normalized if e.label_source in ("nfc_conflict", "tp_conflict")]
    assert rows and not any(e.in_main_benchmark for e in rows)
    assert all("label_conflict" in e.review_reasons for e in rows)


# -----------------------------------------------------------------------------
# 6. needs_review and verify_by_hand.json
# -----------------------------------------------------------------------------

def test_review_codes():
    from pipeline.normalizer import review_codes
    long_ev = "हामीले भिडिओ खोज्यौँ । " * 30
    assert review_codes("conclusion", "नेताले संसदमा भाषण गरे", "claim_box", long_ev) == ""
    assert review_codes("tp_conflict", "नेताले संसदमा भाषण गरे", "claim_box", long_ev) == "label_conflict"
    assert review_codes("nfc_header", "नेताले संसदमा भाषण गरे", "headline", long_ev) == "claim_weak"
    assert review_codes("nfc_header", "नेताले संसदमा भाषण गरे", "claim_box",
                        long_ev + "\nतथ्य : भिडिओ पुरानो") == "contract_violation"
    assert review_codes("nfc_header", "नेताले संसदमा भाषण गरे", "claim_box", "छोटो") == "evidence_short"
    # NFC's section heading "के हो / तथ्य / ?" is not a box line
    assert review_codes("nfc_header", "नेताले संसदमा भाषण गरे", "claim_box",
                        long_ev + "\nके हो\nतथ्य\n?\nथप") == ""


@pytest.mark.data
def test_verify_by_hand_lists_exactly_the_flagged_rows():
    from pathlib import Path
    import pandas as pd
    path = Path("data/verify_by_hand.json")
    if not path.exists():
        pytest.skip("data/verify_by_hand.json not built yet (python -m pipeline.rebuild)")
    df = pd.read_csv("data/nepfakev2.csv", keep_default_na=False)
    flagged = set(df.loc[df.needs_review.astype(str) == "True", "example_id"])
    listed = {r["example_id"] for r in json.loads(path.read_text(encoding="utf-8"))}
    assert listed == flagged
    assert not (df.needs_review.astype(str).eq("True") & df.in_main_benchmark.astype(str).eq("True")).any()


@pytest.mark.data
def test_hand_label_clears_the_label_codes(normalized):
    # a hand label sets label_source hand_checked, which no label code flags
    from pipeline.normalizer import review_codes
    for e in normalized:
        if e.label_source == "hand_checked":
            assert "label_" not in review_codes(e.label_source, e.claim_text,
                                                e.claim_source, e.evidence_text)
