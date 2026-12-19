"""Get nearby everyday-use POI counts and mix summaries for each building."""

import argparse
import logging

import geopandas as gpd

from catalan_sprawl_vote import morphology


def main(buildings_filepath: str, pois_filepath: str, dst_filepath: str) -> None:
    """Count POIs within walking distance of each building and dump to Parquet.

    Parameters
    ----------
    buildings_filepath : str
        Path to the GeoParquet file of buildings.
    pois_filepath : str
        Path to the GeoParquet file of classified POIs from `scripts/get_pois.py`.
    dst_filepath : str
        Path of the output Parquet file, indexed identically to `buildings_filepath`.
    """
    morphology.get_building_pois_df(
        gpd.read_parquet(buildings_filepath, columns=["geometry"]),
        gpd.read_parquet(pois_filepath),
    ).to_parquet(dst_filepath)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("buildings_filepath")
    parser.add_argument("--pois-filepath", required=True)
    parser.add_argument("--dst-filepath", required=True)
    main(**vars(parser.parse_args()))
