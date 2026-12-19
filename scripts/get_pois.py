"""Get everyday-use points of interest and transit stops from OpenStreetMap."""

import argparse
import logging

from catalan_sprawl_vote import osm


def main(dst_filepath: str, *, cache_dir: str | None = None) -> None:
    """Download, classify and dump OpenStreetMap POIs for Catalonia.

    Parameters
    ----------
    dst_filepath : str
        Path of the output GeoParquet file with one point per classified POI.
    cache_dir : str, optional
        Directory holding (or caching) the Geofabrik PBF extract. When omitted, the
        extract is downloaded to a temporary directory and removed once read.
    """
    pooch_kwargs = {"path": cache_dir} if cache_dir is not None else None
    osm.get_pois_gdf(pooch_kwargs=pooch_kwargs).to_parquet(dst_filepath)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dst-filepath", required=True)
    parser.add_argument("--cache-dir", default=None)
    main(**vars(parser.parse_args()))
