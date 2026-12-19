"""Get a dataset made of several INEbase tables, by territorial unit and year."""

import argparse
import logging

from catalan_sprawl_vote import ine


def main(dataset: str, dst_filepath: str) -> None:
    """Get a dataset of INEbase tables and dump it to a CSV file.

    Parameters
    ----------
    dataset : str
        Name of the dataset, i.e., a key of `settings.INE_DATASETS`.
    dst_filepath : str
        Path of the output CSV file, with one row per year and territorial unit.
    """
    ine.get_dataset_df(dataset).to_csv(dst_filepath)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset")
    parser.add_argument("--dst-filepath", required=True)
    main(**vars(parser.parse_args()))
