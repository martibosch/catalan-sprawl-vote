"""Built-form typology of buildings and spatial units."""

import numpy as np
import pandas as pd

from catalan_sprawl_vote import settings, utils


def get_building_types_ser(
    buildings_df: pd.DataFrame,
    *,
    max_detached_shared_wall_ratio: float | None = None,
    min_suburban_year: int | None = None,
    max_low_rise_floors: int | None = None,
    min_high_rise_floors: int | None = None,
) -> pd.Series:
    """Classify residential buildings by their built form.

    Buildings with a single dwelling are single-family: traditional if built before
    `min_suburban_year`, otherwise detached if they share less than
    `max_detached_shared_wall_ratio` of their perimeter with other buildings and
    attached if not. The other buildings are multi-family: high-rise from
    `min_high_rise_floors` floors, low-rise condominiums with a pool on the plot up to
    `max_low_rise_floors` floors and compact otherwise.

    Parameters
    ----------
    buildings_df : pd.DataFrame
        Data frame of buildings with the columns `n_dwellings`, `year`,
        `shared_wall_ratio`, `max_floors` and `n_pools`, e.g., from
        `catastro.get_buildings_gdf`.
    max_detached_shared_wall_ratio : numeric, optional
        Maximum share of the perimeter of a single-family building shared with other
        buildings for it to be detached. If no value is provided, the value set in
        `settings.MAX_DETACHED_SHARED_WALL_RATIO` is used.
    min_suburban_year : int, optional
        First year of construction of suburban (i.e., non-traditional) single-family
        buildings. If no value is provided, the value set in
        `settings.MIN_SUBURBAN_YEAR` is used.
    max_low_rise_floors : int, optional
        Maximum number of floors of low-rise multi-family buildings. If no value is
        provided, the value set in `settings.MAX_LOW_RISE_FLOORS` is used.
    min_high_rise_floors : int, optional
        Minimum number of floors of high-rise multi-family buildings. If no value is
        provided, the value set in `settings.MIN_HIGH_RISE_FLOORS` is used.

    Returns
    -------
    building_types_ser : pd.Series
        Categorical series with the type of each building (one of
        `settings.BUILDING_TYPES`), with the same index as `buildings_df`.
    """
    if max_detached_shared_wall_ratio is None:
        max_detached_shared_wall_ratio = settings.MAX_DETACHED_SHARED_WALL_RATIO
    if min_suburban_year is None:
        min_suburban_year = settings.MIN_SUBURBAN_YEAR
    if max_low_rise_floors is None:
        max_low_rise_floors = settings.MAX_LOW_RISE_FLOORS
    if min_high_rise_floors is None:
        min_high_rise_floors = settings.MIN_HIGH_RISE_FLOORS

    single_family_ser = buildings_df["n_dwellings"] == 1
    # ACHTUNG: buildings of unknown year are not traditional, and multi-family buildings
    # of unknown number of floors are compact
    max_floors_ser = buildings_df["max_floors"].astype(float)
    # the first condition that holds sets the type (`np.select` follows the order)
    return pd.Series(
        np.select(
            [
                single_family_ser
                & buildings_df["year"].astype(float).lt(min_suburban_year),
                single_family_ser
                & (buildings_df["shared_wall_ratio"] < max_detached_shared_wall_ratio),
                single_family_ser,
                max_floors_ser.ge(min_high_rise_floors),
                max_floors_ser.le(max_low_rise_floors) & (buildings_df["n_pools"] > 0),
            ],
            ["sf_traditional", "sf_detached", "sf_attached", "mf_high", "mf_pool"],
            default="mf_compact",
        ),
        index=buildings_df.index,
        dtype=pd.CategoricalDtype(settings.BUILDING_TYPES),
        name="building_type",
    )


def get_building_archetypes_ser(
    buildings_df: pd.DataFrame,
    *,
    max_historic_mf_year: int | None = None,
    min_recent_mf_year: int | None = None,
    building_types_kwargs: utils.KwargsType = None,
) -> pd.Series:
    """Refine ``get_building_types_ser`` by splitting compact multi-family by era.

    Compact multi-family buildings (``mf_compact``) represent about half of all
    dwellings in Catalonia; this helper splits them into ``mf_historic`` (built before
    ``max_historic_mf_year``), ``mf_1950_79`` (between both thresholds) and
    ``mf_1980_plus`` (from ``min_recent_mf_year`` onwards). Compact multi-family
    buildings with unknown construction year receive ``NaN``.

    Parameters
    ----------
    buildings_df : pd.DataFrame
        Data frame of buildings with the columns required by ``get_building_types_ser``.
    max_historic_mf_year : int, optional
        First year of mid-century compact multi-family buildings. Defaults to
        ``settings.MAX_HISTORIC_MF_YEAR``.
    min_recent_mf_year : int, optional
        First year of recent compact multi-family buildings. Defaults to
        ``settings.MIN_RECENT_MF_YEAR``.
    building_types_kwargs : dict, optional
        Keyword arguments passed to ``get_building_types_ser``.

    Returns
    -------
    pd.Series
        Categorical series with values in ``settings.BUILDING_ARCHETYPES``.
    """
    if max_historic_mf_year is None:
        max_historic_mf_year = settings.MAX_HISTORIC_MF_YEAR
    if min_recent_mf_year is None:
        min_recent_mf_year = settings.MIN_RECENT_MF_YEAR
    if building_types_kwargs is None:
        building_types_kwargs = {}

    building_types_ser = get_building_types_ser(
        buildings_df, **building_types_kwargs
    ).astype(str)
    year_ser = buildings_df["year"].astype(float)
    is_compact = building_types_ser == "mf_compact"
    result = np.select(
        [
            ~is_compact,
            year_ser.lt(max_historic_mf_year),
            year_ser.ge(max_historic_mf_year) & year_ser.lt(min_recent_mf_year),
            year_ser.ge(min_recent_mf_year),
        ],
        [building_types_ser, "mf_historic", "mf_1950_79", "mf_1980_plus"],
        default="",
    )
    return pd.Series(
        pd.Categorical(
            np.where(result == "", None, result),
            categories=settings.BUILDING_ARCHETYPES,
        ),
        index=buildings_df.index,
        name="building_archetype",
    )


def get_unit_typology_df(
    buildings_df: pd.DataFrame,
    building_units_ser: pd.Series,
    t0_year: int,
    *,
    min_urbanization_share: float | None = None,
    min_mixed_share: float | None = None,
    building_types_kwargs: utils.KwargsType = None,
) -> pd.DataFrame:
    """Get the built form of each spatial unit at the start of a period.

    The typology is frozen at `t0_year`, i.e., it only considers the buildings built
    before it. Units are urbanizations if suburban single-family buildings (detached or
    attached) hold at least `min_urbanization_share` of their dwellings, villages if
    single-family buildings (including traditional ones) do, mixed if suburban
    single-family buildings hold at least `min_mixed_share` of their dwellings, and
    compact otherwise.

    Parameters
    ----------
    buildings_df : pd.DataFrame
        Data frame of buildings with the columns required by `get_building_types_ser`,
        e.g., from `catastro.get_buildings_gdf`.
    building_units_ser : pd.Series
        Unit of each building, with the same index as `buildings_df`.
    t0_year : int
        Year of the start of the period. ACHTUNG: buildings are only dated by year, so
        the buildings built in `t0_year` count as new ones.
    min_urbanization_share : numeric, optional
        Minimum share of dwellings in (suburban) single-family buildings of
        urbanizations (and in any single-family building of villages). If no value is
        provided, the value set in `settings.MIN_URBANIZATION_SHARE` is used.
    min_mixed_share : numeric, optional
        Minimum share of dwellings in suburban single-family buildings of mixed units.
        If no value is provided, the value set in `settings.MIN_MIXED_SHARE` is used.
    building_types_kwargs : dict, optional
        Keyword arguments passed to `get_building_types_ser`.

    Returns
    -------
    unit_typology_df : pd.DataFrame
        Data frame indexed by unit (`unit_id`) with the share of the dwellings (built
        before `t0_year`) of each building type, the share of the single-family
        dwellings (built before `t0_year`) with a pool (`sf_pool_share`), the number of
        dwellings built before `t0_year` (`n_dwellings`), the share of the current
        dwellings built from `t0_year` (`new_dwelling_share`) and the unit type
        (`unit_type`, one of `settings.UNIT_TYPES`).
    """
    if min_urbanization_share is None:
        min_urbanization_share = settings.MIN_URBANIZATION_SHARE
    if min_mixed_share is None:
        min_mixed_share = settings.MIN_MIXED_SHARE
    if building_types_kwargs is None:
        building_types_kwargs = {}

    building_types_ser = get_building_types_ser(buildings_df, **building_types_kwargs)
    dwellings_ser = buildings_df["n_dwellings"]
    # ACHTUNG: buildings of unknown year are taken as built before `t0_year`
    new_ser = buildings_df["year"].astype(float).ge(t0_year)

    # dwelling shares of each building type at `t0_year`
    t0_dwellings_df = (
        dwellings_ser[~new_ser]
        .groupby(
            [building_units_ser[~new_ser], building_types_ser[~new_ser].astype(str)]
        )
        .sum()
        .unstack(fill_value=0)
        .reindex(columns=settings.BUILDING_TYPES, fill_value=0)
        .rename_axis(index="unit_id", columns=None)
    )
    n_dwellings_ser = t0_dwellings_df.sum(axis="columns")
    unit_typology_df = t0_dwellings_df.div(n_dwellings_ser, axis="index")
    single_family_ser = ~new_ser & building_types_ser.isin(
        settings.SINGLE_FAMILY_BUILDING_TYPES
    )
    unit_typology_df["sf_pool_share"] = (
        (buildings_df.loc[single_family_ser, "n_pools"] > 0)
        .groupby(building_units_ser[single_family_ser])
        .mean()
    )
    unit_typology_df["n_dwellings"] = n_dwellings_ser
    unit_typology_df["new_dwelling_share"] = (
        dwellings_ser[new_ser].groupby(building_units_ser[new_ser]).sum()
        / dwellings_ser.groupby(building_units_ser).sum()
    ).fillna(0)

    # the first condition that holds sets the type (`np.select` follows the order)
    suburban_share_ser = unit_typology_df[settings.SUBURBAN_BUILDING_TYPES].sum(
        axis="columns"
    )
    unit_typology_df["unit_type"] = pd.Categorical(
        np.select(
            [
                suburban_share_ser >= min_urbanization_share,
                unit_typology_df[settings.SINGLE_FAMILY_BUILDING_TYPES].sum(
                    axis="columns"
                )
                >= min_urbanization_share,
                suburban_share_ser >= min_mixed_share,
            ],
            ["urbanization", "village", "mixed"],
            default="compact",
        ),
        categories=settings.UNIT_TYPES,
    )
    return unit_typology_df
