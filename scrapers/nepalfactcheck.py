# scrapers/nepalfactcheck.py
# =============================================================================
# NepalFactCheck scraper.
# Scrapes: nepalfactcheck.org/news/page/{n}/
#
# HTML structure (verified 05 Sep 2026):
#   Listing:     WordPress — articles in <article> tags
#   URL pattern: nepalfactcheck.org/YYYY/MM/slug
#   Date:        meta article:published_time — raw ISO string stored as-is
#   Verdict:     1. SVG image filename: bhramak.svg / mithya.svg etc.
#                2. Title keyword: "भ्रामक", "मिथ्या", "गलत" etc.
#                3. Conclusion section text
#                4. Full body search
#
# Stage 1 principles:
#   - date_published stored as raw ISO string as-is
#   - published_date_iso = first 10 chars for cutoff check ONLY
#   - published_date_iso NOT stored in raw JSON
#
# Fix (21 Sep 2026):
#   - get_article_links() now extracts BS date from card text
#     instead of URL approximation (YYYY-MM-01 was causing missed articles)
# =============================================================================

import re
from datetime import date
from typing import Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from scrapers.base import BaseScraper
from schema.schema import RawArticle
from scrapers.techpana import BS_MONTHS, parse_bs_date_from_text  # FIX: added parse_bs_date_from_text


# =============================================================================
# VERDICT EXTRACTION
# =============================================================================

SVG_VERDICT_MAP = {
    "bhramak": "भ्रामक सूचना",
    "mithya":  "मिथ्या सूचना",
    "apusto":  "अपुष्ट सूचना",
    "sahi":    "सही सूचना",
}

VERDICT_KEYWORDS = {
    "मिथ्या सूचना": "मिथ्या सूचना",
    "भ्रामक सूचना": "भ्रामक सूचना",
    "अपुष्ट सूचना": "अपुष्ट सूचना",
    "सही सूचना":    "सही सूचना",
    "मिथ्या":       "मिथ्या सूचना",
    "भ्रामक":       "भ्रामक सूचना",
    "अपुष्ट":       "अपुष्ट सूचना",
    "सही":          "सही सूचना",
    "गलत":          "मिथ्या सूचना",
    "misleading":   "भ्रामक सूचना",
    "false":        "मिथ्या सूचना",
    "unverified":   "अपुष्ट सूचना",
    "true":         "सही सूचना",
}

BS_MONTH_NAMES = list(BS_MONTHS.keys())

CONCLUSION_MARKERS = [
    "तथ्य जाँच/निष्कर्ष",
    "निष्कर्ष",
    "तथ्य जाँच",
]


def header_tag_line(body_text: str, title: str = "") -> str:
    """
    The article's own tag line: the line just above the first copy of the
    title (normally line 2). Falls back to line 2 when the title is not
    found in the first 6 lines. (Brief B3: a fixed line number breaks as
    soon as the site adds a menu line.)
    """
    lines = body_text.split("\n") if body_text else []
    if title:
        for i, line in enumerate(lines[:6]):
            if i >= 1 and line.strip() == title.strip():
                return lines[i - 1]
    return lines[2] if len(lines) > 2 else ""


def extract_verdict_from_header(body_text: str, title: str = "") -> Optional[str]:
    """Article's own tag line. The page-wide SVG search picked sidebar
    badges: 39 of 677 verdicts wrong (fixed Oct 2026)."""
    head = header_tag_line(body_text, title)
    found = [v for v in ("मिथ्या सूचना", "भ्रामक सूचना", "सही सूचना", "अपुष्ट सूचना") if v in head]
    return found[0] if len(found) == 1 else None


# NFC states its verdict a second time in the article text: the box
# "तथ्य : <verdict> …" line(s), and the lead "यो/उक्त दावी <verdict> …".
# Used to cross-check the header tag (Dec 2026: 6 benchmark rows had tag
# मिथ्या while their own text said भ्रामक, or named a second verdict).
# The box heading is also written "तथ्य/निष्कर्ष :", "तथ्यजाँच :" (164 NFC
# articles), with the colon or the verdict on the next line; and the lead
# also says "यो दावी गलत छ" (= FALSE, FIELD_RULES.md "Words"). Audit 9 Dec
# 2026: 3 benchmark rows with a second verdict were missed before.
NFC_FACT_LINE = re.compile(
    r"(?:^|\n)\s*(?:तथ्य\s*जाँ+च|तथ्यजाँ+च|तथ्य)(?:\s*/\s*नि[ष्श]्कर्ष)?\s*\n?\s*[:ः]\s*\n?\s*([^\n]{0,200})")
NFC_LEAD_VERDICT = re.compile(
    r"(?:यो|उक्त)\s*दा[वब]ी\s*(?:पनि\s*)?(मिथ्या|भ्रामक|अपुष्ट|सही|झुटो|झूटो|गलत)")
_FIRST_VERDICT = re.compile(r"मिथ्या|भ्रामक|अपुष्ट|सही|झुटो|झूटो")
# "आंशिक रूपमा सही" (partly true) is NFC's wording for a MISLEADING finding,
# not a TRUE verdict
_PARTLY_TRUE = re.compile(r"आंशिक\s*(?:रूपमा|रुपमा)?\s*सही")
_TEXT_TO_TAG = {"मिथ्या": "मिथ्या सूचना", "झुटो": "मिथ्या सूचना", "झूटो": "मिथ्या सूचना",
                "गलत": "मिथ्या सूचना",
                "भ्रामक": "भ्रामक सूचना", "अपुष्ट": "अपुष्ट सूचना", "सही": "सही सूचना"}


def text_verdicts(body_text: str) -> set:
    """Verdicts (as tag phrases) NFC names in its own text: the first verdict
    word of each box "तथ्य :" line, and the lead "यो दावी <verdict>"."""
    found = set()
    for m in NFC_FACT_LINE.finditer(body_text or ""):
        v = _FIRST_VERDICT.search(_PARTLY_TRUE.sub("", m.group(1)))
        if v:
            found.add(_TEXT_TO_TAG[v.group(0)])
    text = body_text or ""
    for m in NFC_LEAD_VERDICT.finditer(text):
        rest = text[m.end():m.end() + 40]
        rest = rest[:min([i for i in (rest.find("।"), rest.find("\n")) if i != -1] or [len(rest)])]
        if "?" in rest or re.search(r"नभएको|होइन|हैन|छैन|नरहेको|हुँदैन", rest):
            continue           # "के यो दावी सही हो ?", "उक्त दावी सही नभएको …"
        if m.group(1) == "गलत" and not re.match(
                r"\s*(?:छ|हो|देखियो|देखिएको|रहेको|पुष्टि|ठहर)", rest):
            continue           # only "दावी गलत छ/हो/देखियो"; not "गलत सन्दर्भ"
        found.add(_TEXT_TO_TAG[m.group(1)])
    return found


def tag_conflicts_with_text(tag: str, body_text: str) -> bool:
    """True if the article text names a verdict other than its header tag."""
    return bool(text_verdicts(body_text) - {tag})


def is_explainer(body_text: str, title: str = "") -> bool:
    """Explainers (tag "एक्सप्लेनर") explain a topic and check no claim.
    A tag line that also carries "तथ्यजाँच" is a fact-check written in
    explainer style (first seen 23 Nov 2026), so it keeps its verdict."""
    head = header_tag_line(body_text, title)
    return "एक्सप्लेनर" in head and "तथ्यजाँच" not in head


def extract_verdict_from_svg(soup: BeautifulSoup) -> Optional[str]:
    """Extract verdict from SVG image filename."""
    for img in soup.find_all("img", src=True):
        src = img.get("src", "").lower()
        for keyword, verdict in SVG_VERDICT_MAP.items():
            if keyword in src:
                return verdict
    return None


def extract_verdict_from_title(title: str) -> Optional[str]:
    """Extract verdict from article title keyword."""
    if not title:
        return None
    for keyword, verdict in VERDICT_KEYWORDS.items():
        if keyword in title:
            return verdict
    return None


def extract_verdict_from_conclusion(body_text: str) -> Optional[str]:
    """Extract verdict from conclusion section text."""
    if not body_text:
        return None
    search_text = body_text
    for marker in CONCLUSION_MARKERS:
        idx = body_text.find(marker)
        if idx != -1:
            search_text = body_text[idx:]
            break
    for keyword, verdict in VERDICT_KEYWORDS.items():
        if keyword in search_text:
            return verdict
    return None


def extract_verdict_from_body(body_text: str) -> Optional[str]:
    """Full body search — last resort."""
    if not body_text:
        return None
    for keyword, verdict in VERDICT_KEYWORDS.items():
        if keyword in body_text:
            return verdict
    return None


def date_iso_from_url(url: str) -> str:
    """
    Extract approximate date from NepalFactCheck URL pattern /YYYY/MM/.
    Returns "YYYY-MM-01" — fallback only when BS date not in card text.
    Returns "" if pattern not found.
    """
    match = re.search(r"/(\d{4})/(\d{2})/", url)
    if match:
        return f"{match.group(1)}-{match.group(2)}-01"
    return ""


# =============================================================================
# NEPALFACTCHECK SCRAPER
# =============================================================================

class NepalfactcheckScraper(BaseScraper):
    """
    Scraper for NepalFactCheck Nepali fact-checks.
    nepalfactcheck.org/news/page/{n}/
    Incremental: last_published_date from last_run.json
    """

    def __init__(self):
        super().__init__("nepalfactcheck")
        self.base_url = self.config["base_url"]

    def get_article_links(self, page_url: str) -> list[tuple[str, str]]:
        """
        Extract article URLs and listing-page dates from NepalFactCheck.

        NFC HTML structure (verified Sep 2026):
          <div class="item-desc lowerpart">
            अशोज ६, २०८३              ← BS date is here
            <a href="/2026/09/slug">title</a>
            excerpt...
          </div>

        No <article> tags used. Date is in the parent div of the link.

        Returns:
            List of (url, date_iso) tuples.
            date_iso extracted from parent div text via parse_bs_date_from_text().
            Falls back to URL pattern "YYYY-MM-01" if no BS date found.
        """
        html = self.fetch_page(page_url)
        if not html:
            return []

        soup = BeautifulSoup(html, "lxml")
        link_tuples = []
        seen = set()

        # Strategy 1: <article> tags (some server environments render these)
        articles_found = soup.find_all("article")
        self.logger.info(f"NFC raw <article> count: {len(articles_found)}")

        for article_tag in articles_found:
            # Date and title are in the PARENT div, not inside <article>
            parent = article_tag.find_parent("div") or article_tag
            parent_text = parent.get_text(" ", strip=True)
            date_iso = parse_bs_date_from_text(parent_text) or ""
            for a in article_tag.find_all("a", href=True):
                href = a["href"]
                if not re.search(r"/\d{4}/\d{2}/", href):
                    continue
                url = href if href.startswith("http") else urljoin("https://nepalfactcheck.org", href)
                if url not in seen:
                    seen.add(url)
                    link_tuples.append((url, date_iso or date_iso_from_url(url)))

        self.logger.info(f"NFC Strategy 1 (<article> tags): {len(link_tuples)} links")

        # Strategy 2: heading tags h2/h3
        if not link_tuples:
            for tag in ["h2", "h3"]:
                for heading in soup.find_all(tag):
                    a = heading.find("a", href=True)
                    if not a:
                        continue
                    href = a["href"]
                    url = href if href.startswith("http") else urljoin("https://nepalfactcheck.org", href)
                    parent = heading.find_parent("div") or heading
                    date_iso = parse_bs_date_from_text(
                        parent.get_text(" ", strip=True)
                    ) or date_iso_from_url(url)
                    if url not in seen:
                        seen.add(url)
                        link_tuples.append((url, date_iso))

            self.logger.info(f"NFC Strategy 2 (h2/h3): {len(link_tuples)} links")

        # Strategy 3: all links matching article URL pattern
        # Verified structure: date is in <div class="item-desc lowerpart">
        # which is the direct parent of the <a> tag
        if not link_tuples:
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if re.search(r"nepalfactcheck\.org/\d{4}/\d{2}/\S+", href):
                    if href not in seen:
                        seen.add(href)
                        parent = a.find_parent("div") or a
                        date_iso = parse_bs_date_from_text(
                            parent.get_text(" ", strip=True)
                        ) or date_iso_from_url(href)
                        link_tuples.append((href, date_iso))

            self.logger.info(f"NFC Strategy 3 (all links): {len(link_tuples)} links")

        # Filter out category/tag/pagination URLs
        link_tuples = [
            (url, date_iso) for url, date_iso in link_tuples
            if re.search(r"/\d{4}/\d{2}/", url)
            and "nepalfactcheck.org" in url
            and not url.endswith("/category/")
            and not url.endswith("/tag/")
            and "?p=" not in url
        ]

        self.logger.info(
            f"Found {len(link_tuples)} article links on {page_url}"
        )
        return link_tuples

    def scrape_article(self, url: str) -> Optional[RawArticle]:
        """
        Scrape a single NepalFactCheck article.

        Sets two date fields:
          date_published:     raw ISO string stored in JSON as-is
          published_date_iso: first 10 chars for cutoff tracking, NOT stored
        """
        html = self.fetch_page(url)
        if not html:
            self.logger.warning(f"Failed to fetch: {url}")
            return None

        soup = BeautifulSoup(html, "lxml")

        try:
            # --- Title ---
            title = ""
            h1 = soup.find("h1")
            if h1:
                title = h1.get_text(strip=True)
            if not title:
                og_title = soup.find("meta", property="og:title")
                if og_title:
                    title = og_title.get("content", "").strip()
                    title = title.replace(" - Nepal Factcheck", "").strip()
            if not title:
                self.logger.warning(f"No title: {url}")
                return None

            # --- Body text ---
            body_text = ""
            content_div = (
                soup.find("div", class_="entry-content") or
                soup.find("div", class_="post-content") or
                soup.find("div", class_="post-body") or
                soup.find("div", class_=re.compile(r"content|article|post", re.I)) or
                soup.find("article") or
                soup.find("main")
            )

            if content_div:
                for tag in content_div.find_all(["script", "style", "nav"]):
                    tag.decompose()
                body_text = content_div.get_text(separator="\n", strip=True)

            # Fallback — full page text
            if not body_text or len(body_text) < 100:
                for tag in soup.find_all(["header", "footer", "nav", "script", "style"]):
                    tag.decompose()
                body_text = soup.get_text(separator="\n", strip=True)

            if not body_text:
                self.logger.warning(f"No body text: {url}")
                return None

            # --- Date ---
            # date_published:     raw ISO string stored as-is
            # published_date_iso: first 10 chars for cutoff tracking only
            date_published = ""
            published_date_iso = ""

            # Strategy 1: article:published_time meta tag
            meta_pub = soup.find("meta", property="article:published_time")
            if meta_pub:
                dt = meta_pub.get("content", "")
                if dt:
                    date_published = dt                  # raw ISO → stored as-is
                    published_date_iso = dt[:10]         # YYYY-MM-DD → cutoff only

            # Strategy 2: URL pattern /YYYY/MM/ as fallback
            if not date_published:
                match = re.search(r"/(\d{4})/(\d{2})/", url)
                if match:
                    date_published = f"{match.group(1)}-{match.group(2)}"
                    published_date_iso = f"{match.group(1)}-{match.group(2)}-01"
                    self.logger.warning(f"Date fallback to URL pattern: {url}")

            # --- Author ---
            author = ""
            page_text = soup.get_text()

            for month in BS_MONTH_NAMES:
                idx = page_text.find(month)
                if idx > 10:
                    before = page_text[max(0, idx-80):idx].strip()
                    lines = [l.strip() for l in before.split("\n") if l.strip()]
                    if lines:
                        candidate = lines[-1]
                        if (
                            2 < len(candidate) < 50
                            and not any(c.isdigit() for c in candidate)
                            and not any(
                                skip in candidate
                                for skip in ["होम", "Home", "FAQ", "तथ्यजाँच"]
                            )
                        ):
                            author = candidate
                    break

            if not author:
                author_link = soup.find("a", rel="author")
                if author_link:
                    author = author_link.get_text(strip=True)

            # --- Verdict ---
            raw_verdict = extract_verdict_from_header(body_text)

            if not raw_verdict:
                raw_verdict = extract_verdict_from_title(title)

            if not raw_verdict:
                raw_verdict = extract_verdict_from_conclusion(body_text)

            if not raw_verdict:
                raw_verdict = extract_verdict_from_body(body_text)

            if not raw_verdict:
                self.logger.warning(f"No verdict found: {url}")

            # --- External links ---
            external_links = []
            if content_div:
                for a in content_div.find_all("a", href=True):
                    href = a["href"]
                    if (
                        href.startswith("http")
                        and "nepalfactcheck.org" not in href
                    ):
                        external_links.append(href)

            article = RawArticle(
                source_name="nepalfactcheck",
                source_url=url,
                title=title,
                body_text=body_text,
                raw_verdict_text=raw_verdict or "",
                date_published=date_published,          # raw ISO string
                published_date_iso=published_date_iso,  # cutoff only
                date_scraped=date.today().isoformat(),
                author=author,
                category="factcheck",
                external_links=external_links[:20],
            )

            self.logger.debug(
                f"Scraped: {title[:60]} | "
                f"verdict: {raw_verdict} | "
                f"date_raw: {date_published} | "
                f"date_iso: {published_date_iso}"
            )
            return article

        except Exception as e:
            self.logger.error(f"Error scraping {url}: {e}")
            return None