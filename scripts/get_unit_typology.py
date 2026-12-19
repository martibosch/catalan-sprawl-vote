"""Get the built form of the spatial units of a set of elections."""

import argparse
import logging

import pandas as pd

from catalan_sprawl_vote import typology


def main(
    election_id: str,
    section_year: str,
    units_filepath: str,
    building_sections_filepath: str,
    buildings_filepath: str,
    dst_filepath: str,
) -> None:
    """Get the built form of each unit at the first election and dump it to a CSV file.

    Parameters
    ----------
    election_id : str
        Identifier of the first election of the set, whose year freezes the typology.
    section_year : str
        Year of the sections in force at `election_id`.
    units_filepath : str
        Path to the CSV file with the unit of each section of each election.
    building_sections_filepath : str
        Path to the Parquet file with the section of each building in each year.
    buildings_filepath : str
        Path to the GeoParquet file of buildings.
    dst_filepath : str
        Path of the output CSV file, with one row per unit.
    """
    units_df = pd.read_csv(units_filepath, dtype={"cusec": str}).set_index(
        ["election_id", "cusec"]
    )
    typology.get_unit_typology_df(
        pd.read_parquet(
            buildings_filepath,
            columns=[
                "n_dwellings",
                "year",
                "shared_wall_ratio",
                "max_floors",
                "n_pools",
            ],
        ),
        # the unit of each building, through its section at the first election
        pd.read_parquet(building_sections_filepath, columns=[section_year])[
            section_year
        ].map(units_df.loc[election_id, "unit_id"]),
        int(election_id[1:5]),
    ).to_csv(dst_filepath)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("election_id")
    parser.add_argument("--section-year", required=True)
    parser.add_argument("--units-filepath", required=True)
    parser.add_argument("--building-sections-filepath", required=True)
    parser.add_argument("--buildings-filepath", required=True)
    parser.add_argument("--dst-filepath", required=True)
    main(**vars(parser.parse_args()))
