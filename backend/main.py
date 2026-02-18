from __future__ import annotations

import asyncio
import json
import os
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

try:
    from .analyzer import label_from_score, score_texts
    from .cache import cache
    from .fetcher import fetch_all_headlines
    from .scheduler import start_scheduler, stop_scheduler
except ImportError:  # pragma: no cover
    from analyzer import label_from_score, score_texts
    from cache import cache
    from fetcher import fetch_all_headlines
    from scheduler import start_scheduler, stop_scheduler


refresh_lock = asyncio.Lock()

app = FastAPI(title="Global Mood Tracker API", version="1.0.0")


def _cors_origins() -> list[str]:
    raw = os.getenv("CORS_ORIGINS", "*")
    if raw.strip() == "*":
        return ["*"]
    origins = [origin.strip() for origin in raw.split(",") if origin.strip()]
    return origins or ["*"]


allowed_origins = _cors_origins()
allow_credentials = allowed_origins != ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _json_error(status_code: int, path: str, detail: Any) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "status_code": status_code,
            "path": path,
            "detail": detail,
        },
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    return _json_error(exc.status_code, request.url.path, exc.detail)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return _json_error(422, request.url.path, exc.errors())


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, _: Exception) -> JSONResponse:
    return _json_error(500, request.url.path, "Internal Server Error")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _load_bundled_fallback_headlines() -> list[dict[str, Any]]:
    enabled = os.getenv("ENABLE_BUNDLED_FALLBACK", "true").strip().lower() not in {"0", "false", "no"}
    if not enabled:
        return []

    fallback_file = Path(__file__).resolve().parent / "fallback_headlines.json"
    try:
        data = json.loads(fallback_file.read_text(encoding="utf-8"))
    except Exception:
        return []

    if not isinstance(data, list):
        return []

    valid_items: list[dict[str, Any]] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        url = str(item.get("url") or "").strip()
        source = str(item.get("source") or "").strip()
        country = str(item.get("country") or "").strip()
        country_name = str(item.get("country_name") or "").strip()
        published = str(item.get("published") or _now_iso())
        if not (title and url and source and country and country_name):
            continue
        valid_items.append(
            {
                "title": title,
                "url": url,
                "source": source,
                "country": country,
                "country_name": country_name,
                "published": published,
            }
        )

    return valid_items


def _enrich_headlines(headlines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not headlines:
        return []

    scores = score_texts([item["title"] for item in headlines])
    enriched: list[dict[str, Any]] = []

    for item, score in zip(headlines, scores):
        enriched.append(
            {
                **item,
                "score": score,
                "label": label_from_score(score),
            }
        )

    return enriched


def _to_breakdown_bucket(label: str) -> str:
    if label in {"positive", "very_positive"}:
        return "positive"
    if label in {"negative", "very_negative"}:
        return "negative"
    return "neutral"


def _build_source_error(source_statuses: list[dict[str, Any]]) -> str:
    failed = [item for item in source_statuses if not item.get("ok")]
    if not failed:
        return "RSS fetch returned no headlines"

    snippets = []
    for item in failed[:5]:
        source = item.get("source", "unknown")
        status = item.get("status")
        detail = item.get("error") or "empty"
        snippets.append(f"{source}[status={status}]: {detail}")

    suffix = "" if len(failed) <= 5 else f" (+{len(failed) - 5} more)"
    return f"RSS fetch returned no headlines. Failures: {' | '.join(snippets)}{suffix}"


def _aggregate_payload(enriched: list[dict[str, Any]]) -> dict[str, Any]:
    by_country: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for headline in enriched:
        by_country[headline["country"]].append(headline)

    countries: list[dict[str, Any]] = []
    country_details: dict[str, dict[str, Any]] = {}

    for code, headlines in by_country.items():
        sorted_by_time = sorted(headlines, key=lambda item: item.get("published", ""), reverse=True)
        country_score = sum(item["score"] for item in headlines) / len(headlines)
        country_label = label_from_score(country_score)
        top_headline = max(headlines, key=lambda item: abs(item["score"]))

        breakdown_counter = Counter(_to_breakdown_bucket(item["label"]) for item in headlines)

        countries.append(
            {
                "country_code": code,
                "country_name": headlines[0]["country_name"],
                "score": round(country_score, 4),
                "label": country_label,
                "headline_count": len(headlines),
                "top_headline": top_headline["title"],
            }
        )

        country_details[code] = {
            "country_code": code,
            "country_name": headlines[0]["country_name"],
            "score": round(country_score, 4),
            "label": country_label,
            "headlines": sorted_by_time,
            "mood_breakdown": {
                "positive": breakdown_counter.get("positive", 0),
                "neutral": breakdown_counter.get("neutral", 0),
                "negative": breakdown_counter.get("negative", 0),
            },
        }

    global_score = sum(item["score"] for item in enriched) / len(enriched)
    last_updated = _now_iso()
    global_headlines = sorted(
        enriched,
        key=lambda item: (abs(item["score"]), item.get("published", "")),
        reverse=True,
    )[:40]

    return {
        "global": {
            "global_score": round(global_score, 4),
            "global_label": label_from_score(global_score),
            "top_headlines": global_headlines,
            "last_updated": last_updated,
            "is_stale": False,
        },
        "countries": sorted(countries, key=lambda item: item["country_name"]),
        "country_details": country_details,
        "all_headlines": sorted(enriched, key=lambda item: item.get("published", ""), reverse=True),
        "using_bundled_fallback": False,
        "last_updated": last_updated,
        "is_stale": False,
        "last_error": None,
    }


async def refresh_cache() -> None:
    if refresh_lock.locked():
        return

    async with refresh_lock:
        try:
            raw_headlines, source_statuses = await fetch_all_headlines(limit_per_feed=20)
            if not raw_headlines:
                bundled_headlines = _load_bundled_fallback_headlines()
                if bundled_headlines:
                    enriched = await asyncio.to_thread(_enrich_headlines, bundled_headlines)
                    if enriched:
                        payload = _aggregate_payload(enriched)
                        payload["source_statuses"] = source_statuses
                        payload["is_stale"] = True
                        payload["global"]["is_stale"] = True
                        payload["using_bundled_fallback"] = True
                        payload["last_error"] = (
                            "Live RSS unavailable. Serving bundled fallback headlines. "
                            + _build_source_error(source_statuses)
                        )
                        cache.update(payload, persist=True)
                        return

                cache.mark_stale(_build_source_error(source_statuses), source_statuses=source_statuses)
                return

            enriched = await asyncio.to_thread(_enrich_headlines, raw_headlines)
            if not enriched:
                cache.mark_stale("Sentiment analysis returned no headlines", source_statuses=source_statuses)
                return

            payload = _aggregate_payload(enriched)
            payload["source_statuses"] = source_statuses
            cache.update(payload, persist=True)
        except Exception as exc:
            cache.mark_stale(f"Refresh failed: {exc}")


@app.on_event("startup")
async def startup_event() -> None:
    start_scheduler(refresh_cache)
    asyncio.create_task(refresh_cache())


@app.on_event("shutdown")
async def shutdown_event() -> None:
    stop_scheduler()


@app.get("/api/global-mood")
async def get_global_mood() -> dict[str, Any]:
    data = cache.get()
    return data["global"]


@app.get("/api/countries")
async def get_countries() -> list[dict[str, Any]]:
    data = cache.get()
    return data["countries"]


@app.get("/api/country/{country_code}")
async def get_country_mood(country_code: str) -> dict[str, Any]:
    code = country_code.upper()
    data = cache.get()
    details = data["country_details"].get(code)
    if not details:
        raise HTTPException(status_code=404, detail=f"Country '{code}' not found")
    return details


@app.get("/api/source-health")
async def source_health() -> dict[str, Any]:
    data = cache.get()
    statuses = data.get("source_statuses", [])
    ok_count = sum(1 for item in statuses if item.get("ok"))
    return {
        "total_sources": len(statuses),
        "ok_sources": ok_count,
        "failed_sources": len(statuses) - ok_count,
        "using_bundled_fallback": data.get("using_bundled_fallback", False),
        "sources": statuses,
    }


@app.get("/api/health")
async def health() -> dict[str, Any]:
    data = cache.get()
    statuses = data.get("source_statuses", [])
    ok_count = sum(1 for item in statuses if item.get("ok"))
    return {
        "status": "ok",
        "last_updated": data.get("last_updated"),
        "is_stale": data.get("is_stale", True),
        "last_error": data.get("last_error"),
        "headline_count": len(data.get("all_headlines", [])),
        "using_bundled_fallback": data.get("using_bundled_fallback", False),
        "source_ok": ok_count,
        "source_total": len(statuses),
    }


@app.get("/api")
async def api_root() -> dict[str, Any]:
    return {
        "name": "Global Mood Tracker API",
        "version": app.version,
        "endpoints": ["/api/global-mood", "/api/countries", "/api/country/{country_code}", "/api/source-health", "/api/health"],
    }


@app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"])
async def api_not_found(path: str) -> JSONResponse:
    return _json_error(404, f"/api/{path}", "API route not found")
