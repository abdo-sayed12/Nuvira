import os
import re
from datetime import datetime, timezone
from typing import Any, Callable, Optional

# Verified official publications backing the indexed PDFs in data/pdfs/.
# Every URL here is an official https:// publication landing page or DOI record.
VERIFIED_PDF_CATALOG: dict[str, dict[str, str]] = {
    "انيميا و فقر دم-eng.pdf": {
        "title": "Nutritional anaemias: tools for effective prevention and control",
        "publisher": "World Health Organization (WHO)",
        "url": "https://www.who.int/publications/i/item/9789241513067",
    },
    "عيونeng.pdf": {
        "title": "World report on vision",
        "publisher": "World Health Organization (WHO)",
        "url": "https://www.who.int/publications/i/item/9789241516570",
    },
    "اسنان1.pdf": {
        "title": "Oral health surveys: basic methods (5th edition)",
        "publisher": "World Health Organization (WHO)",
        "url": "https://www.who.int/publications/i/item/9789241548649",
    },
    "اسنان2.pdf": {
        "title": "Oral health surveys: basic methods (5th edition)",
        "publisher": "World Health Organization (WHO)",
        "url": "https://www.who.int/publications/i/item/9789241548649",
    },
    "قلب و شرايين_eng.pdf": {
        "title": "Prevention of cardiovascular disease: guidelines for assessment and management of total cardiovascular risk",
        "publisher": "World Health Organization (WHO)",
        "url": "https://www.who.int/publications/i/item/9789241547178",
    },
    "hernandez-2026-pursuing-clinical-trials-adaptable-to-the-moment-advancing-relevance-reach-and-rapid-learning-with-rigor.pdf": {
        "title": "Pursuing Clinical Trials \"Adaptable\" to the Moment: Advancing Relevance, Reach, and Rapid Learning With Rigor",
        "publisher": "Circulation (American Heart Association)",
        "url": "https://www.ahajournals.org/doi/10.1161/CIRCULATIONAHA.126.080225",
    },
    "ho-tedford-2026-clinical-cardiology-at-the-crossroads-perspectives-on-the-next-era-at-circulation.pdf": {
        "title": "Clinical Cardiology at the Crossroads: Perspectives on the Next Era at Circulation",
        "publisher": "Circulation (American Heart Association)",
        "url": "https://www.ahajournals.org/doi/10.1161/CIRCULATIONAHA.126.080205",
    },
}


def is_valid_https_url(url: Any) -> bool:
    """Return True only when url is a non-empty https:// URL."""
    return isinstance(url, str) and url.strip().startswith("https://") and len(url.strip()) > len("https://")


def resolve_source_metadata(metadata: dict[str, Any] | None) -> Optional[dict[str, str]]:
    """Resolve verified {title, publisher, url} from chunk metadata, or None if no valid https URL."""
    if not isinstance(metadata, dict):
        return None

    raw_source = str(metadata.get("source") or "")
    filename = os.path.basename(raw_source.replace("\\", "/"))
    catalog_entry = VERIFIED_PDF_CATALOG.get(filename)

    if catalog_entry and is_valid_https_url(catalog_entry.get("url")):
        return {
            "title": catalog_entry["title"],
            "publisher": catalog_entry["publisher"],
            "url": catalog_entry["url"],
        }

    url = str(metadata.get("url") or metadata.get("source_url") or "").strip()
    if not is_valid_https_url(url):
        return None

    title = str(metadata.get("title") or metadata.get("section_name") or filename or "Medical Evidence").strip()
    publisher = str(metadata.get("publisher") or metadata.get("organization") or "Verified Source").strip()
    return {
        "title": title,
        "publisher": publisher,
        "url": url,
    }


def verify_sources(
    candidates: list[dict[str, Any]],
    allowed_urls: set[str],
    max_items: int = 5,
    retrieved_at: Optional[str] = None,
) -> list[dict[str, str]]:
    """Enforce verified https:// URLs belonging to retrieved chunks, deduplicated and capped."""
    timestamp = retrieved_at or datetime.now(timezone.utc).isoformat()
    verified: list[dict[str, str]] = []
    seen_urls: set[str] = set()

    for item in candidates:
        url = str(item.get("url") or "").strip()
        if not is_valid_https_url(url):
            continue
        if url not in allowed_urls:
            continue
        if url in seen_urls:
            continue
        seen_urls.add(url)
        verified.append({
            "title": str(item.get("title") or "").strip() or "Verified Medical Source",
            "publisher": str(item.get("publisher") or "").strip() or "Medical Authority",
            "url": url,
            "retrieved_at": str(item.get("retrieved_at") or timestamp),
        })
        if len(verified) >= max_items:
            break

    return verified


_ARABIC_SCRIPT_RE = re.compile(r"[\u0600-\u06FF]")
_LATIN_SCRIPT_RE = re.compile(r"[A-Za-z]")


def is_arabic_text(text: str) -> bool:
    """Return True when the text is primarily written in Arabic script."""
    if not isinstance(text, str) or not text.strip():
        return False
    ar_count = len(_ARABIC_SCRIPT_RE.findall(text))
    if ar_count < 2:
        return False
    latin_count = len(_LATIN_SCRIPT_RE.findall(text))
    return ar_count >= max(2, int(latin_count * 0.25))


def is_arabic_source(item: dict[str, Any]) -> bool:
    """Return True when a source item points to an Arabic-language page."""
    url = str(item.get("url") or "").strip().lower()
    title = str(item.get("title") or "")
    if "/ar/" in url or "%d8%" in url or "%d9%" in url:
        return True
    return bool(_ARABIC_SCRIPT_RE.search(title))


def select_language_matched_sources(
    *,
    answer_is_arabic: bool,
    topic_text: str,
    retrieved_sources: list[dict[str, str]],
    catalog_sources_fn: Callable[..., list[dict[str, str]]],
    max_items: int = 5,
    retrieved_at: Optional[str] = None,
) -> list[dict[str, str]]:
    """Return Arabic-only sources for Arabic answers, and English-only sources for all other languages."""
    seen_urls: set[str] = set()
    selected: list[dict[str, str]] = []

    if answer_is_arabic:
        catalog_items = catalog_sources_fn(topic_text, max_items=max_items, retrieved_at=retrieved_at)
        candidates = [*catalog_items, *[s for s in retrieved_sources if is_arabic_source(s)]]
        for item in candidates:
            url = str(item.get("url") or "").strip()
            if not is_valid_https_url(url) or not is_arabic_source(item) or url in seen_urls:
                continue
            seen_urls.add(url)
            selected.append(item)
            if len(selected) >= max_items:
                break
        return selected

    for item in retrieved_sources:
        url = str(item.get("url") or "").strip()
        if not is_valid_https_url(url) or is_arabic_source(item) or url in seen_urls:
            continue
        seen_urls.add(url)
        selected.append(item)
        if len(selected) >= max_items:
            break
    return selected
