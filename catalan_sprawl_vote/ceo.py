"""Opinion surveys of the Centre d'Estudis d'Opinió (CEO)."""

import tempfile
from os import path

import numpy as np
import pandas as pd
import pooch

from catalan_sprawl_vote import settings, utils


def get_bop_df(*, pooch_kwargs: utils.KwargsType = None) -> pd.DataFrame:
    """Get the respondents of the face-to-face political opinion barometer (BOP).

    Parameters
    ----------
    pooch_kwargs : dict, optional
        Keyword arguments passed to `pooch.retrieve`, e.g., `path` to set a directory
        where the downloaded file is cached (and kept). The file name is always that of
        the URL.

    Returns
    -------
    bop_df : pd.DataFrame
        Data frame with one row per respondent and the columns of
        `settings.CEO_BOP_COLUMNS` (renamed). The weights (`weight`), ages (`age`),
        years and months (of the interview) are numeric, the votes are harmonized
        parties (see `settings.CEO_VOTE_LABELS`), and the birthplaces and tenures are
        mapped as in `settings.CEO_BIRTHPLACE_LABELS` and `settings.CEO_TENURE_LABELS`.
        Non-responses (see `settings.CEO_MISSING_LABELS`) are missing values.
    """
    _pooch_kwargs = settings.POOCH_KWARGS.copy()
    if pooch_kwargs is not None:
        _pooch_kwargs.update(pooch_kwargs)
    _pooch_kwargs["fname"] = path.basename(settings.CEO_BOP_URL)

    with tempfile.TemporaryDirectory() as tmp_dir:
        # unless a cache directory is provided, the file (about 300 MB) is removed
        # together with the temporary directory when exiting this block
        _pooch_kwargs.setdefault("path", tmp_dir)
        # ACHTUNG: the portal may update the file with new waves, so the cached file is
        # not checked against a hash (delete it to download it again)
        bop_filepath = pooch.retrieve(
            settings.CEO_BOP_URL, known_hash=None, **_pooch_kwargs
        )
        # ACHTUNG: the file is encoded in Windows-1252 and the weights use "," as the
        # decimal separator (and may omit the leading zero, e.g., ",52")
        bop_df = (
            pd.read_csv(
                bop_filepath,
                sep=";",
                encoding="cp1252",
                usecols=list(settings.CEO_BOP_COLUMNS),
                dtype=str,
            )
            .rename(columns=settings.CEO_BOP_COLUMNS)
            .replace(settings.CEO_MISSING_LABELS, np.nan)
        )

    bop_df["weight"] = bop_df["weight"].str.replace(",", ".").astype(float)
    for column in ["age", "year", "month"]:
        bop_df[column] = bop_df[column].astype(int)
    for columns, labels in [
        (settings.CEO_VOTE_COLUMNS, settings.CEO_VOTE_LABELS),
        (["birthplace"], settings.CEO_BIRTHPLACE_LABELS),
        (["tenure"], settings.CEO_TENURE_LABELS),
    ]:
        for column in columns:
            unknown_labels = set(bop_df[column].dropna()) - set(labels)
            if unknown_labels:
                raise ValueError(
                    f"Unknown labels of `{column}`: {sorted(unknown_labels)}. Add them "
                    "to the settings."
                )
            bop_df[column] = bop_df[column].map(labels)
    return bop_df
