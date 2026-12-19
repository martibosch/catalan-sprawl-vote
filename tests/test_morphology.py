"""Tests for the morphometric characters of the buildings."""

import unittest
from os import path

import geopandas as gpd
import numpy as np
import pandas as pd

from catalan_sprawl_vote import catastro, morphology, osm, settings

TESTS_DATA_DIR = path.join(path.dirname(path.abspath(__file__)), "data")


class TestBuildingContext(unittest.TestCase):
    """Tests for the contextual characters of the buildings."""

    def setUp(self):  # noqa: D102
        # the buildings of Sant Jaume de Frontanyà and the street network around it,
        # from the cached Catastro zip files and OSM extract of the test data directory
        pooch_kwargs = {"path": TESTS_DATA_DIR}
        municipalities_df = catastro.get_municipalities_df(
            province_codes=["08"], pooch_kwargs=pooch_kwargs
        )
        self.buildings_gdf = catastro.get_buildings_gdf(
            *municipalities_df.loc["08215", ["buildings_url", "parcels_url"]],
            pooch_kwargs=pooch_kwargs,
        )
        self.street_nodes_gdf = osm.get_street_nodes_gdf(pooch_kwargs=pooch_kwargs)

    def test_building_context_df(self):
        """Test the structure and value ranges of the characters."""
        for radius, resolution in [(500, 50), (250, 25), (100, 50), (300, 40)]:
            with self.subTest(radius=radius, resolution=resolution):
                building_context_df = morphology.get_building_context_df(
                    self.buildings_gdf,
                    self.street_nodes_gdf,
                    radius=radius,
                    resolution=resolution,
                )
                pd.testing.assert_index_equal(
                    building_context_df.index, self.buildings_gdf.index
                )
                self.assertEqual(
                    list(building_context_df.columns),
                    [
                        "dwelling_density",
                        "intersection_density",
                        "dead_end_share",
                        "four_way_share",
                    ],
                )
                # every building counts at least its own dwellings
                self.assertTrue(building_context_df["dwelling_density"].gt(0).all())
                self.assertTrue(building_context_df["intersection_density"].ge(0).all())
                for share_col in ["dead_end_share", "four_way_share"]:
                    share_ser = building_context_df[share_col].dropna()
                    self.assertTrue(share_ser.between(0, 1).all())
                # shares are missing exactly where there are no intersections nor dead
                # ends (dead end share) or no intersections (four-way share)
                self.assertTrue(
                    building_context_df.loc[
                        building_context_df["four_way_share"].isna(),
                        "intersection_density",
                    ]
                    .eq(0)
                    .all()
                )

    def test_large_radius(self):
        """Test that every building sees all the dwellings within a large radius."""
        # the buildings lie within about 1.3 km of each other
        radius = 2000
        for resolution in [50, 100, 200]:
            with self.subTest(resolution=resolution):
                dwelling_density_ser = morphology.get_building_context_df(
                    self.buildings_gdf,
                    self.street_nodes_gdf,
                    radius=radius,
                    resolution=resolution,
                )["dwelling_density"]
                self.assertEqual(dwelling_density_ser.nunique(), 1)
                # the neighbourhood approximates a disk of the given radius
                self.assertTrue(
                    np.isclose(
                        dwelling_density_ser.iloc[0] * np.pi * radius**2 / 1e4,
                        self.buildings_gdf["n_dwellings"].sum(),
                        rtol=0.05,
                    )
                )

    def test_street_nodes_crs(self):
        """Test that the street nodes are reprojected to the CRS of the buildings."""
        pd.testing.assert_frame_equal(
            morphology.get_building_context_df(
                self.buildings_gdf, self.street_nodes_gdf.to_crs("epsg:4326")
            ),
            morphology.get_building_context_df(
                self.buildings_gdf, self.street_nodes_gdf
            ),
        )


class TestBuildingPois(unittest.TestCase):
    """Tests for nearby everyday-use POI counts and mix indices."""

    def setUp(self):  # noqa: D102
        self.buildings_gdf = gpd.GeoDataFrame(
            index=pd.Index(["b0", "b1"], name="ref"),
            geometry=gpd.points_from_xy([420000, 425000], [4580000, 4580000]),
            crs=settings.CRS,
        )
        self.pois_gdf = gpd.GeoDataFrame(
            {
                "category": ["retail", "food_drink", "civic", "transit"],
                "is_rail": [False, False, False, True],
            },
            geometry=gpd.points_from_xy(
                [420050, 420060, 420100, 420120],
                [4580020, 4580030, 4580040, 4580050],
            ),
            crs=settings.CRS,
        )

    def test_counts_and_entropy(self):
        """Building near POIs counts them and has positive entropy; far one is zero."""
        df = morphology.get_building_pois_df(
            self.buildings_gdf, self.pois_gdf, radius=500, resolution=50
        )
        pd.testing.assert_index_equal(df.index, self.buildings_gdf.index)
        self.assertEqual(df.loc["b0", "poi_daily"], 3)
        self.assertEqual(df.loc["b0", "transit"], 1)
        self.assertEqual(df.loc["b0", "rail"], 1)
        self.assertEqual(df.loc["b0", "n_services_6"], 4)
        self.assertAlmostEqual(
            df.loc["b0", "mix_entropy"],
            np.log(3) / np.log(len(settings.OSM_NONRES_ENTROPY_CATEGORIES)),
        )
        self.assertEqual(df.loc["b1", "poi_daily"], 0)
        self.assertEqual(df.loc["b1", "n_services_6"], 0)
        self.assertEqual(df.loc["b1", "mix_entropy"], 0.0)

    def test_pois_crs_reprojection(self):
        """POIs passed in another CRS give identical results."""
        pd.testing.assert_frame_equal(
            morphology.get_building_pois_df(
                self.buildings_gdf, self.pois_gdf.to_crs("epsg:4326")
            ),
            morphology.get_building_pois_df(self.buildings_gdf, self.pois_gdf),
        )
