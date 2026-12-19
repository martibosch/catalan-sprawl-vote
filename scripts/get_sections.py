"""Get the census sections of a year."""

import argparse
import logging

from catalan_sprawl_vote import sections


def main(year: int, dst_filepath: str) -> None:
    """Get the census sections of a year and dump them to a GeoParquet file.

    Parameters
    ----------
    year : int
        Year of the sections, which are those in force on January 1.
    dst_filepath : str
        Path of the output GeoParquet file.
    """
    sections.get_sections_gdf(year).to_parquet(dst_filepath)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("year", type=int)
    parser.add_argument("--dst-filepath", required=True)
    main(**vars(parser.parse_args()))
