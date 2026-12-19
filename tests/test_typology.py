"""Tests for the built-form typology."""

import unittest

import numpy as np
import pandas as pd

from catalan_sprawl_vote import settings, typology


class TestTypology(unittest.TestCase):
    """Tests for the typology of buildings and units."""

    def setUp(self):  # noqa: D102
        # one building of each type (and of unknown year or number of floors), in two
        # units: a suburban one with a new building, and a compact one
        self.buildings_df = pd.DataFrame(
            [
                # n_dwellings, year, shared_wall_ratio, max_floors, n_pools
                (1, 1950, 0.0, 2, 0),  # sf_traditional
                (1, 1990, 0.0, 2, 1),  # sf_detached
                (1, 1990, 0.5, 2, 0),  # sf_attached
                (1, pd.NA, 0.0, 1, 0),  # sf_detached (unknown year)
                (1, 2024, 0.0, 2, 1),  # sf_detached (new)
                (20, 1975, 0.2, 10, 0),  # mf_high
                (8, 2005, 0.0, 3, 1),  # mf_pool
                (12, 1980, 0.4, 5, 0),  # mf_compact
                (6, 1985, 0.3, 3, 0),  # mf_compact (low-rise without pool)
                (4, 1990, 0.3, pd.NA, 1),  # mf_compact (unknown floors)
            ],
            columns=[
                "n_dwellings",
                "year",
                "shared_wall_ratio",
                "max_floors",
                "n_pools",
            ],
        ).astype({"year": "Int64", "max_floors": "Int64"})
        self.building_types = [
            "sf_traditional",
            "sf_detached",
            "sf_attached",
            "sf_detached",
            "sf_detached",
            "mf_high",
            "mf_pool",
            "mf_compact",
            "mf_compact",
            "mf_compact",
        ]
        self.building_units_ser = pd.Series([0] * 5 + [1] * 5)
        self.t0_year = 2023

    def test_building_types(self):
        """Test the types and the thresholds that set them."""
        building_types_ser = typology.get_building_types_ser(self.buildings_df)
        self.assertEqual(list(building_types_ser), self.building_types)
        self.assertEqual(
            list(building_types_ser.cat.categories), settings.BUILDING_TYPES
        )
        # each threshold only moves the buildings of the type that it sets
        for kwargs, removed_type, new_type in [
            ({"min_suburban_year": 0}, "sf_traditional", "sf_detached"),
            ({"max_detached_shared_wall_ratio": 1.01}, "sf_attached", "sf_detached"),
            ({"min_high_rise_floors": 100}, "mf_high", "mf_compact"),
            ({"max_low_rise_floors": 0}, "mf_pool", "mf_compact"),
        ]:
            with self.subTest(**kwargs):
                _building_types_ser = typology.get_building_types_ser(
                    self.buildings_df, **kwargs
                )
                self.assertNotIn(removed_type, _building_types_ser.values)
                changed_ser = _building_types_ser != building_types_ser
                self.assertTrue((building_types_ser[changed_ser] == removed_type).all())
                self.assertTrue((_building_types_ser[changed_ser] == new_type).all())

    def test_unit_typology(self):
        """Test the dwelling shares, new dwellings and unit types."""
        unit_typology_df = typology.get_unit_typology_df(
            self.buildings_df, self.building_units_ser, self.t0_year
        )
        self.assertEqual(unit_typology_df.index.name, "unit_id")
        # shares of the dwellings built before `t0_year` by building type
        np.testing.assert_allclose(
            unit_typology_df[settings.BUILDING_TYPES].sum(axis="columns"), 1
        )
        np.testing.assert_allclose(
            unit_typology_df[["sf_traditional", "sf_detached", "sf_attached"]].loc[0],
            [0.25, 0.5, 0.25],
        )
        self.assertEqual(list(unit_typology_df["n_dwellings"]), [4, 50])
        np.testing.assert_allclose(unit_typology_df["new_dwelling_share"], [0.2, 0])
        np.testing.assert_allclose(unit_typology_df.loc[0, "sf_pool_share"], 0.25)
        self.assertEqual(
            list(unit_typology_df["unit_type"]), ["urbanization", "compact"]
        )
        self.assertEqual(
            list(unit_typology_df["unit_type"].cat.categories), settings.UNIT_TYPES
        )

        # the earlier the start of the period, the fewer the dwellings
        n_dwellings_ser = unit_typology_df["n_dwellings"]
        for t0_year in [2000, 1980, 1960]:
            with self.subTest(t0_year=t0_year):
                _n_dwellings_ser = typology.get_unit_typology_df(
                    self.buildings_df, self.building_units_ser, t0_year
                )["n_dwellings"]
                self.assertTrue(
                    (
                        _n_dwellings_ser <= n_dwellings_ser.loc[_n_dwellings_ser.index]
                    ).all()
                )
                n_dwellings_ser = _n_dwellings_ser

        # the thresholds of the unit types and of the building types
        for kwargs, unit_type in [
            # all dwellings are single-family, but only 75% are suburban
            ({"min_urbanization_share": 0.8}, "village"),
            ({"min_urbanization_share": 1.01, "min_mixed_share": 0.75}, "mixed"),
            ({"min_urbanization_share": 1.01, "min_mixed_share": 0.8}, "compact"),
            # with traditional buildings as suburban, all dwellings are suburban
            (
                {
                    "min_urbanization_share": 0.8,
                    "building_types_kwargs": {"min_suburban_year": 0},
                },
                "urbanization",
            ),
        ]:
            with self.subTest(**kwargs):
                self.assertEqual(
                    typology.get_unit_typology_df(
                        self.buildings_df,
                        self.building_units_ser,
                        self.t0_year,
                        **kwargs,
                    ).loc[0, "unit_type"],
                    unit_type,
                )

    def test_building_archetypes(self):
        """Test splitting compact multi-family buildings by construction era."""
        mf_df = pd.DataFrame(
            [
                (6, 1930, 0.5, 4, 0),  # mf_historic
                (6, 1965, 0.5, 4, 0),  # mf_1950_79
                (6, 1995, 0.5, 4, 0),  # mf_1980_plus
                (6, pd.NA, 0.5, 4, 0),  # NaN (unknown year)
                (1, 1930, 0.0, 2, 0),  # sf_traditional (unchanged)
            ],
            columns=self.buildings_df.columns,
        ).astype({"year": "Int64", "max_floors": "Int64"})
        archetypes_ser = typology.get_building_archetypes_ser(mf_df)
        self.assertEqual(
            list(archetypes_ser.cat.categories), settings.BUILDING_ARCHETYPES
        )
        self.assertEqual(
            list(archetypes_ser.iloc[[0, 1, 2, 4]]),
            ["mf_historic", "mf_1950_79", "mf_1980_plus", "sf_traditional"],
        )
        self.assertTrue(pd.isna(archetypes_ser.iloc[3]))
