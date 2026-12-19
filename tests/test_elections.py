"""Tests for the election results."""

import tempfile
import unittest
from os import path

import pandas as pd

from catalan_sprawl_vote import elections, settings

TESTS_DATA_DIR = path.join(path.dirname(path.abspath(__file__)), "data")


class TestSectionResults(unittest.TestCase):
    """Tests for the section results of an election."""

    def setUp(self):  # noqa: D102
        # the test data directory holds the cached downloads restricted to a few
        # sections: "A20241" from the Catalan open data portal (two municipalities,
        # with codes with (votes) and without (participation) the zero padding of the
        # province, as served by the portal) and "G20261" from mapaelectoral.es (the
        # same two municipalities plus three sections of each of the other provinces)
        self.election_ids = ["A20241", "G20261"]
        self.pooch_kwargs = {"path": TESTS_DATA_DIR}

    def test_section_df(self):
        """Test the structure and internal consistency of the section results."""
        for election_id in self.election_ids:
            with self.subTest(election_id=election_id):
                section_df = elections.get_section_df(
                    election_id, pooch_kwargs=self.pooch_kwargs
                )
                # one row per section, with ten-digit codes that match the municipality
                # codes
                self.assertTrue(section_df.index.is_unique)
                self.assertTrue((section_df.index.str.len() == 10).all())
                self.assertTrue(
                    (section_df.index.str[:5] == section_df["mun_code"]).all()
                )
                # the participation counts and all the harmonized parties are columns
                for col in list(settings.PARTICIPATION_COLUMNS.values()) + (
                    settings.PARTIES
                ):
                    self.assertIn(col, section_df.columns)
                # the party votes add up to the candidacy votes, which are bounded by
                # the valid votes, the voters and the electors
                pd.testing.assert_series_equal(
                    section_df[settings.PARTIES].sum(axis="columns"),
                    section_df["candidacies"],
                    check_names=False,
                )
                self.assertTrue(
                    (section_df["candidacies"] <= section_df["valid"]).all()
                )
                self.assertTrue((section_df["valid"] <= section_df["voters"]).all())
                self.assertTrue((section_df["voters"] <= section_df["electors"]).all())
                # the voters are the valid and null votes
                pd.testing.assert_series_equal(
                    section_df["valid"] + section_df["null"],
                    section_df["voters"],
                    check_names=False,
                )

    def test_party_families(self):
        """Test the party families argument."""
        for election_id in self.election_ids:
            with self.subTest(election_id=election_id):
                # equivalent spellings of the default party families file give
                # identical results
                pd.testing.assert_frame_equal(
                    elections.get_section_df(
                        election_id, pooch_kwargs=self.pooch_kwargs
                    ),
                    elections.get_section_df(
                        election_id,
                        party_families_filepath=settings.PARTY_FAMILIES_FILEPATH,
                        pooch_kwargs=self.pooch_kwargs,
                    ),
                )
        # an election without party families raises (before any download is attempted)
        with tempfile.TemporaryDirectory() as tmp_dir:
            with self.assertRaisesRegex(ValueError, "No party families found"):
                elections.get_section_df("M20231", pooch_kwargs={"path": tmp_dir})


class TestMunicipalities(unittest.TestCase):
    """Tests for the municipalities and their comarques."""

    def test_municipalities_df(self):
        """Test the codes and the dropping of the placeholder rows."""
        # the test data directory holds the cached download restricted to three
        # municipalities and the two placeholder rows ("99999x")
        municipalities_df = elections.get_municipalities_df(
            pooch_kwargs={"path": TESTS_DATA_DIR}
        )
        self.assertEqual(municipalities_df.index.name, "mun_code")
        self.assertEqual(list(municipalities_df.index), ["08019", "08215", "25185"])
        self.assertEqual(
            list(municipalities_df.columns),
            ["mun_name", "comarca_code", "comarca_name"],
        )
        self.assertEqual(municipalities_df.loc["08019", "comarca_name"], "Barcelonès")
