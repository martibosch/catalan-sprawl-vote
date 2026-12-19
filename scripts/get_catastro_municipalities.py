"""Get the municipalities of the Catastro INSPIRE download service."""

import argparse
import logging

from catalan_sprawl_vote import catastro


def main(raw_dir: str, dst_filepath: str) -> None:
    """Get the municipalities and the URLs of their zip files into a CSV file.

    Parameters
    ----------
    raw_dir : str
        Directory where the ATOM feeds are cached.
    dst_filepath : str
        Path of the output CSV file, with one row per municipality.
    """
    catastro.get_municipalities_df(pooch_kwargs={"path": raw_dir}).to_csv(dst_filepath)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", required=True)
    parser.add_argument("--dst-filepath", required=True)
    main(**vars(parser.parse_args()))
