"""Get the intersections and dead ends of the street network from OpenStreetMap."""

import argparse
import logging

from catalan_sprawl_vote import osm


def main(dst_filepath: str) -> None:
    """Download, reduce and remove the extract of Catalonia.

    Parameters
    ----------
    dst_filepath : str
        Path of the output GeoParquet file, with one point per dead end or intersection
        of the street network and its degree.
    """
    # the extract is downloaded to a temporary directory that is removed once read
    osm.get_street_nodes_gdf().to_parquet(dst_filepath)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dst-filepath", required=True)
    main(**vars(parser.parse_args()))
