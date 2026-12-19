"""Get spatial units that are stable across the census sections of several elections."""

import argparse
import logging

import pandas as pd

from catalan_sprawl_vote import sections


def main(
    election_ids: list[str],
    section_years: list[str],
    building_sections_filepath: str,
    buildings_filepath: str,
    section_elections_filepath: str,
    dst_filepath: str,
) -> None:
    """Get the unit of each section of each election and dump them to a CSV file.

    Parameters
    ----------
    election_ids : list of str
        Identifiers of the elections.
    section_years : list of str
        Year of the sections in force at each election, in the order of
        `election_ids`.
    building_sections_filepath : str
        Path to the Parquet file with the section of each building in each year.
    buildings_filepath : str
        Path to the GeoParquet file of buildings, with their number of dwellings.
    section_elections_filepath : str
        Path to the CSV file of election results by section.
    dst_filepath : str
        Path of the output CSV file, with one row per election and section.
    """
    section_elections_df = pd.read_csv(
        section_elections_filepath, usecols=["election_id", "cusec"], dtype=str
    )
    sections.get_units_df(
        pd.read_parquet(building_sections_filepath)[section_years].set_axis(
            election_ids, axis="columns"
        ),
        pd.read_parquet(buildings_filepath, columns=["n_dwellings"])["n_dwellings"],
        section_codes={
            election_id: section_elections_df.loc[
                section_elections_df["election_id"] == election_id, "cusec"
            ]
            for election_id in election_ids
        },
    ).to_csv(dst_filepath)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("election_ids", nargs="+")
    parser.add_argument("--section-years", nargs="+", required=True)
    parser.add_argument("--building-sections-filepath", required=True)
    parser.add_argument("--buildings-filepath", required=True)
    parser.add_argument("--section-elections-filepath", required=True)
    parser.add_argument("--dst-filepath", required=True)
    main(**vars(parser.parse_args()))
