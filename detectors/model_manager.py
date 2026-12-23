"""Singleton model manager for one-time loading and caching of heavy AI models (v0.2+)."""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Any


class ModelManager:
    """Thread-safe Singleton registry that loads heavy ML/CV models once and caches them."""

    _instance: ModelManager | None = None
    _lock = threading.Lock()

    def __new__(cls) -> ModelManager:  # noqa: PYI034 - typing.Self is 3.11+; project supports 3.10
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._models: dict[str, Any] = {}
                    cls._instance._model_locks: dict[str, threading.Lock] = {}
        return cls._instance

    def get_or_load(self, model_key: str, loader_fn: Callable[[], Any]) -> Any:
        """Return cached model or load it once using loader_fn."""
        if model_key in self._models:
            return self._models[model_key]

        with self._lock:
            lock = self._model_locks.setdefault(model_key, threading.Lock())

        with lock:
            if model_key not in self._models:
                self._models[model_key] = loader_fn()
            return self._models[model_key]

    def is_loaded(self, model_key: str) -> bool:
        """Check whether a model key is already cached in memory."""
        return model_key in self._models

    def list_loaded_models(self) -> list[str]:
        """Return list of currently cached model keys."""
        return list(self._models.keys())

    def clear(self) -> None:
        """Clear cached models (useful for testing)."""
        with self._lock:
            self._models.clear()
