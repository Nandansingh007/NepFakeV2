# pipeline/claim_extractor.py
# =============================================================================
# Brief item L1: the claim, not the fact-checker's headline.
#
# The headline gives the answer away ("... दाबी भ्रामक", "नझुक्किनुस्").
# Order (first that works wins; claim_source says which):
#   NepalFactCheck only:
#   1. "claim_box"   NFC's summary box near the end of the article:
#                        दावी : <claim>   (or दाबी, ":" or "ः")
#                        दावीकर्ता : <who made it>   -> claimant column
#                        तथ्य : <verdict and finding>
#                    In 85% of benchmark rows (nearly every article from
#                    2021 on). The last box in the body wins.
#   2. "headline_question"  an NFC headline "के … हो?" asks the claim
#                    without answering it: kept as written, minus the "?"
#   TechPana only:
#   1. "claim_box"   TechPana's summary box at the end of the article
#                    (headings on their own lines; 254 of 277 rows, every
#                    month from Feb 2025):
#                        दाबी        <the claim, one or two sentences>
#                        दाबीकर्ता   <who spread it>   -> claimant column
#                        तथ्य        <the finding>     -> conclusion_text
#                        निष्कर्ष    <the verdict>
#                    Same tests as the NFC box, and at most 400 characters
#                    (a few early boxes hold a whole narrative).
#   2. "claim_caption" the post's own text, quoted in the "दाबी" section
#                    ("क्याप्सनमा ‘…’ लेखिएको छ"): first quote of 8+ words
#                    next to a caption cue
#   Both outlets, in this order, if the steps above found nothing:
#   2. "lead_quote"  the quoted claim inside the lead sentence:
#                    सामाजिक सञ्जालमा “<claim>” भन्दै भिडिओ भाइरल छ
#   3. "lead"        the lead sentence that reports the viral claim
#   4. "claim_section" the first sentence under the "दाबी" / "के हो दाबी ?" heading
#   5. "headline"    the headline with prefixes, verdict and cue words removed
# Every step except the last is rejected if it contains a verdict word, and
# the outlet-specific steps also if they contain a finding word (पुरानो,
# होइन, …: "the video is old" is the answer, not the claim).
#
# Hand-written claims in data_validation/claims_reference.csv override all
# of this (claim_source "hand_checked"; pipeline/claims_reference.py).
# Report the 50-claim hand check per claim_source.
# =============================================================================

import re

from pipeline.text_rules import (CUE_WORDS, FINDING_CUE, HEADLINE_PREFIX,
                                 VERDICT_WORDS, has_word, leaks_verdict,
                                 split_sentences)

QUOTE = re.compile(r"[“\"‘']([^“”\"‘’']{15,300})[”\"’']")
VIRAL = re.compile(r"भाइरल|दावी|सामाजिक\s*सञ्जाल|फैलि|फैलाइ|दाबी|शेयर|सेयर|पोस्ट|भनिएको|भन्दै")
DATELINE = re.compile(r"^\s*[\u0900-\u097F]{2,12}\s*।\s*")
CLAIM_HEADING = re.compile(r"\n\s*(?:के\s*(?:हो|छ)\s*)?(?:दाबी|दावी)\s*\??\s*\n")
EN_VERDICT = re.compile(r"\b(?:is\s+)?(?:fake|falsely|false|misleading(?:ly)?|unverified|fabricated|ai[\s-]generated)\b", re.I)

# NFC summary box. The claim runs up to the claimant or the fact line.
# The claimant heading has several spellings: दावीकर्ता, दाबीकर्ता,
# "दावी कर्ता", दाविकर्ता, "दावी गर्ने" (audit 9 Dec 2026: 4 benchmark rows
# had the claimant glued to the end of claim_text and an empty claimant).
NFC_CLAIMANT_LABEL = r"(?:दा[वब][ीि]\s*कर्ता|दा[वब]ी\s*गर्ने)"
NFC_FACT_LABEL = r"(?:(?:तथ्य\s*जाँ+च|तथ्यजाँ+च|तथ्य)(?:\s*/\s*नि[ष्श]्कर्ष)?|नि[ष्श]्कर्ष)"
NFC_BOX = re.compile(
    r"(?:^|\n)\s*दा[वब]ी\s*[:ः]\s*(.{8,600}?)\s*\n\s*(?:" + NFC_CLAIMANT_LABEL + r"|दा[वब]ी|"
    + NFC_FACT_LABEL + r")\s*\n?\s*[:ः]",
    re.S)
NFC_CLAIMANT = re.compile(
    NFC_CLAIMANT_LABEL + r"\s*\n?\s*[:ः]\s*(.{2,300}?)\s*\n\s*" + NFC_FACT_LABEL + r"\s*\n?\s*[:ः]",
    re.S)
TP_BOX_MAX_CLAIM = 700   # was 400 until Dec 2026: 6 real box claims are 418-640 chars
# TechPana "दाबी" section: from the heading to the "तथ्य" / "निष्कर्ष" heading
TP_CLAIM_HEADING = re.compile(r"\n\s*(?:के\s*(?:हो|छ)\s*)?दा[बव]ी\s*\??\s*\n")
TP_SECTION_END = re.compile(r"\n\s*(?:तथ्य|निष्कर्ष)\s*\n")
# A quote is a matched pair: “…”, ‘…’, "…" or '…'. (Until Dec 2026 any
# quote mark closed any other, so 155212's caption stopped at the inner
# apostrophe of 'लाइक, लभ...'.)
TP_QUOTE = re.compile(r"“\s*([^“”]{20,600}?)\s*”|‘\s*([^‘’]{20,600}?)\s*’(?![\u0900-\u097F])"
                      r"|\"\s*([^\"]{20,600}?)\s*\"|(?<![\w\u0900-\u097F])'\s*([^']{20,600}?)\s*'(?![\w\u0900-\u097F])")
# The outlet itself, or someone talking to it: such a quote is evidence
DESK_SOURCE = re.compile(r"टेकपाना|नेपाल\s*फ्याक्ट\s*चेक|नेपालफ्याक्टचेक|फ्याक्ट\s*चेक\s*डेस्क|"
                         r"तथ्य\s*जाँच|तथ्यजाँच|सँगको\s*कुराकानी|सँग\s*कुरा")
CAPTION_CUE = re.compile(r"क्याप्सन|लेखिएको|लेखिएका|लेखेका|लेखेको|भनिएको|भन्दै|उल्लेख|पोस्ट|भनेका|भनेको")
# Words that state the finding: fine in an article, wrong in a claim
FINDING_WORDS = ["पुरानो", "होइन", "हैन", "होइनन्", "छैन", "छैनन्", "नक्कली",
                 "फेक", "एडिटेड", "एडिट", "एआई-निर्मित", "एआई सिर्जित"]
# The summary box (both outlets) quotes the CLAIMANT, so a negation is part
# of the claim ("नेपालमा … पत्ता लगाउने प्रविधि छैन", "… अनुमति पाएको हैन").
# The box claim is rejected only for a verdict word or for words that state
# the finding (पुरानो, नक्कली, …); negations (छैन, होइन, हैन) are allowed.
# (Until Dec 2026 the box went through the prose filter: 8 NFC and 6
# TechPana box claims were thrown away for छैन/होइन.)
BOX_FINDING_WORDS = ["पुरानो", "नक्कली", "फेक", "एडिटेड", "एडिट",
                     "एआई-निर्मित", "एआई सिर्जित"]


GENERIC = set("""
सामाजिक सञ्जाल सञ्जालमा फेसबुक फेसबुकमा टिकटक युट्युब एक एउटा केही दिन दिनदेखि
दिनयता यता पछिल्ला पछिल्लो अहिले यतिबेला हिजोदेखि आजदेखि बिहीबारदेखि बुधबारदेखि
मङ्गलबारदेखि सोमबारदेखि आइतबारदेखि शनिबारदेखि शुक्रबारदेखि भिडिओ भिडियो तस्बिर
फोटो पोस्ट भाइरल भइरहेको भएको छ छन् हो गरिएको गर्दै भन्दै दाबी दावी सहित दाबीसहित
""".split())


def is_generic(sentence: str) -> bool:
    """A lead sentence that says only "a video is going viral"."""
    words = re.findall(r"[\u0900-\u097F]+|[A-Za-z]+", sentence or "")
    return len([w for w in words if w not in GENERIC]) < 4


def clean_headline(headline: str) -> str:
    """Headline minus prefixes, verdict words and cue words."""
    text = HEADLINE_PREFIX.sub("", headline or "")
    for w in VERDICT_WORDS + CUE_WORDS + ["दाबी", "दावी", "यसकारण", "तथ्य", "साँचो होइन", "होइन"]:
        text = re.sub(rf"(?<![ऀ-ॿ]){re.escape(w)}(?![ऀ-ॿ])", " ", text)
    text = EN_VERDICT.sub(" ", text)
    text = re.sub(r"\s*[,;:ः!|]\s*(?=[,;:ः!|]|$)", " ", text)
    return re.sub(r"\s{2,}", " ", text).strip(" ,;:ः!?|-–—")


def _lead_sentences(evidence_lead: str) -> list[str]:
    out = []
    for s in split_sentences(evidence_lead.replace("\xa0", " "))[:5]:
        s = DATELINE.sub("", s).strip()
        if len(s) < 15:
            continue    # the dateline "काठमाडौँ ।" on its own
        if FINDING_CUE.search(s) or s.startswith("तर"):
            break       # the finding sentence ends the claim part of the lead
        out.append(s)
    return out


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").replace("\xa0", " ")).strip()


def _usable(claim: str, min_words: int = 3) -> bool:
    """A claim from an outlet-specific step: long enough, no verdict word,
    no finding word."""
    return (len(claim) >= 15 and len(claim.split()) >= min_words
            and not is_generic(claim)
            and not leaks_verdict(claim) and not has_word(claim, FINDING_WORDS))


def box_claim_usable(claim: str) -> bool:
    """A claim read from an outlet's summary box (see BOX_FINDING_WORDS)."""
    return (15 <= len(claim) <= TP_BOX_MAX_CLAIM and len(claim.split()) >= 3
            and not is_generic(claim)
            and not leaks_verdict(claim)          # every verdict word, गलत/भ्रम included:
            and not EN_VERDICT.search(claim)      # claim_text is a model input
            and not has_word(claim, BOX_FINDING_WORDS))


def box_claim_refusal(claim: str) -> str:
    """Why box_claim_usable() refuses a box claim ("" if it does not), for
    data/decisions.jsonl."""
    if len(claim) < 15 or len(claim.split()) < 3:
        return "too_short"
    if len(claim) > TP_BOX_MAX_CLAIM:
        return "too_long"
    if is_generic(claim):
        return "only_says_viral"
    if leaks_verdict(claim) or EN_VERDICT.search(claim):
        return "verdict_word"
    if has_word(claim, BOX_FINDING_WORDS):
        return "finding_word"
    return ""


def nfc_claim_box(text: str) -> str:
    """The claim from NFC's summary box ("" if there is none). Last box wins:
    an earlier one can belong to a related article quoted in the body."""
    t = "\n" + (text or "")
    boxes = list(NFC_BOX.finditer(t))
    if not boxes:
        return ""
    last = boxes[-1]
    # Two "दावी :" headings in a row (b113593a4a: NFC wrote the claimant
    # under a second "दाबी :"): the first one is the claim.
    if len(boxes) > 1 and not t[boxes[-2].end(1):last.start()].strip(" \n:ः।"):
        last = boxes[-2]
    return _flat(last.group(1)).strip(" ‘’“”\"'।")


def nfc_claimant(text: str) -> str:
    """Who made the claim, from NFC's summary box ("" if not given)."""
    found = list(NFC_CLAIMANT.finditer("\n" + (text or "")))
    if not found:
        return ""
    return _flat(found[-1].group(1)).strip(" :ः।")


# Where the claim spread (claim_platform). Fixed order, joined with "|".
# Read from the claimant line (NFC) and the first 300 characters of the
# "दाबी" section (TechPana), where the outlet names the page or account.
_L = "\u0900-\u0963\u0971-\u097F"
PLATFORMS = (
    ("facebook",   r"फेसबुक|फेसबूक|facebook"),
    ("tiktok",     r"टिकटक|टिक\s*टक|tiktok"),
    ("x",          rf"(?<![{_L}])एक्स(?![{_L}])|ट्विटर|twitter|ट्वीट"),
    ("youtube",    r"युट्युब|यूट्यूब|youtube"),
    ("instagram",  r"इन्स्टाग्राम|इन्स्टाग्राम|instagram"),
    ("messaging",  r"ह्वाट्सएप|ह्वाट्सएप|भाइबर|मेसेन्जर|whatsapp|viber|messenger"),
    ("news_media", r"डटकम|डट\s*कम|\.com|दैनिक|पत्रिका|टेलिभिजन|(?<![{_L}])टिभी|अनलाइन|"
                   r"सञ्चार\s*माध्यम|कान्तिपुर|रातोपाटी|सेतोपाटी|गोरखापत्र|न्युज\s*पोर्टल"),
)
PLATFORM_VALUES = tuple(name for name, _ in PLATFORMS)


def find_platforms(text: str) -> str:
    """"facebook|news_media" etc. ("" if no platform is named)."""
    return "|".join(name for name, pat in PLATFORMS
                    if re.search(pat, text or "", re.IGNORECASE))


def extract_platform(source_name: str, claimant: str, body_text: str) -> str:
    """claim_platform column. "" means the article names no platform."""
    text = claimant or ""
    if source_name == "techpana":
        text += " " + tp_claim_section(body_text)[:300]
    return find_platforms(text)


def extract_claimant(source_name: str, body_text: str) -> str:
    """claimant column: NFC's "दावीकर्ता :" line, TechPana's "दाबीकर्ता"
    box line ("" if not given)."""
    if source_name == "nepalfactcheck":
        return nfc_claimant(body_text)
    if source_name == "techpana":
        box = tp_box(body_text)
        return box["claimant"][:300] if box else ""
    return ""


def headline_question(headline: str) -> str:
    """NFC headline "के … हो?" -> the question without "?" ("" otherwise)."""
    h = _flat(headline)
    if re.match(r"^के\s", h) and h.endswith("?"):
        return h.rstrip(" ?")
    return ""


# One heading line of TechPana's box: the word alone on its line, with an
# optional ":"/"ः" and an optional zero-width joiner (दाबी‍कर्ता).
TP_BOX_HEADING = re.compile(
    r"\n[ \t]*(?P<h>दाबी\u200d?\s*कर्ता[ \t]*[:ः]?|दाबी[ \t]*[:ः]?|दावी\u200d?\s*कर्ता|दावी"
    r"|तथ्य[ \t]*[:ः]?|नि[ष्श]्कर्ष[ \t]*[:ः]?)[ \t]*(?=\n)(?!\n[ \t]*[:ः])")
# A colon is accepted only after TechPana's own spelling (दाबी, Dec 2026:
# 153755, 155399 "दाबी:"). "दावी :" / "दावीकर्ता :" with a colon is NFC's
# box, read by NFC_BOX / NFC_CLAIMANT; so is a heading whose colon starts
# the next line.


def _tp_heading_kind(word: str) -> str:
    w = re.sub(r"[\u200d\s:ः]", "", word)
    if "कर्ता" in w:
        return "claimant"
    if w.startswith("दा"):
        return "claim"
    if w.startswith("तथ्य"):
        return "fact"
    return "conclusion"


def tp_box(text: str):
    """TechPana's summary box at the end of the article. Returns
    {"start", "claim", "claimant", "fact"} ("start" = where the box's first
    heading line begins in text) or None.

    Anchor: the LAST "तथ्य" heading. The box is the "दाबी" and "दाबीकर्ता"
    headings just before it, in either order, each optional; the fact runs to
    the next "निष्कर्ष" heading (or to the end). Headings may carry ":"/"ः"
    or a zero-width joiner. A "दाबी" section longer than TP_BOX_MAX_CLAIM is
    the article's narrative "दाबी" section, not the box, and is left out.
    (Before Dec 2026 the four headings had to be bare words in one fixed
    order: 11 benchmark rows lost their box, 4 of them their evidence.)"""
    t = "\n" + (text or "")
    heads = [(m.start(), m.end(), _tp_heading_kind(m.group("h")))
             for m in TP_BOX_HEADING.finditer(t)]
    facts = [i for i, h in enumerate(heads) if h[2] == "fact"]
    if not facts:
        return None
    f = facts[-1]
    fact_start, fact_end = heads[f][0], heads[f][1]
    nxt = next((h for h in heads[f + 1:] if h[2] == "conclusion"), None)
    fact = _flat(t[fact_end:nxt[0]] if nxt else t[fact_end:])
    parts = {"claim": "", "claimant": ""}
    start = fact_start
    seg_end = fact_start
    for h in reversed(heads[max(0, f - 2):f]):
        kind = h[2]
        if kind not in parts or parts[kind]:
            break
        segment = _flat(t[h[1]:seg_end])
        if kind == "claim" and len(segment) > TP_BOX_MAX_CLAIM:
            break                      # the narrative "दाबी" section
        if kind == "claim" and not parts["claimant"] \
                and not any(x[2] == "claim" for x in heads[:heads.index(h)]):
            break                      # no claimant line and the article's
                                       # FIRST "दाबी": the narrative section
        if kind == "claimant" and len(segment) > 600:
            break
        parts[kind] = segment.strip(" ‘’“”\"'।:ः") if kind == "claim" else segment.strip(" :ः।")
        start, seg_end = h[0], h[0]
    if not parts["claim"] and not parts["claimant"] and fact_start < 0.6 * len(t):
        return None                    # a lone "तथ्य" heading mid-article
    return {"start": max(start - 1, 0), "claim": parts["claim"],
            "claimant": parts["claimant"], "fact": fact}


def tp_box_claim(text: str) -> str:
    """The claim from TechPana's summary box if usable, else ""."""
    box = tp_box(text)
    if not box or not box["claim"]:
        return ""
    claim = box["claim"]
    return claim if box_claim_usable(claim) else ""


def tp_claim_section(text: str) -> str:
    """TechPana's "दाबी" section, flattened ("" if there is none)."""
    m = TP_CLAIM_HEADING.search("\n" + (text or ""))
    if not m:
        return ""
    rest = ("\n" + text)[m.end():]
    end = TP_SECTION_END.search(rest)
    return _flat(rest[:end.start()] if end else rest[:2000])


def tp_caption(text: str) -> str:
    """First quote of 8+ words in the "दाबी" section that sits next to a
    caption cue ("क्याप्सनमा ‘…’ लेखिएको छ") ("" if none)."""
    section = tp_claim_section(text)
    for m in TP_QUOTE.finditer(section):
        quote = _flat(next(g for g in m.groups() if g)).strip(" ।")
        context = section[max(0, m.start() - 120):m.end() + 60]
        # the sentence around the quote: a quote the desk got from someone
        # it asked ("… ले टेकपानासँग भने") is evidence, not the claim
        sent_start = max(section.rfind("।", 0, m.start()), section.rfind("\n", 0, m.start())) + 1
        sent_end = section.find("।", m.end())
        sentence = section[sent_start:sent_end if sent_end != -1 else len(section)]
        if len(quote.split()) >= 8 and CAPTION_CUE.search(context) \
                and not leaks_verdict(quote) and not has_word(quote, FINDING_WORDS) \
                and not DESK_SOURCE.search(sentence):
            return quote[:500]
    return ""


def extract_claim(source_name: str, headline: str, evidence_text: str,
                  conclusion_text: str, body_text: str = "",
                  trace: list = None) -> tuple[str, str]:
    """Returns (claim_text, claim_source). body_text is the full raw body
    (the NFC box and the TechPana "दाबी" section are read from it; without
    it, evidence_text and conclusion_text are searched). If `trace` is a
    list, each outlet-specific step tried is appended to it as
    {"step", "text", "refused"} (refused = "" for the step that was used)."""
    full = body_text or (evidence_text + "\n" + conclusion_text)
    trace = trace if trace is not None else []
    if source_name == "nepalfactcheck":
        box = nfc_claim_box(full)
        if box:
            why = box_claim_refusal(box)
            trace.append({"step": "claim_box", "text": box[:300], "refused": why})
            if not why:
                return box, "claim_box"
        question = headline_question(headline)
        if question:
            ok = _usable(question)
            trace.append({"step": "headline_question", "text": question,
                          "refused": "" if ok else "verdict_or_finding_word_or_short"})
            if ok:
                return question, "headline_question"
    elif source_name == "techpana":
        box = tp_box(full)
        if box and box["claim"]:
            why = box_claim_refusal(box["claim"])
            trace.append({"step": "claim_box", "text": box["claim"][:300], "refused": why})
            if not why:
                return box["claim"], "claim_box"
        caption = tp_caption(full)
        if caption and not leaks_verdict(caption):
            trace.append({"step": "claim_caption", "text": caption[:300], "refused": ""})
            return caption, "claim_caption"
    claim, source = lead_claim(headline, evidence_text)
    trace.append({"step": source, "text": claim[:300], "refused": ""})
    return claim, source


def lead_claim(headline: str, evidence_text: str) -> tuple[str, str]:
    """The fallback steps, both outlets: a quote in the lead, the lead
    sentence, the "दाबी" section's first sentence, the cleaned headline.
    (Also used by pipeline/claim_groups.py, so grouping does not depend on
    which step or person wrote claim_text.)"""
    lead = _lead_sentences(evidence_text[:1500])
    for i, sentence in enumerate(lead):
        if not VIRAL.search(sentence):
            continue
        if is_generic(sentence):
            # "a video is going viral." -> the claim is in the next sentence
            if i + 1 < len(lead) and not is_generic(lead[i + 1]):
                sentence = sentence + " " + lead[i + 1]
            else:
                continue
        # A quote is the claim only if it is a statement, not a name
        quotes = [q for q in QUOTE.findall(sentence)
                  if not leaks_verdict(q) and len(q.split()) >= 5]
        if quotes:
            return max(quotes, key=len).strip(), "lead_quote"
        if 20 <= len(sentence) <= 400 and not leaks_verdict(sentence):
            return sentence, "lead"

    heading = CLAIM_HEADING.search("\n" + evidence_text)
    if heading:
        for sentence in split_sentences(("\n" + evidence_text)[heading.end():])[:4]:
            if 20 <= len(sentence) <= 400 and not leaks_verdict(sentence) \
                    and not is_generic(sentence) \
                    and not re.match(r"^[\d१-९]+\)?$", sentence):
                return sentence, "claim_section"

    cleaned = clean_headline(headline)
    return (cleaned or (headline or "").strip()), "headline"


def claim_has_leak(claim_text: str) -> bool:
    """For tests: a verdict word left in a claim. (Cue words such as नक्कली
    are only removed from headlines: "नक्कली भुटानी शरणार्थी" is a topic.)"""
    return leaks_verdict(claim_text)
