"""Get the residents by recent arrival at their dwelling and municipality (Idescat)."""

import argparse
import logging

from catalan_sprawl_vote import idescat


def main(geo: str, dst_filepath: str) -> None:
    """Get the residents by recent arrival and dump them to a CSV file.

    Parameters
    ----------
    geo : {"sec", "mun"}
        Territorial level: census sections (all nationalities) or municipalities (by
        nationality).
    dst_filepath : str
        Path of the output CSV file, with one row per territorial unit (and
        nationality).
    """
    idescat.get_arrivals_df(geo).to_csv(dst_filepath)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("geo", choices=["sec", "mun"])
    parser.add_argument("--dst-filepath", required=True)
    main(**vars(parser.parse_args()))
