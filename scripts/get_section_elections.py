"""Get the results of several elections by census section into a single table."""

import argparse
import logging

import pandas as pd

from catalan_sprawl_vote import elections


def main(
    election_ids: list[str],
    party_families_filepath: str,
    raw_dir: str,
    dst_filepath: str,
) -> None:
    """Get the section results of each election and dump them to a CSV file.

    Parameters
    ----------
    election_ids : list of str
        Identifiers of the elections in the Catalan open data portal.
    party_families_filepath : str
        Path to the CSV file that maps candidacies to harmonized parties.
    raw_dir : str
        Directory where the downloads are cached.
    dst_filepath : str
        Path of the output CSV file, with one row per election and section.
    """
    section_elections_df = pd.concat(
        {
            election_id: elections.get_section_df(
                election_id,
                party_families_filepath=party_families_filepath,
                pooch_kwargs={"path": raw_dir},
            )
            for election_id in election_ids
        },
        names=["election_id"],
    )
    section_elections_df.to_csv(dst_filepath)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("election_ids", nargs="+")
    parser.add_argument("--party-families-filepath", required=True)
    parser.add_argument("--raw-dir", required=True)
    parser.add_argument("--dst-filepath", required=True)
    main(**vars(parser.parse_args()))
