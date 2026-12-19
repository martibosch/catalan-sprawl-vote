"""Tests for the CEO opinion surveys."""

import tempfile
import unittest
from os import path

import pandas as pd

from catalan_sprawl_vote import ceo, settings

TESTS_DATA_DIR = path.join(path.dirname(path.abspath(__file__)), "data")
BOP_FILENAME = path.basename(settings.CEO_BOP_URL)


class TestBOP(unittest.TestCase):
    """Tests for the respondents of the political opinion barometer."""

    def setUp(self):  # noqa: D102
        # the test data directory holds the cached download restricted to the columns
        # of the reader plus another one, and to four respondents of several waves, with
        # the bytes (Windows-1252) as served
        self.pooch_kwargs = {"path": TESTS_DATA_DIR}

    def test_bop_df(self):
        """Test the columns, types and harmonized labels."""
        bop_df = ceo.get_bop_df(pooch_kwargs=self.pooch_kwargs)
        self.assertEqual(set(bop_df.columns), set(settings.CEO_BOP_COLUMNS.values()))
        for column in ["weight", "age", "year", "month"]:
            with self.subTest(column=column):
                self.assertTrue(pd.api.types.is_numeric_dtype(bop_df[column]))
        # the weights use "," as the decimal separator, sometimes without the leading
        # zero, and the electorate is aged 18 or more
        self.assertTrue((bop_df["weight"] > 0).all())
        self.assertTrue((bop_df["weight"] != 1).any())
        self.assertTrue((bop_df["age"] >= 18).all())
        # labels are harmonized or missing
        for columns, labels in [
            (settings.CEO_VOTE_COLUMNS, settings.CEO_VOTE_LABELS),
            (["birthplace"], settings.CEO_BIRTHPLACE_LABELS),
            (["tenure"], settings.CEO_TENURE_LABELS),
        ]:
            for column in columns:
                with self.subTest(column=column):
                    self.assertTrue(
                        bop_df[column].dropna().isin(set(labels.values())).all()
                    )
                    self.assertTrue(bop_df[column].notna().any())

    def test_unknown_labels(self):
        """Test that an unknown label raises a `ValueError`."""
        with open(path.join(TESTS_DATA_DIR, BOP_FILENAME), "rb") as src:
            content = src.read()
        with tempfile.TemporaryDirectory() as tmp_dir:
            with open(path.join(tmp_dir, BOP_FILENAME), "wb") as dst:
                dst.write(content.replace(b";PSC-PSOE;", b";Partit Nou;", 1))
            with self.assertRaisesRegex(ValueError, "Unknown labels of `"):
                ceo.get_bop_df(pooch_kwargs={"path": tmp_dir})
        # the label was in the fixture, so that the test is meaningful
        self.assertIn(b";PSC-PSOE;", content)
