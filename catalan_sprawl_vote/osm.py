"""Street network and points of interest from OpenStreetMap."""

import os
import re
import sys
import tempfile
from collections.abc import Sequence
from os import path

import geopandas as gpd
import numpy as np
import pandas as pd
import pooch
import pyogrio
import shapely

from catalan_sprawl_vote import settings, utils

_POI_EXTRA_POINT_ATTRS = (
    "amenity,shop,leisure,office,craft,railway,public_transport"
)


def get_street_nodes_gdf(
    *,
    pbf_url: str | None = None,
    highway_values: Sequence[str] | None = None,
    crs: str | None = None,
    pooch_kwargs: utils.KwargsType = None,
) -> gpd.GeoDataFrame:
    """Get the intersections and dead ends of the street network.

    The degree of a node is the number of street segments that meet at it, i.e., the
    degree of the node in the (primal) graph of the street network, split at every node
    shared by two or more streets. Only the nodes whose degree is not two are kept, i.e.,
    dead ends (one) and intersections (three or more). Unless a `path` is provided in
    `pooch_kwargs`, the extract is downloaded to a temporary directory that is removed
    once it has been read, so that only the nodes are kept.

    Parameters
    ----------
    pbf_url : str, optional
        URL of the OpenStreetMap extract (PBF file). If no value is provided, the value
        set in `settings.OSM_PBF_URL` is used.
    highway_values : list-like of str, optional
        Values of the `highway` tag of the ways that are streets. If no value is
        provided, the value set in `settings.STREET_HIGHWAY_VALUES` is used.
    crs : str, optional
        Projected CRS of the nodes. If no value is provided, the value set in
        `settings.CRS` is used.
    pooch_kwargs : dict, optional
        Keyword arguments passed to `pooch.retrieve`, e.g., `path` to set a directory
        where the extract is cached (and kept). The file name is always that of the URL.

    Returns
    -------
    street_nodes_gdf : gpd.GeoDataFrame
        Geo-data frame with one point per dead end or intersection and its degree
        (`degree`).
    """
    if pbf_url is None:
        pbf_url = settings.OSM_PBF_URL
    if highway_values is None:
        highway_values = settings.STREET_HIGHWAY_VALUES
    if crs is None:
        crs = settings.CRS
    _pooch_kwargs = settings.POOCH_KWARGS.copy()
    if pooch_kwargs is not None:
        _pooch_kwargs.update(pooch_kwargs)

    with tempfile.TemporaryDirectory() as tmp_dir:
        # unless a cache directory is provided, the extract is removed together with the
        # temporary directory when exiting this block
        _pooch_kwargs.setdefault("path", tmp_dir)
        _pooch_kwargs["fname"] = path.basename(pbf_url)
        pbf_filepath = pooch.retrieve(pbf_url, known_hash=None, **_pooch_kwargs)
        # the `lines` layer of GDAL's OSM driver holds the (non-closed or non-area) ways
        street_gser = gpd.read_file(
            pbf_filepath,
            layer="lines",
            columns=["highway"],
            where="highway IN ({})".format(
                ", ".join(f"'{highway}'" for highway in highway_values)
            ),
        ).geometry.to_crs(crs)

    # ACHTUNG: the ways of two streets that meet share an OSM node, i.e., the very same
    # coordinates, so that the nodes of the graph are found by matching the vertices of
    # the ways exactly. Streets that cross without sharing a node (e.g., bridges or
    # tunnels) do not meet, as in OSM
    coords_arr, way_arr = shapely.get_coordinates(
        street_gser.to_numpy(), return_index=True
    )
    # each way adds one segment to the degree of its end vertices and two (the segments
    # before and after) to that of its inner vertices
    end_arr = (
        np.r_[True, way_arr[1:] != way_arr[:-1]]
        | np.r_[way_arr[1:] != way_arr[:-1], True]
    )
    degree_ser = (
        pd.DataFrame(
            {
                "x": coords_arr[:, 0],
                "y": coords_arr[:, 1],
                "degree": np.where(end_arr, 1, 2),
            }
        )
        .groupby(["x", "y"])["degree"]
        .sum()
    )
    degree_ser = degree_ser[degree_ser != 2].reset_index()
    return gpd.GeoDataFrame(
        degree_ser[["degree"]],
        geometry=gpd.points_from_xy(degree_ser["x"], degree_ser["y"]),
        crs=crs,
    )


def _find_osmconf_ini() -> str:
    candidates = [
        os.environ.get("OSM_CONFIG_FILE"),
        path.join(os.environ["GDAL_DATA"], "osmconf.ini")
        if "GDAL_DATA" in os.environ
        else None,
        path.join(sys.prefix, "share", "gdal", "osmconf.ini"),
    ]
    for candidate in candidates:
        if candidate and path.isfile(candidate):
            return candidate
    raise FileNotFoundError("Could not locate GDAL's default osmconf.ini")


def classify_pois_df(raw_gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Assign mutually exclusive everyday-use categories to raw OSM POI features.

    Parameters
    ----------
    raw_gdf : gpd.GeoDataFrame
        Raw features read from the `points` or `multipolygons` layer of an OSM extract,
        containing a subset of `amenity`, `shop`, `leisure`, `office`, `craft`,
        `highway`, and `railway`.

    Returns
    -------
    pois_gdf : gpd.GeoDataFrame
        Filtered copy containing only classified features and columns `category`,
        `is_rail`, and `geometry`.
    """

    def _col(name: str) -> pd.Series:
        if name in raw_gdf.columns:
            return raw_gdf[name]
        return pd.Series(pd.NA, index=raw_gdf.index, dtype="object")

    shop = _col("shop")
    amenity = _col("amenity")
    leisure = _col("leisure")
    office = _col("office")
    craft = _col("craft")
    highway = _col("highway")
    railway = _col("railway")

    is_office = (office.notna() & office.ne("no")) | (craft.notna() & craft.ne("no"))
    is_park = leisure.isin(settings.OSM_POI_PARKS_SPORT_LEISURE)
    is_civic = amenity.isin(settings.OSM_POI_CIVIC_AMENITIES)
    is_health = amenity.isin(settings.OSM_POI_HEALTH_AMENITIES)
    is_food = amenity.isin(settings.OSM_POI_FOOD_DRINK_AMENITIES)
    is_retail = (
        shop.notna() & ~shop.isin(settings.OSM_POI_EXCLUDED_SHOPS)
    ) | amenity.isin(settings.OSM_POI_RETAIL_AMENITIES)
    is_rail = railway.isin(settings.OSM_POI_RAIL_VALUES)
    is_transit = highway.eq("bus_stop") | is_rail | amenity.eq("bus_station")

    category_ser = pd.Series(pd.NA, index=raw_gdf.index, dtype="string")
    for mask_ser, label in [
        (is_office, "office_craft"),
        (is_park, "parks_sport"),
        (is_civic, "civic"),
        (is_health, "health"),
        (is_food, "food_drink"),
        (is_retail, "retail"),
        (is_transit, "transit"),
    ]:
        category_ser = category_ser.mask(mask_ser.fillna(False), label)

    keep_ser = category_ser.notna()
    return gpd.GeoDataFrame(
        {
            "category": category_ser.loc[keep_ser].to_numpy(),
            "is_rail": is_rail.loc[keep_ser].fillna(False).to_numpy(dtype=bool),
        },
        geometry=raw_gdf.geometry.loc[keep_ser].to_numpy(),
        crs=raw_gdf.crs,
    )


def get_pois_gdf(
    *,
    pbf_url: str | None = None,
    crs: str | None = None,
    max_polygon_area: float | None = None,
    pooch_kwargs: utils.KwargsType = None,
) -> gpd.GeoDataFrame:
    """Get everyday-use points of interest and transit stops from OpenStreetMap.

    Reads both `points` and `multipolygons` (replacing polygons whose projected area is
    at most `max_polygon_area` with a representative interior point). Unless a `path`
    is provided in `pooch_kwargs`, the extract is downloaded to a temporary directory
    that is removed once read.

    Parameters
    ----------
    pbf_url : str, optional
        URL of the OpenStreetMap PBF extract. Defaults to `settings.OSM_PBF_URL`.
    crs : str, optional
        Projected CRS (in meters) of the returned points. Defaults to `settings.CRS`.
    max_polygon_area : float, optional
        Maximum multipolygon area in square meters to retain. Defaults to
        `settings.OSM_POI_MAX_POLYGON_AREA`.
    pooch_kwargs : dict, optional
        Keyword arguments passed to `pooch.retrieve`, e.g., `path` for caching.

    Returns
    -------
    pois_gdf : gpd.GeoDataFrame
        Geo-data frame with one point per classified POI and columns `category` and
        `is_rail`.
    """
    if pbf_url is None:
        pbf_url = settings.OSM_PBF_URL
    if crs is None:
        crs = settings.CRS
    if max_polygon_area is None:
        max_polygon_area = settings.OSM_POI_MAX_POLYGON_AREA
    _pooch_kwargs = settings.POOCH_KWARGS.copy()
    if pooch_kwargs is not None:
        _pooch_kwargs.update(pooch_kwargs)

    src_conf = _find_osmconf_ini()
    with open(src_conf, encoding="utf-8") as src:
        conf_text = src.read()
    conf_text = re.sub(
        r"(\[points\][\s\S]*?\nattributes=[^\n]+)",
        rf"\1,{_POI_EXTRA_POINT_ATTRS}",
        conf_text,
        count=1,
    )
    conf_text = re.sub(r"\nother_tags=yes", "\nother_tags=no", conf_text)

    with tempfile.TemporaryDirectory() as tmp_dir:
        conf_filepath = path.join(tmp_dir, "osmconf_pois.ini")
        with open(conf_filepath, "w", encoding="utf-8") as dst:
            dst.write(conf_text)
        _pooch_kwargs.setdefault("path", tmp_dir)
        _pooch_kwargs["fname"] = path.basename(pbf_url)
        pbf_filepath = pooch.retrieve(pbf_url, known_hash=None, **_pooch_kwargs)

        prev_conf = os.environ.get("OSM_CONFIG_FILE")
        os.environ["OSM_CONFIG_FILE"] = conf_filepath
        try:
            pts_raw = pyogrio.read_dataframe(
                pbf_filepath,
                layer="points",
                columns=[
                    "amenity",
                    "shop",
                    "leisure",
                    "office",
                    "craft",
                    "highway",
                    "railway",
                ],
                where=(
                    "amenity IS NOT NULL OR shop IS NOT NULL OR leisure IS NOT NULL "
                    "OR office IS NOT NULL OR craft IS NOT NULL "
                    "OR highway = 'bus_stop' OR railway IS NOT NULL"
                ),
            )
            polys_raw = pyogrio.read_dataframe(
                pbf_filepath,
                layer="multipolygons",
                columns=["amenity", "shop", "leisure", "office", "craft"],
                where=(
                    "amenity IS NOT NULL OR shop IS NOT NULL OR leisure IS NOT NULL "
                    "OR office IS NOT NULL OR craft IS NOT NULL"
                ),
            )
        finally:
            if prev_conf is None:
                os.environ.pop("OSM_CONFIG_FILE", None)
            else:
                os.environ["OSM_CONFIG_FILE"] = prev_conf

    pts_gdf = classify_pois_df(pts_raw).to_crs(crs)
    polys_gdf = classify_pois_df(polys_raw).to_crs(crs)
    if not polys_gdf.empty:
        polys_gdf = polys_gdf.loc[polys_gdf.geometry.area <= max_polygon_area].copy()
        polys_gdf["geometry"] = polys_gdf.geometry.representative_point()
    return gpd.GeoDataFrame(
        pd.concat([pts_gdf, polys_gdf], ignore_index=True), crs=crs
    )
