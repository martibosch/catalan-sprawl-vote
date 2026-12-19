"""Get the buildings with dwellings of a municipality from the Catastro."""

import argparse
import logging

import pandas as pd

from catalan_sprawl_vote import catastro


def main(
    catastro_mun_code: str, municipalities_filepath: str, dst_filepath: str
) -> None:
    """Download, aggregate and remove the Catastro files of a municipality.

    Parameters
    ----------
    catastro_mun_code : str
        Cadastral code of the municipality (five digits).
    municipalities_filepath : str
        Path to the CSV file of municipalities, with the URLs of their zip files.
    dst_filepath : str
        Path of the output GeoParquet file, with one point per building.
    """
    # ACHTUNG: `dtype` does not apply to `index_col`, which would drop the zero padding
    # of the codes, so the index is set after reading
    municipality_ser = (
        pd.read_csv(municipalities_filepath, dtype=str)
        .set_index("catastro_mun_code")
        .loc[catastro_mun_code]
    )
    # the zip files are downloaded to a temporary directory that is removed once read
    catastro.get_buildings_gdf(
        municipality_ser["buildings_url"], municipality_ser["parcels_url"]
    ).assign(catastro_mun_code=catastro_mun_code).to_parquet(dst_filepath)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catastro_mun_code")
    parser.add_argument("--municipalities-filepath", required=True)
    parser.add_argument("--dst-filepath", required=True)
    main(**vars(parser.parse_args()))
