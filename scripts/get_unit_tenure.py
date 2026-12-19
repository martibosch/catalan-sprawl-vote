"""Get main dwellings by tenure regime for the spatial units of a set."""

import argparse
import logging

import pandas as pd

from catalan_sprawl_vote import panel, settings


def main(
    election_id: str,
    section_year: str,
    units_filepath: str,
    building_sections_filepath: str,
    buildings_filepath: str,
    section_tenure_filepath: str,
    dst_filepath: str,
) -> None:
    """Aggregate 2021 census section tenure counts to harmonized spatial units.

    Parameters
    ----------
    election_id : str
        Identifier of the first election of the set.
    section_year : str
        Year of the sections in force at ``election_id``.
    units_filepath : str
        Path to the CSV file with the unit of each section of each election.
    building_sections_filepath : str
        Path to the Parquet file with the section of each building in each year.
    buildings_filepath : str
        Path to the GeoParquet file of buildings.
    section_tenure_filepath : str
        Path to the CSV file of main dwellings by tenure regime and section.
    dst_filepath : str
        Path of the output CSV file, with one row per unit.
    """
    units_df = pd.read_csv(units_filepath, dtype={"cusec": str}).set_index(
        ["election_id", "cusec"]
    )
    census_year = str(settings.ARRIVALS_YEAR)
    building_sections_df = pd.read_parquet(
        building_sections_filepath, columns=list({census_year, section_year})
    )
    unit_tenure_df = panel.get_unit_counts_df(
        pd.read_csv(section_tenure_filepath, dtype={"cusec": str}, index_col="cusec"),
        building_sections_df[census_year],
        building_sections_df[section_year].map(units_df.loc[election_id, "unit_id"]),
        pd.read_parquet(buildings_filepath, columns=["n_dwellings"])["n_dwellings"],
    )
    known_ser = unit_tenure_df[["owned", "rented", "other"]].sum(
        axis="columns", min_count=1
    )
    unit_tenure_df["known"] = known_ser
    unit_tenure_df["owner_share"] = unit_tenure_df["owned"] / known_ser * 100
    unit_tenure_df["rental_share"] = unit_tenure_df["rented"] / known_ser * 100
    unit_tenure_df.to_csv(dst_filepath)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("election_id")
    parser.add_argument("--section-year", required=True)
    parser.add_argument("--units-filepath", required=True)
    parser.add_argument("--building-sections-filepath", required=True)
    parser.add_argument("--buildings-filepath", required=True)
    parser.add_argument("--section-tenure-filepath", required=True)
    parser.add_argument("--dst-filepath", required=True)
    main(**vars(parser.parse_args()))
