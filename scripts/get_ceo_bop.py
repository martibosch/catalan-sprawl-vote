"""Get the respondents of the CEO political opinion barometer (BOP)."""

import argparse
import logging

from catalan_sprawl_vote import ceo


def main(dst_filepath: str) -> None:
    """Get the respondents of the BOP and dump them to a CSV file.

    Parameters
    ----------
    dst_filepath : str
        Path of the output CSV file, with one row per respondent.
    """
    ceo.get_bop_df().to_csv(dst_filepath, index=False)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dst-filepath", required=True)
    main(**vars(parser.parse_args()))
