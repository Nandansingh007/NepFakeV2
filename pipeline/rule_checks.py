# pipeline/rule_checks.py
# =============================================================================
# A separate check of every row against FIELD_RULES.md.
#
# The patterns here are written from the rule text and are NOT imported from
# the code that applies the rules (text_rules, evidence_cleaner,
# claim_extractor, the scrapers). If both shared one pattern, a sentence the
# pattern misses would be missed twice and the row would look clean.
# tests/test_rule_checks.py fails if this module imports that code.
#
# A row this check catches gets review code rule_check_failed, is listed in
# data/verify_by_hand.json with what was caught (rules_broken), and stays
# there until the code or the rule is fixed.
# =============================================================================

import re

# --- Word lists, copied from FIELD_RULES.md ---------------------------------
_L = "ऀ-ॣॱ-ॿ"                                    # Devanagari letters and signs


def _whole(w: str) -> str:
    return rf"(?<![{_L}]){w}(?![{_L}])"


# "Words" paragraph + evidence step 4: stems, whole words, "… सूचना", English
VERDICT = re.compile(
    "|".join([rf"(?<![{_L}]){w}" for w in ("मिथ्या", "भ्रामक", "अपुष्ट", "झुटो", "झूटो", "असत्य")]
             + [_whole("गलत"), _whole("भ्रम")])
    + r"|(?:सही|सत्य|साँचो)\s*सूचना"
    + r"|\b(?:misleading|false)\b", re.I)
# गलत is not a verdict in "गलत सूचना" (Words paragraph)
NOT_VERDICT = re.compile(r"गलत\s*सूचना")
# box-claim refusal list (claim_text step 1)
FINDING_WORD = re.compile(rf"(?<![{_L}])(?:पुरानो|नक्कली|फेक|एडिट|एआई[-\s]?निर्मित|एआई\s*सिर्जित)")
CLAIMANT_LABEL = re.compile(r"दा[वब][ीि]‍?\s*कर्ता|दा[वब]ी\s*गर्ने\s*[:ः]")
# a second "दावी :" heading glued into the claim (NFC writes two in a row)
BOX_HEADING_IN_CLAIM = re.compile(rf"(?<![{_L}])दा[वब]ी\s*[:ः]")
OUTLET = re.compile(r"नेपाल\s*फ्याक्ट\s*चेक|नेपालफ्याक्टचेक|टेकपाना|techpana|nepalfactcheck", re.I)
# evidence step 2: these lines end the article
CHROME_LINE = re.compile(r"(?m)^[ \t]*(?:प्रतिक्रिया दिनुहोस्|सम्बन्धित समाचार|टिप्पणीहरू"
                         r"|पछिल्लो अध्यावधिक\s*:)[ \t]*$")
# evidence step 3: the box. NFC "दावी : / दावीकर्ता : / तथ्य :", TechPana
# headings "दाबीकर्ता", "तथ्य" on their own line (TechPana's narrative
# "दाबीः" section heading is not its box, so दाबी alone is NFC only)
BOX_ANY = re.compile(r"(?m)^[ \t]*(?:तथ्य\s*/\s*निष्कर्ष\s*[:ः]|तथ्यजाँच\s*[:ः]"
                     r"|दा[वब][ीि]‍?\s*कर्ता[ \t]*(?:[:ः]|$)"
                     r"|तथ्य[ \t]*[:ः]?[ \t]*$(?!\n[ \t]*\?)|तथ्य\s*[:ः])")
#   (a lone "तथ्य" line followed by a "?" line is NFC's section heading "के हो / तथ्य / ?")
# the heading that opens the box ("तथ्यजाँच", "तथ्य जाँच", colon or not) as
# the last line of the evidence: the box must start there
BOX_HEADING_AT_END = re.compile(r"(?:^|\n)[ \t]*तथ्य\s*जाँच[ \t]*[:ः]?[ \t]*$")
BOX_NFC = re.compile(r"(?m)^[ \t]*दा[वब]ी(?:\s*गर्ने)?[ \t]*[:ः]")
# evidence step 4, bullet 2-3: outlet (or हाम्रो) + checking word + result verb
DESK_WHO = re.compile(r"\[OUTLET\]|हाम्रो")
DESK_CHECK = re.compile(r"तथ्य\s*जाँच|तथ्यजाँच|फ्याक्ट\s*चेक|अनुसन्धान|परीक्षण")
DESK_RESULT = re.compile(r"पुष्टि|ठहर|निष्कर्ष|(?:पाइएको|देखिएको|खुलेको)\s*छ")
# bullet 4: the post as subject + finding word + हो/हुन् at the end
POST = re.compile(r"भिडि[यओ]ो?|तस्बिर|तस्विर|फोटो|पोस्ट|सामग्री|अडियो")
FIND_FACT_WORD = re.compile(r"पुरानो|नक्कली|बनावटी|डिपफेक|डीपफेक|फेक|एडिट|(?<![{0}])एआई".format(_L))
ENDS_HO = re.compile(r"(?<![{0}])(?:हो|हुन्)\s*[।!]?\s*$".format(_L))
# what stays: a definition or a sentence about a tool
DEFINITION = re.compile(r"भनेको|(?:प्रविधि|मोडेल|टुल|उपकरण|सफ्टवेयर)\s*(?:हो|हुन्)\s*[।!]?\s*$")


def _sentences(text: str):
    return [s.strip() for s in re.split(r"(?<=[।?!])\s*|\n+", text or "") if s.strip()]


def _hit(rule: str, text: str) -> dict:
    return {"rule": rule, "text": re.sub(r"\s+", " ", text or "").strip()[:200]}


def check_row(row: dict, body_text: str = None) -> list[dict]:
    """Field rules one row breaks: [{"rule", "text"}], [] if none.
    `row` needs claim_text, claim_source, claimant, evidence_text,
    source_name. `body_text` (raw article) enables the claimant check."""
    out = []
    claim = row.get("claim_text") or ""
    source = row.get("claim_source") or ""
    ev = row.get("evidence_text") or ""
    nfc = row.get("source_name") == "nepalfactcheck"
    hand = source == "hand_checked"

    # --- claim_text, claimant ---
    if not hand:
        m = VERDICT.search(NOT_VERDICT.sub(" ", claim))
        if m:
            out.append(_hit("claim_verdict_word", claim))
        if source == "claim_box" and (FINDING_WORD.search(claim) or len(claim) < 15
                                      or len(claim) > 700 or len(claim.split()) < 3):
            out.append(_hit("box_claim_refused", claim))
        if CLAIMANT_LABEL.search(claim) or BOX_HEADING_IN_CLAIM.search(claim):
            out.append(_hit("claimant_in_claim", claim))
        if source == "headline_question" and "?" in claim:
            out.append(_hit("question_mark_in_claim", claim))
        if body_text is not None and row.get("claimant") and not CLAIMANT_LABEL.search(body_text):
            out.append(_hit("claimant_without_line", row.get("claimant")))

    # --- evidence_text ---
    m = CHROME_LINE.search(ev)
    if m:
        out.append(_hit("page_chrome_in_evidence", m.group(0)))
    m = (BOX_ANY.search(ev) or (BOX_NFC.search(ev) if nfc else None)
         or BOX_HEADING_AT_END.search(ev))
    if m:
        out.append(_hit("box_line_in_evidence", m.group(0)))
    for s in _sentences(ev):
        if VERDICT.search(NOT_VERDICT.sub(" ", s)):
            out.append(_hit("verdict_word_in_evidence", s))
        elif DESK_WHO.search(s) and DESK_CHECK.search(s) and DESK_RESULT.search(s):
            out.append(_hit("desk_result_in_evidence", s))
        elif (POST.search(s) and FIND_FACT_WORD.search(s) and ENDS_HO.search(s)
              and not DEFINITION.search(s)):
            out.append(_hit("finding_as_fact_in_evidence", s))
    m = re.search(r"https?://\S+", ev) or OUTLET.search(ev)
    if m:
        out.append(_hit("link_or_outlet_in_evidence", m.group(0)))
    return out
