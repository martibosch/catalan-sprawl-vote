"""Tests for the panels of spatial units."""

import unittest

import numpy as np
import pandas as pd

from catalan_sprawl_vote import panel, settings

AGE_COLUMNS = [f"age_{age}_{age + 4}" for age in range(0, 100, 5)] + ["age_100_plus"]
MORTALITY_COLUMNS = [f"age_{age}_{age + 4}" for age in range(15, 95, 5)] + [
    "age_95_plus"
]


class TestPanel(unittest.TestCase):
    """Tests for the unit panel and the churn of the electorate."""

    def setUp(self):  # noqa: D102
        # two elections: in the second, the section "0800101002" is split (and a new
        # section "0800101003" appears), so both are in the same unit, which also holds
        # a section of another municipality
        section_codes = {
            "e1": ["0800101001", "0800101002", "0800201001"],
            "e2": ["0800101001", "0800101002", "0800101003", "0800201001"],
        }
        rows = []
        rng = np.random.default_rng(0)
        for election_id, codes in section_codes.items():
            for cusec in codes:
                electors = {"0800101002": 300, "0800101003": 150}.get(cusec, 200)
                party_votes = rng.integers(0, 10, len(settings.PARTIES))
                rows.append(
                    {
                        "election_id": election_id,
                        "cusec": cusec,
                        "mun_code": cusec[:5],
                        "electors": electors,
                        "voters": electors // 2,
                        "valid": party_votes.sum() + 1,
                        "blank": 1,
                        "null": 0,
                        "candidacies": party_votes.sum(),
                        **dict(zip(settings.PARTIES, party_votes)),
                    }
                )
        self.section_elections_df = pd.DataFrame(rows).set_index(
            ["election_id", "cusec"]
        )
        self.units_df = pd.DataFrame(
            [
                ("e1", "0800101001", 0),
                ("e1", "0800101002", 1),
                ("e1", "0800201001", 1),
                ("e2", "0800101001", 0),
                ("e2", "0800101002", 1),
                ("e2", "0800101003", 1),
                ("e2", "0800201001", 1),
            ],
            columns=["election_id", "cusec", "unit_id"],
        ).set_index(["election_id", "cusec"])
        # census of the years of the sections of each election, with 10 people in each
        # age group, a fifth of them foreign
        self.section_years = {"e1": 2021, "e2": 2024}
        census_rows = []
        for election_id, year in self.section_years.items():
            for cusec in section_codes[election_id]:
                population = 10 * len(AGE_COLUMNS)
                census_rows.append(
                    {
                        "year": year,
                        "cusec": cusec,
                        "population": population,
                        "spanish": population * 4 / 5,
                        "foreign": population / 5,
                        **{column: 10 for column in AGE_COLUMNS},
                    }
                )
        self.census_df = pd.DataFrame(census_rows).set_index(["year", "cusec"])
        # income of the year before the sections of the first election only, with a
        # missing indicator
        self.income_df = pd.DataFrame(
            {
                "year": 2020,
                "cusec": section_codes["e1"],
                "net_income_per_person": [10.0, 10.0, 20.0],
                "mean_age": [40.0, np.nan, 50.0],
                "population": [100, 100, 300],
            }
        ).set_index(["year", "cusec"])
        # churn: rates of a single year (2021), used for the whole period, and a uniform
        # mortality of 10 per 1000
        self.migrations_df = pd.DataFrame(
            {
                "year": 2021,
                "mun_code": ["08001", "08002"],
                "in_spanish": [168, 84],
                "out_spanish": [84, 42],
            }
        ).set_index(["year", "mun_code"])
        self.mortality_df = pd.DataFrame(
            [
                {
                    "year": 2021,
                    "province_code": "08",
                    **dict.fromkeys(MORTALITY_COLUMNS, 10),
                }
            ]
        ).set_index(["year", "province_code"])
        self.election_dates = {"e1": "2021-01-01", "e2": "2024-01-01"}

    def _churn_df(self, **churn_kwargs):
        return panel.get_churn_df(
            panel.get_unit_panel_df(
                self.section_elections_df,
                self.units_df,
                census_df=self.census_df,
                section_years=self.section_years,
            ),
            "e1",
            "e2",
            census_df=self.census_df,
            migrations_df=self.migrations_df,
            mortality_df=self.mortality_df,
            election_dates=self.election_dates,
            **churn_kwargs,
        )

    def test_unit_panel(self):
        """Test the aggregation of results and demography to units."""
        unit_panel_df = panel.get_unit_panel_df(
            self.section_elections_df,
            self.units_df,
            census_df=self.census_df,
            income_df=self.income_df,
            section_years=self.section_years,
        )
        self.assertEqual(unit_panel_df.index.names, ["election_id", "unit_id"])
        self.assertEqual(len(unit_panel_df), 4)
        # counts are preserved and blocs are sums of parties
        count_cols = ["electors", "valid"] + settings.PARTIES
        pd.testing.assert_frame_equal(
            unit_panel_df.groupby(level="election_id")[count_cols].sum(),
            self.section_elections_df.groupby(level="election_id")[count_cols].sum(),
        )
        for bloc, parties in settings.PARTY_BLOCS.items():
            with self.subTest(bloc=bloc):
                pd.testing.assert_series_equal(
                    unit_panel_df[bloc],
                    unit_panel_df[parties].sum(axis="columns"),
                    check_names=False,
                )
        # the municipality with the most electors
        self.assertEqual(unit_panel_df.loc[("e1", 1), "mun_code"], "08001")
        self.assertEqual(unit_panel_df.loc[("e2", 1), "mun_code"], "08001")
        # census sums, in the year of the sections of each election
        self.assertEqual(
            list(unit_panel_df["population"]),
            [10 * len(AGE_COLUMNS) * n for n in [1, 2, 1, 3]],
        )
        # income: population-weighted means ignoring missing indicators, only for the
        # election whose sections are those of the income year
        self.assertAlmostEqual(
            unit_panel_df.loc[("e1", 1), "adrh_net_income_per_person"], 17.5
        )
        self.assertAlmostEqual(unit_panel_df.loc[("e1", 1), "adrh_mean_age"], 50)
        self.assertEqual(unit_panel_df.loc[("e1", 1), "adrh_population"], 400)
        self.assertTrue(unit_panel_df.loc["e2", "adrh_mean_age"].isna().all())

        # demography requires the years of the sections
        for kwargs in [{"census_df": self.census_df}, {"income_df": self.income_df}]:
            with self.subTest(kwargs=list(kwargs)):
                with self.assertRaisesRegex(ValueError, "`section_years` is required"):
                    panel.get_unit_panel_df(
                        self.section_elections_df, self.units_df, **kwargs
                    )

    def test_churn(self):
        """Test the accounting of the turnover and its scaling."""
        unit_panel_df = panel.get_unit_panel_df(
            self.section_elections_df,
            self.units_df,
            census_df=self.census_df,
            section_years=self.section_years,
        )
        years = (pd.Timestamp("2024-01-01") - pd.Timestamp("2021-01-01")).days / 365.25
        churn_df = self._churn_df(migration_factor=1)
        # accounting identities
        pd.testing.assert_series_equal(
            churn_df["stayers"],
            churn_df["electors_t0"] - churn_df["leavers"],
            check_names=False,
        )
        pd.testing.assert_series_equal(
            churn_df["newcomers"],
            churn_df["electors_t1"] - churn_df["stayers"],
            check_names=False,
        )
        # uniform mortality, and a Spanish population of 168 per section in 2021, so
        # that the out-migration rate of "08001" (two sections) is 25% per year
        np.testing.assert_allclose(
            churn_df["deaths"], churn_df["electors_t0"] * 0.01 * years
        )
        np.testing.assert_allclose(
            churn_df.loc[0, "out_migrants"],
            churn_df.loc[0, "electors_t0"] * 0.25 * years,
        )
        # one fifth of the Spanish 15-19 group comes of age every year
        np.testing.assert_allclose(
            churn_df["coming_of_age"],
            unit_panel_df.loc["e1", "age_15_19"] * 4 / 5 / 5 * years,
        )
        # the migration factor only scales the migrations
        for migration_factor in [0.5, 2]:
            with self.subTest(migration_factor=migration_factor):
                _churn_df = self._churn_df(migration_factor=migration_factor)
                pd.testing.assert_series_equal(_churn_df["deaths"], churn_df["deaths"])
                for column in ["out_migrants", "in_migrants"]:
                    np.testing.assert_allclose(
                        _churn_df[column], churn_df[column] * migration_factor
                    )

    def test_churn_arrivals(self):
        """Test the migration factor of each unit from its arrivals."""
        # three moves within the municipality per move into it in both units. Unit 0
        # holds half of the Spanish nationals of "08001", and unit 1 all of them (it
        # spans "08001" and "08002", but has more electors in "08001")
        arrivals_df = pd.DataFrame(
            {"dwelling_arrivals": [60.0, 30.0], "municipality_arrivals": [20.0, 10.0]},
            index=pd.Index([0, 1], name="unit_id"),
        )
        floor_churn_df = self._churn_df(migration_factor=1)
        for migration_kappa in [0, 0.5, 1]:
            with self.subTest(migration_kappa=migration_kappa):
                churn_df = self._churn_df(
                    arrivals_df=arrivals_df, migration_kappa=migration_kappa
                )
                np.testing.assert_allclose(
                    churn_df["migration_factor"],
                    [1 + 2 * (1 - 0.5**migration_kappa), 1],
                )
                # the factor only scales the migrations
                for column in ["out_migrants", "in_migrants"]:
                    np.testing.assert_allclose(
                        churn_df[column],
                        floor_churn_df[column] * churn_df["migration_factor"],
                    )
                # `migration_factor` is ignored if `arrivals_df` is provided
                pd.testing.assert_frame_equal(
                    churn_df,
                    self._churn_df(
                        arrivals_df=arrivals_df,
                        migration_kappa=migration_kappa,
                        migration_factor=5,
                    ),
                )
        # if all the moves within the municipality stay in the unit, the factor is 1
        pd.testing.assert_frame_equal(
            self._churn_df(arrivals_df=arrivals_df, migration_kappa=0), floor_churn_df
        )
        # `migration_kappa` is ignored if `arrivals_df` is not provided
        pd.testing.assert_frame_equal(
            self._churn_df(migration_kappa=1), self._churn_df()
        )
        # units without arrivals, or with fewer arrivals at their dwelling than at their
        # municipality (rounding), get a factor of 1
        for _arrivals_df in [
            arrivals_df.loc[[1]],
            arrivals_df.assign(dwelling_arrivals=[10.0, 30.0]),
        ]:
            with self.subTest(arrivals_df=_arrivals_df.to_dict()):
                self.assertEqual(
                    self._churn_df(arrivals_df=_arrivals_df, migration_kappa=1).loc[
                        0, "migration_factor"
                    ],
                    1,
                )


class TestArrivals(unittest.TestCase):
    """Tests for the arrivals of Spanish nationals and their aggregation to units."""

    def setUp(self):  # noqa: D102
        # sections of a municipality whose arrivals by nationality are published
        # ("08001") and of one whose are not ("08002")
        self.section_arrivals_df = pd.DataFrame(
            {
                "population": [100.0, 100.0, 100.0],
                "dwelling_arrivals": [30.0, 20.0, 30.0],
                "municipality_arrivals": [15.0, 10.0, 15.0],
            },
            index=pd.Index(["0800101001", "0800101002", "0800201001"], name="cusec"),
        )
        # the second section has no foreign nationals
        self.spanish_ser = pd.Series(
            [80.0, 100.0, 50.0], index=self.section_arrivals_df.index
        )
        # foreign nationals of "08001" arrive at their dwelling at twice the rate of
        # Spanish ones, and at their municipality at three times
        self.municipality_arrivals_df = pd.DataFrame(
            {
                "mun_code": ["08001", "08001", "08003", "08003"],
                "nationality": ["spanish", "foreign"] * 2,
                "population": [100.0, 50.0, 100.0, 100.0],
                "dwelling_arrivals": [10.0, 10.0, 10.0, 40.0],
                "municipality_arrivals": [5.0, 7.5, 5.0, 5.0],
            }
        ).set_index(["mun_code", "nationality"])

    def test_spanish_arrivals(self):
        """Test the arrivals of Spanish nationals by section."""
        spanish_arrivals_df = panel.get_spanish_arrivals_df(
            self.section_arrivals_df, self.municipality_arrivals_df, self.spanish_ser
        )
        self.assertEqual(
            list(spanish_arrivals_df.columns),
            ["spanish", "dwelling_arrivals", "municipality_arrivals"],
        )
        pd.testing.assert_series_equal(
            spanish_arrivals_df["spanish"], self.spanish_ser, check_names=False
        )
        # the arrivals of a section are those of its Spanish and foreign nationals, the
        # rate of the latter being that of the former times the ratio of the
        # municipality, or of all the published municipalities if not published
        pooled_df = self.municipality_arrivals_df.groupby(level="nationality").sum()
        for cusec, rate_ratios in [
            ("0800101001", {"dwelling_arrivals": 2, "municipality_arrivals": 3}),
            (
                "0800201001",
                {
                    column: (pooled_df.loc["foreign", column] / 150)
                    / (pooled_df.loc["spanish", column] / 200)
                    for column in ["dwelling_arrivals", "municipality_arrivals"]
                },
            ),
        ]:
            spanish = self.spanish_ser[cusec]
            foreign = self.section_arrivals_df.loc[cusec, "population"] - spanish
            for column, rate_ratio in rate_ratios.items():
                with self.subTest(cusec=cusec, column=column):
                    spanish_arrivals = spanish_arrivals_df.loc[cusec, column]
                    self.assertAlmostEqual(
                        spanish_arrivals
                        + spanish_arrivals / spanish * rate_ratio * foreign,
                        self.section_arrivals_df.loc[cusec, column],
                    )
        # without foreign nationals, all the arrivals are of Spanish nationals
        pd.testing.assert_series_equal(
            spanish_arrivals_df.loc["0800101002"].drop("spanish"),
            self.section_arrivals_df.loc["0800101002"].drop("population"),
        )

    def test_unit_counts(self):
        """Test the split of the counts of sections among units."""
        # section "s1" is split between units 0 and 1 (one and three dwellings), "s2"
        # is in unit 1, "s3" only has dwellings in buildings without a unit, "s4" has no
        # buildings, and unit 2 is in a section without counts
        section_counts_df = pd.DataFrame(
            {"count": [4.0, 10.0, 7.0, 2.0]},
            index=pd.Index(["s1", "s2", "s3", "s4"], name="cusec"),
        )
        building_idx = pd.RangeIndex(6)
        unit_counts_df = panel.get_unit_counts_df(
            section_counts_df,
            pd.Series(["s1", "s1", "s2", "s3", "s3", "s5"], index=building_idx),
            pd.Series([0, 1, 1, 1, np.nan, 2], index=building_idx),
            pd.Series([1, 3, 2, 0, 5, 1], index=building_idx),
        )
        self.assertEqual(unit_counts_df.index.name, "unit_id")
        self.assertEqual(unit_counts_df.loc[0, "count"], 1)
        self.assertEqual(unit_counts_df.loc[1, "count"], 3 + 10)
        self.assertTrue(np.isnan(unit_counts_df.loc[2, "count"]))
