"""Tests for the street network from OpenStreetMap."""

import unittest
from os import path

import geopandas as gpd
import pandas as pd

from catalan_sprawl_vote import osm, settings

TESTS_DATA_DIR = path.join(path.dirname(path.abspath(__file__)), "data")


class TestStreetNodes(unittest.TestCase):
    """Tests for the dead ends and intersections of the street network."""

    def setUp(self):  # noqa: D102
        # the test data directory holds the extract of Catalonia (named as the served
        # file so that it is not downloaded) restricted to the ways with a `highway` tag
        # around Sant Jaume de Frontanyà
        self.pooch_kwargs = {"path": TESTS_DATA_DIR}

    def test_street_nodes_gdf(self):
        """Test the structure of the nodes in each CRS."""
        for crs in [None, "epsg:3857"]:
            with self.subTest(crs=crs):
                street_nodes_gdf = osm.get_street_nodes_gdf(
                    crs=crs, pooch_kwargs=self.pooch_kwargs
                )
                # one point per node, in the requested CRS
                self.assertTrue((street_nodes_gdf.geom_type == "Point").all())
                self.assertFalse(street_nodes_gdf.geometry.duplicated().any())
                self.assertEqual(
                    street_nodes_gdf.crs, settings.CRS if crs is None else crs
                )
                # dead ends and intersections, but no inner nodes of a street
                degree_ser = street_nodes_gdf["degree"]
                self.assertTrue(degree_ser.eq(1).any())
                self.assertTrue(degree_ser.ge(3).any())
                self.assertFalse(degree_ser.lt(1).any() or degree_ser.eq(2).any())

    def test_highway_values(self):
        """Test that adding streets never lowers the degree of an intersection."""
        # nested sets of streets, from the main roads to all the ways of the default
        # streets plus tracks and paths
        highway_values_list = [
            ["primary", "secondary", "tertiary"],
            ["primary", "secondary", "tertiary", "unclassified", "residential"],
            settings.STREET_HIGHWAY_VALUES,
            settings.STREET_HIGHWAY_VALUES + ["track", "path"],
        ]
        degree_sers = [
            pd.Series(
                street_nodes_gdf["degree"].to_numpy(),
                index=street_nodes_gdf.geometry.to_wkb(),
            )
            for street_nodes_gdf in (
                osm.get_street_nodes_gdf(
                    highway_values=highway_values, pooch_kwargs=self.pooch_kwargs
                )
                for highway_values in highway_values_list
            )
        ]
        for i in range(len(highway_values_list) - 1):
            with self.subTest(highway_values=highway_values_list[i]):
                # every intersection of a subset of the streets is an intersection of a
                # superset, with at least the same degree
                intersection_ser = degree_sers[i][degree_sers[i] >= 3]
                self.assertTrue(
                    intersection_ser.index.isin(degree_sers[i + 1].index).all()
                )
                self.assertTrue(
                    (
                        degree_sers[i + 1].reindex(intersection_ser.index)
                        >= intersection_ser
                    ).all()
                )
            # the sets of streets are different
            self.assertGreater(len(degree_sers[i + 1]), 0)


class TestPois(unittest.TestCase):
    """Tests for everyday-use POI classification and extraction."""

    def test_classify_pois_df(self):
        """Test category mapping, exclusions (private pools/vacant), and rail flag."""
        rows = [
            {"shop": "bakery"},
            {"shop": "vacant"},
            {"amenity": "cafe"},
            {"amenity": "library"},
            {"amenity": "pharmacy"},
            {"leisure": "park"},
            {"leisure": "swimming_pool"},
            {"office": "company"},
            {"highway": "bus_stop"},
            {"railway": "station"},
            {"amenity": "bench"},
        ]
        raw_gdf = gpd.GeoDataFrame(
            rows,
            geometry=gpd.points_from_xy(range(len(rows)), range(len(rows))),
            crs=settings.CRS,
        )
        pois_gdf = osm.classify_pois_df(raw_gdf)
        self.assertEqual(
            list(pois_gdf["category"]),
            [
                "retail",
                "food_drink",
                "civic",
                "health",
                "parks_sport",
                "office_craft",
                "transit",
                "transit",
            ],
        )
        self.assertEqual(pois_gdf["is_rail"].sum(), 1)
        self.assertTrue(pois_gdf.iloc[-1]["is_rail"])

    def test_get_pois_gdf_schema(self):
        """Test reading the minimal test PBF yields a valid projected Point frame."""
        pois_gdf = osm.get_pois_gdf(pooch_kwargs={"path": TESTS_DATA_DIR})
        self.assertEqual(list(pois_gdf.columns), ["category", "is_rail", "geometry"])
        self.assertEqual(pois_gdf.crs, settings.CRS)
        self.assertTrue(pois_gdf["category"].isin(settings.OSM_POI_CATEGORIES).all())
        if not pois_gdf.empty:
            self.assertTrue((pois_gdf.geom_type == "Point").all())
