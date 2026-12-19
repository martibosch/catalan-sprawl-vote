"""Get the dasymetric map of the spatial units of a window with shares and turnover."""

import argparse
import logging

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

from catalan_sprawl_vote import utils


def _dasymetric_geometries(
    unit_geom_ser: gpd.GeoSeries,
    buildings_xy_arr: np.ndarray,
    building_units_arr: np.ndarray,
    *,
    grid_size: float = 40.0,
    buffer_radius: float = 115.0,
    simplify_tolerance: float = 10.0,
    full_coverage_threshold: float = 0.92,
) -> list:
    """Clip each unit's polygon to a smooth buffer around its residential buildings.

    To keep union times fast and avoid visual noise at regional zoom, building points
    are deduplicated onto a ``grid_size`` metre grid inside each unit, buffered by
    ``buffer_radius`` metres (``quad_segs=4``), dissolved and intersected with the
    exact unit polygon. Units already almost completely covered (e.g., dense city
    sections) retain their exact polygon so shared urban borders stay seamless.
    """
    valid_mask = ~pd.isna(building_units_arr)
    u_ids = building_units_arr[valid_mask].astype(np.int64)
    gx = (np.floor(buildings_xy_arr[valid_mask, 0] / grid_size) + 0.5) * grid_size
    gy = (np.floor(buildings_xy_arr[valid_mask, 1] / grid_size) + 0.5) * grid_size

    pts_df = pd.DataFrame({"unit_id": u_ids, "gx": gx, "gy": gy}).drop_duplicates()
    pts_df = pts_df.sort_values("unit_id", kind="mergesort")
    grouped_ids = pts_df["unit_id"].to_numpy()
    split_ids, split_starts = np.unique(grouped_ids, return_index=True)
    split_ends = np.append(split_starts[1:], len(grouped_ids))
    unit_slices = dict(zip(split_ids.tolist(), zip(split_starts, split_ends)))

    all_circles = shapely.buffer(
        shapely.points(pts_df["gx"].to_numpy(), pts_df["gy"].to_numpy()),
        buffer_radius,
        quad_segs=4,
    )

    clipped = []
    for unit_id, geom in unit_geom_ser.items():
        bounds = unit_slices.get(int(unit_id))
        if bounds is None:
            clipped.append(geom)
            continue
        start, end = bounds
        mask = shapely.unary_union(all_circles[start:end])
        inter = shapely.intersection(geom, mask)
        if inter.is_empty:
            clipped.append(geom)
        elif inter.area / geom.area >= full_coverage_threshold:
            clipped.append(geom)
        else:
            clipped.append(
                shapely.simplify(inter, simplify_tolerance, preserve_topology=True)
            )
    return clipped


def main(
    election_id: str,
    section_year: str,
    new_dwellings_year: int,
    units_filepath: str,
    sections_filepath: str,
    building_sections_filepath: str,
    buildings_filepath: str,
    unit_shares_filepath: str,
    municipalities_filepath: str,
    dst_filepath: str,
    unit_tenure_filepath: str | None = None,
    unit_clusters_filepath: str | None = None,
    outlines_dst_filepath: str | None = None,
    buffer_radius: float = 115.0,
) -> None:
    """Build dasymetric unit polygons (and optional full outlines) for vector tiles.

    Parameters
    ----------
    election_id : str
        Identifier of the first election of the window.
    section_year : str
        Year of the sections in force at ``election_id``.
    new_dwellings_year : int
        First year of construction of the dwellings counted as new.
    units_filepath : str
        Path to the CSV file with the unit of each section of each election.
    sections_filepath : str
        Path to the GeoParquet file of the sections of ``section_year``.
    building_sections_filepath : str
        Path to the Parquet file with the section of each building in each year.
    buildings_filepath : str
        Path to the GeoParquet file of buildings.
    unit_shares_filepath : str
        Path to the CSV file with the shares of each bloc and the turnover of each unit.
    municipalities_filepath : str
        Path to the CSV file of municipalities.
    dst_filepath : str
        Path of the output dasymetric vector file (in WGS84), one feature per unit.
    unit_tenure_filepath : str, optional
        Path to the CSV file with harmonized 2021 census tenure shares per unit.
    outlines_dst_filepath : str, optional
        Optional path of the output vector file with the full (unclipped) unit
        polygons (in WGS84), for faint reference borders and hover/swipe outlines.
    buffer_radius : float, default 115.0
        Radius (in metres) of the residential built-up buffer for dasymetric clipping.
    """
    section_units_ser = (
        pd.read_csv(units_filepath, dtype={"cusec": str})
        .set_index(["election_id", "cusec"])
        .loc[election_id, "unit_id"]
    )
    unit_shares_df = pd.read_csv(
        unit_shares_filepath, dtype={"mun_code": str}, index_col="unit_id"
    )
    # shift of each bloc (shares of the electorate `r` and of valid votes `v`), plus
    # shift relative to the elector-weighted mean of the same municipality (missing for
    # single-unit municipalities)
    mun_unit_counts = unit_shares_df.groupby("mun_code")["electors_t0"].transform(
        "size"
    )
    unit_shares_df["mun_units"] = mun_unit_counts.astype(int)
    w_ser = unit_shares_df["electors_t0"]
    mun_w_sum = w_ser.groupby(unit_shares_df["mun_code"]).transform("sum")
    for column in unit_shares_df.columns[unit_shares_df.columns.str.endswith("_r0")]:
        bloc = column.removesuffix("_r0")
        for share in ["r", "v"]:
            unit_shares_df[f"{bloc}_d{share}"] = (
                unit_shares_df[f"{bloc}_{share}1"] - unit_shares_df[f"{bloc}_{share}0"]
            )
        dr_ser = unit_shares_df[f"{bloc}_dr"]
        mun_dr = (
            (dr_ser * w_ser).groupby(unit_shares_df["mun_code"]).transform("sum")
            / mun_w_sum
        )
        unit_shares_df[f"{bloc}_dr_rel"] = (dr_ser - mun_dr).where(mun_unit_counts > 1)

    if unit_tenure_filepath is not None:
        unit_tenure_df = pd.read_csv(unit_tenure_filepath, index_col="unit_id")
        unit_shares_df["owner_share"] = unit_tenure_df["owner_share"].reindex(
            unit_shares_df.index
        )
    if unit_clusters_filepath is not None:
        unit_clusters_df = pd.read_csv(unit_clusters_filepath, index_col="unit_id")
        unit_shares_df["morph_cluster"] = unit_clusters_df["morph_cluster"].reindex(
            unit_shares_df.index
        )

    buildings_gdf = gpd.read_parquet(
        buildings_filepath,
        columns=["condition", "year", "n_dwellings", "n_pools", "geometry"],
    )
    non_ruin_mask = buildings_gdf["condition"] != "ruin"
    building_units_ser = pd.read_parquet(
        building_sections_filepath, columns=[section_year]
    )[section_year].map(section_units_ser)

    dwellings_ser = buildings_gdf["n_dwellings"]
    new_ser = buildings_gdf["year"] >= new_dwellings_year
    total_dw_by_unit = dwellings_ser.groupby(building_units_ser).sum()
    unit_shares_df["new_dwelling_share"] = (
        dwellings_ser[new_ser].groupby(building_units_ser[new_ser]).sum()
        / total_dw_by_unit
    ).reindex(unit_shares_df.index).fillna(0) * 100
    pool_dw_ser = dwellings_ser.where(buildings_gdf["n_pools"] > 0, 0)
    unit_shares_df["pool_share"] = (
        pool_dw_ser.groupby(building_units_ser).sum() / total_dw_by_unit
    ).reindex(unit_shares_df.index).fillna(0) * 100

    # official names put the article last (e.g., "Catllar, el"), so move it first
    mun_name_ser = (
        pd.read_csv(municipalities_filepath, dtype=str)
        .set_index("mun_code")["mun_name"]
        .str.replace(
            r"^(.+), (el|la|els|les|l')$",
            lambda match: match[2].capitalize()
            + ("" if match[2].endswith("'") else " ")
            + match[1],
            case=False,
            regex=True,
        )
    )
    sections_gdf = gpd.read_parquet(sections_filepath)
    full_unit_gdf = (
        sections_gdf[["geometry"]]
        .join(section_units_ser, how="inner")
        .dissolve(by="unit_id")
        .join(unit_shares_df, how="inner")
        .join(mun_name_ser, on="mun_code")
    )
    raw_area_km2 = full_unit_gdf.geometry.area.sum() / 1e6

    if outlines_dst_filepath is not None:
        outlines_gdf = (
            full_unit_gdf[["mun_name", "unit_type", "geometry"]]
            .to_crs("epsg:4326")
            .reset_index()
        )
        outlines_gdf.to_file(outlines_dst_filepath)
        utils.log(f"Wrote {len(outlines_gdf)} full unit outlines")

    active_buildings = buildings_gdf.loc[non_ruin_mask]
    active_units = building_units_ser.loc[non_ruin_mask].to_numpy()
    xy_arr = shapely.get_coordinates(active_buildings.geometry.to_numpy())
    dasym_geoms = _dasymetric_geometries(
        full_unit_gdf.geometry,
        xy_arr,
        active_units,
        buffer_radius=buffer_radius,
    )
    unit_gdf = full_unit_gdf.set_geometry(dasym_geoms, crs=full_unit_gdf.crs)
    dasym_area_km2 = unit_gdf.geometry.area.sum() / 1e6
    utils.log(
        f"Mapped {len(unit_gdf)} units of {section_units_ser.nunique()} "
        f"({len(unit_shares_df)} in the analysis); built-up area "
        f"{dasym_area_km2:.0f} / {raw_area_km2:.0f} km² "
        f"({dasym_area_km2 / raw_area_km2:.1%})"
    )

    unit_gdf = unit_gdf.to_crs("epsg:4326")
    # one decimal is enough for popups and halves the size of the vector tiles
    unit_gdf.round(
        {
            column: 1
            for column in unit_gdf.select_dtypes("float").columns
            if column != "migration_factor"
        }
        | {"migration_factor": 2}
    ).reset_index().to_file(dst_filepath)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("election_id")
    parser.add_argument("--section-year", required=True)
    parser.add_argument("--new-dwellings-year", type=int, required=True)
    parser.add_argument("--units-filepath", required=True)
    parser.add_argument("--sections-filepath", required=True)
    parser.add_argument("--building-sections-filepath", required=True)
    parser.add_argument("--buildings-filepath", required=True)
    parser.add_argument("--unit-shares-filepath", required=True)
    parser.add_argument("--unit-tenure-filepath", default=None)
    parser.add_argument("--unit-clusters-filepath", default=None)
    parser.add_argument("--municipalities-filepath", required=True)
    parser.add_argument("--dst-filepath", required=True)
    parser.add_argument("--outlines-dst-filepath", default=None)
    parser.add_argument("--buffer-radius", type=float, default=115.0)
    main(**vars(parser.parse_args()))
