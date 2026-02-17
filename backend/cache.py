from __future__ import annotations

import json
import os
from copy import deepcopy
from pathlib import Path
from threading import Lock
from typing import Any


class MoodCache:
    def __init__(self, cache_file: str | None = None) -> None:
        self._lock = Lock()
        cache_path = cache_file or os.getenv("CACHE_FILE", "")
        if cache_path:
            self._cache_file = Path(cache_path).expanduser()
            if not self._cache_file.is_absolute():
                self._cache_file = Path(__file__).resolve().parent.parent / self._cache_file
        else:
            self._cache_file = Path(__file__).resolve().parent / "mood_cache.json"

        self._data = self._empty_payload()
        self._load_from_disk()

    @staticmethod
    def _empty_payload() -> dict[str, Any]:
        return {
            "global": {
                "global_score": 0.0,
                "global_label": "neutral",
                "top_headlines": [],
                "last_updated": None,
                "is_stale": True,
            },
            "countries": [],
            "country_details": {},
            "all_headlines": [],
            "source_statuses": [],
            "using_bundled_fallback": False,
            "last_updated": None,
            "is_stale": True,
            "last_error": "No data loaded yet",
        }

    def _normalize(self, payload: dict[str, Any]) -> dict[str, Any]:
        base = self._empty_payload()

        merged = {
            **base,
            **payload,
        }

        merged_global = {
            **base["global"],
            **(payload.get("global") or {}),
        }
        merged["global"] = merged_global

        if not isinstance(merged.get("countries"), list):
            merged["countries"] = []
        if not isinstance(merged.get("country_details"), dict):
            merged["country_details"] = {}
        if not isinstance(merged.get("all_headlines"), list):
            merged["all_headlines"] = []
        if not isinstance(merged.get("source_statuses"), list):
            merged["source_statuses"] = []
        if not isinstance(merged.get("using_bundled_fallback"), bool):
            merged["using_bundled_fallback"] = False

        return merged

    def _load_from_disk(self) -> None:
        try:
            if not self._cache_file.exists():
                return
            content = json.loads(self._cache_file.read_text(encoding="utf-8"))
            with self._lock:
                self._data = self._normalize(content)
        except Exception:
            # Keep defaults when stale cache cannot be read.
            return

    def _persist(self, data: dict[str, Any]) -> None:
        try:
            self._cache_file.parent.mkdir(parents=True, exist_ok=True)
            temp_file = self._cache_file.with_suffix(".tmp")
            temp_file.write_text(json.dumps(data, ensure_ascii=True, separators=(",", ":")), encoding="utf-8")
            temp_file.replace(self._cache_file)
        except Exception:
            return

    def get(self) -> dict[str, Any]:
        with self._lock:
            return deepcopy(self._data)

    def update(self, payload: dict[str, Any], persist: bool = True) -> None:
        with self._lock:
            normalized = self._normalize(payload)
            self._data = normalized
            snapshot = deepcopy(normalized)

        if persist:
            self._persist(snapshot)

    def mark_stale(self, error_message: str, source_statuses: list[dict[str, Any]] | None = None) -> None:
        with self._lock:
            self._data["is_stale"] = True
            self._data["last_error"] = error_message
            self._data["global"]["is_stale"] = True
            if source_statuses is not None:
                self._data["source_statuses"] = source_statuses
            snapshot = deepcopy(self._data)

        self._persist(snapshot)


cache = MoodCache()
