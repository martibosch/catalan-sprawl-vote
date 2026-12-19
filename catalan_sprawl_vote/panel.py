"""Panels of election results, demography and churn by spatial unit."""

from collections.abc import Mapping

import numpy as np
import pandas as pd

from catalan_sprawl_vote import settings, utils


def get_unit_panel_df(
    section_elections_df: pd.DataFrame,
    units_df: pd.DataFrame,
    *,
    census_df: pd.DataFrame | None = None,
    income_df: pd.DataFrame | None = None,
    section_years: Mapping[str, int] | None = None,
    party_blocs: Mapping[str, list[str]] | None = None,
) -> pd.DataFrame:
    """Aggregate the election results and demography of sections to spatial units.

    Parameters
    ----------
    section_elections_df : pd.DataFrame
        Data frame indexed by election (`election_id`) and section (`cusec`), with the
        municipality of each section (`mun_code`), its participation counts (see
        `settings.PARTICIPATION_COLUMNS`) and the votes of each party (see
        `settings.PARTIES`), e.g., from `elections.get_section_df`. Only the elections
        of `units_df` are kept.
    units_df : pd.DataFrame
        Data frame indexed by election (`election_id`) and section (`cusec`), with the
        unit of each section (`unit_id`), e.g., from `sections.get_units_df`.
    census_df : pd.DataFrame, optional
        Data frame of counts of the annual census, indexed by year (`year`) and section
        (`cusec`), e.g., from `ine.get_dataset_df("section-census")`. Each election is
        matched with the census of the year of its sections (as of January 1).
    income_df : pd.DataFrame, optional
        Data frame of indicators of the household income distribution atlas (ADRH),
        indexed by year (`year`) and section (`cusec`), with the population of each
        section (`population`), e.g., from `ine.get_dataset_df("section-income")`. Each
        election is matched with the income of the year before that of its sections
        (whose sections are those of the election), and the indicators are averaged
        weighting by population.
    section_years : mapping, optional
        Mapping of each election to the year of its sections. Required if `census_df`
        or `income_df` are provided.
    party_blocs : mapping, optional
        Mapping of each bloc to its parties, whose votes are summed. If no value is
        provided, the value set in `settings.PARTY_BLOCS` is used.

    Returns
    -------
    unit_panel_df : pd.DataFrame
        Data frame indexed by election (`election_id`) and unit (`unit_id`), with the
        municipality with the most electors of each unit (`mun_code`), the summed
        counts of `section_elections_df`, the votes of each bloc, the summed counts of
        `census_df` and the averaged indicators of `income_df` (prefixed with "adrh_").
        The demography is missing for the elections without census or income data.
    """
    if (census_df is not None or income_df is not None) and section_years is None:
        raise ValueError(
            "`section_years` is required if `census_df` or `income_df` are provided."
        )
    if party_blocs is None:
        party_blocs = settings.PARTY_BLOCS

    # election results: sum the counts of the sections of each unit
    count_cols = list(settings.PARTICIPATION_COLUMNS.values()) + settings.PARTIES
    _section_elections_df = section_elections_df.join(units_df, how="inner")
    unit_panel_df = _section_elections_df.groupby(["election_id", "unit_id"])[
        count_cols
    ].sum()
    unit_panel_df.insert(
        0,
        "mun_code",
        _section_elections_df.groupby(["election_id", "unit_id", "mun_code"])[
            "electors"
        ]
        .sum()
        .reset_index("mun_code")
        .sort_values("electors")
        .groupby(level=["election_id", "unit_id"])["mun_code"]
        .last(),
    )
    for bloc, parties in party_blocs.items():
        unit_panel_df[bloc] = unit_panel_df[parties].sum(axis="columns")

    # demography: match the sections of each election with those of the census (same
    # year) and the income atlas (previous year)
    def _year_units_ser(year_df, year, election_units_ser):
        unit_ser = year_df.index.to_series().map(election_units_ser)
        # ACHTUNG: sections without a unit (i.e., without dwellings nor electors) are
        # dropped
        if unit_ser.isna().any():
            utils.log(
                f"Dropped {unit_ser.isna().sum()} sections of {year} without a unit"
            )
        return unit_ser.dropna().astype(int)

    demography_dfs = []
    for election_id, election_units_ser in units_df["unit_id"].groupby(
        level="election_id"
    ):
        election_units_ser = election_units_ser.droplevel("election_id")
        election_dfs = []
        year = section_years[election_id] if section_years is not None else None
        if census_df is not None and year in census_df.index.get_level_values("year"):
            year_df = census_df.loc[year]
            unit_ser = _year_units_ser(year_df, year, election_units_ser)
            election_dfs.append(year_df.loc[unit_ser.index].groupby(unit_ser).sum())
        if income_df is not None and year - 1 in income_df.index.get_level_values(
            "year"
        ):
            year_df = income_df.loc[year - 1]
            unit_ser = _year_units_ser(year_df, year - 1, election_units_ser)
            year_df = year_df.loc[unit_ser.index]
            # population-weighted means, ignoring the missing indicators
            weights_df = year_df.notna().mul(year_df["population"], axis="index")
            election_dfs.append(
                year_df.mul(weights_df)
                .groupby(unit_ser)
                .sum()
                .div(weights_df.groupby(unit_ser).sum())
                .assign(population=year_df["population"].groupby(unit_ser).sum())
                .add_prefix("adrh_")
            )
        if election_dfs:
            demography_dfs.append(
                pd.concat(election_dfs, axis="columns").assign(election_id=election_id)
            )
    if demography_dfs:
        unit_panel_df = unit_panel_df.join(
            pd.concat(demography_dfs)
            .rename_axis(index="unit_id")
            .set_index("election_id", append=True)
            .reorder_levels(["election_id", "unit_id"])
        )
    return unit_panel_df


def get_spanish_arrivals_df(
    section_arrivals_df: pd.DataFrame,
    municipality_arrivals_df: pd.DataFrame,
    spanish_ser: pd.Series,
) -> pd.DataFrame:
    """Estimate the recent arrivals of the Spanish nationals of each section.

    The arrivals by section are only published for all nationalities. The arrival rates
    (at the dwelling and at the municipality) of the foreign nationals of each section
    are assumed to be those of its Spanish nationals times the ratio between both in its
    municipality, or in all the municipalities published by nationality if its own is
    not.

    Parameters
    ----------
    section_arrivals_df : pd.DataFrame
        Data frame indexed by section (`cusec`), with the residents (`population`) and
        their recent arrivals at their dwelling (`dwelling_arrivals`) and at their
        municipality (`municipality_arrivals`), e.g., from
        `idescat.get_arrivals_df("sec")`.
    municipality_arrivals_df : pd.DataFrame
        Data frame with the same columns, indexed by municipality (`mun_code`) and
        nationality (`nationality`, "spanish" or "foreign"), e.g., from
        `idescat.get_arrivals_df("mun")`.
    spanish_ser : pd.Series
        Spanish nationals of each section (indexed by `cusec`) at the date of the
        arrivals, e.g., from the annual census.

    Returns
    -------
    spanish_arrivals_df : pd.DataFrame
        Data frame indexed by section (`cusec`), for the sections of both
        `section_arrivals_df` and `spanish_ser`, with the Spanish nationals (`spanish`)
        and their estimated recent arrivals at their dwelling (`dwelling_arrivals`) and
        at their municipality (`municipality_arrivals`).
    """
    arrival_cols = ["dwelling_arrivals", "municipality_arrivals"]

    # ratio between the arrival rates of foreign and Spanish nationals, by municipality
    # and pooling all the municipalities
    rate_df = municipality_arrivals_df[arrival_cols].div(
        municipality_arrivals_df["population"], axis="index"
    )
    pooled_df = municipality_arrivals_df.groupby(level="nationality").sum()
    pooled_rate_df = pooled_df[arrival_cols].div(pooled_df["population"], axis="index")

    cusec_idx = section_arrivals_df.index.intersection(spanish_ser.index)
    section_arrivals_df = section_arrivals_df.loc[cusec_idx]
    spanish_ser = spanish_ser.loc[cusec_idx]
    rate_ratio_df = (
        (
            rate_df.xs("foreign", level="nationality")
            / rate_df.xs("spanish", level="nationality")
        )
        .reindex(cusec_idx.str[:5])
        .set_axis(cusec_idx)
        .fillna(pooled_rate_df.loc["foreign"] / pooled_rate_df.loc["spanish"])
    )
    # ACHTUNG: both sources are rounded, so the foreign nationals are clipped at 0
    foreign_ser = (section_arrivals_df["population"] - spanish_ser).clip(lower=0)
    # arrivals = Spanish rate * (Spanish nationals + rate ratio * foreign nationals)
    return (
        section_arrivals_df[arrival_cols]
        .div(
            rate_ratio_df.mul(foreign_ser, axis="index").add(spanish_ser, axis="index")
        )
        .mul(spanish_ser, axis="index")
        .assign(spanish=spanish_ser)[["spanish"] + arrival_cols]
    )


def get_unit_counts_df(
    section_counts_df: pd.DataFrame,
    building_sections_ser: pd.Series,
    building_units_ser: pd.Series,
    dwellings_ser: pd.Series,
) -> pd.DataFrame:
    """Aggregate counts by section to spatial units based on other sections.

    The counts of each section are split among the units of its buildings, in
    proportion to their dwellings.

    Parameters
    ----------
    section_counts_df : pd.DataFrame
        Data frame of counts indexed by section (`cusec`).
    building_sections_ser : pd.Series
        Section (of the index of `section_counts_df`) of each building.
    building_units_ser : pd.Series
        Unit of each building (missing if none), with the index of
        `building_sections_ser`.
    dwellings_ser : pd.Series
        Dwellings of each building, with the index of `building_sections_ser`.

    Returns
    -------
    unit_counts_df : pd.DataFrame
        Data frame of counts indexed by unit (`unit_id`), missing for the units whose
        sections are all missing from `section_counts_df`. ACHTUNG: the counts of the
        sections without dwellings in buildings assigned to a unit are lost (and logged).
    """
    buildings_df = pd.DataFrame(
        {
            "cusec": building_sections_ser,
            "unit_id": building_units_ser,
            "dwellings": dwellings_ser,
        }
    ).dropna()
    weights_ser = (
        buildings_df[buildings_df["dwellings"] > 0]
        .astype({"unit_id": int})
        .groupby(["cusec", "unit_id"])["dwellings"]
        .sum()
    )
    weights_ser /= weights_ser.groupby(level="cusec").transform("sum")
    unit_counts_df = (
        section_counts_df.reindex(weights_ser.index.get_level_values("cusec"))
        .set_axis(weights_ser.index)
        .mul(weights_ser, axis="index")
        .groupby(level="unit_id")
        .sum(min_count=1)
    )
    lost_ser = 1 - unit_counts_df.sum() / section_counts_df.sum()
    utils.log(
        "Share of the counts in sections without dwellings assigned to units: "
        + ", ".join(f"{col} {lost:.2%}" for col, lost in lost_ser.items())
    )
    return unit_counts_df


def get_churn_df(
    unit_panel_df: pd.DataFrame,
    t0_election_id: str,
    t1_election_id: str,
    *,
    census_df: pd.DataFrame,
    migrations_df: pd.DataFrame,
    mortality_df: pd.DataFrame,
    arrivals_df: pd.DataFrame | None = None,
    migration_kappa: float | None = None,
    migration_factor: float | None = None,
    election_dates: Mapping[str, str] | None = None,
) -> pd.DataFrame:
    """Estimate the turnover of the electorate of each unit between two elections.

    The electorate at `t0_election_id` (E0) is split into leavers (L), i.e., deaths
    and out-migrants, and stayers (S = E0 - L), and the electorate at `t1_election_id`
    (E1) into stayers and newcomers (N = E1 - S), i.e., in-migrants, people coming of
    age and naturalizations. Deaths are estimated from the age structure of the unit
    (in the census matched to `t0_election_id`) and the mortality rates of its
    province, and out-migrants from the out-migration rate of Spanish nationals of its
    municipality (to other municipalities), times a migration factor that accounts for
    the moves within the municipality that cross the boundary of the unit.

    If `arrivals_df` is provided, the factor of each unit is 1 + (D / A - 1) * (1 - q),
    where D / A is the ratio between the recent arrivals of its Spanish nationals at
    their dwelling and at their municipality, and q = (P / M) ** `migration_kappa` the
    share of the moves within the municipality into the unit that come from the unit
    itself, with P and M the Spanish populations of the unit and of its municipality.
    Otherwise, the factor is `migration_factor` for all units. ACHTUNG: moves from or to
    abroad are not counted.

    Parameters
    ----------
    unit_panel_df : pd.DataFrame
        Data frame indexed by election (`election_id`) and unit (`unit_id`), with the
        municipality (`mun_code`), the electors (`electors`) and the census counts by
        nationality and age group (at least for `t0_election_id`), e.g., from
        `get_unit_panel_df`.
    t0_election_id, t1_election_id : str
        Identifiers of the elections at the start and end of the period.
    census_df : pd.DataFrame
        Data frame of counts of the annual census, indexed by year (`year`) and section
        (`cusec`), with the Spanish population (`spanish`), from which the population
        of each municipality is computed.
    migrations_df : pd.DataFrame
        Data frame of migrations, indexed by year (`year`) and municipality
        (`mun_code`), with the in- and out-migrations of Spanish nationals
        (`in_spanish` and `out_spanish`), e.g., from
        `ine.get_dataset_df("municipality-migrations")`.
    mortality_df : pd.DataFrame
        Data frame of mortality rates (per 1000 inhabitants), indexed by year (`year`)
        and province (`province_code`), with one column per age group of the electorate
        (from "age_15_19" to "age_95_plus"), e.g., from
        `ine.get_dataset_df("province-mortality")`.
    arrivals_df : pd.DataFrame, optional
        Data frame indexed by unit (`unit_id`), with the recent arrivals of Spanish
        nationals at their dwelling (`dwelling_arrivals`) and at their municipality
        (`municipality_arrivals`), e.g., from `get_spanish_arrivals_df` and
        `get_unit_counts_df`. ACHTUNG: the units missing from it get a factor of 1,
        since Idescat does not publish the sections of municipalities with a single
        section, which are whole units.
    migration_kappa : numeric, optional
        Exponent of the share of the moves within the municipality into a unit that
        come from the unit itself: 0 means that all of them do (factor 1), and 1 that
        destinations are random within the municipality. Ignored if `arrivals_df` is
        not provided. If no value is provided, the value set in
        `settings.MIGRATION_KAPPA` is used.
    migration_factor : numeric, optional
        Factor of all units. Ignored if `arrivals_df` is provided. If no value is
        provided, the value set in `settings.MIGRATION_FACTOR` is used.
    election_dates : mapping, optional
        Mapping of each election to its date. If no value is provided, the value set in
        `settings.ELECTION_DATES` is used.

    Returns
    -------
    churn_df : pd.DataFrame
        Data frame indexed by unit (`unit_id`), for the units of both elections, with
        the electors at each election (`electors_t0`, `electors_t1`), the migration
        factor (`migration_factor`), the estimated deaths, out-migrants, leavers,
        stayers and newcomers, and, as a check of the newcomers, the people coming of
        age (`coming_of_age`) and the in-migrants (`in_migrants`) estimated as the
        deaths and out-migrants.
    """
    if election_dates is None:
        election_dates = settings.ELECTION_DATES

    # fraction of a year of the period in each calendar year
    t0_date = pd.Timestamp(election_dates[t0_election_id])
    t1_date = pd.Timestamp(election_dates[t1_election_id])
    year_fractions_ser = pd.Series(
        {
            year: (
                min(t1_date, pd.Timestamp(year + 1, 1, 1))
                - max(t0_date, pd.Timestamp(year, 1, 1))
            ).days
            / 365.25
            for year in range(t0_date.year, t1_date.year + 1)
        }
    )

    def _period_rate_ser(rates_ser):
        # sum the annual rates (indexed by year first) over the period, taking the rates
        # of the last (first) year with data for the years after (before) it
        rates_df = rates_ser.unstack("year")
        return (
            rates_df[
                np.clip(
                    year_fractions_ser.index,
                    rates_df.columns.min(),
                    rates_df.columns.max(),
                )
            ]
            * year_fractions_ser.to_numpy()
        ).sum(axis="columns")

    t0_df = unit_panel_df.loc[t0_election_id]
    t1_df = unit_panel_df.loc[t1_election_id]
    unit_idx = t0_df.index.intersection(t1_df.index)
    t0_df = t0_df.loc[unit_idx]
    churn_df = pd.DataFrame(
        {
            "electors_t0": t0_df["electors"],
            "electors_t1": t1_df.loc[unit_idx, "electors"],
        }
    )

    # deaths: adult age structure (only the ages 18 and 19 of the 15-19 group) times
    # the mortality rates of the province. ACHTUNG: the age structure is that of all
    # the residents, including foreign nationals (younger on average)
    adults_df = t0_df[mortality_df.columns.drop("age_95_plus")].assign(
        age_95_plus=t0_df["age_95_99"] + t0_df["age_100_plus"]
    )
    adults_df["age_15_19"] *= 2 / 5
    mortality_rate_df = (
        _period_rate_ser(
            mortality_df.stack().rename_axis(["year", "province_code", "age"])
        ).unstack("age")[adults_df.columns]
        / 1000
    )
    churn_df["deaths"] = (
        adults_df.div(adults_df.sum(axis="columns"), axis="index")
        .mul(mortality_rate_df.loc[t0_df["mun_code"].str[:2]].to_numpy())
        .sum(axis="columns")
        * churn_df["electors_t0"]
    )

    # migrations: rates of Spanish nationals of the municipality
    mun_spanish_ser = (
        census_df["spanish"]
        .groupby(
            [
                census_df.index.get_level_values("year"),
                census_df.index.get_level_values("cusec").str[:5],
            ]
        )
        .sum()
        .rename_axis(["year", "mun_code"])
    )
    if arrivals_df is None:
        if migration_factor is None:
            migration_factor = settings.MIGRATION_FACTOR
        churn_df["migration_factor"] = float(migration_factor)
    else:
        if migration_kappa is None:
            migration_kappa = settings.MIGRATION_KAPPA
        # share of the Spanish population of the municipality in each unit, in the
        # census of the year of `t0_election_id` (or the closest one). ACHTUNG: units
        # may slightly exceed their municipality if they span another one
        census_years = mun_spanish_ser.index.get_level_values("year")
        mun_share_ser = (
            t0_df["spanish"]
            / mun_spanish_ser.loc[
                np.clip(t0_date.year, census_years.min(), census_years.max())
            ]
            .loc[t0_df["mun_code"]]
            .to_numpy()
        ).clip(upper=1)
        # moves within the municipality per move into it. ACHTUNG: both arrivals are
        # rounded, so the ratio is clipped at 1
        arrival_ratio_ser = (
            (arrivals_df["dwelling_arrivals"] / arrivals_df["municipality_arrivals"])
            .clip(lower=1)
            .reindex(unit_idx)
        )
        churn_df["migration_factor"] = (
            1 + (arrival_ratio_ser - 1) * (1 - mun_share_ser**migration_kappa)
        ).fillna(1)
    for direction in ["out", "in"]:
        migration_rate_ser = _period_rate_ser(
            (migrations_df[f"{direction}_spanish"] / mun_spanish_ser).dropna()
        )
        churn_df[f"{direction}_migrants"] = (
            churn_df["migration_factor"]
            * migration_rate_ser.loc[t0_df["mun_code"]].to_numpy()
            * churn_df["electors_t0"]
        )

    # coming of age: Spanish nationals in the 15-19 group at t0 turn 18 at a rate of
    # one fifth of the group per year
    churn_df["coming_of_age"] = (
        t0_df["age_15_19"]
        * t0_df["spanish"]
        / t0_df["population"]
        / 5
        * year_fractions_ser.sum()
    )

    churn_df["leavers"] = churn_df["deaths"] + churn_df["out_migrants"]
    churn_df["stayers"] = churn_df["electors_t0"] - churn_df["leavers"]
    churn_df["newcomers"] = churn_df["electors_t1"] - churn_df["stayers"]
    return churn_df
