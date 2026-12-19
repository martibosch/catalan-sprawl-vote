"""Tables of the Statistical Institute of Catalonia (Idescat)."""

import json
import tempfile
from collections.abc import Mapping
from urllib import parse

import numpy as np
import pandas as pd
import pooch

from catalan_sprawl_vote import settings, utils


def get_table_ser(
    table: str,
    geo: str,
    *,
    filters: Mapping[str, str] | None = None,
    pooch_kwargs: utils.KwargsType = None,
) -> pd.Series:
    """Get a table of the Idescat Taules API (v2).

    Unless a `path` is provided in `pooch_kwargs`, the JSON-stat file is downloaded to a
    temporary directory that is removed once it has been read.

    Parameters
    ----------
    table : str
        Path of the table in the API, i.e., the statistic, node and table identifiers,
        e.g., "censph/7725/19859".
    geo : str
        Territorial level, e.g., "sec" (census sections) or "mun" (municipalities).
    filters : mapping, optional
        Categories to keep (codes separated by commas) of some dimensions, e.g.,
        `{"SEX": "TOTAL"}`. If no value is provided, all categories are kept.
    pooch_kwargs : dict, optional
        Keyword arguments passed to `pooch.retrieve`, e.g., `path` to set a directory
        where the downloaded files are cached (and kept). The file names are always made
        of the table, the territorial level and the filters.

    Returns
    -------
    table_ser : pd.Series
        Values (missing where they are not published), indexed by the category codes of
        each dimension with more than one category (named as in the API).
    """
    if filters is None:
        filters = {}
    _pooch_kwargs = settings.POOCH_KWARGS.copy()
    if pooch_kwargs is not None:
        _pooch_kwargs.update(pooch_kwargs)
    _pooch_kwargs["fname"] = (
        "-".join(
            [table.replace("/", "-"), geo]
            + [
                f"{dimension}-{categories.replace(',', '-')}"
                for dimension, categories in filters.items()
            ]
        )
        + ".json"
    )

    url = f"{settings.IDESCAT_TAULES_URL}/{table}/{geo}/data"
    if filters:
        url += f"?{parse.urlencode(filters)}"
    with tempfile.TemporaryDirectory() as tmp_dir:
        _pooch_kwargs.setdefault("path", tmp_dir)
        with open(pooch.retrieve(url, known_hash=None, **_pooch_kwargs)) as src:
            table_dict = json.load(src)

    # JSON-stat: the values are flattened in the order of the dimensions (row-major)
    dimensions = table_dict["id"]
    table_ser = pd.Series(
        np.array(table_dict["value"], dtype=float),
        index=pd.MultiIndex.from_product(
            [
                table_dict["dimension"][dimension]["category"]["index"]
                for dimension in dimensions
            ],
            names=dimensions,
        ),
        name="value",
    )
    return table_ser.droplevel(
        [
            dimension
            for dimension, size in zip(dimensions, table_dict["size"])
            if size == 1
        ]
    )


def get_arrivals_df(
    geo: str,
    *,
    recent_years: list[int] | None = None,
    pooch_kwargs: utils.KwargsType = None,
) -> pd.DataFrame:
    """Get the residents by recent arrival at their dwelling and their municipality.

    The data are those of the 2021 census (as of January 1). ACHTUNG: the values are
    randomly rounded to multiples of 3, and the year of arrival at the dwelling is
    unknown for about a fifth of the residents, almost all of them Spanish nationals who
    have long lived in their municipality, so they are counted as not recent.

    Parameters
    ----------
    geo : {"sec", "mun"}
        Territorial level: census sections (all nationalities) or municipalities (by
        nationality, only those above a size).
    recent_years : list of int, optional
        Years of arrival that count as recent (at most three). If no value is provided,
        the value set in `settings.ARRIVALS_RECENT_YEARS` is used.
    pooch_kwargs : dict, optional
        Keyword arguments passed to `pooch.retrieve`, e.g., `path` to set a directory
        where the downloaded files are cached (and kept).

    Returns
    -------
    arrivals_df : pd.DataFrame
        Data frame with the residents (`population`) and those who arrived in
        `recent_years` at their dwelling (`dwelling_arrivals`) and at their municipality
        (`municipality_arrivals`), indexed by section (`cusec`) if `geo` is "sec", or by
        municipality (`mun_code`) and nationality (`nationality`, "spanish" or
        "foreign") if `geo` is "mun".
    """
    if recent_years is None:
        recent_years = settings.ARRIVALS_RECENT_YEARS

    recent_categories = [f"Y_{year}" for year in recent_years]
    filters = {"SEX": "TOTAL", "YARR": ",".join(recent_categories + ["TOTAL"])}
    table_dfs = {
        arrival: get_table_ser(
            table, geo, filters=filters, pooch_kwargs=pooch_kwargs
        ).unstack("YARR")
        for arrival, table in settings.IDESCAT_ARRIVALS_TABLES[geo].items()
    }
    # the residents are taken from the table of arrivals at the dwelling (the totals of
    # both tables only differ by the rounding)
    arrivals_df = pd.DataFrame(
        {
            f"{arrival}_arrivals": table_df[recent_categories].sum(axis="columns")
            for arrival, table_df in table_dfs.items()
        }
        | {"population": table_dfs["dwelling"]["TOTAL"]}
    )

    # ACHTUNG: the territorial units include the total of Catalonia, and their codes
    # include the check digit of the municipality code (sixth digit)
    geo_level = arrivals_df.index.names[0]
    arrivals_df = arrivals_df.loc[
        arrivals_df.index.get_level_values(geo_level) != "TOTAL"
    ]
    codes = arrivals_df.index.get_level_values(geo_level)
    if geo == "sec":
        return arrivals_df.set_axis(
            pd.Index(codes.str[:5] + codes.str[6:], name="cusec")
        )
    return (
        arrivals_df.loc[
            arrivals_df.index.get_level_values("NATION").isin(
                list(settings.IDESCAT_NATIONALITIES)
            )
        ]
        .rename(index=settings.IDESCAT_NATIONALITIES, level="NATION")
        .rename_axis(index={geo_level: "mun_code", "NATION": "nationality"})
        .rename(index=lambda code: code[:5], level="mun_code")
    )


def get_tenure_df(*, pooch_kwargs: utils.KwargsType = None) -> pd.DataFrame:
    """Get main dwellings by tenure regime and census section (2021 census).

    Data come from the Idescat Taules API (v2) table ``settings.IDESCAT_TENURE_TABLE``.
    Values are randomly rounded to multiples of 3 by the INE; very small municipalities
    (under 500 inhabitants) are not published at the section level.

    Parameters
    ----------
    pooch_kwargs : dict, optional
        Keyword arguments passed to ``pooch.retrieve``, e.g., ``path`` to set a cache
        directory.

    Returns
    -------
    tenure_df : pd.DataFrame
        Data frame indexed by census section (``cusec``, 10-digit INE code without the
        Idescat check digit) with columns ``owned``, ``rented``, ``other`` and
        ``total``.
    """
    categories = settings.IDESCAT_TENURE_CATEGORIES
    filters = {"TENURE_REGIME": ",".join(categories)}
    tenure_df = (
        get_table_ser(
            settings.IDESCAT_TENURE_TABLE,
            "sec",
            filters=filters,
            pooch_kwargs=pooch_kwargs,
        )
        .unstack("TENURE_REGIME")
        .reindex(columns=list(categories))
        .rename(columns=categories)
        .rename_axis(columns=None)
    )
    tenure_df = tenure_df.loc[tenure_df.index != "TOTAL"]
    codes = tenure_df.index.astype(str)
    return tenure_df.set_axis(pd.Index(codes.str[:5] + codes.str[6:], name="cusec"))
