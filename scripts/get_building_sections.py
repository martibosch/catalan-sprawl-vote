"""Assign each building to the census section where it lies in several years."""

import argparse
import logging
from os import path

import geopandas as gpd

from catalan_sprawl_vote import sections


def main(
    sections_filepaths: list[str], buildings_filepath: str, dst_filepath: str
) -> None:
    """Assign each building to a section of each year and dump them to a Parquet file.

    Parameters
    ----------
    sections_filepaths : list of str
        Paths to the GeoParquet files of the sections of each year, named after the
        year (e.g., "2024.parquet").
    buildings_filepath : str
        Path to the GeoParquet file of buildings.
    dst_filepath : str
        Path of the output Parquet file, with one row per building and one column per
        year (named after the files of the sections).
    """
    sections.get_building_sections_df(
        gpd.read_parquet(buildings_filepath, columns=["geometry"]),
        {
            path.splitext(path.basename(sections_filepath))[0]: gpd.read_parquet(
                sections_filepath
            )
            for sections_filepath in sections_filepaths
        },
    ).to_parquet(dst_filepath)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sections_filepaths", nargs="+")
    parser.add_argument("--buildings-filepath", required=True)
    parser.add_argument("--dst-filepath", required=True)
    main(**vars(parser.parse_args()))
