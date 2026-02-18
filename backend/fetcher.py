from __future__ import annotations

import asyncio
import os
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import quote_plus

import feedparser


@dataclass(frozen=True)
class FeedCandidate:
    name: str
    url: str
    source_label: str


@dataclass(frozen=True)
class FeedSource:
    country_code: str
    country_name: str
    candidates: tuple[FeedCandidate, ...]


COUNTRY_PROFILES: tuple[tuple[str, str], ...] = (
    ("US", "United States"),
    ("CA", "Canada"),
    ("MX", "Mexico"),
    ("BR", "Brazil"),
    ("AR", "Argentina"),
    ("CL", "Chile"),
    ("CO", "Colombia"),
    ("PE", "Peru"),
    ("GB", "United Kingdom"),
    ("IE", "Ireland"),
    ("FR", "France"),
    ("DE", "Germany"),
    ("ES", "Spain"),
    ("IT", "Italy"),
    ("NL", "Netherlands"),
    ("BE", "Belgium"),
    ("CH", "Switzerland"),
    ("SE", "Sweden"),
    ("NO", "Norway"),
    ("DK", "Denmark"),
    ("FI", "Finland"),
    ("PL", "Poland"),
    ("RO", "Romania"),
    ("CZ", "Czechia"),
    ("HU", "Hungary"),
    ("PT", "Portugal"),
    ("GR", "Greece"),
    ("TR", "Turkey"),
    ("UA", "Ukraine"),
    ("RU", "Russia"),
    ("IL", "Israel"),
    ("AE", "United Arab Emirates"),
    ("SA", "Saudi Arabia"),
    ("EG", "Egypt"),
    ("MA", "Morocco"),
    ("NG", "Nigeria"),
    ("KE", "Kenya"),
    ("GH", "Ghana"),
    ("ZA", "South Africa"),
    ("IN", "India"),
    ("PK", "Pakistan"),
    ("BD", "Bangladesh"),
    ("CN", "China"),
    ("JP", "Japan"),
    ("KR", "South Korea"),
    ("TW", "Taiwan"),
    ("HK", "Hong Kong"),
    ("ID", "Indonesia"),
    ("MY", "Malaysia"),
    ("SG", "Singapore"),
    ("TH", "Thailand"),
    ("VN", "Vietnam"),
    ("PH", "Philippines"),
    ("AU", "Australia"),
    ("NZ", "New Zealand"),
)

DIRECT_FEEDS_BY_COUNTRY: dict[str, tuple[tuple[str, str], ...]] = {
    "GB": (
        ("BBC", "http://feeds.bbci.co.uk/news/world/rss.xml"),
        ("Guardian", "https://www.theguardian.com/world/rss"),
    ),
    "US": (
        ("Reuters", "https://feeds.reuters.com/reuters/topNews"),
    ),
    "DE": (
        ("Deutsche Welle", "https://rss.dw.com/rdf/rss-en-world"),
    ),
    "FR": (
        ("France24", "https://www.france24.com/en/rss"),
    ),
    "TR": (
        ("Hurriyet Daily", "https://www.hurriyetdailynews.com/rss.aspx"),
    ),
    "JP": (
        ("Japan Times", "https://www.japantimes.co.jp/news_category/national/feed/"),
    ),
    "IN": (
        ("Times of India", "https://timesofindia.indiatimes.com/rssfeedstopstories.cms"),
    ),
    "BR": (
        ("Agencia Brasil", "https://agenciabrasil.ebc.com.br/rss/ultimasnoticias/feed.rss"),
    ),
    "AU": (
        ("ABC News AU", "https://www.abc.net.au/news/feed/51120/rss.xml"),
    ),
    "CA": (
        ("CBC", "https://www.cbc.ca/webfeed/rss/rss-world"),
    ),
    "NZ": (
        ("RNZ", "https://www.rnz.co.nz/rss/world.xml"),
    ),
}

REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/121.0.0.0 Safari/537.36 WorldPulse/1.0"
    ),
    "Accept": "application/rss+xml,application/xml,text/xml;q=0.9,*/*;q=0.8",
}

FEED_TIMEOUT_SEC = max(3, int(os.getenv("FEED_TIMEOUT_SEC", "10")))
INSECURE_SSL = os.getenv("FEED_INSECURE_SSL", "false").strip().lower() in {"1", "true", "yes"}


def _max_countries() -> int:
    try:
        return max(1, int(os.getenv("FEED_MAX_COUNTRIES", "60")))
    except ValueError:
        return 60


def _selected_country_codes() -> set[str]:
    raw = os.getenv("FEED_COUNTRIES", "").strip()
    if not raw:
        return set()
    return {part.strip().upper() for part in raw.split(",") if part.strip()}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _google_locale(country_code: str) -> str:
    preferred = {
        "BR": "pt-BR",
        "FR": "fr-FR",
        "DE": "de-DE",
        "ES": "es-ES",
        "IT": "it-IT",
        "TR": "tr-TR",
        "JP": "ja-JP",
        "KR": "ko-KR",
        "CN": "zh-CN",
        "TW": "zh-TW",
        "HK": "zh-HK",
        "IN": "en-IN",
        "AE": "ar-AE",
        "SA": "ar-SA",
        "EG": "ar-EG",
        "RU": "ru-RU",
    }
    return preferred.get(country_code.upper(), "en-US")


def _google_news_urls(country_code: str, country_name: str) -> tuple[str, str, str]:
    cc = country_code.upper()
    locale = _google_locale(cc)
    ceid = f"{cc}:en"
    top_url = f"https://news.google.com/rss?hl={locale}&gl={cc}&ceid={ceid}"

    query_country = quote_plus(f"{country_name} when:1d")
    search_country_url = f"https://news.google.com/rss/search?q={query_country}&hl={locale}&gl={cc}&ceid={ceid}"

    query_world = quote_plus("world news when:1d")
    world_url = f"https://news.google.com/rss/search?q={query_world}&hl={locale}&gl={cc}&ceid={ceid}"

    return top_url, search_country_url, world_url


def _parse_published(entry: dict[str, Any]) -> str:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed:
        try:
            dt = datetime(*parsed[:6], tzinfo=timezone.utc)
            return dt.isoformat().replace("+00:00", "Z")
        except Exception:
            pass

    raw = entry.get("published") or entry.get("updated") or entry.get("pubDate")
    if raw:
        try:
            dt = parsedate_to_datetime(str(raw))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
        except Exception:
            pass

    return _now_iso()


def _status_from_parsed(parsed: Any) -> int | None:
    raw_status = getattr(parsed, "status", None)
    if raw_status is None and isinstance(parsed, dict):
        raw_status = parsed.get("status")

    try:
        return int(raw_status) if raw_status is not None else None
    except (TypeError, ValueError):
        return None


def _bozo_message(parsed: Any) -> str | None:
    exc = getattr(parsed, "bozo_exception", None)
    if not exc:
        return None
    return f"{type(exc).__name__}: {exc}"


def _entries_from_parsed(parsed: Any) -> list[Any]:
    entries = getattr(parsed, "entries", None)
    if entries is None and isinstance(parsed, dict):
        entries = parsed.get("entries")
    return list(entries or [])


def _build_ssl_context() -> ssl.SSLContext:
    context = ssl.create_default_context()
    if INSECURE_SSL:
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
    return context


def _download_feed_bytes(url: str) -> tuple[bytes, int | None]:
    request = urllib.request.Request(url, headers=REQUEST_HEADERS)
    context = _build_ssl_context()
    with urllib.request.urlopen(request, timeout=FEED_TIMEOUT_SEC, context=context) as response:
        status = getattr(response, "status", None)
        payload = response.read()
        return payload, status


def _dedupe_candidates(candidates: list[FeedCandidate]) -> tuple[FeedCandidate, ...]:
    seen_urls: set[str] = set()
    unique: list[FeedCandidate] = []
    for item in candidates:
        if item.url in seen_urls:
            continue
        seen_urls.add(item.url)
        unique.append(item)
    return tuple(unique)


def _slugify(value: str) -> str:
    return value.strip().lower().replace(" ", "-")


def _build_feed_sources() -> tuple[FeedSource, ...]:
    selected_codes = _selected_country_codes()
    max_countries = _max_countries()

    sources: list[FeedSource] = []
    for country_code, country_name in COUNTRY_PROFILES:
        if selected_codes and country_code not in selected_codes:
            continue

        google_top_url, google_search_url, google_world_url = _google_news_urls(country_code, country_name)

        candidates: list[FeedCandidate] = [
            FeedCandidate(name="google-top", url=google_top_url, source_label="Google News"),
            FeedCandidate(name="google-search-country", url=google_search_url, source_label="Google News"),
            FeedCandidate(name="google-search-world", url=google_world_url, source_label="Google News"),
        ]

        for direct_label, direct_url in DIRECT_FEEDS_BY_COUNTRY.get(country_code, ()):
            candidate_name = f"direct-{_slugify(direct_label)}"
            candidates.append(
                FeedCandidate(name=candidate_name, url=direct_url, source_label=direct_label)
            )

        sources.append(
            FeedSource(
                country_code=country_code,
                country_name=country_name,
                candidates=_dedupe_candidates(candidates),
            )
        )

        if len(sources) >= max_countries:
            break

    return tuple(sources)


FEED_SOURCES: tuple[FeedSource, ...] = _build_feed_sources()


def _to_headlines(
    entries: list[Any],
    feed: FeedSource,
    source_label: str,
    limit: int,
) -> list[dict[str, Any]]:
    headlines: list[dict[str, Any]] = []

    for entry in entries[:limit]:
        title = str(entry.get("title") or "").strip()
        url = str(entry.get("link") or "").strip()
        if not title or not url:
            continue

        headlines.append(
            {
                "title": title,
                "url": url,
                "source": source_label,
                "country": feed.country_code,
                "country_name": feed.country_name,
                "published": _parse_published(entry),
            }
        )

    return headlines


async def _parse_from_url(url: str) -> tuple[Any | None, int | None, str | None]:
    try:
        parsed = await asyncio.to_thread(
            feedparser.parse,
            url,
            request_headers=REQUEST_HEADERS,
        )
        return parsed, _status_from_parsed(parsed), _bozo_message(parsed)
    except Exception as exc:
        return None, None, f"parse-url failed: {type(exc).__name__}: {exc}"


async def _parse_from_download(url: str) -> tuple[Any | None, int | None, str | None]:
    try:
        payload, status = await asyncio.to_thread(_download_feed_bytes, url)
        parsed = await asyncio.to_thread(feedparser.parse, payload)
        bozo_message = _bozo_message(parsed)
        return parsed, status or _status_from_parsed(parsed), bozo_message
    except urllib.error.URLError as exc:
        return None, None, f"download failed: URLError: {exc}"
    except Exception as exc:
        return None, None, f"download failed: {type(exc).__name__}: {exc}"


async def _fetch_from_candidate(
    feed: FeedSource,
    candidate: FeedCandidate,
    limit: int,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    attempts: list[str] = []

    parsed, status, err = await _parse_from_url(candidate.url)
    if err:
        attempts.append(f"direct: {err}")

    entries = _entries_from_parsed(parsed)
    headlines = _to_headlines(entries, feed, candidate.source_label, limit)
    if headlines:
        return headlines, {
            "source": candidate.source_label,
            "country_code": feed.country_code,
            "country_name": feed.country_name,
            "url": candidate.url,
            "candidate": candidate.name,
            "headline_count": len(headlines),
            "status": status,
            "ok": True,
            "method": "feedparser-url",
            "error": err,
        }

    if status and status >= 400:
        attempts.append(f"direct-status: {status}")

    parsed, dl_status, dl_err = await _parse_from_download(candidate.url)
    if dl_err:
        attempts.append(f"download: {dl_err}")

    entries = _entries_from_parsed(parsed)
    headlines = _to_headlines(entries, feed, candidate.source_label, limit)
    if headlines:
        return headlines, {
            "source": candidate.source_label,
            "country_code": feed.country_code,
            "country_name": feed.country_name,
            "url": candidate.url,
            "candidate": candidate.name,
            "headline_count": len(headlines),
            "status": dl_status,
            "ok": True,
            "method": "download+feedparser",
            "error": dl_err,
        }

    if candidate.url.startswith("http://"):
        https_url = f"https://{candidate.url[len('http://') :]}"
        parsed, https_status, https_err = await _parse_from_url(https_url)
        if https_err:
            attempts.append(f"https-upgrade: {https_err}")

        entries = _entries_from_parsed(parsed)
        headlines = _to_headlines(entries, feed, candidate.source_label, limit)
        if headlines:
            return headlines, {
                "source": candidate.source_label,
                "country_code": feed.country_code,
                "country_name": feed.country_name,
                "url": https_url,
                "candidate": f"{candidate.name}-https-upgrade",
                "headline_count": len(headlines),
                "status": https_status,
                "ok": True,
                "method": "https-upgrade",
                "error": https_err,
            }

        if https_status and https_status >= 400:
            attempts.append(f"https-status: {https_status}")

    return [], {
        "source": candidate.source_label,
        "country_code": feed.country_code,
        "country_name": feed.country_name,
        "url": candidate.url,
        "candidate": candidate.name,
        "headline_count": 0,
        "status": dl_status if dl_status is not None else status,
        "ok": False,
        "method": "failed",
        "error": "; ".join(attempts)[:1000] if attempts else "No entries returned",
    }


async def fetch_country_headlines(
    feed: FeedSource,
    limit: int = 20,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    reports: list[dict[str, Any]] = []

    for candidate in feed.candidates:
        headlines, report = await _fetch_from_candidate(feed, candidate, limit)
        reports.append(report)

        if headlines:
            report["attempted_candidates"] = [item.get("candidate") for item in reports]
            report["tried_urls"] = [item.get("url") for item in reports]
            report["fallback_used"] = candidate.name != "google-top"
            return headlines, report

    last_report = reports[-1] if reports else None
    joined_error = " | ".join(
        f"{item.get('candidate')}: {item.get('error') or 'empty'}"
        for item in reports
    )[:2500]

    return [], {
        "source": "Google News",
        "country_code": feed.country_code,
        "country_name": feed.country_name,
        "url": feed.candidates[0].url if feed.candidates else "",
        "candidate": "none",
        "headline_count": 0,
        "status": last_report.get("status") if last_report else None,
        "ok": False,
        "method": "failed-all-candidates",
        "error": joined_error or "No candidates",
        "attempted_candidates": [item.get("candidate") for item in reports],
        "tried_urls": [item.get("url") for item in reports],
        "fallback_used": False,
    }


async def fetch_all_headlines(limit_per_feed: int = 20) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    tasks = [fetch_country_headlines(feed, limit=limit_per_feed) for feed in FEED_SOURCES]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    all_items: list[dict[str, Any]] = []
    source_statuses: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    for feed, result in zip(FEED_SOURCES, results):
        if isinstance(result, Exception):
            source_statuses.append(
                {
                    "source": "Google News",
                    "country_code": feed.country_code,
                    "country_name": feed.country_name,
                    "url": feed.candidates[0].url if feed.candidates else "",
                    "candidate": "exception",
                    "headline_count": 0,
                    "status": None,
                    "ok": False,
                    "method": "exception",
                    "error": f"Unhandled error: {type(result).__name__}: {result}",
                    "attempted_candidates": [],
                    "tried_urls": [],
                    "fallback_used": False,
                }
            )
            continue

        headlines, report = result
        source_statuses.append(report)

        for item in headlines:
            url = item.get("url")
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)
            all_items.append(item)

    # Keep newest headlines first before sentiment stage.
    all_items.sort(key=lambda item: item.get("published", ""), reverse=True)

    return all_items, source_statuses
