"""Census sections (INE) and spatial units that are stable across elections."""

import fnmatch
import itertools
import tempfile
import zipfile
from collections.abc import Hashable, Mapping, Sequence
from os import path

import geopandas as gpd
import networkx as nx
import numpy as np
import pandas as pd

from catalan_sprawl_vote import ine, settings, utils


def get_sections_gdf(
    year: int,
    *,
    province_codes: Sequence[str] | None = None,
    pooch_kwargs: utils.KwargsType = None,
) -> gpd.GeoDataFrame:
    """Get the census sections of a year.

    Unless a `path` is provided in `pooch_kwargs`, the zip file (which covers all of
    Spain) is downloaded to a temporary directory that is removed once the sections of
    the provinces have been read.

    Parameters
    ----------
    year : int
        Year of the sections, which are those in force on January 1.
    province_codes : list-like of str, optional
        Two-digit codes of the provinces. If no value is provided, the value set in
        `settings.PROVINCE_CODES` is used.
    pooch_kwargs : dict, optional
        Keyword arguments passed to `pooch.retrieve`, e.g., `path` to set a directory
        where the downloaded files are cached (and kept). The file names are always
        those of the URLs.

    Returns
    -------
    sections_gdf : gpd.GeoDataFrame
        Geo-data frame indexed by census section code (`cusec`, ten digits), with the
        INE municipality code (`mun_code`) and the section polygons, in the CRS set in
        `settings.CRS`.
    """
    if province_codes is None:
        province_codes = settings.PROVINCE_CODES

    with tempfile.TemporaryDirectory() as tmp_dir:
        # unless a cache directory is provided, the zip file is removed together with
        # the temporary directory when exiting this block
        zip_filepath = ine.retrieve(
            settings.INE_SECTIONS_URL_TEMPLATE.format(year=year),
            tmp_dir,
            pooch_kwargs=pooch_kwargs,
        )

        # ACHTUNG: the layout of the zip file changes across years, e.g.,
        # "SECC_CE_20150101_01_R_INE.shp" at the root (2015) or
        # "España_Seccionado2026_ETRS89H30/SECC_CE_20260101.shp" (2026). Some years
        # (e.g., 2025) encode the folder name in CP437 without flagging it, which GDAL
        # does not decode, so the files of the shapefile are extracted with `zipfile`
        with zipfile.ZipFile(zip_filepath) as zf:
            (shp_filename,) = (
                name
                for name in zf.namelist()
                if fnmatch.fnmatch(path.basename(name), "SECC_CE_*.shp")
            )
            shp_stem = path.splitext(shp_filename)[0]
            zf.extractall(
                tmp_dir,
                members=[
                    name for name in zf.namelist() if path.splitext(name)[0] == shp_stem
                ],
            )
        province_codes_str = ", ".join(
            f"'{province_code}'" for province_code in province_codes
        )
        # ACHTUNG: the field of the attribute filter must be read too, otherwise GDAL
        # ignores it and no feature passes the filter
        sections_gdf = gpd.read_file(
            path.join(tmp_dir, shp_filename),
            columns=["CUSEC", "CUMUN", "CPRO"],
            where=f"CPRO IN ({province_codes_str})",
        )

    return (
        sections_gdf.drop(columns="CPRO")
        .rename(columns={"CUSEC": "cusec", "CUMUN": "mun_code"})
        .set_index("cusec")
        .to_crs(settings.CRS)
    )


def get_building_sections_df(
    buildings_gdf: gpd.GeoDataFrame,
    sections_gdfs: Mapping[Hashable, gpd.GeoDataFrame],
) -> pd.DataFrame:
    """Assign each building to the section where it lies in several sets of sections.

    Parameters
    ----------
    buildings_gdf : gpd.GeoDataFrame
        Geo-data frame of buildings, with one point per building, e.g., from
        `catastro.get_buildings_gdf`.
    sections_gdfs : mapping
        Mapping of a key (e.g., the year) to the geo-data frame of a set of sections,
        indexed by section code, e.g., from `get_sections_gdf`.

    Returns
    -------
    building_sections_df : pd.DataFrame
        Data frame with the same index as `buildings_gdf` and one column per key of
        `sections_gdfs`, with the code of the section where each building lies (or of
        the nearest section, for buildings outside all the sections of the set).
    """
    building_sections_dict = {}
    for key, sections_gdf in sections_gdfs.items():
        # the join is done in the (projected) CRS of the sections, so that the
        # distances to the nearest section below are in meters
        _sections_gdf = sections_gdf[["geometry"]].rename_axis("cusec")
        _buildings_gdf = buildings_gdf[["geometry"]].to_crs(_sections_gdf.crs)
        cusec_ser = _buildings_gdf.sjoin(_sections_gdf, how="left")["cusec"]
        # ACHTUNG: a building on the boundary of two sections (or where they overlap)
        # is assigned to the first of them
        cusec_ser = cusec_ser[~cusec_ser.index.duplicated(keep="first")]
        # ACHTUNG: the sections are less detailed than the buildings (e.g., along the
        # coastline), so the few buildings outside every section are assigned to the
        # nearest one
        outside_ser = cusec_ser.isna()
        nearest_ser = _buildings_gdf[outside_ser].sjoin_nearest(_sections_gdf)["cusec"]
        cusec_ser[outside_ser] = nearest_ser[
            ~nearest_ser.index.duplicated(keep="first")
        ]
        building_sections_dict[key] = cusec_ser
    return pd.DataFrame(building_sections_dict, index=buildings_gdf.index)


def get_units_df(
    building_sections_df: pd.DataFrame,
    dwellings_ser: pd.Series,
    *,
    section_codes: Mapping[Hashable, Sequence[str]] | None = None,
    min_dwelling_overlap: float | None = None,
) -> pd.DataFrame:
    """Get spatial units that are stable across the sections of several elections.

    Two sections of different elections are linked when the dwellings in both make up
    at least `min_dwelling_overlap` of the dwellings of either of them, and each unit is
    a connected component of the resulting graph, i.e., the lowest common geography of
    the sections of the elections.

    Parameters
    ----------
    building_sections_df : pd.DataFrame
        Data frame with one row per building and one column per election, with the code
        of the section where the building lies (in the sections in force at the time of
        the election), e.g., from `get_building_sections_df`.
    dwellings_ser : pd.Series
        Number of dwellings of each building, with the same index as
        `building_sections_df`.
    section_codes : mapping, optional
        Mapping of an election (a column of `building_sections_df`) to the codes of its
        sections, e.g., those with results. Codes that are only in the election or only
        in `building_sections_df` are taken as sections split or merged within their
        district after the sections of `building_sections_df` came into force, so all
        the sections of the district are put in the same unit. If no value is provided,
        the codes of `building_sections_df` are assumed to be those of the elections.
    min_dwelling_overlap : numeric, optional
        Minimum share of the dwellings of a section that must lie in a section of
        another election for both to be in the same unit. If no value is provided, the
        value set in `settings.MIN_DWELLING_OVERLAP` is used.

    Returns
    -------
    units_df : pd.DataFrame
        Data frame indexed by election (`election_id`) and section code (`cusec`), with
        the identifier of the unit of each section (`unit_id`, an integer) with
        dwellings or in `section_codes`.
    """
    if min_dwelling_overlap is None:
        min_dwelling_overlap = settings.MIN_DWELLING_OVERLAP

    # each section is a node identified by its election and its code
    graph = nx.Graph()
    section_dwellings_dict = {
        election_id: dwellings_ser.groupby(building_sections_df[election_id]).sum()
        for election_id in building_sections_df.columns
    }
    for election_id, section_dwellings_ser in section_dwellings_dict.items():
        graph.add_nodes_from(
            (election_id, cusec) for cusec in section_dwellings_ser.index
        )

    # link the sections of each pair of elections that share enough dwellings
    for election_i, election_j in itertools.combinations(
        building_sections_df.columns, 2
    ):
        overlap_ser = dwellings_ser.groupby(
            [building_sections_df[election_i], building_sections_df[election_j]]
        ).sum()
        cusec_i_idx = overlap_ser.index.get_level_values(0)
        cusec_j_idx = overlap_ser.index.get_level_values(1)
        overlap_share_arr = np.maximum(
            overlap_ser.to_numpy()
            / section_dwellings_dict[election_i].loc[cusec_i_idx].to_numpy(),
            overlap_ser.to_numpy()
            / section_dwellings_dict[election_j].loc[cusec_j_idx].to_numpy(),
        )
        link_arr = overlap_share_arr >= min_dwelling_overlap
        graph.add_edges_from(
            zip(
                [(election_i, cusec) for cusec in cusec_i_idx[link_arr]],
                [(election_j, cusec) for cusec in cusec_j_idx[link_arr]],
            )
        )

    # link all the sections of a district (the first seven digits of the code) where
    # the codes of the election do not match those of the buildings
    if section_codes is not None:
        for election_id, election_codes in section_codes.items():
            building_codes = set(section_dwellings_dict[election_id].index)
            election_codes = set(election_codes)
            for district_code in {
                cusec[:7] for cusec in building_codes ^ election_codes
            }:
                nx.add_path(
                    graph,
                    [
                        (election_id, cusec)
                        for cusec in sorted(building_codes | election_codes)
                        if cusec.startswith(district_code)
                    ],
                )

    # units are numbered in the order of their first section (by election and code)
    return (
        pd.DataFrame(
            [
                (election_id, cusec, unit_id)
                for unit_id, component in enumerate(
                    sorted(
                        sorted(component)
                        for component in nx.connected_components(graph)
                    )
                )
                for election_id, cusec in component
            ],
            columns=["election_id", "cusec", "unit_id"],
        )
        .set_index(["election_id", "cusec"])
        .sort_index()
    )
