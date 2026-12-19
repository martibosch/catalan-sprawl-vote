"""Merge the buildings of several municipalities into a single file."""

import argparse
import logging

import geopandas as gpd
import pandas as pd


def main(src_filepaths: list[str], dst_filepath: str) -> None:
    """Concatenate the buildings of each municipality into a single GeoParquet file.

    Parameters
    ----------
    src_filepaths : list of str
        Paths to the GeoParquet files of buildings of each municipality.
    dst_filepath : str
        Path of the output GeoParquet file.
    """
    # ACHTUNG: cadastral references are only unique within a municipality (e.g.,
    # "000200500CF45A" identifies two different buildings in 43173 and 43185), so the
    # buildings are indexed by municipality and reference, and a repeated pair means
    # that a municipality has been included twice
    pd.concat(
        [
            gpd.read_parquet(src_filepath).set_index("catastro_mun_code", append=True)
            for src_filepath in src_filepaths
        ],
        verify_integrity=True,
    ).reorder_levels(["catastro_mun_code", "ref"]).to_parquet(dst_filepath)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("src_filepaths", nargs="+")
    parser.add_argument("--dst-filepath", required=True)
    main(**vars(parser.parse_args()))
