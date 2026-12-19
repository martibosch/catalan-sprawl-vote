"""Get the moves into and out of the sub-city districts of large cities (INE)."""

import argparse
import logging

from catalan_sprawl_vote import ine


def main(dst_filepath: str) -> None:
    """Get the moves of the sub-city districts and dump them to a CSV file.

    Parameters
    ----------
    dst_filepath : str
        Path of the output CSV file, with one row per city, sub-city district,
        birthplace and year.
    """
    ine.get_scd_migrations_df().to_csv(dst_filepath)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dst-filepath", required=True)
    main(**vars(parser.parse_args()))
