"""Get main dwellings by tenure regime and census section (Idescat, 2021 census)."""

import argparse
import logging

from catalan_sprawl_vote import idescat


def main(dst_filepath: str, cache_dir: str | None = None) -> None:
    """Get main dwellings by tenure regime and dump them to a CSV file.

    Parameters
    ----------
    dst_filepath : str
        Path of the output CSV file, with one row per census section.
    cache_dir : str, optional
        Optional directory where the raw JSON-stat file is cached.
    """
    pooch_kwargs = {"path": cache_dir} if cache_dir is not None else None
    idescat.get_tenure_df(pooch_kwargs=pooch_kwargs).to_csv(dst_filepath)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dst-filepath", required=True)
    parser.add_argument("--cache-dir", default=None)
    main(**vars(parser.parse_args()))
