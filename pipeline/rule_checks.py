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
OUTLET = re.compile(r"नेपाल\s*फ्याक्ट\s*चेक|नेपालफ्याक्टचेक|टेकपाना|techpana|nepalfactcheck"
                    r"|नेपाल\s*तथ्य\s*-?\s*जाँ+च", re.I)
# evidence step 2: these lines end the article
CHROME_LINE = re.compile(r"(?m)^[ \t]*(?:प्रतिक्रिया दिनुहोस्|सम्बन्धित समाचार|टिप्पणीहरू"
                         r"|ट्रेन्डिङ समाचार|पछिल्ला अपडेट|सबैभन्दा धेरै हेरिएको"
                         r"|अहिलेसम्म गरिएका तथ्यजाँच सङ्ख्या|पछिल्लो अध्यावधिक\s*:.*)[ \t]*$")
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
FIND_FACT_WORD = re.compile(r"पुरान[ोाी]|नक्कली|बनावटी|डिपफेक|डीपफेक|फेक|एडिट|(?<![{0}])एआई".format(_L))
ENDS_HO = re.compile(r"(?<![{0}])(?:हो|हुन्)\s*[।!]?\s*$".format(_L))
# what stays: a definition or a sentence about a tool
DEFINITION = re.compile(r"भनेको|(?:प्रविधि|मोडेल|टुल|उपकरण|सफ्टवेयर)\s*(?:हो|हुन्)\s*[।!]?\s*$")

# Step 4, "in any other words" (flag only): the outlet, the check, a result in any verb form
OPEN_WHO = re.compile(r"\[OUTLET\]|हाम्रो|हामीले\s*गरेको|टेकपा[^\s।]*|नेपाल\s*फ्याक्ट\s*-?\s*चेक|नेपाल\s*तथ्य\s*-?\s*जाँ+च")
#   the check named as the place of the result: "…तथ्यजाँचमा/बाट/ले/अनुसार", "…का क्रममा", "… गर्दा"
OPEN_CHECK = re.compile(r"(?:तथ्य\s*-?\s*जाँ+च|फ्याक्ट\s*-?\s*चेक|अनुसन्धान|परीक्षण)"
                        r"(?:मा|बाट|ले|अनुसार|\s*अनुसार|(?:का|को)\s*क्रममा|\s*गर्दा)(?![{0}])".format(_L))
#   a result, in any tense or polarity
OPEN_RESULT = re.compile(r"पुष्टि|ठहर|निष्कर्ष|पत्ता\s*ल[ाग]|देखि|देखा|पाइ|भेटि|खुल|प्रमाणित"
                         r"|(?<![{0}])(?:छैन|होइन|होइनन्|नभई|हो|हुन्)(?![{0}])".format(_L))
#   what is a step of the work, a request, a reach count, a source speaking or background
OPEN_STEP = re.compile(
    r"(?:यौँ|यौं|यौ|छौँ|छौं|छौ|नौँ|नौं|यौँ)\s*[।!]?\s*$"
    r"|(?<![{0}])(?:थियो|थिए|थिइन्|बताए|बताइन्|बताउँछन्|बताउनुभयो|भने|भनिन्)\s*[।!]?\s*$"
    r"|अनुरोध|गर्न(?:का|को)?\s*(?:लागि|निम्ति)|सम्म(?:मा)?(?![{0}])"
    r"|(?:तथ्य\s*-?\s*जाँ+च|फ्याक्ट\s*-?\s*चेक)\S*\s*(?:गरेका|गरिसकेको|गरेको)\s*(?:छौँ|छौं|छ|हो)\s*[।]?\s*$"
    r"|सम्पर्क\s*गर्दा|क्रममा\s*हामीले|अघि\s*बढा".format(_L))
#   a left-over tail of a removed sentence that carries the result
ORPHAN_TAIL = re.compile(r"^(?:रहेको|भएको|गरेको|गरिएको|देखिएको|पाइएको|हुने|नभएको|नरहेको)\s")
TAIL_RESULT = re.compile(r"पुष्टि|ठहर|प्रमाणित")


def normalise(text: str) -> str:
    """The view every check reads (FIELD_RULES.md, "Text the checks read").
    Only the checks use it; the fields themselves are not changed.
      - "ो" / "ौ" typed as two signs (ा + े, ा + ै) -> one sign, so "हाे" is "हो"
      - zero-width joiners removed
      - a danda (।) alone on a line joins the line before it"""
    t = (text or "").replace("\u093e\u0947", "\u094b").replace("\u093e\u0948", "\u094c")
    t = t.replace("\u200d", "").replace("\u200c", "").replace("\xa0", " ")
    return re.sub(r"[ \t]*\n[ \t]*(?=[।|])", "", t)


def joined(text: str) -> str:
    """The joined view (FIELD_RULES.md, "Text the checks read"): a line that does
    not end in । ? ! or a colon is joined to the next line, because the page puts
    bold or linked words on lines of their own."""
    return re.sub(r"(?<![।?!:ः|])[ \t]*\n[ \t]*(?=\S)", " ", text or "")


def _sentences(text: str):
    return [s.strip() for s in re.split(r"(?<=[।?!])\s*|\n+", text or "") if s.strip()]


def _hit(rule: str, text: str) -> dict:
    return {"rule": rule, "text": re.sub(r"\s+", " ", text or "").strip()[:200]}


def check_row(row: dict, body_text: str = None) -> list[dict]:
    """Field rules one row breaks: [{"rule", "text"}], [] if none.
    `row` needs claim_text, claim_source, claimant, evidence_text,
    source_name. `body_text` (raw article) enables the claimant check."""
    out = []
    claim = normalise(row.get("claim_text"))
    source = row.get("claim_source") or ""
    ev = normalise(row.get("evidence_text"))
    body_text = normalise(body_text) if body_text is not None else None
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
    seen = set()
    for s in _sentences(ev) + _sentences(joined(ev)):   # line view, then joined view
        hit = None
        if VERDICT.search(NOT_VERDICT.sub(" ", s)):
            hit = "verdict_word_in_evidence"
        elif DESK_WHO.search(s) and DESK_CHECK.search(s) and DESK_RESULT.search(s):
            hit = "desk_result_in_evidence"
        elif (POST.search(s) and FIND_FACT_WORD.search(s) and ENDS_HO.search(s)
              and not DEFINITION.search(s)):
            hit = "finding_as_fact_in_evidence"
        elif (OPEN_WHO.search(s) and OPEN_CHECK.search(s) and OPEN_RESULT.search(s)
              and not OPEN_STEP.search(s)):
            hit = "desk_result_open"
        elif len(s.split()) <= 5 and ORPHAN_TAIL.search(s) and TAIL_RESULT.search(s):
            hit = "orphan_result_tail"
        if hit and (hit, s) not in seen:
            seen.add((hit, s))
            out.append(_hit(hit, s))
    m = re.search(r"https?://\S+|<\s*iframe", ev) or OUTLET.search(ev)
    if m:
        out.append(_hit("link_or_outlet_in_evidence", m.group(0)))
    return out


# =============================================================================
# Page-level checks (Dec 2026, "checks only"): the label, the lead answer,
# the conclusion, the claim steps, the claimant line and multi-claim rows,
# each read again from the raw article with this module's own patterns.
# A hit sends the row to verify_by_hand.json; it changes no field.
#   label hits      -> review code label_check   (settled by a hand label)
#   multi_claim     -> review code multi_claim   (settled by a hand label)
#   every other hit -> review code rule_check_failed
# =============================================================================

LABEL_RULES = {"label_not_tag", "label_not_conclusion", "second_reading_differs",
               "true_label_unsupported", "closing_verdict_differs"}
CLAIM_SOURCES = {"claim_box", "headline_question", "claim_caption", "lead_quote", "lead",
                 "claim_section", "headline", "hand_checked"}

# "Words" paragraph (+ details the code applies, FIELD_RULES.md)
_NOT_TRUE = re.compile(r"(?:सही|सत्य|साँचो)\s*(?:हो\s*)?(?:होइन|हैन|छैन|होइनन्|नभएको|नरहेको|हुँदैन|ठहरिँदैन)"
                       r"|(?:सही|सत्य|साँचो)\s*(?:हो\s*)?(?:भए\s*(?:ता)?\s*पनि|भएता\s*पनि|भएतापनि|भएपनि)"
                       r"|आंशिक\s*(?:रूपमा|रुपमा)?\s*सही")


def verdicts(text: str) -> set:
    """Labels a piece of text names (FALSE / MISLEADING / TRUE / UNVERIFIED)."""
    t = _NOT_TRUE.sub(" ", normalise(text))
    out = set()
    if re.search(rf"(?<![{_L}])(?:मिथ्या|झुटो|झूटो|असत्य)(?![{_L}])", t): out.add("FALSE")
    if re.search(rf"(?<![{_L}])(?:भ्रामक|भ्रम)(?![{_L}])", t): out.add("MISLEADING")
    if re.search(rf"(?<![{_L}])अपुष्ट(?![{_L}])", t): out.add("UNVERIFIED")
    if re.search(rf"(?<![{_L}])(?:सही|सत्य|साँचो)(?![{_L}])", t): out.add("TRUE")
    if re.search(rf"(?<![{_L}])गलत\s*(?:सन्दर्भ|अर्थ|व्याख्या|तरिका|रूप|ढङ्ग|ढंग|दिशा)", t): out.add("MISLEADING")
    if re.search(rf"(?<![{_L}])गलत\s*(?:हो|हुन्|छ|रहेको|भएको|ठहरिएको|पाइएको|देखिएको|देखियो|साबित)(?![{_L}])", t):
        out.add("FALSE")
    return out


# closing sentence (F3): only the outlet's own verdict words, not गलत or भ्रम
_CLOSING_WORDS = {"मिथ्या": "FALSE", "झुटो": "FALSE", "झूटो": "FALSE", "असत्य": "FALSE",
                  "भ्रामक": "MISLEADING", "अपुष्ट": "UNVERIFIED"}
_TAG = {"मिथ्या": "FALSE", "भ्रामक": "MISLEADING", "सही": "TRUE", "अपुष्ट": "UNVERIFIED"}
_SECTION = re.compile(r"^(?:के\s*(?:हो|छ)\s*.{0,25}\?|.{0,30}के\s*हो\s*\?|दा[बव]ी\s*[:ः]?|दा[बव]ी\s*के\s*हो\s*\?"
                      r"|अनुसन्धान|तथ्य|claim|investigation)\s*$", re.I)
_RESULT_END = re.compile(rf"(?:(?<![{_L}])(?:हो|हुन्|होइन|होइनन्|छैन|देखिन्छ)|(?:पाइएको|देखिएको|खुलेको|रहेको|गरिएको)\s*छ)\s*[।!]?\s*$")
_STEP_OR_BACKGROUND = re.compile(rf"हामीले|(?<![{_L}])(?:थियो|थिए|थिइन्|थिएन)\s*[।!]?\s*$")
_DESK_WHO_RAW = re.compile(r"टेकपाना|नेपाल\s*फ्याक्ट\s*चेक|नेपालफ्याक्टचेक|हाम्रो")
_NUMBERED_CLAIM = re.compile(r"(?m)^\s*दा[बव]ी\s*[-–]?\s*[२३४५2-5]\s*(?:को\s*तथ्य)?\s*[:ः]?\s*$"
                             r"|दा[बव]ी\s*[२३४५2-5]\s*को\s*तथ्य")
_LIST_IN_CLAIM = re.compile(r"(?:^|\s)[१1]\s*[).]\s.*(?:^|\s)[२2]\s*[).]\s", re.S)
_BS_DATE = re.compile(r"^(?:बैशाख|वैशाख|जेठ|जेष्ठ|असार|साउन|श्रावण|भदौ|असोज|अशोज|कात्तिक|कार्तिक|मंसिर|मङ्सिर|पुस|पौष|माघ|फागुन|फाल्गुन|चैत|चैत्र)\s+[०-९\d]+,?\s+[०-९\d]{4}")


def _lines(text):
    return [x.strip() for x in normalise(text).split("\n")]


def _clean(s):
    return re.sub(r"\s+", " ", re.sub(r"https?://\S+|www\.\S+", " ", s or "")).strip(" ।.,:ः-–‘’'\"“”")


def _article(source_name, title, body):
    """The article between the start and end of FIELD_RULES evidence step 1-2."""
    lines = _lines(body)
    t = _clean(normalise(title))
    start = 0
    if source_name == "nepalfactcheck":
        copies = [i for i, x in enumerate(lines) if _clean(x) == t]
        start = copies[1] + 1 if len(copies) > 1 else (copies[0] + 1 if copies else 0)
        # author and date lines that follow the last title copy are chrome too
    else:
        for i, x in enumerate(lines[:12]):
            if _BS_DATE.match(x):
                start = i + 1
                break
    end = len(lines)
    for i in range(start, len(lines)):
        if CHROME_LINE.match(lines[i]) or re.match(r"^प्रतिक्रिया\s*$", lines[i]):
            end = i
            break
    return lines[start:end]


def _tp_conclusion(lines):
    idx = [i for i, x in enumerate(lines) if re.match(r"^नि[ष्श]्कर्ष\s*[:ःः]?\s*$", x)]
    return " ".join(lines[idx[-1] + 1:]) if idx else None


def _lead(source_name, lines):
    out = []
    for x in lines:
        if source_name == "techpana" and re.match(r"^दा[बव]ी\s*[:ः]?\s*$", x):
            break
        if source_name == "nepalfactcheck" and len(x) < 45 and _SECTION.match(x):
            break
        out.append(x)
    return out


def _box_claim(source_name, lines):
    """(claim, claimant_line_present, claimant) from the last summary box."""
    claim, claimant, has_claimant = None, None, False
    if source_name == "nepalfactcheck":
        heads = [i for i, x in enumerate(lines) if re.match(r"^दा[वब]ी(?:\s*गर्ने)?\s*[:ः]", x)
                 and not re.match(r"^दा[वब]ी\s*गर्ने", x)]
        if heads:
            i = heads[-1]
            # two "दावी :" in a row: the first is the claim (FIELD_RULES claimant)
            if len(heads) > 1 and heads[-1] - heads[-2] <= 2:
                i = heads[-2]
            v = re.sub(r"^दा[वब]ी\s*[:ः]\s*", "", lines[i])
            claim = v or (lines[i + 1] if i + 1 < len(lines) else "")
    else:
        facts = [i for i, x in enumerate(lines) if re.match(r"^तथ्य\s*[:ः]?\s*$", x)]
        if facts:
            t = facts[-1]
            heads = [i for i in range(max(0, t - 20), t)
                     if re.match(r"^दाबी\s*[:ः]?", lines[i]) and "कर्ता" not in lines[i]]
            if heads:
                c = heads[-1]
                v = re.sub(r"^दाबी\s*[:ः]?\s*", "", lines[c])
                stop = [i for i in range(c + 1, t + 1) if re.match(r"^(?:दा[बव][ीि]\s*कर्ता|तथ्य)", lines[i])]
                claim = v or " ".join(lines[c + 1:(stop[0] if stop else t)])
    for i, x in enumerate(lines):
        m = re.match(r"^(?:दा[वब][ीि]\s*कर्ता|दावी\s*गर्ने)\s*[:ः]?\s*(.*)$", x)
        if m:
            has_claimant = True
            claimant = m.group(1) or (lines[i + 1] if i + 1 < len(lines) else "")
    return claim, has_claimant, claimant


def _box_claim_usable(c):
    c = _clean(c)
    if not c or len(c) < 15 or len(c.split()) < 3 or len(c) > 700:
        return False
    if VERDICT.search(NOT_VERDICT.sub(" ", c)) or FINDING_WORD.search(c):
        return False
    return True


def check_page(row: dict, title: str, body_text: str) -> list[dict]:
    """Rules of FIELD_RULES.md that need the raw article. `row` needs
    claim_text, claim_source, claimant, evidence_text, conclusion_text,
    label_fine, label_source, source_name."""
    out = []
    src = row.get("source_name") or ""
    nfc = src == "nepalfactcheck"
    label, lsource = row.get("label_fine") or "", row.get("label_source") or ""
    claim, csource = normalise(row.get("claim_text")), row.get("claim_source") or ""
    ev, co = normalise(row.get("evidence_text")), normalise(row.get("conclusion_text"))
    body = normalise(body_text)
    lines = _lines(body)
    art = _article(src, title, body)
    lead = _lead(src, art)
    hand_label = lsource == "hand_checked"

    # ---- claim_source (CS1), claim steps (C1, C7, C9) ----
    if csource not in CLAIM_SOURCES:
        out.append(_hit("claim_source_unknown", csource))
    box, has_claimant_line, claimant_line = _box_claim(src, art)
    if csource not in ("claim_box", "hand_checked") and box is not None and _box_claim_usable(box) \
            and len([w for w in _clean(box).split() if w not in _GENERIC]) >= 4:
        out.append(_hit("box_claim_skipped", box))
    if csource in ("headline_question", "claim_caption") and (
            VERDICT.search(NOT_VERDICT.sub(" ", claim)) or FINDING_WORD.search(claim)
            or re.search(rf"(?<![{_L}])(?:छैन|होइन|हैन)(?![{_L}])", claim)):
        out.append(_hit("step2_claim_refused", claim))
    if csource == "lead" and not 20 <= len(claim) <= 400:
        out.append(_hit("lead_claim_length", claim))

    # ---- claimant (CL1) ----
    cl = _clean(normalise(row.get("claimant")))
    if csource != "hand_checked":
        if has_claimant_line and _clean(claimant_line) and not cl:
            out.append(_hit("claimant_line_ignored", claimant_line))
        if cl and has_claimant_line and cl not in _clean(claimant_line) and _clean(claimant_line) not in cl:
            out.append(_hit("claimant_not_from_line", cl))

    # ---- evidence start (EV1) ----
    first = _clean(ev.split("\n", 1)[0]) if ev else ""
    if first and (first == _clean(normalise(title)) or first in ("Home", "☰", "×") or _BS_DATE.match(first)):
        out.append(_hit("evidence_starts_in_chrome", first))

    # ---- lead answer sentences (EV4e) ----
    lead_sents = _sentences("\n".join(lead))
    evn = _clean(ev)
    for i, s in enumerate(lead_sents):
        if _DESK_WHO_RAW.search(s) and DESK_CHECK.search(s) and (DESK_RESULT.search(s) or verdicts(s)):
            for nxt in lead_sents[i + 1:i + 3]:
                if _STEP_OR_BACKGROUND.search(nxt) or not (_RESULT_END.search(nxt) or TAIL_RESULT.search(nxt)):
                    break
                if len(_clean(nxt)) >= 15 and _clean(nxt) in evn:
                    out.append(_hit("lead_answer_in_evidence", nxt))
            break

    # ---- whole article kept (CO1), conclusion not empty (CO2) ----
    both = _clean(ev.replace("[OUTLET]", " ") + " " + co.replace("[OUTLET]", " "))
    both = re.sub(r"\s+", " ", OUTLET.sub(" ", both))
    for x in _sentences("\n".join(art)):
        xx = re.sub(r"\s+", " ", OUTLET.sub(" ", _clean(x)))
        if len(xx) >= 40 and not CHROME_LINE.match(x) and xx[:40] not in both:
            out.append(_hit("text_lost", x))
            break
    if not co.strip():
        out.append(_hit("conclusion_empty", ""))

    # ---- label (L1-L5) ----
    if not hand_label and label:
        if nfc:
            t = _clean(normalise(title))
            copies = [i for i, x in enumerate(lines[:8]) if _clean(x) == t and i > 0]
            tag = None
            if copies:
                found = [v for k, v in _TAG.items() if re.search(k + r"\s*सूचना", lines[copies[0] - 1])]
                tag = found[0] if len(found) == 1 else None
            if lsource in ("nfc_header", "nfc_conflict") and tag != label:
                out.append(_hit("label_not_tag", f"tag {tag} label {label}"))
            second = set()
            for i, x in enumerate(art):
                m = re.match(r"^(?:तथ्य\s*जाँ+च|तथ्यजाँ+च|तथ्य)(?:\s*/\s*नि[ष्श]्कर्ष)?\s*[:ः]\s*(.*)$", x) or (
                    re.match(r"^(?:तथ्य\s*जाँ+च|तथ्यजाँ+च|तथ्य)\s*$", x) and i + 1 < len(art)
                    and re.match(r"^[:ः]\s*(.*)$", art[i + 1]))
                if m:
                    val = m.group(1) or (art[i + 1] if i + 1 < len(art) else "")
                    first_s = _sentences(val)[:1]
                    if first_s:
                        second |= verdicts(first_s[0]) - ({"TRUE"} if label != "TRUE" else set())
            for s in _sentences("\n".join(lead)):
                m = re.search(r"(?:यो|उक्त)\s*दा[वब]ी\s*(?:पनि\s*)?([^।?]{0,40})", s)
                if m and "?" not in s and not re.search(r"नभएको|होइन|हैन|छैन|नरहेको", m.group(1)):
                    second |= verdicts(m.group(0)) - {"TRUE"}
            closing = set()
            for s in _sentences(joined(co)):
                if BOX_NFC.search(s) or re.match(r"^(?:तथ्य|दा[वब]ी\s*कर्ता)", s):
                    break                            # the box starts: stop
                m = re.search(r"दा[वब]ी\S*\s*(?:पनि\s*)?([^।?]{0,30})", s)
                if m and "?" not in s and not re.search(r"नभएको|होइन|हैन|छैन|नरहेको", m.group(1)):
                    closing |= {v for w, v in _CLOSING_WORDS.items()
                                if re.search(rf"(?<![{_L}]){w}(?![{_L}])", m.group(0))}
            if lsource == "nfc_header" and closing - {label}:
                out.append(_hit("closing_verdict_differs", f"label {label} closing {sorted(closing)}"))
            if lsource == "nfc_header" and second and second != {label}:
                out.append(_hit("second_reading_differs", f"label {label} text {sorted(second)}"))
        else:
            concl = _tp_conclusion(art)
            cv = verdicts(concl) if concl is not None else set()
            if lsource == "conclusion" and cv != {label}:
                out.append(_hit("label_not_conclusion", f"label {label} conclusion {sorted(cv)}"))
            lead_v = set()
            for s in _sentences("\n".join(lead)):     # the lead's finding sentences
                if re.search(r"फ्याक्ट\s*-?\s*चेक|तथ्य\s*-?\s*जाँच|तथ्यजाँच|अनुसन्धान|पुष्टि", s):
                    lead_v |= verdicts(s) - {"TRUE"}
            other = lead_v - {label}                 # the lead names a verdict besides the label
            if lsource == "conclusion_mixed" and lead_v == {"FALSE", "MISLEADING"}:
                other = set()                        # the lead also names both: that rule's own case
            if lsource in ("conclusion", "conclusion_claim", "conclusion_mixed", "summary") and other:
                out.append(_hit("second_reading_differs", f"label {label} lead {sorted(lead_v)}"))
            if lsource == "summary" and cv - {"TRUE"} and label not in cv:
                out.append(_hit("second_reading_differs", f"label {label} conclusion {sorted(cv)}"))
            if label == "TRUE" and concl is not None and not re.search(
                    r"दा[बव]ी[^।]{0,80}(?<![" + _L + r"])(?:सही|सत्य|साँचो)(?![" + _L + r"])"
                    r"|दाबी\s*सही\s*हुँदा", _NOT_TRUE.sub(" ", concl)):
                out.append(_hit("true_label_unsupported", concl[:200]))

        # ---- several claims under one label (MC) ----
        if _NUMBERED_CLAIM.search("\n".join(art)) or _LIST_IN_CLAIM.search(claim):
            out.append(_hit("multi_claim", claim))
    return out


_GENERIC = set("""
सामाजिक सञ्जाल सञ्जालमा फेसबुक फेसबुकमा टिकटक युट्युब एक एउटा केही दिन दिनदेखि
दिनयता यता पछिल्ला पछिल्लो अहिले यतिबेला हिजोदेखि आजदेखि बिहीबारदेखि बुधबारदेखि
मङ्गलबारदेखि सोमबारदेखि आइतबारदेखि शनिबारदेखि शुक्रबारदेखि भिडिओ भिडियो तस्बिर
फोटो पोस्ट भाइरल भइरहेको भएको छ छन् हो गरिएको गर्दै भन्दै दाबी दावी सहित दाबीसहित
""".split())
#   (FIELD_RULES.md "only says viral": fewer than 4 words outside this list,
#    copied from the rule text, not imported)


def review_code(rule: str) -> str:
    """The review_reasons code a hit sends the row to."""
    if rule in LABEL_RULES:
        return "label_check"
    if rule == "multi_claim":
        return "multi_claim"
    return "rule_check_failed"
