"""Election results by census section, and municipalities (Catalan open data)."""

import json
import logging
import urllib.parse

import pandas as pd
import pooch

from catalan_sprawl_vote import settings, utils


def _get_soda_df(
    dataset_id: str,
    election_id: str,
    select: list[str],
    *,
    pooch_kwargs: utils.KwargsType = None,
) -> pd.DataFrame:
    """Get the section-level rows of an election from a Catalan open data dataset.

    Parameters
    ----------
    dataset_id : str
        Socrata identifier of the dataset.
    election_id : str
        Identifier of the election, e.g., "A20241".
    select : list of str
        Columns to retrieve.
    pooch_kwargs : dict, optional
        Keyword arguments passed to `pooch.retrieve`, e.g., `path` to set the cache
        directory. The file name is always derived from `dataset_id` and `election_id`.

    Returns
    -------
    pd.DataFrame
        Retrieved rows, with all columns read as strings.
    """
    where = (
        f"id_eleccio='{election_id}' AND "
        f"id_nivell_territorial='{settings.SECTION_LEVEL}' AND "
        f"territori_codi not like '%{settings.CERA_MUN_CODE_SUFFIX}'"
    )
    url = f"https://{settings.SOCRATA_DOMAIN}/resource/{dataset_id}.csv?" + (
        urllib.parse.urlencode(
            {
                "$select": ",".join(select),
                "$where": where,
                "$limit": settings.SOCRATA_LIMIT,
            }
        )
    )
    _pooch_kwargs = settings.POOCH_KWARGS.copy()
    if pooch_kwargs is not None:
        _pooch_kwargs.update(pooch_kwargs)
    # the url query string is not a valid file name
    _pooch_kwargs["fname"] = f"{dataset_id}-{election_id}.csv"
    # ACHTUNG: the portal may revise the data, so the cached file is not checked against
    # a hash (delete it to download it again)
    filepath = pooch.retrieve(url, known_hash=None, **_pooch_kwargs)
    # read everything as strings so that the zero padding of the codes is preserved
    return pd.read_csv(filepath, dtype=str)


def get_section_df(
    election_id: str,
    *,
    party_families_filepath: utils.PathType | None = None,
    pooch_kwargs: utils.KwargsType = None,
) -> pd.DataFrame:
    """Get the results of an election by census section.

    The results of the elections listed in `settings.MAPAELECTORAL_URL_TEMPLATES` are
    taken from mapaelectoral.es, and those of any other election from the Catalan open
    data portal. Votes from residents abroad (CERA) cannot be located and are excluded.

    Parameters
    ----------
    election_id : str
        Identifier of the election in the Catalan open data portal, i.e., the election
        type ("G" for Congrés, "A" for Parlament, "M" for municipal, "E" for European)
        followed by the year and a sequence number, e.g., "A20241" or "G20192".
    party_families_filepath : path-like, optional
        Path to the CSV file that maps the candidacies of each election (columns
        `election_id` and `candidatura_sigles`) to a harmonized party (column
        `party`). Candidacies that are not listed are assigned to "other". If no value
        is provided, the value set in `settings.PARTY_FAMILIES_FILEPATH` is used.
    pooch_kwargs : dict, optional
        Keyword arguments passed to `pooch.retrieve`, e.g., `path` to set the
        directory where the downloads are cached.

    Returns
    -------
    section_df : pd.DataFrame
        Data frame indexed by census section code (`cusec`, ten digits), with the
        municipality code, the participation counts (`electors`, `voters`, `valid`,
        `blank`, `null`, `candidacies`) and the votes of each harmonized party (one
        column for each party in `settings.PARTIES`).
    """
    if party_families_filepath is None:
        party_families_filepath = settings.PARTY_FAMILIES_FILEPATH
    party_families_df = pd.read_csv(party_families_filepath, dtype=str)
    party_ser = party_families_df[
        party_families_df["election_id"] == election_id
    ].set_index("candidatura_sigles")["party"]
    if party_ser.empty:
        # otherwise all the votes would silently end up in "other"
        raise ValueError(
            f"No party families found for election `{election_id}` in "
            f"{party_families_filepath}"
        )

    # each source is read into a data frame of participation counts indexed by section
    # and a data frame of votes with one row per section and candidacy
    if election_id in settings.MAPAELECTORAL_URL_TEMPLATES:
        utils.log(f"Results of `{election_id}` are taken from mapaelectoral.es")
        _pooch_kwargs = settings.POOCH_KWARGS.copy()
        if pooch_kwargs is not None:
            _pooch_kwargs.update(pooch_kwargs)
        province_part_dfs = []
        province_votes_dfs = []
        for province_code in settings.PROVINCE_CODES:
            _pooch_kwargs["fname"] = f"mapaelectoral-{election_id}-{province_code}.json"
            # ACHTUNG: the files are not an official release and may be revised, so
            # they are not checked against a hash (delete them to download them again)
            filepath = pooch.retrieve(
                settings.MAPAELECTORAL_URL_TEMPLATES[election_id].format(
                    province_code=province_code
                ),
                known_hash=None,
                **_pooch_kwargs,
            )
            with open(filepath, encoding="utf-8") as src:
                province_dict = json.load(src)
            # ACHTUNG: each section is an array with the electors, voters, blank and
            # null votes followed by the votes of each candidacy, in the order of
            # `siglas`, which differs across provinces
            candidacy_codes = province_dict["siglas"]
            province_df = pd.DataFrame.from_dict(
                province_dict["s"],
                orient="index",
                columns=["electors", "voters", "blank", "null"] + candidacy_codes,
            ).rename_axis(index="cusec")
            province_part_dfs.append(
                province_df[["electors", "voters", "blank", "null"]].assign(
                    candidacies=province_df[candidacy_codes].sum(axis="columns")
                )
            )
            province_votes_dfs.append(
                province_df[candidacy_codes]
                .rename_axis(columns="candidatura_sigles")
                .stack()
                .rename("vots")
                .reset_index()
            )
        part_df = pd.concat(province_part_dfs)
        # valid votes are the candidacy and blank votes
        part_df["valid"] = part_df["candidacies"] + part_df["blank"]
        votes_df = pd.concat(province_votes_dfs, ignore_index=True)
    else:

        def _cusec_ser(_df, sec_col):
            # municipality codes come without the zero padding of the province code
            return (
                _df["territori_codi"].str.zfill(5)
                + _df["districte"].str.zfill(2)
                + _df[sec_col].str.zfill(3)
            )

        # participation: one row per section
        part_df = _get_soda_df(
            settings.PARTICIPATION_DATASET_ID,
            election_id,
            ["territori_codi", "districte", "seccio"]
            + list(settings.PARTICIPATION_COLUMNS),
            pooch_kwargs=pooch_kwargs,
        )
        part_df = (
            part_df.assign(cusec=_cusec_ser(part_df, "seccio"))
            .set_index("cusec")
            .rename(columns=settings.PARTICIPATION_COLUMNS)
        )
        # votes: one row per section and candidacy
        votes_df = _get_soda_df(
            settings.VOTES_DATASET_ID,
            election_id,
            ["territori_codi", "districte", "secci_", "candidatura_sigles", "vots"],
            pooch_kwargs=pooch_kwargs,
        )
        votes_df = votes_df.assign(cusec=_cusec_ser(votes_df, "secci_"))

    # at this point, both sources share the same structure
    part_df = part_df[list(settings.PARTICIPATION_COLUMNS.values())].astype(int)
    part_df.insert(0, "mun_code", part_df.index.str[:5])
    votes_df = votes_df.assign(
        party=votes_df["candidatura_sigles"].map(party_ser).fillna("other"),
        vots=votes_df["vots"].astype(int),
    )
    # warn about unlisted candidacies with a non-negligible share of votes, which
    # suggests that the party families file is incomplete
    unlisted_ser = (
        votes_df[~votes_df["candidatura_sigles"].isin(party_ser.index)]
        .groupby("candidatura_sigles")["vots"]
        .sum()
        / votes_df["vots"].sum()
    )
    if (unlisted_ser > 0.001).any():
        utils.log(
            f"Candidacies of `{election_id}` not listed in the party families file "
            "with more than 0.1% of the votes (assigned to 'other'): "
            f"{unlisted_ser[unlisted_ser > 0.001].round(4).to_dict()}",
            level=logging.WARNING,
        )
    party_votes_df = (
        votes_df.groupby(["cusec", "party"])["vots"]
        .sum()
        .unstack(fill_value=0)
        .reindex(columns=settings.PARTIES, fill_value=0)
    )

    # at this point, both data frames are indexed by section
    section_df = part_df.join(party_votes_df, how="left")
    section_df[settings.PARTIES] = section_df[settings.PARTIES].fillna(0).astype(int)
    # ACHTUNG: the participation and votes of the Catalan open data portal are published
    # as separate datasets, so check that they agree
    mismatch_ser = (
        section_df[settings.PARTIES].sum(axis="columns").ne(section_df["candidacies"])
    )
    if mismatch_ser.any():
        utils.log(
            f"Votes of `{election_id}` do not add up to the candidacy votes in "
            f"{mismatch_ser.sum()} sections",
            level=logging.WARNING,
        )
    return section_df


def get_municipalities_df(*, pooch_kwargs: utils.KwargsType = None) -> pd.DataFrame:
    """Get the municipalities of Catalonia and their comarques.

    Parameters
    ----------
    pooch_kwargs : dict, optional
        Keyword arguments passed to `pooch.retrieve`, e.g., `path` to set the cache
        directory. The file name is always derived from the dataset identifier.

    Returns
    -------
    municipalities_df : pd.DataFrame
        Data frame indexed by the five-digit INE code of the municipality (`mun_code`),
        with its name (`mun_name`) and the code and name of its comarca
        (`comarca_code`, `comarca_name`).
    """
    url = (
        f"https://{settings.SOCRATA_DOMAIN}/resource/"
        f"{settings.MUNICIPALITIES_DATASET_ID}.csv?"
        + urllib.parse.urlencode(
            {
                "$select": "codi,nom,codi_comarca,nom_comarca",
                "$limit": settings.SOCRATA_LIMIT,
            }
        )
    )
    _pooch_kwargs = settings.POOCH_KWARGS.copy()
    if pooch_kwargs is not None:
        _pooch_kwargs.update(pooch_kwargs)
    # the url query string is not a valid file name
    _pooch_kwargs["fname"] = f"{settings.MUNICIPALITIES_DATASET_ID}.csv"
    municipalities_df = pd.read_csv(
        pooch.retrieve(url, known_hash=None, **_pooch_kwargs), dtype=str
    )
    # ACHTUNG: the codes have a sixth (check) digit, which INE does not use elsewhere,
    # and the dataset has placeholder rows (e.g., "99999 No consta") that are dropped
    municipalities_df = municipalities_df[
        municipalities_df["codi"].str[:2].isin(settings.PROVINCE_CODES)
    ]
    return (
        municipalities_df.assign(mun_code=municipalities_df["codi"].str[:5])
        .rename(
            columns={
                "nom": "mun_name",
                "codi_comarca": "comarca_code",
                "nom_comarca": "comarca_name",
            }
        )
        .set_index("mun_code")[["mun_name", "comarca_code", "comarca_name"]]
        .sort_index()
    )
