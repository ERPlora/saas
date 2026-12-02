"""The log lines every pass of the ``saas-worker`` shares. ``saas.worker.pass_failed`` is the text the infra's metric
filter looks for to raise its alarm."""

import logging
from collections.abc import Mapping

logger = logging.getLogger("base.worker")


def summary(counts: Mapping[str, int]) -> str:
    return " ".join(f"{key}={value}" for key, value in counts.items() if value)


def pass_failed(name: str, owed: str = "") -> None:
    """One ERROR line: with the error in course, or with what the pass left ``owed``."""
    if owed:
        logger.error("saas.worker.pass_failed task=%s left work owed: %s", name, owed)
    else:
        logger.exception("saas.worker.pass_failed task=%s", name)
