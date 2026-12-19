"""Morphometric characters of the buildings."""

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from scipy import ndimage
from scipy.spatial import cKDTree

from catalan_sprawl_vote import settings


def get_building_context_df(
    buildings_gdf: gpd.GeoDataFrame,
    street_nodes_gdf: gpd.GeoDataFrame,
    *,
    radius: float | None = None,
    resolution: float | None = None,
) -> pd.DataFrame:
    """Get the contextual morphometric characters of each building.

    The characters describe the neighbourhood of each building, i.e., the dwellings and
    the street nodes within `radius` of it. They are computed on a grid: the dwellings
    and nodes are counted in each cell, and the neighbourhood of a building is made of
    the cells whose centre is within `radius` of the centre of its own cell, so that
    distances are approximated to the size of the cells.

    Parameters
    ----------
    buildings_gdf : gpd.GeoDataFrame
        Geo-data frame of buildings (points, in a projected CRS in meters) with their
        number of dwellings (`n_dwellings`), e.g., from `catastro.get_buildings_gdf`.
    street_nodes_gdf : gpd.GeoDataFrame
        Geo-data frame of the dead ends and intersections of the street network (points)
        with their degree (`degree`), e.g., from `osm.get_street_nodes_gdf`. It is
        reprojected to the CRS of `buildings_gdf` if needed.
    radius : numeric, optional
        Radius (in meters) of the neighbourhood of each building. If no value is
        provided, the value set in `settings.MORPHOMETRIC_RADIUS` is used.
    resolution : numeric, optional
        Size (in meters) of the cells of the grid. If no value is provided, the value
        set in `settings.MORPHOMETRIC_RESOLUTION` is used.

    Returns
    -------
    building_context_df : pd.DataFrame
        Data frame with the same index as `buildings_gdf` and the following columns:

        - `dwelling_density`: dwellings per hectare.
        - `intersection_density`: intersections (nodes of degree three or more) per
          square kilometer.
        - `dead_end_share`: share of the street nodes that are dead ends, i.e., of
          degree one (missing if there are no nodes).
        - `four_way_share`: share of the intersections that join four or more street
          segments (missing if there are no intersections).
    """
    if radius is None:
        radius = settings.MORPHOMETRIC_RADIUS
    if resolution is None:
        resolution = settings.MORPHOMETRIC_RESOLUTION

    # the grid covers the neighbourhoods of all the buildings, so that the street nodes
    # outside of it are beyond `radius` of every building
    building_xy_arr = shapely.get_coordinates(buildings_gdf.geometry.to_numpy())
    origin_arr = building_xy_arr.min(axis=0) - radius
    n_cols, n_rows = np.ceil(
        (building_xy_arr.max(axis=0) + radius - origin_arr) / resolution
    ).astype(int)
    # disk of the cells whose centre is within `radius` of the centre of the middle cell
    offset_arr = (
        np.arange(-(radius // resolution), radius // resolution + 1) * resolution
    )
    kernel_arr = (
        offset_arr[:, np.newaxis] ** 2 + offset_arr[np.newaxis, :] ** 2 <= radius**2
    ).astype(np.float32)
    # ACHTUNG: the area of the neighbourhoods includes that of the cells over the sea or
    # beyond the borders of Catalonia, which lowers the densities on the coast and the
    # borders
    kernel_area = kernel_arr.sum() * resolution**2

    def _cell_indices(xy_arr):
        col_arr, row_arr = ((xy_arr - origin_arr) // resolution).astype(int).T
        return row_arr, col_arr

    building_row_arr, building_col_arr = _cell_indices(building_xy_arr)

    def _neighbourhood_sum(xy_arr, weight_arr):
        # count (or sum the weights of) the points in each cell and then in the
        # neighbourhood of each cell, which is read at the cell of each building
        row_arr, col_arr = _cell_indices(xy_arr)
        in_grid_arr = (
            (row_arr >= 0) & (row_arr < n_rows) & (col_arr >= 0) & (col_arr < n_cols)
        )
        count_arr = np.zeros((n_rows, n_cols), dtype=np.float32)
        np.add.at(
            count_arr,
            (row_arr[in_grid_arr], col_arr[in_grid_arr]),
            weight_arr[in_grid_arr],
        )
        return ndimage.convolve(count_arr, kernel_arr, mode="constant")[
            building_row_arr, building_col_arr
        ].astype(float)

    dwelling_arr = _neighbourhood_sum(
        building_xy_arr, buildings_gdf["n_dwellings"].to_numpy(dtype=np.float32)
    )
    node_xy_arr = shapely.get_coordinates(
        street_nodes_gdf.geometry.to_crs(buildings_gdf.crs).to_numpy()
    )
    degree_arr = street_nodes_gdf["degree"].to_numpy()
    dead_end_arr, three_way_arr, four_way_arr = (
        _neighbourhood_sum(
            node_xy_arr[mask_arr], np.ones(mask_arr.sum(), dtype=np.float32)
        )
        for mask_arr in [degree_arr == 1, degree_arr == 3, degree_arr >= 4]
    )
    intersection_arr = three_way_arr + four_way_arr
    node_arr = dead_end_arr + intersection_arr
    return pd.DataFrame(
        {
            "dwelling_density": dwelling_arr / kernel_area * 1e4,
            "intersection_density": intersection_arr / kernel_area * 1e6,
            # shares are missing where the denominator is zero
            "dead_end_share": np.divide(
                dead_end_arr,
                node_arr,
                out=np.full(len(node_arr), np.nan),
                where=node_arr > 0,
            ),
            "four_way_share": np.divide(
                four_way_arr,
                intersection_arr,
                out=np.full(len(intersection_arr), np.nan),
                where=intersection_arr > 0,
            ),
        },
        index=buildings_gdf.index,
    )


def get_building_pois_df(
    buildings_gdf: gpd.GeoDataFrame,
    pois_gdf: gpd.GeoDataFrame,
    *,
    radius: float | None = None,
    resolution: float | None = None,
) -> pd.DataFrame:
    """Count nearby everyday-use POIs and compute mix summaries for each building.

    Building locations are snapped to the centres of a square grid of side `resolution`
    and queried against exact POI coordinates within Euclidean distance `radius` via a
    KD-tree.

    Parameters
    ----------
    buildings_gdf : gpd.GeoDataFrame
        Geo-data frame of building representative points in a projected CRS (in meters).
    pois_gdf : gpd.GeoDataFrame
        Geo-data frame of classified POIs with columns `category` and `is_rail`, e.g.,
        from `osm.get_pois_gdf`. Reprojected to the CRS of `buildings_gdf` if needed.
    radius : numeric, optional
        Search radius in meters. Defaults to `settings.MORPHOMETRIC_RADIUS`.
    resolution : numeric, optional
        Grid snapping step in meters for building locations. Defaults to
        `settings.MORPHOMETRIC_RESOLUTION`.

    Returns
    -------
    building_pois_df : pd.DataFrame
        Data frame indexed as `buildings_gdf` with counts for each category in
        `settings.OSM_POI_CATEGORIES`, `rail`, `poi_daily` (sum of
        `settings.OSM_DAILY_POI_CATEGORIES`), `n_services_6` (count of present pillar
        categories in `settings.OSM_SERVICE_PILLAR_CATEGORIES`), and `mix_entropy`
        (normalized Shannon entropy across `settings.OSM_NONRES_ENTROPY_CATEGORIES`,
        zero when no non-residential POI lies within `radius`).
    """
    if radius is None:
        radius = settings.MORPHOMETRIC_RADIUS
    if resolution is None:
        resolution = settings.MORPHOMETRIC_RESOLUTION

    building_xy_arr = shapely.get_coordinates(buildings_gdf.geometry.to_numpy())
    cell_arr = np.floor(building_xy_arr / resolution).astype(np.int64)
    unique_cells, inv_idx = np.unique(cell_arr, axis=0, return_inverse=True)
    query_xy_arr = (unique_cells + 0.5) * resolution

    if pois_gdf.crs != buildings_gdf.crs:
        pois_gdf = pois_gdf.to_crs(buildings_gdf.crs)
    poi_xy_arr = shapely.get_coordinates(pois_gdf.geometry.to_numpy())

    def _count(mask_arr: np.ndarray) -> np.ndarray:
        if not mask_arr.any():
            return np.zeros(len(buildings_gdf), dtype=np.int32)
        tree = cKDTree(poi_xy_arr[mask_arr])
        counts = tree.query_ball_point(
            query_xy_arr, r=radius, return_length=True, workers=-1
        )
        return np.asarray(counts, dtype=np.int32)[inv_idx]

    category_ser = pois_gdf["category"]
    data = {
        cat: _count(category_ser.eq(cat).to_numpy())
        for cat in settings.OSM_POI_CATEGORIES
    }
    data["rail"] = _count(pois_gdf["is_rail"].to_numpy(dtype=bool))
    result_df = pd.DataFrame(data, index=buildings_gdf.index)
    result_df["poi_daily"] = result_df[settings.OSM_DAILY_POI_CATEGORIES].sum(axis=1)
    result_df["n_services_6"] = (
        result_df[settings.OSM_SERVICE_PILLAR_CATEGORIES].gt(0).sum(axis=1)
    )
    use_arr = result_df[settings.OSM_NONRES_ENTROPY_CATEGORIES].to_numpy(dtype=float)
    total_arr = use_arr.sum(axis=1, keepdims=True)
    with np.errstate(divide="ignore", invalid="ignore"):
        prob_arr = np.where(total_arr > 0, use_arr / total_arr, 0.0)
        entropy_arr = -np.sum(
            np.where(prob_arr > 0, prob_arr * np.log(prob_arr), 0.0), axis=1
        ) / np.log(len(settings.OSM_NONRES_ENTROPY_CATEGORIES))
    result_df["mix_entropy"] = np.where(total_arr[:, 0] > 0, entropy_arr, 0.0)
    return result_df
