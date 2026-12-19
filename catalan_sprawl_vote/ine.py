"""Files and tables of the Spanish Statistics Institute (INE)."""

import ssl
import tempfile
from collections.abc import Sequence
from os import path

import pandas as pd
import pooch
import requests

from catalan_sprawl_vote import settings, utils


def retrieve(
    url: str, dst_dir: utils.PathType, *, pooch_kwargs: utils.KwargsType = None
) -> str:
    """Download a file from www.ine.es.

    Parameters
    ----------
    url : str
        URL of the file.
    dst_dir : path-like
        Directory where the certificate bundle is written and, unless a `path` is
        provided in `pooch_kwargs`, where the file is downloaded (e.g., a temporary
        directory).
    pooch_kwargs : dict, optional
        Keyword arguments passed to `pooch.retrieve`, e.g., `path` to set a directory
        where the downloaded files are cached (and kept). The file names are always
        those of the URLs.

    Returns
    -------
    filepath : str
        Path to the downloaded file.
    """
    _pooch_kwargs = settings.POOCH_KWARGS.copy()
    if pooch_kwargs is not None:
        _pooch_kwargs.update(pooch_kwargs)
    _pooch_kwargs.setdefault("path", dst_dir)

    # ACHTUNG: www.ine.es does not serve the intermediate certificate of its chain, so
    # the certificate bundle of requests is extended with it (the chain is still
    # verified up to the root certificate of the bundle)
    _pooch_kwargs["fname"] = path.basename(settings.INE_INTERMEDIATE_CERT_URL)
    cert_filepath = pooch.retrieve(
        settings.INE_INTERMEDIATE_CERT_URL,
        known_hash=settings.INE_INTERMEDIATE_CERT_HASH,
        **_pooch_kwargs,
    )
    ca_bundle_filepath = path.join(dst_dir, "ca-bundle.pem")
    with (
        open(requests.certs.where()) as src,
        open(cert_filepath, "rb") as cert,
        open(ca_bundle_filepath, "w") as dst,
    ):
        dst.write(src.read() + "\n" + ssl.DER_cert_to_PEM_cert(cert.read()))

    _pooch_kwargs["fname"] = path.basename(url)
    # ACHTUNG: large tables can take a while to be served (they are generated on
    # request), so the timeout of pooch (30 seconds) is extended
    _pooch_kwargs["downloader"] = pooch.HTTPDownloader(
        progressbar=False, timeout=settings.INE_TIMEOUT, verify=ca_bundle_filepath
    )
    return pooch.retrieve(url, known_hash=None, **_pooch_kwargs)


def get_table_df(
    table_id: int, *, pooch_kwargs: utils.KwargsType = None
) -> pd.DataFrame:
    """Get a table of INEbase.

    Unless a `path` is provided in `pooch_kwargs`, the CSV file is downloaded to a
    temporary directory that is removed once it has been read.

    Parameters
    ----------
    table_id : int
        Identifier of the table in INEbase.
    pooch_kwargs : dict, optional
        Keyword arguments passed to `pooch.retrieve`, e.g., `path` to set a directory
        where the downloaded files are cached (and kept). The file names are always
        those of the URLs.

    Returns
    -------
    table_df : pd.DataFrame
        Data frame in long format, with one categorical column per dimension of the
        table (named and labeled as in INEbase) and the values in a numeric `value`
        column (missing where they are not published).
    """
    with tempfile.TemporaryDirectory() as tmp_dir:
        table_filepath = retrieve(
            settings.INE_TABLE_URL_TEMPLATE.format(table_id=table_id),
            tmp_dir,
            pooch_kwargs=pooch_kwargs,
        )
        # ACHTUNG: the files start with a byte order mark, and the values use "." as
        # the thousands separator, whereas "." and ".." mark missing values. The values
        # are read as floats so that any other marker raises a `ValueError`
        read_csv_kwargs = {"sep": ";", "encoding": "utf-8-sig"}
        columns = pd.read_csv(table_filepath, nrows=0, **read_csv_kwargs).columns
        table_df = pd.read_csv(
            table_filepath,
            dtype={
                **{dimension_col: "category" for dimension_col in columns[:-1]},
                columns[-1]: "float64",
            },
            thousands=".",
            decimal=",",
            na_values=[".", ".."],
            **read_csv_kwargs,
        )
    return table_df.rename(columns={columns[-1]: "value"})


def get_dataset_df(
    dataset: str,
    *,
    province_codes: Sequence[str] | None = None,
    pooch_kwargs: utils.KwargsType = None,
) -> pd.DataFrame:
    """Get a dataset made of several INEbase tables, by territorial unit and year.

    Parameters
    ----------
    dataset : str
        Name of the dataset, i.e., a key of `settings.INE_DATASETS`, which sets its
        tables and the level of its territorial units.
    province_codes : list-like of str, optional
        Two-digit codes of the provinces. If no value is provided, the value set in
        `settings.PROVINCE_CODES` is used.
    pooch_kwargs : dict, optional
        Keyword arguments passed to `pooch.retrieve`, e.g., `path` to set a directory
        where the downloaded files are cached (and kept). The file names are always
        those of the URLs.

    Returns
    -------
    dataset_df : pd.DataFrame
        Data frame indexed by year (`year`) and code of the territorial unit (named as
        set in `settings.INE_DATASETS`, e.g., `cusec`), with one column per label of
        the tables of the dataset (missing where they are not published).
    """
    if province_codes is None:
        province_codes = settings.PROVINCE_CODES
    dataset_dict = settings.INE_DATASETS[dataset]
    level_col = dataset_dict["level"]

    dfs = []
    for table_dict in dataset_dict["tables"]:
        if "table_ids" in table_dict:
            # one table per province
            table_ids = [
                table_dict["table_ids"][province_code]
                for province_code in province_codes
            ]
        else:
            # a single national table
            table_ids = [table_dict["table_id"]]
        table_dfs = []
        for table_id in table_ids:
            table_df = get_table_df(table_id, pooch_kwargs=pooch_kwargs)
            # rows without a label at the level of the dataset are totals of larger
            # territorial units, and the labels start with the code of the unit, e.g.,
            # "0800101001 Abrera sección 01001"
            table_df = table_df[table_df[level_col].notna()]
            code_ser = table_df[level_col].astype(str).str.split(" ", n=1).str[0]
            mask_ser = code_ser.str[:2].isin(province_codes)
            for filter_col, filter_label in table_dict.get("filters", {}).items():
                mask_ser &= table_df[filter_col] == filter_label
            table_dfs.append(
                pd.DataFrame(
                    {
                        "year": table_df.loc[mask_ser, "Periodo"].astype(int),
                        "code": code_ser[mask_ser],
                        "label": table_df.loc[mask_ser, table_dict["dimension"]].astype(
                            str
                        ),
                        "value": table_df.loc[mask_ser, "value"],
                    }
                ).pivot(index=["year", "code"], columns="label", values="value")[
                    # ACHTUNG: this raises a `KeyError` if a label is missing, e.g.,
                    # because INE renamed it
                    list(table_dict["columns"])
                ]
            )
        # tables of different provinces are stacked, then the tables are joined
        dfs.append(pd.concat(table_dfs).rename(columns=table_dict["columns"]))
    return (
        pd.concat(dfs, axis="columns")
        .rename_axis(index=["year", dataset_dict["index_name"]], columns=None)
        # e.g., sections that did not exist yet in a given year
        .dropna(how="all")
        .sort_index()
    )


def get_scd_migrations_df(*, pooch_kwargs: utils.KwargsType = None) -> pd.DataFrame:
    """Get the moves into and out of the sub-city districts of large Spanish cities.

    Parameters
    ----------
    pooch_kwargs : dict, optional
        Keyword arguments passed to `pooch.retrieve`, e.g., `path` to set a directory
        where the downloaded files are cached (and kept).

    Returns
    -------
    scd_migrations_df : pd.DataFrame
        Data frame of the residents of all ages, indexed by city (`city`), sub-city
        district (`scd`, an empty string for the whole city), birthplace (`birthplace`,
        see `settings.INE_SCD_MIGRATIONS_BIRTHPLACES`) and year (`year`), with one
        column per indicator (see `settings.INE_SCD_MIGRATIONS_INDICATORS`).
    """
    table_df = get_table_df(
        settings.INE_SCD_MIGRATIONS_TABLE_ID, pooch_kwargs=pooch_kwargs
    )
    table_df = table_df[
        (table_df["Grupos de edad"] == "Total")
        & table_df["País de nacimiento"].isin(
            list(settings.INE_SCD_MIGRATIONS_BIRTHPLACES)
        )
        & table_df["Indicadores"].isin(list(settings.INE_SCD_MIGRATIONS_INDICATORS))
    ]
    return (
        pd.DataFrame(
            {
                "city": table_df["Municipios"].astype(str),
                # the rows of the whole city have no sub-city district
                "scd": table_df["Subciudad"]
                .astype(str)
                .where(table_df["Subciudad"].notna(), ""),
                "birthplace": table_df["País de nacimiento"]
                .astype(str)
                .map(settings.INE_SCD_MIGRATIONS_BIRTHPLACES),
                "year": table_df["Periodo"].astype(int),
                "indicator": table_df["Indicadores"]
                .astype(str)
                .map(settings.INE_SCD_MIGRATIONS_INDICATORS),
                "value": table_df["value"],
            }
        )
        .set_index(["city", "scd", "birthplace", "year", "indicator"])["value"]
        .unstack("indicator")[list(settings.INE_SCD_MIGRATIONS_INDICATORS.values())]
        .rename_axis(columns=None)
        .sort_index()
    )
