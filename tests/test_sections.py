"""Tests for the census sections and the spatial units."""

import unittest
from os import path

import pandas as pd

from catalan_sprawl_vote import catastro, sections, settings

TESTS_DATA_DIR = path.join(path.dirname(path.abspath(__file__)), "data")


class TestSections(unittest.TestCase):
    """Tests for the census sections of a year."""

    def setUp(self):  # noqa: D102
        # the test data directory holds the cached intermediate certificate and the zip
        # files of three years restricted to three sections (two in Catalonia and one in
        # Madrid), with the layout of each year: at the root (2015), in a folder whose
        # name is encoded in CP437 without flagging it (2025) and in a folder whose name
        # is encoded in UTF-8 (2026)
        self.years = [2015, 2025, 2026]
        self.pooch_kwargs = {"path": TESTS_DATA_DIR}

    def test_sections_gdf(self):
        """Test the structure of the sections geo-data frame."""
        for year in self.years:
            with self.subTest(year=year):
                sections_gdf = sections.get_sections_gdf(
                    year, pooch_kwargs=self.pooch_kwargs
                )
                # only the sections of the Catalan provinces, with unique ten-digit
                # codes that start with the municipality code
                self.assertGreater(len(sections_gdf), 0)
                self.assertEqual(sections_gdf.index.name, "cusec")
                self.assertTrue(sections_gdf.index.is_unique)
                self.assertTrue((sections_gdf.index.str.len() == 10).all())
                self.assertTrue(
                    sections_gdf.index.str[:2].isin(settings.PROVINCE_CODES).all()
                )
                self.assertTrue(
                    (sections_gdf["mun_code"] == sections_gdf.index.str[:5]).all()
                )
                self.assertTrue(
                    sections_gdf.geom_type.isin(["Polygon", "MultiPolygon"]).all()
                )
                self.assertEqual(sections_gdf.crs, settings.CRS)

    def test_province_codes(self):
        """Test that only the sections of the provinces are returned."""
        for year in self.years:
            for province_codes in [["08"], ["25"], ["08", "25"], ["28"]]:
                with self.subTest(year=year, province_codes=province_codes):
                    sections_gdf = sections.get_sections_gdf(
                        year,
                        province_codes=province_codes,
                        pooch_kwargs=self.pooch_kwargs,
                    )
                    self.assertEqual(
                        set(sections_gdf.index.str[:2]), set(province_codes)
                    )


class TestBuildingSections(unittest.TestCase):
    """Tests for the assignment of buildings to sections."""

    def setUp(self):  # noqa: D102
        municipalities_df = catastro.get_municipalities_df(
            province_codes=["08", "25"], pooch_kwargs={"path": TESTS_DATA_DIR}
        )
        self.buildings_gdf = pd.concat(
            [
                catastro.get_buildings_gdf(
                    municipalities_df.loc[catastro_mun_code, "buildings_url"],
                    municipalities_df.loc[catastro_mun_code, "parcels_url"],
                    pooch_kwargs={"path": TESTS_DATA_DIR},
                )
                for catastro_mun_code in ["08215", "25185"]
            ]
        )
        self.sections_gdfs = {
            year: sections.get_sections_gdf(year, pooch_kwargs={"path": TESTS_DATA_DIR})
            for year in [2015, 2025, 2026]
        }

    def test_building_sections_df(self):
        """Test that each building is assigned to a section of each year."""
        building_sections_df = sections.get_building_sections_df(
            self.buildings_gdf, self.sections_gdfs
        )
        self.assertTrue(building_sections_df.index.equals(self.buildings_gdf.index))
        self.assertEqual(list(building_sections_df.columns), list(self.sections_gdfs))
        for year, sections_gdf in self.sections_gdfs.items():
            self.assertTrue(building_sections_df[year].isin(sections_gdf.index).all())
        # ACHTUNG: cadastral municipality codes do not always match the INE codes
        # (Sant Jaume de Frontanyà is "08215" in the Catastro and "08216" in the INE)
        self.assertEqual(set(building_sections_df[2026]), {"0821601001", "2590601001"})
        # sections are matched regardless of the CRS of the buildings
        self.assertTrue(
            sections.get_building_sections_df(
                self.buildings_gdf.to_crs("epsg:4326"), self.sections_gdfs
            ).equals(building_sections_df)
        )

    def test_nearest_section(self):
        """Test that buildings outside every section get the nearest one."""
        # without the section of Sant Jaume de Frontanyà, its buildings lie outside
        # every section, and the only one left is that of Les Valls d'Aguilar
        building_sections_df = sections.get_building_sections_df(
            self.buildings_gdf,
            {
                year: sections_gdf.drop("0821601001")
                for year, sections_gdf in self.sections_gdfs.items()
            },
        )
        self.assertTrue((building_sections_df == "2590601001").all(axis=None))


class TestUnits(unittest.TestCase):
    """Tests for the spatial units that are stable across elections."""

    def setUp(self):  # noqa: D102
        # two elections of a municipality with two districts: between the elections, the
        # first section of the first district is split in two, and two of the 100
        # dwellings of the first section of the second district move to the second
        self.building_sections_df = pd.DataFrame(
            {
                "e1": [
                    "0800101001",
                    "0800101001",
                    "0800101002",
                    "0800102001",
                    "0800102001",
                    "0800102002",
                ],
                "e2": [
                    "0800101001",
                    "0800101003",
                    "0800101002",
                    "0800102001",
                    "0800102002",
                    "0800102002",
                ],
            }
        )
        self.dwellings_ser = pd.Series([10, 10, 20, 98, 2, 100])

    def _get_unit_sets(self, units_df):
        # the sections of each unit, as a set of frozensets of (election, code) pairs
        return {frozenset(unit_df.index) for _, unit_df in units_df.groupby("unit_id")}

    def test_units_df(self):
        """Test the structure and the composition of the units."""
        units_df = sections.get_units_df(self.building_sections_df, self.dwellings_ser)
        # one row per election and section, with consecutive unit identifiers
        self.assertEqual(units_df.index.names, ["election_id", "cusec"])
        self.assertEqual(
            set(units_df.index),
            {
                (election_id, cusec)
                for election_id in self.building_sections_df.columns
                for cusec in self.building_sections_df[election_id]
            },
        )
        self.assertEqual(
            sorted(units_df["unit_id"].unique()),
            list(range(units_df["unit_id"].nunique())),
        )
        # the split section and its parts form one unit, and the sections that only
        # share 2% of their dwellings are not merged
        self.assertEqual(
            self._get_unit_sets(units_df),
            {
                frozenset(
                    [
                        ("e1", "0800101001"),
                        ("e2", "0800101001"),
                        ("e2", "0800101003"),
                    ]
                ),
                frozenset([("e1", "0800101002"), ("e2", "0800101002")]),
                frozenset([("e1", "0800102001"), ("e2", "0800102001")]),
                frozenset([("e1", "0800102002"), ("e2", "0800102002")]),
            },
        )

    def test_min_dwelling_overlap(self):
        """Test that lower overlap thresholds merge more sections."""
        n_units = [
            sections.get_units_df(
                self.building_sections_df,
                self.dwellings_ser,
                min_dwelling_overlap=min_dwelling_overlap,
            )["unit_id"].nunique()
            for min_dwelling_overlap in [0.5, 0.05, 0.01]
        ]
        self.assertEqual(n_units, sorted(n_units, reverse=True))
        # at 1%, the sections of the second district are merged into one unit
        self.assertEqual(n_units[-1], 3)

    def test_section_codes(self):
        """Test that unmatched codes merge all the sections of their district."""
        # the second election has a new section in the first district, which has no
        # buildings (e.g., because it was created after the sections of the buildings)
        units_df = sections.get_units_df(
            self.building_sections_df,
            self.dwellings_ser,
            section_codes={
                "e2": list(self.building_sections_df["e2"].unique()) + ["0800101004"]
            },
        )
        self.assertIn(("e2", "0800101004"), units_df.index)
        unit_sets = self._get_unit_sets(units_df)
        self.assertIn(
            frozenset(
                [("e1", "0800101001"), ("e1", "0800101002")]
                + [("e2", f"080010100{i}") for i in range(1, 5)]
            ),
            unit_sets,
        )
        # the second district is not affected
        self.assertEqual(len(unit_sets), 3)
        # matching codes do not change the units
        self.assertTrue(
            sections.get_units_df(
                self.building_sections_df,
                self.dwellings_ser,
                section_codes={
                    election_id: self.building_sections_df[election_id].unique()
                    for election_id in self.building_sections_df.columns
                },
            ).equals(
                sections.get_units_df(self.building_sections_df, self.dwellings_ser)
            )
        )
