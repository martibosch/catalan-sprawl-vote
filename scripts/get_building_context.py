"""Get the contextual morphometric characters of each building."""

import argparse
import logging

import geopandas as gpd

from catalan_sprawl_vote import morphology


def main(
    buildings_filepath: str, street_nodes_filepath: str, dst_filepath: str
) -> None:
    """Characterize the neighbourhood of each building and dump it to a Parquet file.

    Parameters
    ----------
    buildings_filepath : str
        Path to the GeoParquet file of buildings.
    street_nodes_filepath : str
        Path to the GeoParquet file of the dead ends and intersections of the street
        network.
    dst_filepath : str
        Path of the output Parquet file, with one row per building (indexed as in
        `buildings_filepath`) and one column per character.
    """
    morphology.get_building_context_df(
        gpd.read_parquet(buildings_filepath, columns=["n_dwellings", "geometry"]),
        gpd.read_parquet(street_nodes_filepath),
    ).to_parquet(dst_filepath)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("buildings_filepath")
    parser.add_argument("--street-nodes-filepath", required=True)
    parser.add_argument("--dst-filepath", required=True)
    main(**vars(parser.parse_args()))
