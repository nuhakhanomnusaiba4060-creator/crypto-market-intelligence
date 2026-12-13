
"""Provider registry for Crypto Market Intelligence."""

from collections.abc import Callable
from threading import RLock
from typing import Any


class ProviderRegistry:
    """Central registry for external data providers."""

    def __init__(self) -> None:
        self._providers: dict[str, Callable[..., Any]] = {}
        self._lock = RLock()

    def register(
        self,
        name: str,
        provider: Callable[..., Any],
        *,
        replace: bool = False,
    ) -> None:
        key = name.strip().lower()

        if not key:
            raise ValueError("Provider name cannot be empty.")

        if not callable(provider):
            raise TypeError("Provider must be callable.")

        with self._lock:
            if key in self._providers and not replace:
                raise ValueError(f"Provider already registered: {key}")

            self._providers[key] = provider

    def get(self, name: str) -> Callable[..., Any]:
        key = name.strip().lower()

        with self._lock:
            try:
                return self._providers[key]
            except KeyError as exc:
                raise KeyError(f"Unknown provider: {key}") from exc

    def fetch(self, name: str, *args: Any, **kwargs: Any) -> Any:
        provider = self.get(name)
        return provider(*args, **kwargs)

    def unregister(self, name: str) -> bool:
        key = name.strip().lower()

        with self._lock:
            return self._providers.pop(key, None) is not None

    def list_providers(self) -> tuple[str, ...]:
        with self._lock:
            return tuple(sorted(self._providers))


provider_registry = ProviderRegistry()

__all__ = ["ProviderRegistry", "provider_registry"]
