# pipeline/evidence_cleaner.py
# =============================================================================
# Brief item L2: evidence without the answer.
#
# body_text (the whole article) contains the verdict several times: NFC's tag
# line, the headline, the summary's finding sentence, the conclusion box. A
# word counter on body_text scored 93.5% on FALSE vs MISLEADING. This module
# builds:
#   evidence_text    the article body with the header, the conclusion, the
#                    footer/sidebar and every verdict-bearing sentence removed
#   conclusion_text  the fact-checker's conclusion, kept separately
#                    (for annotation and audits; NEVER a model input)
#
# The raw layer keeps the full body_text, unchanged.
# =============================================================================

import re

from config.settings import NFC_BOX_IN_EVIDENCE, TP_BOX_IN_EVIDENCE
from pipeline.text_rules import LEAD_END_HEADING, leaks_verdict, split_sentences, states_finding
from pipeline.claim_extractor import tp_box
from scrapers.techpana import CONCLUSION_HEADING, extract_own_date, strip_sidebar

TP_CONCLUSION = CONCLUSION_HEADING   # scrapers/techpana.py (also "निष्कर्ष:" / "निश्कर्ष")
TP_FOOTER = re.compile(r"\n\s*प्रतिक्रिया\s*\n")
NFC_CONCLUSION = re.compile(r"\n\s*(?:तथ्य\s*जाँ+च\s*/\s*नि[ष्श]्कर्ष|नि[ष्श]्कर्ष)\s*:?\s*\n")
# NFC's summary box at the end of the article: "तथ्य जाँच" heading (optional),
# then "दावी : …", "दावीकर्ता : …", "तथ्य : <verdict>. <finding>". It is the
# fact-checker's own summary of the answer, like TechPana's निष्कर्ष box, so
# it goes to conclusion_text with it (config NFC_BOX_IN_EVIDENCE). The claim
# and the claimant are read from it into their own columns.
NFC_BOX_START = re.compile(r"(?:\n\s*(?:तथ्य\s*जाँ+च|तथ्यजाँ+च)\s*)?\n\s*दा[वब]ी\s*[:ः]")
NFC_FOOTER = "प्रतिक्रिया दिनुहोस्"
NFC_BS_DATE = re.compile(r"^(?:बैशाख|वैशाख|जेठ|जेष्ठ|असार|आषाढ|साउन|श्रावण|भदौ|भाद्र|असोज|अशोज|आश्विन|"
                         r"कात्तिक|कार्तिक|मंसिर|मङ्सिर|पुस|पौष|माघ|फागुन|फाल्गुन|चैत|चैत्र)\s+[०-९\d]+")


# Links are in external_evidence_urls. In evidence_text they were a shortcut:
# NFC's own upload links (".../wp-content/uploads/2026/11/x.mp4") carry the
# date and the media type, and were in 26% of MISLEADING but 13% of FALSE
# benchmark rows (28 Nov 2026).
URL = re.compile(r"https?://\S+|www\.\S+")
# The outlet naming itself ("टेकपाना फ्याक्टचेक डेस्कले …") tells a model the
# source, which is a column of its own and correlates with the label.
OUTLET = re.compile(r"टेकपाना|नेपाल\s*फ्याक्ट\s*चेक|नेपालफ्याक्टचेक|tech\s*pana|nepal\s*fact\s*check"
                    r"|नेपाल\s*तथ्य\s*-?\s*जाँ+च",       # NFC's Nepali name (Dec 2026)
                    re.I)
OUTLET_TOKEN = "[OUTLET]"
# A conclusion heading left at the very end (heading written inline)
TRAILING_HEADING = re.compile(r"\s*नि[ष्श]्कर्ष\s*[:ः]\s*$")


def mask_shortcuts(text: str) -> str:
    """Remove links and replace the outlet's own name (evidence_text only)."""
    text = URL.sub(" ", text)
    text = OUTLET.sub(OUTLET_TOKEN, text)
    text = TRAILING_HEADING.sub("", text)
    return re.sub(r"[ \t]{2,}", " ", text).strip()


def _answer_reason(sentence: str) -> str:
    """Why a sentence states the answer ("" if it does not): a verdict word,
    the desk's own result, or a finding stated as a fact (text_rules)."""
    if leaks_verdict(sentence):
        return "verdict"
    return states_finding(sentence)


def split_answer(text: str) -> tuple[str, list[str]]:
    """(evidence, removed): every sentence that states the answer is taken
    out. See split_answer_logged for the rules."""
    evidence, removed = split_answer_logged(text)
    return evidence, [r["text"] for r in removed]


LEAD_ANSWER_MAX = 2
# A lead sentence that states a result ("… भारतको हो।", "… पाइएको छ।"), not a
# step of the investigation ("हामीले … खोज्यौँ।") or background ("… थियो।")
LEAD_RESULT_END = re.compile(
    r"(?:हो|हुन्|होइन|होइनन्|(?:पाइएको|देखिएको|खुलेको|रहेको|गरिएको|बनाइएको)\s*(?:छ|हो)|देखिन्छ|पाइन्छ|छैन|छैनन्)\s*।\s*$")


def _is_heading(piece: str) -> bool:
    """A section heading of either outlet (text_rules.LEAD_END_HEADING), or
    any short line ending in "?" ("दावी के छ ?", "के छ भाइरल दावीमा ?")."""
    return bool(LEAD_END_HEADING.match(piece)) or (
        piece.rstrip().endswith("?") and len(piece.split()) <= 6) or piece.strip() == "?"


def split_answer_logged(text: str) -> tuple[str, list[dict]]:
    """(evidence, removed), removed = [{"text", "reason"}] in page order.

    Reasons (data/decisions.jsonl):
      verdict     a verdict word (text_rules.leaks_verdict)
      desk        the outlet reports its own result (text_rules.states_finding)
      finding     a finding stated as a fact about the post
      fragment    a piece of 3 words or fewer next to a removed verdict word:
                  the page sets bold/linked words on their own line, so the
                  unfinished line before it and a short tail after it go too
                  (otherwise a sentence with a hole stays; 9 NFC rows, Dec 2026)
      lead_answer one of the (at most 2) sentences right after the desk's
                  result in the lead that state a result, before the first
                  heading: "भिडियो नेपालको नभई भारतको हो।" (audit 9 Dec 2026)
    """
    pieces = split_sentences(text)
    reason = [_answer_reason(p) for p in pieces]
    for i, p in enumerate(pieces):
        if reason[i] != "verdict" or len(p.split()) > 3:
            continue
        if i > 0 and not reason[i - 1] and not re.search(r"[।?!]\s*$", pieces[i - 1]):
            reason[i - 1] = "fragment"
        if i + 1 < len(pieces) and not reason[i + 1] and len(pieces[i + 1].split()) <= 3:
            reason[i + 1] = "fragment"
    # The lead's answer: up to LEAD_ANSWER_MAX full sentences right after the
    # desk's result, if that result is in the lead (before the first heading).
    # Only full sentences that state a result count (LEAD_RESULT_END); the
    # first piece that is not one (a heading, a name on its own line, an
    # investigation step) ends the block.
    # Danda-only pieces in between go with it.
    first_heading = next((i for i, p in enumerate(pieces) if _is_heading(p)), len(pieces))
    # (the desk's result often also names the verdict, reason "verdict")
    desks = [i for i in range(first_heading)
             if reason[i] in ("desk", "verdict") and states_finding(pieces[i]) == "desk"]
    if desks:
        taken, i = 0, desks[-1] + 1
        while i < first_heading and taken < LEAD_ANSWER_MAX:
            p = pieces[i]
            if not re.sub(r"[।\s.]", "", p):
                reason[i] = reason[i] or "lead_answer"          # a lone danda
            elif not reason[i] and len(p.split()) >= 4 and LEAD_RESULT_END.search(p):
                reason[i] = "lead_answer"
                taken += 1
            elif not reason[i]:
                break
            i += 1
    kept = [p for p, r in zip(pieces, reason) if not r]
    removed = [{"text": p, "reason": r} for p, r in zip(pieces, reason) if r]
    return "\n".join(kept).strip(), removed


def _drop_leaking_sentences(text: str) -> str:
    return split_answer(text)[0]


def _techpana(title: str, body: str) -> tuple[str, str]:
    start = 0
    own_date = extract_own_date(body)
    if own_date:
        line_end = body.find("\n", body.index(own_date))
        start = line_end + 1 if line_end != -1 else 0
    elif body.startswith(title):
        start = len(title)
    text = body[start:]

    conclusion = ""
    heads = list(TP_CONCLUSION.finditer(text))
    if heads:
        after = text[heads[-1].end():]
        foot = TP_FOOTER.search("\n" + after)
        conclusion = strip_sidebar(after[:foot.start()] if foot else after).strip()
        text = text[:heads[-1].start()]
    else:
        foot = TP_FOOTER.search(text)
        if foot:
            text = text[:foot.start()]
    # TechPana's summary box (दाबी / दाबीकर्ता / तथ्य) sits just before the
    # conclusion. Its तथ्य line states the finding ("… भिडिओ एआई निर्मित हो",
    # "… तीन वर्ष पुरानो हो"), so, like NFC's box, it goes to conclusion_text
    # (config TP_BOX_IN_EVIDENCE). Claim and claimant are read from it.
    # (Since Dec 2026 also without a "निष्कर्ष" heading: 150074's box has
    # none, and its तथ्य finding stayed in the evidence.)
    if not TP_BOX_IN_EVIDENCE:
        box = tp_box(text + "\nनिष्कर्ष\n")
        if box:
            conclusion = (text[box["start"]:].strip() + "\n" + conclusion).strip()
            text = text[:box["start"]]
    return strip_sidebar(text), conclusion


def _nfc(title: str, body: str) -> tuple[str, str]:
    lines = body.split("\n")
    start = None
    # Content starts after the second copy of the title (header: menu, tag
    # line, title, breadcrumbs, author, date, title again)
    title_hits = [i for i, l in enumerate(lines[:20]) if l.strip() == title.strip()]
    if len(title_hits) >= 2:
        start = title_hits[1] + 1
    else:
        for i, l in enumerate(lines[:20]):
            if NFC_BS_DATE.match(l.strip()):
                start = i + 1
                if start < len(lines) and lines[start].strip() == title.strip():
                    start += 1
                break
    text = "\n".join(lines[start if start is not None else 0:])

    cut = text.find(NFC_FOOTER)
    if cut != -1:
        text = text[:cut]

    conclusion = ""
    heads = list(NFC_CONCLUSION.finditer("\n" + text))
    if heads:
        h = heads[-1]
        conclusion = ("\n" + text)[h.end():].strip()
        text = ("\n" + text)[:h.start()].strip()
    if not NFC_BOX_IN_EVIDENCE:
        boxes = list(NFC_BOX_START.finditer("\n" + text))
        if boxes:
            b = boxes[-1]
            # two "दावी :" headings in a row (the second one is NFC's typo for
            # the claimant heading): the box starts at the first
            between = ("\n" + text)[boxes[-2].end():b.start()] if len(boxes) > 1 else None
            if between is not None and len(between) <= 300 and between.count("\n") <= 2:
                b = boxes[-2]
            box = ("\n" + text)[b.start():].strip()
            text = ("\n" + text)[:b.start()].strip()
            conclusion = (box + "\n" + conclusion).strip()
    return text, conclusion


def clean_evidence(source_name: str, title: str, body_text: str) -> tuple[str, str]:
    """
    Returns (evidence_text, conclusion_text).

    evidence_text has no verdict words (pipeline/text_rules.VERDICT_WORDS)
    and no finding sentence; it may be short or empty for very short
    articles (the validator warns, it does not drop the row).
    """
    evidence, conclusion, _ = clean_evidence_logged(source_name, title, body_text)
    return evidence, conclusion


BOX_OPENING_HEADING = re.compile(r"\n[ \t]*तथ्य\s*जाँच[ \t]*[:ः]?[ \t]*$")


def clean_evidence_logged(source_name: str, title: str, body_text: str):
    """clean_evidence() plus the list of sentences taken out of the evidence,
    each with its reason (see split_answer_logged; "box" = the summary box
    and the conclusion section, moved whole)."""
    body = (body_text or "").strip()
    if source_name == "techpana":
        text, conclusion = _techpana(title or "", body)
    elif source_name == "nepalfactcheck":
        text, conclusion = _nfc(title or "", body)
    else:
        text, conclusion = body, ""
    if conclusion:
        # A "तथ्यजाँच" / "तथ्य जाँच" heading line right above the box opens the
        # box: it goes with the box, not into the evidence (rule-check 9 Dec
        # 2026: 49b40de883, fdd600f726, 0d30ade2c4, d9a7b29bbf, 155334).
        m = BOX_OPENING_HEADING.search("\n" + text)
        if m:
            text = ("\n" + text)[:m.start()].strip()
            conclusion = m.group(0).strip() + "\n" + conclusion
    evidence, removed = split_answer_logged(text)
    # ... and when it is left alone at the end once the answer sentence after
    # it is gone (TechPana 155334: a linked "तथ्यजाँच" + "बाट … पुष्टि भएको छ")
    m = BOX_OPENING_HEADING.search("\n" + evidence)
    if m:
        evidence = ("\n" + evidence)[:m.start()].strip()
        removed = list(removed) + [{"text": m.group(0).strip(), "reason": "fragment"}]
    log = list(removed)
    if conclusion:
        # the box and the conclusion section, moved whole (first 200 chars)
        log.append({"text": conclusion.strip()[:200], "reason": "box"})
    conclusion = "\n".join([r["text"] for r in removed] + ([conclusion] if conclusion else [])).strip()
    return mask_shortcuts(evidence), conclusion, log
