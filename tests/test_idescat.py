"""Tests for the Idescat tables."""

import unittest
from os import path

from catalan_sprawl_vote import idescat, settings

TESTS_DATA_DIR = path.join(path.dirname(path.abspath(__file__)), "data")


class TestIdescat(unittest.TestCase):
    """Tests for the arrivals of the 2021 census."""

    def setUp(self):  # noqa: D102
        # the test data directory holds the tables of arrivals restricted to some
        # sections and municipalities of the province of Lleida and to the total of
        # Catalonia, as served
        self.pooch_kwargs = {"path": TESTS_DATA_DIR}
        self.filters = {
            "SEX": "TOTAL",
            "YARR": ",".join(
                [f"Y_{year}" for year in settings.ARRIVALS_RECENT_YEARS] + ["TOTAL"]
            ),
        }

    def test_table_ser(self):
        """Test the dimensions of a table."""
        for geo, geo_dimension in [("sec", "SEC"), ("mun", "MUN")]:
            for table in settings.IDESCAT_ARRIVALS_TABLES[geo].values():
                with self.subTest(geo=geo, table=table):
                    table_ser = idescat.get_table_ser(
                        table, geo, filters=self.filters, pooch_kwargs=self.pooch_kwargs
                    )
                    # the dimensions with a single category are dropped
                    self.assertIn(geo_dimension, table_ser.index.names)
                    self.assertIn("YARR", table_ser.index.names)
                    for dimension in ["YEAR", "SEX", "CONCEPT"]:
                        self.assertNotIn(dimension, table_ser.index.names)
                    self.assertEqual(
                        len(table_ser.index.get_level_values("YARR").unique()),
                        len(settings.ARRIVALS_RECENT_YEARS) + 1,
                    )
                    self.assertTrue((table_ser >= 0).all())

    def test_arrivals_df(self):
        """Test the structure of the arrivals and their consistency."""
        for geo, index_names, code_len in [
            ("sec", ["cusec"], 10),
            ("mun", ["mun_code", "nationality"], 5),
        ]:
            with self.subTest(geo=geo):
                arrivals_df = idescat.get_arrivals_df(
                    geo, pooch_kwargs=self.pooch_kwargs
                )
                self.assertEqual(list(arrivals_df.index.names), index_names)
                self.assertEqual(
                    set(arrivals_df.columns),
                    {"population", "dwelling_arrivals", "municipality_arrivals"},
                )
                # codes without the check digit, and without the total of Catalonia
                codes = arrivals_df.index.get_level_values(index_names[0])
                self.assertTrue((codes.str.len() == code_len).all())
                self.assertTrue(codes.str.startswith("25").all())
                # the recent arrivals are part of the residents
                for column in ["dwelling_arrivals", "municipality_arrivals"]:
                    self.assertTrue(
                        (arrivals_df[column] <= arrivals_df["population"]).all()
                    )
        self.assertEqual(
            set(
                idescat.get_arrivals_df(
                    "mun", pooch_kwargs=self.pooch_kwargs
                ).index.get_level_values("nationality")
            ),
            set(settings.IDESCAT_NATIONALITIES.values()),
        )

    def test_tenure_df(self):
        """Test the structure and consistency of the 2021 census tenure table."""
        tenure_df = idescat.get_tenure_df(pooch_kwargs=self.pooch_kwargs)
        self.assertEqual(list(tenure_df.index.names), ["cusec"])
        self.assertEqual(
            list(tenure_df.columns), list(settings.IDESCAT_TENURE_CATEGORIES.values())
        )
        codes = tenure_df.index.astype(str)
        self.assertTrue((codes.str.len() == 10).all())
        self.assertTrue(codes.str.startswith("25").all())
        self.assertTrue((tenure_df >= 0).all().all())
        self.assertTrue((tenure_df["owned"] <= tenure_df["total"]).all())
