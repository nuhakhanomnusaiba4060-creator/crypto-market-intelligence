"""Application logging configuration."""

import logging
import os

def configure_logging(level: str | None = None) -> None:
    selected_level = (level or os.getenv("LOG_LEVEL", "INFO")).upper()
    numeric_level = getattr(logging, selected_level, None)

    if not isinstance(numeric_level, int):
        raise ValueError("Invalid logging level")

    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        force=True,
    )
