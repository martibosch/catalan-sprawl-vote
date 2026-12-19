"""Get the municipalities of Catalonia and their comarques."""

import argparse
import logging

from catalan_sprawl_vote import elections


def main(raw_dir: str, dst_filepath: str) -> None:
    """Get the municipalities and their comarques and dump them to a CSV file.

    Parameters
    ----------
    raw_dir : str
        Directory where the downloaded file is cached.
    dst_filepath : str
        Path of the output CSV file, with one row per municipality.
    """
    elections.get_municipalities_df(pooch_kwargs={"path": raw_dir}).to_csv(dst_filepath)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", required=True)
    parser.add_argument("--dst-filepath", required=True)
    main(**vars(parser.parse_args()))
