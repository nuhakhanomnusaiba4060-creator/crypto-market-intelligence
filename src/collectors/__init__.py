
"""Central collector registry and existing source integration."""

from threading import RLock
from typing import Any


class CollectorRegistry:
    """Register and execute existing data collectors."""

    def __init__(self) -> None:
        self._collectors: dict[str, Any] = {}
        self._lock = RLock()

    def register(
        self,
        name: str,
        collector: Any,
        *,
        replace: bool = False,
    ) -> None:
        key = name.strip().lower()

        if not key:
            raise ValueError("Collector name cannot be empty.")

        if not callable(getattr(collector, "collect", None)) and not callable(
            getattr(collector, "collect_all", None)
        ):
            raise TypeError(
                "Collector must provide collect() or collect_all()."
            )

        with self._lock:
            if key in self._collectors and not replace:
                raise ValueError(f"Collector already registered: {key}")

            self._collectors[key] = collector

    def get(self, name: str) -> Any:
        key = name.strip().lower()

        with self._lock:
            try:
                return self._collectors[key]
            except KeyError as exc:
                raise KeyError(f"Unknown collector: {key}") from exc

    def collect(self, name: str, *args: Any, **kwargs: Any) -> Any:
        collector = self.get(name)

        method = getattr(collector, "collect", None)
        if callable(method):
            return method(*args, **kwargs)

        return collector.collect_all(*args, **kwargs)

    def unregister(self, name: str) -> bool:
        with self._lock:
            return self._collectors.pop(name.strip().lower(), None) is not None

    def list_collectors(self) -> tuple[str, ...]:
        with self._lock:
            return tuple(sorted(self._collectors))


collector_registry = CollectorRegistry()


def register_existing_collectors(
    *,
    defillama: Any = None,
    rss: Any = None,
    replace: bool = False,
) -> tuple[str, ...]:
    """Register already-created DeFiLlama and RSS collector instances."""

    registered = []

    for name, collector in (
        ("defillama", defillama),
        ("rss", rss),
    ):
        if collector is not None:
            collector_registry.register(
                name,
                collector,
                replace=replace,
            )
            registered.append(name)

    return tuple(registered)


__all__ = [
    "CollectorRegistry",
    "collector_registry",
    "register_existing_collectors",
]
