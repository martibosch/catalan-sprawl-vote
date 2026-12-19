"""Tests for the Catastro buildings."""

import unittest
from os import path

import numpy as np

from catalan_sprawl_vote import catastro

TESTS_DATA_DIR = path.join(path.dirname(path.abspath(__file__)), "data")


class TestMunicipalities(unittest.TestCase):
    """Tests for the municipalities of the Catastro download service."""

    def setUp(self):  # noqa: D102
        # the test data directory holds the cached ATOM feeds of the Barcelona province
        # restricted to three municipalities
        self.province_codes = ["08"]
        self.pooch_kwargs = {"path": TESTS_DATA_DIR}

    def test_municipalities_df(self):
        """Test the structure of the municipalities data frame."""
        municipalities_df = catastro.get_municipalities_df(
            province_codes=self.province_codes, pooch_kwargs=self.pooch_kwargs
        )
        # one row per municipality, with five-digit codes of the requested provinces
        self.assertTrue(municipalities_df.index.is_unique)
        self.assertTrue((municipalities_df.index.str.len() == 5).all())
        self.assertTrue(municipalities_df.index.str[:2].isin(self.province_codes).all())
        # every municipality has the zip file of each dataset, named after its code
        for url_col, dataset_code in [("buildings_url", "BU"), ("parcels_url", "CP")]:
            self.assertTrue(
                (
                    municipalities_df[url_col].str.split("/").str[-1]
                    == "A.ES.SDGC."
                    + dataset_code
                    + "."
                    + municipalities_df.index
                    + ".zip"
                ).all()
            )
        # ACHTUNG: cadastral codes do not always match the INE codes (e.g., Barcelona is
        # "08900" in the Catastro and "08019" in the INE)
        self.assertEqual(municipalities_df.loc["08900", "mun_name"], "BARCELONA")


class TestBuildings(unittest.TestCase):
    """Tests for the buildings of a municipality."""

    def setUp(self):  # noqa: D102
        # the test data directory holds the cached zip files of two municipalities, with
        # the parcels restricted to those with buildings: Sant Jaume de Frontanyà
        # ("08215"), as served, and Les Valls d'Aguilar ("25185"), restricted to eight
        # buildings whose dates are all well formed (so GDAL parses them as dates) and
        # without other constructions (so GDAL finds no layer in their GML file)
        municipalities_df = catastro.get_municipalities_df(
            province_codes=["08", "25"], pooch_kwargs={"path": TESTS_DATA_DIR}
        )
        self.url_pairs = [
            tuple(municipalities_df.loc[mun_code, ["buildings_url", "parcels_url"]])
            for mun_code in ["08215", "25185"]
        ]
        self.pooch_kwargs = {"path": TESTS_DATA_DIR}

    def test_buildings_gdf(self):
        """Test the structure and value ranges of the buildings."""
        for buildings_url, parcels_url in self.url_pairs:
            with self.subTest(buildings_url=buildings_url):
                buildings_gdf = catastro.get_buildings_gdf(
                    buildings_url, parcels_url, pooch_kwargs=self.pooch_kwargs
                )
                self._test_buildings_gdf(buildings_gdf)

    def _test_buildings_gdf(self, buildings_gdf):
        # one point per building, identified by its cadastral reference
        self.assertEqual(buildings_gdf.index.name, "ref")
        self.assertTrue(buildings_gdf.index.is_unique)
        self.assertTrue((buildings_gdf.index.str.len() == 14).all())
        self.assertTrue((buildings_gdf.geom_type == "Point").all())
        self.assertEqual(buildings_gdf.crs.to_epsg(), 25831)
        # only buildings with dwellings are kept
        self.assertTrue((buildings_gdf["n_dwellings"] > 0).all())
        # value ranges
        self.assertTrue((buildings_gdf["footprint_area"] > 0).all())
        self.assertTrue(buildings_gdf["shared_wall_ratio"].between(0, 1).all())
        self.assertTrue((buildings_gdf["n_pools"] >= 0).all())
        self.assertTrue((buildings_gdf["year"].dropna() >= 1000).all())
        self.assertTrue(buildings_gdf["year"].notna().any())
        self.assertTrue((buildings_gdf["max_floors"].dropna() >= 0).all())
        # parcels contain the footprint of their building
        self.assertTrue(
            (buildings_gdf["parcel_area"] >= buildings_gdf["footprint_area"] - 1).all()
        )

    def test_shared_wall_tolerance(self):
        """Test the shared wall tolerance argument."""
        buildings_url, parcels_url = self.url_pairs[0]
        # a larger tolerance can only increase the shared wall ratio
        shared_wall_ratio_ser = None
        for shared_wall_tolerance in [0.01, 0.1, 1]:
            buildings_gdf = catastro.get_buildings_gdf(
                buildings_url,
                parcels_url,
                shared_wall_tolerance=shared_wall_tolerance,
                pooch_kwargs=self.pooch_kwargs,
            )
            if shared_wall_ratio_ser is not None:
                self.assertTrue(
                    (
                        buildings_gdf["shared_wall_ratio"]
                        >= shared_wall_ratio_ser - np.finfo(float).eps
                    ).all()
                )
            shared_wall_ratio_ser = buildings_gdf["shared_wall_ratio"]
        # non-positive tolerances raise
        for shared_wall_tolerance in [0, -1]:
            with self.assertRaisesRegex(ValueError, "must be positive"):
                catastro.get_buildings_gdf(
                    buildings_url,
                    parcels_url,
                    shared_wall_tolerance=shared_wall_tolerance,
                    pooch_kwargs=self.pooch_kwargs,
                )
