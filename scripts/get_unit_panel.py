"""Get the panel of election results and demography of a set of spatial units."""

import argparse
import logging

import pandas as pd

from catalan_sprawl_vote import panel


def main(
    election_ids: list[str],
    section_years: list[str],
    units_filepath: str,
    section_elections_filepath: str,
    census_filepath: str,
    income_filepath: str,
    dst_filepath: str,
) -> None:
    """Aggregate the sections of each election to units and dump them to a CSV file.

    Parameters
    ----------
    election_ids : list of str
        Identifiers of the elections.
    section_years : list of str
        Year of the sections in force at each election, in the order of
        `election_ids`.
    units_filepath : str
        Path to the CSV file with the unit of each section of each election.
    section_elections_filepath : str
        Path to the CSV file of election results by section.
    census_filepath : str
        Path to the CSV file of the annual census by section.
    income_filepath : str
        Path to the CSV file of the household income distribution atlas by section.
    dst_filepath : str
        Path of the output CSV file, with one row per election and unit.
    """
    panel.get_unit_panel_df(
        pd.read_csv(
            section_elections_filepath, dtype={"cusec": str, "mun_code": str}
        ).set_index(["election_id", "cusec"]),
        pd.read_csv(units_filepath, dtype={"cusec": str}).set_index(
            ["election_id", "cusec"]
        ),
        census_df=pd.read_csv(census_filepath, dtype={"cusec": str}).set_index(
            ["year", "cusec"]
        ),
        income_df=pd.read_csv(income_filepath, dtype={"cusec": str}).set_index(
            ["year", "cusec"]
        ),
        section_years={
            election_id: int(section_year)
            for election_id, section_year in zip(election_ids, section_years)
        },
    ).to_csv(dst_filepath)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("election_ids", nargs="+")
    parser.add_argument("--section-years", nargs="+", required=True)
    parser.add_argument("--units-filepath", required=True)
    parser.add_argument("--section-elections-filepath", required=True)
    parser.add_argument("--census-filepath", required=True)
    parser.add_argument("--income-filepath", required=True)
    parser.add_argument("--dst-filepath", required=True)
    main(**vars(parser.parse_args()))
