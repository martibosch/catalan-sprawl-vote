"""Get the recent arrivals of the Spanish nationals of the spatial units of a set."""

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
    section_arrivals_filepath: str,
    municipality_arrivals_filepath: str,
    census_filepath: str,
    dst_filepath: str,
) -> None:
    """Get the recent arrivals of each unit and dump them to a CSV file.

    The arrivals (of the census of `settings.ARRIVALS_YEAR`) of the Spanish nationals of
    each section are estimated and split among the units by the dwellings of the
    buildings.

    Parameters
    ----------
    election_id : str
        Identifier of the first election of the set.
    section_year : str
        Year of the sections in force at `election_id`.
    units_filepath : str
        Path to the CSV file with the unit of each section of each election.
    building_sections_filepath : str
        Path to the Parquet file with the section of each building in each year.
    buildings_filepath : str
        Path to the GeoParquet file of buildings.
    section_arrivals_filepath : str
        Path to the CSV file of the residents by recent arrival, by section.
    municipality_arrivals_filepath : str
        Path to the CSV file of the residents by recent arrival, by municipality and
        nationality.
    census_filepath : str
        Path to the CSV file of the annual census by section.
    dst_filepath : str
        Path of the output CSV file, with one row per unit.
    """
    units_df = pd.read_csv(units_filepath, dtype={"cusec": str}).set_index(
        ["election_id", "cusec"]
    )
    arrivals_year = str(settings.ARRIVALS_YEAR)
    building_sections_df = pd.read_parquet(
        building_sections_filepath, columns=list({arrivals_year, section_year})
    )
    panel.get_unit_counts_df(
        panel.get_spanish_arrivals_df(
            pd.read_csv(
                section_arrivals_filepath, dtype={"cusec": str}, index_col="cusec"
            ),
            pd.read_csv(
                municipality_arrivals_filepath, dtype={"mun_code": str}
            ).set_index(["mun_code", "nationality"]),
            pd.read_csv(census_filepath, dtype={"cusec": str})
            .set_index(["year", "cusec"])
            .loc[settings.ARRIVALS_YEAR, "spanish"],
        ),
        building_sections_df[arrivals_year],
        # the unit of each building, through its section at the first election
        building_sections_df[section_year].map(units_df.loc[election_id, "unit_id"]),
        pd.read_parquet(buildings_filepath, columns=["n_dwellings"])["n_dwellings"],
    ).to_csv(dst_filepath)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("election_id")
    parser.add_argument("--section-year", required=True)
    parser.add_argument("--units-filepath", required=True)
    parser.add_argument("--building-sections-filepath", required=True)
    parser.add_argument("--buildings-filepath", required=True)
    parser.add_argument("--section-arrivals-filepath", required=True)
    parser.add_argument("--municipality-arrivals-filepath", required=True)
    parser.add_argument("--census-filepath", required=True)
    parser.add_argument("--dst-filepath", required=True)
    main(**vars(parser.parse_args()))
