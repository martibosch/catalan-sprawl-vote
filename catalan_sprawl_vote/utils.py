"""Utils."""

import logging
import os
from collections.abc import Mapping

PathType = str | os.PathLike
KwargsType = Mapping | None

LOGGER = logging.getLogger("catalan_sprawl_vote")


def log(msg: str, *, level: int = logging.INFO) -> None:
    """Log a message with the package logger.

    Parameters
    ----------
    msg : str
        Message to log.
    level : int, default `logging.INFO`
        Logging level.
    """
    LOGGER.log(level, msg)
