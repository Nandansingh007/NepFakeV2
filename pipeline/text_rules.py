# pipeline/text_rules.py
# =============================================================================
# Word lists and small text helpers shared by the claim extractor, the
# evidence cleaner and the leakage tests. One list, so the tests check
# exactly what the cleaners remove.
# =============================================================================

import re

# Verdict words: any of these in a model input gives the label away.
VERDICT_WORDS = [
    "मिथ्या", "भ्रामक", "अपुष्ट", "झुटो", "झूटो", "असत्य", "गलत", "भ्रम",
]
# "True" words only count as a verdict inside a finding sentence (they are
# ordinary words elsewhere: "यो कुरा सत्य हो" in a narrative).
TRUE_WORDS = ["सही", "सत्य", "साँचो"]

# Cue words in fact-checker headlines that hint at the verdict
CUE_WORDS = [
    "नझुक्किनुस्", "नझुक्किनुहोस्", "नक्कली", "फेक", "झुक्किनुभयो",
    "भ्रममा", "हल्ला",
]

# Headline prefixes ("फ्याक्टचेक:", "टेकपाना फ्याक्टचेकः", "Fact Check:")
HEADLINE_PREFIX = re.compile(
    r"^\s*(?:टेकपाना\s*)?(?:फ्याक्ट\s*चेक|फ्याक्टचेक|तथ्य\s*जाँच|fact[\s\-]*check)\s*[:ः\-–—!]*\s*",
    re.IGNORECASE)

# Sentences that report the fact-checker's finding
FINDING_CUE = re.compile(
    r"फ्याक्ट\s*चेक|फ्याक्टचेक|तथ्य\s*जाँच|तथ्यजाँच|पुष्टि|नेपालफ्याक्टचेक|अनुसन्धानबाट|ठहर")
# NFC's verdict phrase, also inside older articles' "तथ्य : सही सूचना" box
VERDICT_PHRASE = re.compile(r"(?:सही|सत्य|साँचो|मिथ्या|भ्रामक|अपुष्ट)\s*सूचना")

DEVANAGARI = re.compile(r"[ऀ-ॿ]")
LATIN = re.compile(r"[A-Za-z]")


# Devanagari letters and vowel signs, NOT the danda (।, ॥) or the digits:
# "भ्रामक।" is the word भ्रामक followed by a full stop. (Before 28 Nov 2026
# the danda counted as a letter, so "तथ्य : भ्रामक।" was not caught.)
_LETTER = "\u0900-\u0963\u0971-\u097F"

# Tag words that are never anything but a verdict, so any word that starts
# with them counts too: भ्रामकका, भ्रामकता, मिथ्यापूर्ण, अपुष्टता.
# (भ्रम and गलत stay whole-word only: भ्रमण is travel, गलती is a mistake.)
TAG_STEMS = ["मिथ्या", "भ्रामक", "अपुष्ट"]


def has_word(text: str, words) -> bool:
    """Whole-word match for Devanagari (भ्रम must not match भ्रमण)."""
    return any(
        re.search(rf"(?<![{_LETTER}]){re.escape(w)}(?![{_LETTER}])", text or "")
        for w in words)


def has_tag_stem(text: str) -> bool:
    """A word starting with a verdict tag (मिथ्या…, भ्रामक…, अपुष्ट…)."""
    return any(re.search(rf"(?<![{_LETTER}]){w}", text or "") for w in TAG_STEMS)


def leaks_verdict(sentence: str) -> bool:
    """True if a sentence gives the verdict away."""
    if has_word(sentence, VERDICT_WORDS) or has_tag_stem(sentence) \
            or VERDICT_PHRASE.search(sentence or ""):
        return True
    if re.search(r"\b(?:misleading|false|fake|unverified)\b", sentence or "", re.I):
        return True
    return bool(FINDING_CUE.search(sentence or "")) and has_word(sentence, TRUE_WORDS)


def split_sentences(text: str) -> list[str]:
    """Split on the danda (।), ? and line breaks; keep non-empty pieces."""
    parts = re.split(r"(?<=[।?!|])\s*|\n+", (text or "").replace("\xa0", " "))
    return [p.strip() for p in parts if p and p.strip()]


def devanagari_share(text: str) -> float:
    """Share of letters that are Devanagari (0..1); 0 if no letters."""
    dev = len(DEVANAGARI.findall(text or ""))
    lat = len(LATIN.findall(text or ""))
    return dev / (dev + lat) if dev + lat else 0.0


def text_leaks(text: str) -> bool:
    """True if any sentence of a text gives the verdict away. (Checked per
    sentence: a finding cue in one sentence and an ordinary सही in another
    is not a verdict.)"""
    return any(leaks_verdict(s) for s in split_sentences(text))


# -----------------------------------------------------------------------------
# Sentences that state the answer without a verdict word (Dec 2026)
# -----------------------------------------------------------------------------
# 1. The desk reports its own result: "तर, नेपालफ्याक्टचेकले गरेको तथ्य जाँचमा
#    उक्त भिडिओ एआई जेनेरेटेड भएको पुष्टि भएको छ ।" The outlet (or "our
#    fact-check") is the agent, and the verb announces a result. This is the
#    conclusion in the outlet's words; it was in the evidence of 203
#    benchmark rows (7 Dec data).
DESK_AGENT = re.compile(
    r"(?:टेकपाना|नेपाल\s*फ्याक्ट\s*चेक|नेपालफ्याक्टचेक)\s*(?:फ्याक्ट\s*चेक\s*|फ्याक्टचेक\s*)?(?:डेस्क\s*)?"
    r"(?:ले\s*गरेको|ले\s*गर्दा|को\s*(?:तथ्य\s*जाँच|तथ्यजाँच|फ्याक्ट\s*चेक|फ्याक्टचेक|अनुसन्धान))"
    r"|हाम्रो\s*(?:तथ्य\s*जाँच|तथ्यजाँच|अनुसन्धान)"
    r"|(?:तथ्य\s*जाँच|तथ्यजाँच)(?:मा|बाट|ले|को\s*क्रममा|का\s*क्रममा)"
    r"|(?:फ्याक्ट\s*चेक|फ्याक्टचेक)(?:मा|अनुसार|बाट)"
    r"|अनुसन्धानबाट")
DESK_RESULT = re.compile(r"पुष्टि|ठहर|देखिएको\s*छ|पाइएको\s*छ|पाइयो|(?:हो|हुन्)\s*[।!]?\s*$|रहेको\s*छ")

# 2. A finding stated as a fact about the post: "त्यो फेक, डिपफेक भिडियो हो।",
#    "भाइरल भिडियो ७ वर्ष पुरानो हो।". Subject (the video/photo/post/claim) +
#    a finding word + the copula हो/हुन् at the end. Fabrication words and
#    old/out-of-context words are both listed, so neither label loses more.
FINDING_SUBJECT = re.compile(r"भिडि[यओ]ो?|भिडियो|भिडिओ|तस्बिर|फोटो|पोस्ट|दा[बव]ी|सामग्री|अडियो|स्क्रिनसट|स्क्रिनशट|समाचार")
FINDING_STATE = re.compile(
    r"नक्कली|बनावटी|चिपफेक|डिपफेक|डीपफेक|(?<![ऀ-ॣॱ-ॿ])फेक"
    r"|एआई[\s-]*(?:निर्मित|सिर्जित|जेनेरेटेड)|एडिट(?:ेड)?|सम्पादित"
    r"|पुरानो|असम्बन्धित|फरक\s*सन्दर्भ"
    # "made by AI" in any wording ("एआईले नै तयार पारेको हो", "तस्बिर चैं एआई
    # हो", "गुगल एआईबाट तयार भएको हो"): 12 benchmark rows kept one (audit 9 Dec
    # 2026). Still needs a subject and the copula at the end, so "एआई टुलमा
    # जाँच गर्‍यौँ" (a step) stays.
    r"|(?<![ऀ-ॣॱ-ॿ])एआई|आर्टिफिसियल\s*इन्टेलिजेन्स")
FINDING_END = re.compile(r"(?:हो|हुन्|होइन|होइनन्)\s*[।!]?\s*$")


# 1b. The same desk report in another word order (audit 9 Dec 2026: 10
#    benchmark rows kept one): "तर [OUTLET] फ्याक्टचेकका क्रममा उक्त तस्विर
#    एआईबाट तयार … पुष्टि भएको छ", "[OUTLET]ले तथ्यजाँच गर्ने क्रममा उक्त
#    भिडिओ डिपफेक भएको पाइएको छ". Three parts anywhere in the sentence: the
#    outlet (or "हाम्रो"), the act of checking, and a result verb.
DESK_WHO = re.compile(r"टेकपाना|नेपाल\s*फ्याक्ट\s*चेक|नेपालफ्याक्टचेक|\[OUTLET\]|हाम्रो")
DESK_ACT = re.compile(r"तथ्य\s*-?\s*जाँच|तथ्यजाँच|फ्याक्ट\s*चेक|फ्याक्टचेक|अनुसन्धान|परीक्षण"
                      r"|हाम्रो\s*तथ्य")   # NFC typo "हाम्रो तथ्य यो भिडियो … पुष्टि गरेको छ"
DESK_VERB = re.compile(r"पुष्टि|ठहर|निष्कर्ष|(?:पाइएको|देखिएको|खुलेको)\s*(?:छ|हो)|पाइयो|देखियो|खुल्यो")


# "SynthID … पहिचान गर्न प्रयोग हुने प्रविधि हो": describes a tool, not the post
TOOL_DEFINITION = re.compile(r"(?:प्रविधि|मोडेल|टुल|उपकरण|सफ्टवेयर)\s*(?:हो|हुन्)\s*[।!]?\s*$")


def states_finding(sentence: str) -> str:
    """"desk" or "finding" if a sentence states the answer without a
    verdict word (see above), else ""."""
    s = (sentence or "").strip()
    if DESK_AGENT.search(s) and DESK_RESULT.search(s):
        return "desk"
    if DESK_WHO.search(s) and DESK_ACT.search(s) and DESK_VERB.search(s):
        return "desk"
    if FINDING_SUBJECT.search(s) and FINDING_STATE.search(s) and FINDING_END.search(s) \
            and "भनेको" not in s \
            and not TOOL_DEFINITION.search(s):   # a definition ("डिपफेक भनेको … हो",
        #                                          "भिओ गुगलको … एआई भिडिओ मोडेल हो")
        return "finding"
    return ""


# -----------------------------------------------------------------------------
# The lead's answer block (audit 9 Dec 2026)
# -----------------------------------------------------------------------------
# Both outlets open with: the viral claim, then the desk's result ("तर, …
# तथ्यजाँचमा … पुष्टि भएको छ"), then one or two sentences that say what the
# post really is ("भिडियो नेपालको नभई भारतको हो।"), then the first section
# heading. The sentences after the desk's result are the answer too (37
# benchmark rows kept one), so everything from the desk's result to the first
# heading leaves the evidence. A heading is one of the outlets' section names
# on a line of its own.
LEAD_END_HEADING = re.compile(
    r"^\s*(?:के\s*(?:हो|छ)\s*(?:दा[वब]ी|तथ्य|भिडि[यओ]ो?|भाइरल\s*सामग्री(?:मा)?)[^।]{0,25}\??"
    r"|दा[वब]ी(?:\s*[\d१-९]+)?|दा[वब]ी\s*के\s*छ|दा[वब]ीको\s*प्रभाव|अनुसन्धान|तथ्य\s*जाँच|तथ्यजाँच|तथ्य|पृष्ठभूमि|"
    r"भाइरल\s*(?:पोस्ट|भिडि[यओ]ो?|तस्बिर|फोटो)\s*(?:मा\s*के\s*छ)?)\s*\??\s*[:ः]?\s*$")
