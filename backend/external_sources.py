import html
import os
import re
import xml.etree.ElementTree as ET
from typing import Any
from urllib.parse import urlparse

import httpx

ALLOWED_EXTERNAL_HOSTS = {
    "medlineplus.gov",
    "www.medlineplus.gov",
    "pubmed.ncbi.nlm.nih.gov",
}

MEDLINEPLUS_SEARCH_URL = "https://wsearch.nlm.nih.gov/ws/query"
PUBMED_ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
PUBMED_ESUMMARY_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")
_XML_UNSAFE_RE = re.compile(r"<!\s*(?:DOCTYPE|ENTITY)", re.IGNORECASE)
_FILLER_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "for", "from", "how", "i", "in", "is", "it", "me", "my", "of", "on",
    "or", "the", "to", "what", "when", "where", "which", "who", "why", "with",
    "about", "cause", "causes", "symptom", "symptoms", "sign", "signs",
    "management", "manage", "managing", "treatment", "treat", "treating",
    "therapy", "therapies", "remedy", "remedies", "cure", "cures", "relief",
    "prevention", "prevent", "preventing", "diagnosis", "diagnose", "overview",
    "guidance", "guide", "help", "explain", "tell", "patient", "patients",
    "person", "people", "should", "could", "would", "handled", "handle",
    "chronic", "acute", "severe", "mild", "syndrome", "disease", "diseases",
    "disorder", "disorders", "condition", "conditions", "illness", "problem",
    "problems", "issue", "issues", "test", "testing", "health", "medical",
    "general", "common",
}
_GENERIC_BODY_WORDS = {"pain", "ache", "care", "drug", "drugs", "medicine", "medicines"}
_NOISE_TITLES = ("palliative care", "hospice care", "end of life")


def _strip_html(raw: str) -> str:
    if not raw:
        return ""
    unescaped = html.unescape(raw)
    no_tags = _HTML_TAG_RE.sub(" ", unescaped)
    return _WHITESPACE_RE.sub(" ", no_tags).strip()


def _is_allowed_external_url(url: str) -> bool:
    if not isinstance(url, str):
        return False
    cleaned = url.strip()
    if not cleaned.startswith("https://"):
        return False
    try:
        parsed = urlparse(cleaned)
        return (parsed.hostname or "").lower() in ALLOWED_EXTERNAL_HOSTS
    except Exception:
        return False


def _clean_search_phrase(query: str) -> str:
    cleaned = _WHITESPACE_RE.sub(" ", (query or "").strip())
    if not cleaned:
        return ""
    tokens = re.findall(r"[A-Za-z0-9-]+", cleaned)
    focused = [t for t in tokens if t.lower() not in _FILLER_WORDS]
    phrase = " ".join(focused) if focused else cleaned
    return phrase[:160]


def _query_tokens(term: str) -> list[str]:
    return [t.lower() for t in re.findall(r"[A-Za-z0-9]{3,}", term or "") if t.lower() not in _FILLER_WORDS]


def _token_matches_title(tok: str, title_lower: str) -> bool:
    if tok in title_lower:
        return True
    if len(tok) >= 6:
        stem = tok[:5]
        return any(word.startswith(stem) for word in re.findall(r"[a-z0-9]+", title_lower))
    return False


def _search_medlineplus(client: httpx.Client, term: str, max_results: int) -> list[dict[str, Any]]:
    resp = client.get(
        MEDLINEPLUS_SEARCH_URL,
        params={"db": "healthTopics", "term": term, "retmax": max(max_results * 2, 8)},
    )
    resp.raise_for_status()
    xml_text = resp.text or ""
    if _XML_UNSAFE_RE.search(xml_text):
        return []

    root = ET.fromstring(xml_text)
    tokens = _query_tokens(term)
    specific_tokens = [tok for tok in tokens if tok not in _GENERIC_BODY_WORDS] or tokens
    scored: list[tuple[int, int, int, int, dict[str, Any]]] = []
    seen_urls: set[str] = set()

    for idx, doc in enumerate(root.findall(".//list/document")):
        url = (doc.attrib.get("url") or "").strip()
        if not _is_allowed_external_url(url) or url in seen_urls:
            continue

        fields: dict[str, str] = {}
        for content in doc.findall("content"):
            name = (content.attrib.get("name") or "").strip()
            text_val = "".join(content.itertext())
            if name and text_val:
                fields[name.lower()] = _strip_html(text_val)

        title = fields.get("title") or ""
        summary = fields.get("fullsummary") or fields.get("snippet") or ""
        if not title or not summary:
            continue

        title_lower = title.lower()
        summary_head = summary[:500].lower()
        if any(noise in title_lower for noise in _NOISE_TITLES) and not any(
            noise_tok in tokens for noise_tok in ("palliative", "hospice", "life")
        ):
            continue

        specific_title_hits = sum(1 for tok in specific_tokens if _token_matches_title(tok, title_lower))
        if specific_tokens and specific_title_hits == 0:
            continue

        total_title_hits = sum(1 for tok in tokens if _token_matches_title(tok, title_lower))
        summary_hits = sum(1 for tok in tokens if tok in summary_head)

        seen_urls.add(url)
        scored.append((
            -specific_title_hits,
            -total_title_hits,
            -summary_hits,
            idx,
            {
                "text": f"{title}\n\n{summary}"[:4000],
                "metadata": {
                    "url": url,
                    "title": title,
                    "publisher": "MedlinePlus (National Library of Medicine / NIH)",
                    "section_name": title,
                    "section_number": "MedlinePlus Health Topic",
                },
            },
        ))

    scored.sort(key=lambda row: (row[0], row[1], row[2], row[3]))
    return [row[4] for row in scored[:max_results]]


def _search_pubmed(client: httpx.Client, term: str, max_results: int) -> list[dict[str, Any]]:
    api_key = os.getenv("NCBI_API_KEY", "").strip()
    search_params: dict[str, Any] = {
        "db": "pubmed",
        "term": f"{term}[Title/Abstract]",
        "retmode": "json",
        "retmax": max_results,
        "sort": "relevance",
    }
    if api_key:
        search_params["api_key"] = api_key

    s_resp = client.get(PUBMED_ESEARCH_URL, params=search_params)
    s_resp.raise_for_status()
    pmids = [
        str(p).strip()
        for p in (s_resp.json().get("esearchresult") or {}).get("idlist", [])
        if str(p).strip().isdigit()
    ]
    if not pmids:
        return []

    sum_params: dict[str, Any] = {
        "db": "pubmed",
        "id": ",".join(pmids[:max_results]),
        "retmode": "json",
    }
    if api_key:
        sum_params["api_key"] = api_key

    sum_resp = client.get(PUBMED_ESUMMARY_URL, params=sum_params)
    sum_resp.raise_for_status()
    result_obj = sum_resp.json().get("result") or {}

    chunks: list[dict[str, Any]] = []
    for pmid in result_obj.get("uids", []):
        pmid_str = str(pmid).strip()
        if not pmid_str.isdigit():
            continue
        article = result_obj.get(pmid_str) or {}
        title = _strip_html(str(article.get("title") or "")).rstrip(".")
        journal = _strip_html(str(article.get("fulljournalname") or article.get("source") or ""))
        pubdate = _strip_html(str(article.get("pubdate") or ""))
        url = f"https://pubmed.ncbi.nlm.nih.gov/{pmid_str}/"
        if not title or not _is_allowed_external_url(url):
            continue

        publisher = f"{journal} (PubMed / NIH)" if journal else "PubMed (NIH)"
        meta_line = f"{title}. Published in {journal} ({pubdate})." if journal else title
        chunks.append({
            "text": meta_line[:2000],
            "metadata": {
                "url": url,
                "title": title,
                "publisher": publisher,
                "section_name": title,
                "section_number": f"PMID {pmid_str}",
            },
        })
        if len(chunks) >= max_results:
            break

    return chunks


def search_verified_medical_web(query: str, max_results: int = 4) -> list[dict[str, Any]]:
    """Query official NIH MedlinePlus and PubMed endpoints for verified https:// evidence."""
    term = _clean_search_phrase(query)
    if not term:
        return []

    max_results = max(1, min(int(max_results), 5))
    chunks: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    try:
        with httpx.Client(timeout=4.0, follow_redirects=False) as client:
            try:
                for item in _search_medlineplus(client, term, max_results):
                    url = item["metadata"]["url"]
                    if url not in seen_urls:
                        seen_urls.add(url)
                        chunks.append(item)
            except Exception as e:
                print(f"[WARN] MedlinePlus lookup skipped: {e}")

            if len(chunks) < 2 and len(term.split()) >= 2:
                try:
                    remaining = max_results - len(chunks)
                    for item in _search_pubmed(client, term, remaining):
                        url = item["metadata"]["url"]
                        if url not in seen_urls:
                            seen_urls.add(url)
                            chunks.append(item)
                except Exception as e:
                    print(f"[WARN] PubMed lookup skipped: {e}")
    except Exception as e:
        print(f"[WARN] External medical search failed: {e}")

    return chunks[:max_results]
