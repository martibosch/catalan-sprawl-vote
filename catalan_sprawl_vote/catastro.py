"""Buildings from the Spanish cadastre (Dirección General del Catastro)."""

import tempfile
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from os import path

import geopandas as gpd
import numpy as np
import pandas as pd
import pooch
import pyogrio

from catalan_sprawl_vote import settings, utils

ATOM_NAMESPACES = {"atom": "http://www.w3.org/2005/Atom"}


def get_municipalities_df(
    *,
    province_codes: Sequence[str] | None = None,
    pooch_kwargs: utils.KwargsType = None,
) -> pd.DataFrame:
    """Get the municipalities of the Catastro INSPIRE download service.

    Parameters
    ----------
    province_codes : list-like of str, optional
        Two-digit codes of the provinces. If no value is provided, the value set in
        `settings.PROVINCE_CODES` is used.
    pooch_kwargs : dict, optional
        Keyword arguments passed to `pooch.retrieve` to download the ATOM feeds, e.g.,
        `path` to set the cache directory. The file names are always derived from the
        dataset and the province code.

    Returns
    -------
    municipalities_df : pd.DataFrame
        Data frame indexed by the cadastral municipality code (`catastro_mun_code`,
        five digits, which do not always match the INE code), with the municipality
        name and the URL of the zip file of each dataset (`buildings_url` and
        `parcels_url`).
    """
    if province_codes is None:
        province_codes = settings.PROVINCE_CODES
    _pooch_kwargs = settings.POOCH_KWARGS.copy()
    if pooch_kwargs is not None:
        _pooch_kwargs.update(pooch_kwargs)

    url_dicts = []
    for dataset, url_template in settings.CATASTRO_ATOM_URL_TEMPLATES.items():
        for province_code in province_codes:
            _pooch_kwargs["fname"] = f"catastro-{dataset}-{province_code}.xml"
            # ACHTUNG: the feeds are updated twice a year, so the cached file is not
            # checked against a hash (delete it to download it again)
            feed_filepath = pooch.retrieve(
                url_template.format(province_code=province_code),
                known_hash=None,
                **_pooch_kwargs,
            )
            # each entry of the feed links the zip file of a municipality, with an url
            # that ends with ".../{code}-{name}/A.ES.SDGC.{BU|CP}.{code}.zip"
            for link in ET.parse(feed_filepath).iterfind(
                "atom:entry/atom:link[@rel='enclosure']", ATOM_NAMESPACES
            ):
                url = link.get("href")
                mun_code, mun_name = url.split("/")[-2].split("-", maxsplit=1)
                url_dicts.append(
                    {
                        "catastro_mun_code": mun_code,
                        "mun_name": mun_name,
                        "dataset": f"{dataset}_url",
                        "url": url,
                    }
                )
    return (
        pd.DataFrame(url_dicts)
        .pivot(index=["catastro_mun_code", "mun_name"], columns="dataset", values="url")
        .reset_index(level="mun_name")
        .rename_axis(columns=None)
    )


def get_buildings_gdf(
    buildings_url: str,
    parcels_url: str,
    *,
    shared_wall_tolerance: float | None = None,
    pooch_kwargs: utils.KwargsType = None,
) -> gpd.GeoDataFrame:
    """Get the buildings with dwellings of a municipality and their main attributes.

    Unless a `path` is provided in `pooch_kwargs`, the zip files are downloaded to a
    temporary directory that is removed once they have been read, so that only the
    aggregated attributes are kept.

    Parameters
    ----------
    buildings_url, parcels_url : str
        URLs of the zip files of the buildings and the cadastral parcels of the
        municipality, e.g., from `get_municipalities_df`.
    shared_wall_tolerance : numeric, optional
        Maximum distance (in meters) between the footprints of two buildings for their
        walls to be considered shared. Must be positive. If no value is provided, the
        value set in `settings.SHARED_WALL_TOLERANCE` is used.
    pooch_kwargs : dict, optional
        Keyword arguments passed to `pooch.retrieve`, e.g., `path` to set a directory
        where the zip files are cached (and kept). The file names are always those of
        the URLs.

    Returns
    -------
    buildings_gdf : gpd.GeoDataFrame
        Geo-data frame indexed by cadastral reference (`ref`, which is shared by the
        building and its parcel), with one point per building with at least one
        dwelling (the representative point of its footprint) and the following columns:

        - `use`: current use, e.g., "1_residential".
        - `condition`: condition of construction, e.g., "functional" or "ruin".
        - `year`: year of construction (missing if unknown).
        - `n_dwellings`, `n_units`: number of dwellings and of building units.
        - `floor_area`: gross floor area, in m2.
        - `footprint_area`: footprint area, in m2.
        - `max_floors`: maximum number of floors above ground of the building parts.
        - `shared_wall_ratio`: share of the footprint perimeter that is shared with
          other buildings.
        - `n_pools`: number of open-air pools in the parcel.
        - `parcel_area`: area of the parcel, in m2.
    """
    if shared_wall_tolerance is None:
        shared_wall_tolerance = settings.SHARED_WALL_TOLERANCE
    if shared_wall_tolerance <= 0:
        # otherwise the buffer of the boundaries is empty and no wall is ever shared
        raise ValueError(
            f"`shared_wall_tolerance` must be positive, got {shared_wall_tolerance}"
        )
    _pooch_kwargs = settings.POOCH_KWARGS.copy()
    if pooch_kwargs is not None:
        _pooch_kwargs.update(pooch_kwargs)

    with tempfile.TemporaryDirectory() as tmp_dir:
        # unless a cache directory is provided, the zip files are removed together with
        # the temporary directory when exiting this block
        _pooch_kwargs.setdefault("path", tmp_dir)
        zip_filepaths = []
        for url in [buildings_url, parcels_url]:
            _pooch_kwargs["fname"] = path.basename(url)
            zip_filepaths.append(pooch.retrieve(url, known_hash=None, **_pooch_kwargs))
        buildings_zip_filepath, parcels_zip_filepath = zip_filepaths

        def _read_layer(zip_filepath, layer, columns, **read_file_kwargs):
            # each zip file holds one GML file per layer, named after the zip file
            gml_filename = path.basename(zip_filepath).replace(".zip", f".{layer}.gml")
            gml_path = f"zip://{zip_filepath}!{gml_filename}"
            # ACHTUNG: GDAL does not find any layer in a GML file without features
            # (e.g., the other constructions of a municipality without pools)
            if len(pyogrio.list_layers(gml_path)) == 0:
                return pd.DataFrame(columns=columns)
            # ACHTUNG: GDAL infers the field types from the values, so dates are only
            # parsed as such when all of them are well formed; read them as strings
            # so that their type does not change across municipalities
            return gpd.read_file(
                gml_path, columns=columns, datetime_as_string=True, **read_file_kwargs
            )

        building_gdf = _read_layer(
            buildings_zip_filepath,
            "building",
            [
                "localId",
                "conditionOfConstruction",
                "beginning",
                "currentUse",
                "numberOfBuildingUnits",
                "numberOfDwellings",
                "value",
            ],
        ).set_index("localId")
        part_df = _read_layer(
            buildings_zip_filepath,
            "buildingpart",
            ["localId", "numberOfFloorsAboveGround"],
            ignore_geometry=True,
        )
        other_df = _read_layer(
            buildings_zip_filepath,
            "otherconstruction",
            ["localId", "constructionNature"],
            ignore_geometry=True,
        )
        parcel_df = _read_layer(
            parcels_zip_filepath,
            "cadastralparcel",
            ["localId", "areaValue"],
            ignore_geometry=True,
        )

    # shared walls are computed among all the buildings (a house attached to a shop is
    # still attached), considering pairs of distinct footprints within the tolerance,
    # since adjoining footprints do not always share their vertices exactly
    footprint_gser = building_gdf.geometry
    left_arr, right_arr = footprint_gser.sindex.query(
        footprint_gser, predicate="dwithin", distance=shared_wall_tolerance
    )
    distinct_arr = left_arr != right_arr
    left_arr, right_arr = left_arr[distinct_arr], right_arr[distinct_arr]
    boundary_gser = footprint_gser.boundary
    shared_length_arr = (
        boundary_gser.iloc[left_arr]
        .intersection(
            boundary_gser.iloc[right_arr].buffer(shared_wall_tolerance), align=False
        )
        .length.to_numpy()
    )
    # ACHTUNG: wall ends within the tolerance of several neighbors are counted more than
    # once, so the ratio may slightly exceed one
    shared_wall_ratio_arr = np.clip(
        np.bincount(left_arr, weights=shared_length_arr, minlength=len(footprint_gser))
        / boundary_gser.length.to_numpy(),
        0,
        1,
    )

    # building parts and other constructions are identified by the reference of their
    # building (i.e., of their parcel) followed by a suffix, e.g., "_part1" or "_PI.1"
    max_floors_ser = part_df.groupby(part_df["localId"].str.split("_").str[0])[
        "numberOfFloorsAboveGround"
    ].max()
    n_pools_ser = (
        other_df.loc[other_df["constructionNature"] == "openAirPool", "localId"]
        .str.split("_")
        .str[0]
        .value_counts()
    )
    # ACHTUNG: multi-part parcels are split into several features with the same
    # reference, whose areas add up to the area of the parcel
    parcel_area_ser = parcel_df.groupby("localId")["areaValue"].sum()

    buildings_gdf = gpd.GeoDataFrame(
        {
            "use": building_gdf["currentUse"],
            "condition": building_gdf["conditionOfConstruction"],
            # ACHTUNG: unknown years are recorded as "--01-01T00:00:00" and a few are
            # malformed (e.g., "150-01-01T00:00:00"), so only four-digit years are kept
            "year": pd.to_numeric(
                building_gdf["beginning"].str.extract(r"^(\d{4})-", expand=False)
            ).astype("Int64"),
            "n_dwellings": building_gdf["numberOfDwellings"],
            "n_units": building_gdf["numberOfBuildingUnits"],
            "floor_area": building_gdf["value"],
            "footprint_area": footprint_gser.area,
            "max_floors": max_floors_ser.reindex(building_gdf.index).astype("Int64"),
            "shared_wall_ratio": shared_wall_ratio_arr,
            "n_pools": n_pools_ser.reindex(building_gdf.index, fill_value=0),
            "parcel_area": parcel_area_ser.reindex(building_gdf.index).astype("Int64"),
        },
        geometry=footprint_gser.representative_point(),
        crs=building_gdf.crs,
    ).rename_axis("ref")
    return buildings_gdf[buildings_gdf["n_dwellings"] > 0]
