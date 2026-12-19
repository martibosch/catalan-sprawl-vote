"""Tests for the INE tables and datasets."""

import shutil
import tempfile
import unittest
from os import path

import pandas as pd

from catalan_sprawl_vote import ine, settings

TESTS_DATA_DIR = path.join(path.dirname(path.abspath(__file__)), "data")


class TestINE(unittest.TestCase):
    """Tests for the tables and datasets of INEbase."""

    def setUp(self):  # noqa: D102
        # the test data directory holds the cached intermediate certificate and the
        # tables of the datasets for the province of Lleida, restricted to the rows of
        # three of its municipalities (and of Madrid in the national tables) and to the
        # totals of larger territorial units (since 2020 for the mortality rates), with
        # the bytes as served
        self.province_codes = ["25"]
        self.pooch_kwargs = {"path": TESTS_DATA_DIR}

    def test_table_df(self):
        """Test the structure of a table and the parsing of its values."""
        for table_id in [69205, 31079, 69743]:
            with self.subTest(table_id=table_id):
                table_df = ine.get_table_df(table_id, pooch_kwargs=self.pooch_kwargs)
                self.assertEqual(table_df.columns[-1], "value")
                self.assertTrue(pd.api.types.is_numeric_dtype(table_df["value"]))
                for dimension_col in table_df.columns[:-1]:
                    self.assertIsInstance(
                        table_df[dimension_col].dtype, pd.CategoricalDtype
                    )
        # ACHTUNG: "." is both the thousands separator and the marker of missing values,
        # e.g., the income of Arres ("25031") is not published for some years
        table_df = ine.get_table_df(31079, pooch_kwargs=self.pooch_kwargs)
        income_ser = table_df.loc[
            (table_df["Municipios"] == "25031 Arres")
            & table_df["Distritos"].isna()
            & (table_df.iloc[:, 3] == "Renta neta media por persona"),
            "value",
        ]
        self.assertTrue(income_ser.isna().any())
        self.assertTrue((income_ser.dropna() > 1000).all())

    def test_missing_markers(self):
        """Test that ".." is missing and that unknown markers raise."""
        # write a copy of a table whose first value is replaced by each marker
        with open(path.join(TESTS_DATA_DIR, "31079.csv"), "rb") as src:
            header, first_line, *lines = src.read().split(b"\r\n")
        for marker, is_valid in [(b"..", True), (b"-", False)]:
            with self.subTest(marker=marker), tempfile.TemporaryDirectory() as tmp_dir:
                shutil.copy(path.join(TESTS_DATA_DIR, "ACCOMP.crt"), tmp_dir)
                with open(path.join(tmp_dir, "31079.csv"), "wb") as dst:
                    dst.write(
                        b"\r\n".join(
                            [header, first_line.rsplit(b";", 1)[0] + b";" + marker]
                            + lines
                        )
                    )
                if is_valid:
                    table_df = ine.get_table_df(31079, pooch_kwargs={"path": tmp_dir})
                    self.assertTrue(pd.isna(table_df["value"].iloc[0]))
                else:
                    with self.assertRaises(ValueError):
                        ine.get_table_df(31079, pooch_kwargs={"path": tmp_dir})

    def test_dataset_df(self):
        """Test the structure of each dataset."""
        for dataset, dataset_dict in settings.INE_DATASETS.items():
            with self.subTest(dataset=dataset):
                dataset_df = ine.get_dataset_df(
                    dataset,
                    province_codes=self.province_codes,
                    pooch_kwargs=self.pooch_kwargs,
                )
                index_name = dataset_dict["index_name"]
                self.assertEqual(dataset_df.index.names, ["year", index_name])
                self.assertTrue(dataset_df.index.is_unique)
                # only the territorial units of the province (e.g., not Madrid in the
                # national tables), at the level of the dataset
                code_idx = dataset_df.index.get_level_values(index_name)
                self.assertTrue(code_idx.str[:2].isin(self.province_codes).all())
                self.assertEqual(
                    set(code_idx.str.len()),
                    {{"cusec": 10, "mun_code": 5, "province_code": 2}[index_name]},
                )
                # one column per label of the tables
                self.assertEqual(
                    list(dataset_df.columns),
                    [
                        column
                        for table_dict in dataset_dict["tables"]
                        for column in table_dict["columns"].values()
                    ],
                )
                self.assertTrue((dataset_df.fillna(0) >= 0).all(axis=None))

    def test_section_census(self):
        """Test that the breakdowns of the census add up to the population."""
        census_df = ine.get_dataset_df(
            "section-census",
            province_codes=self.province_codes,
            pooch_kwargs=self.pooch_kwargs,
        )
        population_ser = census_df["population"]
        for columns in [
            ["spanish", "foreign"],
            ["born_spain", "born_abroad"],
            census_df.columns[census_df.columns.str.startswith("age_")],
        ]:
            with self.subTest(columns=columns):
                self.assertTrue(
                    census_df[columns].sum(axis="columns").equals(population_ser)
                )

    def test_scd_migrations(self):
        """Test the structure of the moves of the sub-city districts."""
        # the table is restricted to Barcelona and Vitoria-Gasteiz (whole city and one
        # district each), two age groups and two years
        scd_df = ine.get_scd_migrations_df(pooch_kwargs=self.pooch_kwargs)
        self.assertEqual(scd_df.index.names, ["city", "scd", "birthplace", "year"])
        self.assertTrue(scd_df.index.is_unique)
        self.assertEqual(
            list(scd_df.columns), list(settings.INE_SCD_MIGRATIONS_INDICATORS.values())
        )
        self.assertEqual(
            set(scd_df.index.get_level_values("birthplace")),
            set(settings.INE_SCD_MIGRATIONS_BIRTHPLACES.values()),
        )
        # one row per city, district, birthplace and year (i.e., only all ages)
        self.assertEqual(len(scd_df), 2 * 2 * 2 * 2)
        for city in ["Barcelona", "Vitoria-Gasteiz"]:
            with self.subTest(city=city):
                # the whole city has more residents and moves than any district
                city_df = scd_df.loc[city]
                self.assertTrue(
                    (
                        city_df.xs("", level="scd")
                        >= city_df.drop("", level="scd").droplevel("scd")
                    ).all(axis=None)
                )
