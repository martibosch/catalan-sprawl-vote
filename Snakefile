from pathlib import Path

import pandas as pd

from catalan_sprawl_vote import settings

PROJECT_NAME = "catalan-sprawl-vote"
CODE_DIR = "catalan_sprawl_vote"
PYTHON_VERSION = "3.13"

NOTEBOOKS_DIR = Path("notebooks")
NOTEBOOKS_OUTPUT_DIR = NOTEBOOKS_DIR / "output"

DATA_DIR = Path("data")
DATA_RAW_DIR = DATA_DIR / "raw"
DATA_INTERIM_DIR = DATA_DIR / "interim"
DATA_PROCESSED_DIR = DATA_DIR / "processed"

REFERENCES_DIR = Path("references")

# elections (Catalan open data identifiers): Congrés and Parlament. The 29N-2026 Congrés
# election ("G20261") is not yet in the Catalan open data portal, so its provisional
# count is taken from mapaelectoral.es (see `MAPAELECTORAL_URL_TEMPLATES` in settings).
# Each election is mapped to the year of the census sections (as of January 1) whose
# codes match those of its results, which all do except for 12 sections created during
# 2026 (that will only be in the sections of 2027)
ELECTION_SECTION_YEARS = {
    "G20151": 2015,
    "G20161": 2016,
    "G20191": 2019,
    "G20192": 2020,
    "G20231": 2024,
    "G20261": 2026,
    "A20151": 2015,
    "A20171": 2018,
    "A20211": 2021,
    "A20241": 2024,
}
ELECTION_IDS = list(ELECTION_SECTION_YEARS)
PARTY_FAMILIES_FILEPATH = REFERENCES_DIR / "party-families.csv"

# buildings (Catastro): the zip files of each municipality are downloaded, aggregated
# into points with the building attributes and removed
CATASTRO_MUNICIPALITIES_FILEPATH = DATA_INTERIM_DIR / "catastro-municipalities.csv"
CATASTRO_BUILDINGS_DIR = DATA_INTERIM_DIR / "catastro-buildings"

# census sections (INE), one file per year
SECTIONS_DIR = DATA_INTERIM_DIR / "sections"

# street network (OpenStreetMap): the extract of Catalonia is downloaded, reduced to the
# dead ends and intersections of the streets and removed
STREET_NODES_FILEPATH = DATA_PROCESSED_DIR / "street-nodes.parquet"
# everyday-use points of interest and transit stops (OpenStreetMap)
POIS_FILEPATH = DATA_PROCESSED_DIR / "pois.parquet"
# contextual morphometric characters of each building, i.e., of its neighbourhood
BUILDING_CONTEXT_FILEPATH = DATA_PROCESSED_DIR / "building-context.parquet"
BUILDING_POIS_FILEPATH = DATA_PROCESSED_DIR / "building-pois.parquet"

# sets of elections compared in the analysis, each with its own spatial units
UNIT_SETS = {
    "g2023-g2026": ["G20231", "G20261"],
    "a2021-a2024": ["A20211", "A20241"],
    "g2019n-g2023": ["G20192", "G20231"],
    "g2016-g2026": ["G20161", "G20261"],
    "all": ELECTION_IDS,
}
UNITS_DIR = DATA_PROCESSED_DIR / "units"

# demography (INE): annual census and income (ADRH) by section, and migrations by
# municipality. The tables are downloaded, reduced to Catalonia and removed
INE_DATASETS = list(settings.INE_DATASETS)

# municipalities and their comarques (Catalan open data portal)
MUNICIPALITIES_FILEPATH = DATA_PROCESSED_DIR / "municipalities.csv"

# opinion surveys (CEO): the accumulated barometer microdata are downloaded, reduced to
# the variables of the analysis and removed
CEO_BOP_FILEPATH = DATA_PROCESSED_DIR / "ceo-bop.csv"

# built form (frozen at the first election of each set) and panel of election results
# and demography of each set of units
UNIT_TYPOLOGIES_DIR = DATA_PROCESSED_DIR / "unit-typologies"
UNIT_PANELS_DIR = DATA_PROCESSED_DIR / "unit-panels"

# migration factor: residents by recent arrival at their dwelling and municipality
# (census 2021, Idescat), by section (all nationalities) and by municipality and
# nationality, split among the units of each window, and moves between the
# neighbourhoods of large cities (INE), to calibrate the share of the moves within a
# municipality that stay in a unit
ARRIVALS_LEVELS = {"section": "sec", "municipality": "mun"}
SCD_MIGRATIONS_FILEPATH = DATA_PROCESSED_DIR / "scd-migrations.csv"
UNIT_ARRIVALS_DIR = DATA_PROCESSED_DIR / "unit-arrivals"
# housing tenure (census 2021, Idescat), by section and harmonized to window units
SECTION_TENURE_FILEPATH = DATA_PROCESSED_DIR / "section-tenure.csv"
UNIT_TENURE_DIR = DATA_PROCESSED_DIR / "unit-tenure"

# analysis: conversion vs composition in each window (S1-S3), with the CEO vote
# variables of each election (see the parameters of the notebook), and event study (S4)
WINDOWS = {
    "g2023-g2026": {
        "ceo_t0_column": "rec_congres",
        "ceo_t1_column": "int_congres",
        "ceo_t1_after": False,
        "blocs": ["spanish_right", "far_right", "vox", "pp"],
    },
    "a2021-a2024": {
        "ceo_t0_column": "rec_parlament",
        "ceo_t1_column": "rec_parlament",
        "ceo_t1_after": True,
        "blocs": ["spanish_right", "far_right", "vox", "pp", "ac"],
    },
}
WINDOW_TABLES = ["shifts", "income-shifts", "s1", "s2", "s3", "units"]
RESULTS_DIR = DATA_PROCESSED_DIR / "results"
# window whose units illustrate the migration factor
MIGRATION_FACTOR_UNIT_SET = "g2023-g2026"
MIGRATION_FACTOR_TABLES = ["cities", "kappa", "unit-types"]
# pure-morphology neighborhood typologies (k = 6) and housing tenure check
MORPHOLOGY_ELECTION_ID = "G20261"
MORPHOLOGY_WINDOW = "g2023-g2026"
MORPHOLOGY_TABLES = [
    "clusters-units",
    "clusters-summary",
    "clusters-hists",
    "clusters-s1",
    "clusters-series",
    "tenure-summary",
    "ceo-tenure",
]

# viz: streamlined charts (Vega-Lite), static 6-panel cluster map, and compact GeoJSON
# for the interactive 6-cluster map
VIZ_DIR = DATA_PROCESSED_DIR / "viz"
UNIT_MAPS_DIR = DATA_PROCESSED_DIR / "unit-maps"
VIZ_UNIT_SET = "g2023-g2026"
NEW_DWELLINGS_YEAR = 2015
CHARTS = [
    "breakdown",
    "cluster-hists",
    "cluster-profiles",
    "cluster-series",
]


rule all:
    input:
        DATA_PROCESSED_DIR / "section-elections.csv",
        DATA_PROCESSED_DIR / "buildings.parquet",
        expand(UNITS_DIR / "{unit_set}.csv", unit_set=UNIT_SETS),
        expand(DATA_PROCESSED_DIR / "{ine_dataset}.csv", ine_dataset=INE_DATASETS),
        MUNICIPALITIES_FILEPATH,
        CEO_BOP_FILEPATH,
        expand(UNIT_TYPOLOGIES_DIR / "{unit_set}.csv", unit_set=UNIT_SETS),
        expand(UNIT_PANELS_DIR / "{unit_set}.csv", unit_set=UNIT_SETS),
        expand(
            DATA_PROCESSED_DIR / "{arrivals_level}-arrivals.csv",
            arrivals_level=ARRIVALS_LEVELS,
        ),
        SCD_MIGRATIONS_FILEPATH,
        expand(UNIT_ARRIVALS_DIR / "{unit_set}.csv", unit_set=WINDOWS),
        SECTION_TENURE_FILEPATH,
        UNIT_TENURE_DIR / f"{MORPHOLOGY_WINDOW}.csv",
        NOTEBOOKS_OUTPUT_DIR / "migration-factor.ipynb",
        expand(NOTEBOOKS_OUTPUT_DIR / "window-{unit_set}.ipynb", unit_set=WINDOWS),
        NOTEBOOKS_OUTPUT_DIR / "event-study.ipynb",
        NOTEBOOKS_OUTPUT_DIR / "geography.ipynb",
        NOTEBOOKS_OUTPUT_DIR / "morphology.ipynb",
        NOTEBOOKS_OUTPUT_DIR / "figures.ipynb",


rule section_elections:
    input:
        party_families=PARTY_FAMILIES_FILEPATH,
    output:
        DATA_PROCESSED_DIR / "section-elections.csv",
    params:
        election_ids=" ".join(ELECTION_IDS),
        raw_dir=DATA_RAW_DIR / "elections",
    shell:
        "python scripts/get_section_elections.py {params.election_ids} "
        "--party-families-filepath {input.party_families} "
        "--raw-dir {params.raw_dir} --dst-filepath {output}"


checkpoint catastro_municipalities:
    output:
        CATASTRO_MUNICIPALITIES_FILEPATH,
    params:
        raw_dir=DATA_RAW_DIR / "catastro",
    shell:
        "python scripts/get_catastro_municipalities.py --raw-dir {params.raw_dir} "
        "--dst-filepath {output}"


# the per-municipality files are removed once merged
rule catastro_buildings:
    input:
        CATASTRO_MUNICIPALITIES_FILEPATH,
    output:
        temp(CATASTRO_BUILDINGS_DIR / "{catastro_mun_code}.parquet"),
    wildcard_constraints:
        catastro_mun_code=r"\d{5}",
    retries: 3
    shell:
        "python scripts/get_catastro_buildings.py {wildcards.catastro_mun_code} "
        "--municipalities-filepath {input} --dst-filepath {output}"


def catastro_buildings_filepaths(wildcards):
    # the municipalities are only known once the ATOM feeds have been read
    municipalities_filepath = checkpoints.catastro_municipalities.get().output[0]
    return expand(
        CATASTRO_BUILDINGS_DIR / "{catastro_mun_code}.parquet",
        catastro_mun_code=pd.read_csv(municipalities_filepath, dtype=str)[
            "catastro_mun_code"
        ],
    )


rule buildings:
    input:
        catastro_buildings_filepaths,
    output:
        DATA_PROCESSED_DIR / "buildings.parquet",
    shell:
        "python scripts/merge_buildings.py {input} --dst-filepath {output}"


# census sections (INE): the zip file of all of Spain is downloaded, filtered to
# Catalonia and removed
rule sections:
    output:
        SECTIONS_DIR / "{year}.parquet",
    wildcard_constraints:
        year=r"\d{4}",
    retries: 3
    shell:
        "python scripts/get_sections.py {wildcards.year} --dst-filepath {output}"


rule building_sections:
    input:
        sections=expand(
            SECTIONS_DIR / "{year}.parquet",
            year=sorted(set(ELECTION_SECTION_YEARS.values())),
        ),
        buildings=DATA_PROCESSED_DIR / "buildings.parquet",
    output:
        DATA_INTERIM_DIR / "building-sections.parquet",
    shell:
        "python scripts/get_building_sections.py {input.sections} "
        "--buildings-filepath {input.buildings} --dst-filepath {output}"


rule street_nodes:
    output:
        STREET_NODES_FILEPATH,
    retries: 3
    shell:
        "python scripts/get_street_nodes.py --dst-filepath {output}"


rule building_context:
    input:
        buildings=DATA_PROCESSED_DIR / "buildings.parquet",
        street_nodes=STREET_NODES_FILEPATH,
    output:
        BUILDING_CONTEXT_FILEPATH,
    shell:
        "python scripts/get_building_context.py {input.buildings} "
        "--street-nodes-filepath {input.street_nodes} --dst-filepath {output}"


rule pois:
    output:
        POIS_FILEPATH,
    retries: 3
    shell:
        "python scripts/get_pois.py --dst-filepath {output}"


rule building_pois:
    input:
        buildings=DATA_PROCESSED_DIR / "buildings.parquet",
        pois=POIS_FILEPATH,
    output:
        BUILDING_POIS_FILEPATH,
    shell:
        "python scripts/get_building_pois.py {input.buildings} "
        "--pois-filepath {input.pois} --dst-filepath {output}"


rule units:
    input:
        building_sections=DATA_INTERIM_DIR / "building-sections.parquet",
        buildings=DATA_PROCESSED_DIR / "buildings.parquet",
        section_elections=DATA_PROCESSED_DIR / "section-elections.csv",
    output:
        UNITS_DIR / "{unit_set}.csv",
    params:
        election_ids=lambda wildcards: " ".join(UNIT_SETS[wildcards.unit_set]),
        section_years=lambda wildcards: " ".join(
            str(ELECTION_SECTION_YEARS[election_id])
            for election_id in UNIT_SETS[wildcards.unit_set]
        ),
    shell:
        "python scripts/get_units.py {params.election_ids} "
        "--section-years {params.section_years} "
        "--building-sections-filepath {input.building_sections} "
        "--buildings-filepath {input.buildings} "
        "--section-elections-filepath {input.section_elections} "
        "--dst-filepath {output}"


rule ine_dataset:
    output:
        DATA_PROCESSED_DIR / "{ine_dataset}.csv",
    wildcard_constraints:
        ine_dataset="|".join(INE_DATASETS),
    retries: 3
    shell:
        "python scripts/get_ine_dataset.py {wildcards.ine_dataset} "
        "--dst-filepath {output}"


rule municipalities:
    output:
        MUNICIPALITIES_FILEPATH,
    params:
        raw_dir=DATA_RAW_DIR / "municipalities",
    shell:
        "python scripts/get_municipalities.py --raw-dir {params.raw_dir} "
        "--dst-filepath {output}"


rule ceo_bop:
    output:
        CEO_BOP_FILEPATH,
    retries: 3
    shell:
        "python scripts/get_ceo_bop.py --dst-filepath {output}"


rule unit_typology:
    input:
        units=UNITS_DIR / "{unit_set}.csv",
        building_sections=DATA_INTERIM_DIR / "building-sections.parquet",
        buildings=DATA_PROCESSED_DIR / "buildings.parquet",
    output:
        UNIT_TYPOLOGIES_DIR / "{unit_set}.csv",
    params:
        election_id=lambda wildcards: UNIT_SETS[wildcards.unit_set][0],
        section_year=lambda wildcards: ELECTION_SECTION_YEARS[
            UNIT_SETS[wildcards.unit_set][0]
        ],
    shell:
        "python scripts/get_unit_typology.py {params.election_id} "
        "--section-year {params.section_year} --units-filepath {input.units} "
        "--building-sections-filepath {input.building_sections} "
        "--buildings-filepath {input.buildings} --dst-filepath {output}"


rule unit_panel:
    input:
        units=UNITS_DIR / "{unit_set}.csv",
        section_elections=DATA_PROCESSED_DIR / "section-elections.csv",
        census=DATA_PROCESSED_DIR / "section-census.csv",
        income=DATA_PROCESSED_DIR / "section-income.csv",
    output:
        UNIT_PANELS_DIR / "{unit_set}.csv",
    params:
        election_ids=lambda wildcards: " ".join(UNIT_SETS[wildcards.unit_set]),
        section_years=lambda wildcards: " ".join(
            str(ELECTION_SECTION_YEARS[election_id])
            for election_id in UNIT_SETS[wildcards.unit_set]
        ),
    shell:
        "python scripts/get_unit_panel.py {params.election_ids} "
        "--section-years {params.section_years} --units-filepath {input.units} "
        "--section-elections-filepath {input.section_elections} "
        "--census-filepath {input.census} --income-filepath {input.income} "
        "--dst-filepath {output}"


rule idescat_arrivals:
    output:
        DATA_PROCESSED_DIR / "{arrivals_level}-arrivals.csv",
    wildcard_constraints:
        arrivals_level="|".join(ARRIVALS_LEVELS),
    params:
        geo=lambda wildcards: ARRIVALS_LEVELS[wildcards.arrivals_level],
    retries: 3
    shell:
        "python scripts/get_idescat_arrivals.py {params.geo} --dst-filepath {output}"


rule scd_migrations:
    output:
        SCD_MIGRATIONS_FILEPATH,
    retries: 3
    shell:
        "python scripts/get_scd_migrations.py --dst-filepath {output}"


rule unit_arrivals:
    input:
        units=UNITS_DIR / "{unit_set}.csv",
        building_sections=DATA_INTERIM_DIR / "building-sections.parquet",
        buildings=DATA_PROCESSED_DIR / "buildings.parquet",
        section_arrivals=DATA_PROCESSED_DIR / "section-arrivals.csv",
        municipality_arrivals=DATA_PROCESSED_DIR / "municipality-arrivals.csv",
        census=DATA_PROCESSED_DIR / "section-census.csv",
    output:
        UNIT_ARRIVALS_DIR / "{unit_set}.csv",
    params:
        election_id=lambda wildcards: UNIT_SETS[wildcards.unit_set][0],
        section_year=lambda wildcards: ELECTION_SECTION_YEARS[
            UNIT_SETS[wildcards.unit_set][0]
        ],
    shell:
        "python scripts/get_unit_arrivals.py {params.election_id} "
        "--section-year {params.section_year} --units-filepath {input.units} "
        "--building-sections-filepath {input.building_sections} "
        "--buildings-filepath {input.buildings} "
        "--section-arrivals-filepath {input.section_arrivals} "
        "--municipality-arrivals-filepath {input.municipality_arrivals} "
        "--census-filepath {input.census} --dst-filepath {output}"


rule idescat_tenure:
    output:
        SECTION_TENURE_FILEPATH,
    retries: 3
    shell:
        "python scripts/get_idescat_tenure.py --dst-filepath {output}"


rule unit_tenure:
    input:
        units=UNITS_DIR / "{unit_set}.csv",
        building_sections=DATA_INTERIM_DIR / "building-sections.parquet",
        buildings=DATA_PROCESSED_DIR / "buildings.parquet",
        section_tenure=SECTION_TENURE_FILEPATH,
    output:
        UNIT_TENURE_DIR / "{unit_set}.csv",
    params:
        election_id=lambda wildcards: UNIT_SETS[wildcards.unit_set][0],
        section_year=lambda wildcards: ELECTION_SECTION_YEARS[
            UNIT_SETS[wildcards.unit_set][0]
        ],
    shell:
        "python scripts/get_unit_tenure.py {params.election_id} "
        "--section-year {params.section_year} --units-filepath {input.units} "
        "--building-sections-filepath {input.building_sections} "
        "--buildings-filepath {input.buildings} "
        "--section-tenure-filepath {input.section_tenure} --dst-filepath {output}"


rule migration_factor:
    input:
        notebook=NOTEBOOKS_DIR / "migration-factor.ipynb",
        scd_migrations=SCD_MIGRATIONS_FILEPATH,
        municipality_arrivals=DATA_PROCESSED_DIR / "municipality-arrivals.csv",
        unit_arrivals=UNIT_ARRIVALS_DIR / f"{MIGRATION_FACTOR_UNIT_SET}.csv",
        unit_panel=UNIT_PANELS_DIR / f"{MIGRATION_FACTOR_UNIT_SET}.csv",
        unit_typology=UNIT_TYPOLOGIES_DIR / f"{MIGRATION_FACTOR_UNIT_SET}.csv",
        census=DATA_PROCESSED_DIR / "section-census.csv",
        migrations=DATA_PROCESSED_DIR / "municipality-migrations.csv",
        mortality=DATA_PROCESSED_DIR / "province-mortality.csv",
    output:
        notebook=NOTEBOOKS_OUTPUT_DIR / "migration-factor.ipynb",
        tables=expand(
            RESULTS_DIR / "migration-factor" / "{table}.csv",
            table=MIGRATION_FACTOR_TABLES,
        ),
    params:
        t0_election_id=UNIT_SETS[MIGRATION_FACTOR_UNIT_SET][0],
        t1_election_id=UNIT_SETS[MIGRATION_FACTOR_UNIT_SET][-1],
        dst_dir=RESULTS_DIR / "migration-factor",
    shell:
        "papermill {input.notebook} {output.notebook} "
        "-p t0_election_id {params.t0_election_id} "
        "-p t1_election_id {params.t1_election_id} "
        "-p scd_migrations_filepath {input.scd_migrations} "
        "-p municipality_arrivals_filepath {input.municipality_arrivals} "
        "-p unit_arrivals_filepath {input.unit_arrivals} "
        "-p unit_panel_filepath {input.unit_panel} "
        "-p unit_typology_filepath {input.unit_typology} "
        "-p census_filepath {input.census} "
        "-p migrations_filepath {input.migrations} "
        "-p mortality_filepath {input.mortality} "
        "-p dst_dir {params.dst_dir}"


rule window:
    input:
        notebook=NOTEBOOKS_DIR / "window.ipynb",
        unit_panel=UNIT_PANELS_DIR / "{unit_set}.csv",
        unit_typology=UNIT_TYPOLOGIES_DIR / "{unit_set}.csv",
        unit_arrivals=UNIT_ARRIVALS_DIR / "{unit_set}.csv",
        census=DATA_PROCESSED_DIR / "section-census.csv",
        migrations=DATA_PROCESSED_DIR / "municipality-migrations.csv",
        mortality=DATA_PROCESSED_DIR / "province-mortality.csv",
        municipalities=MUNICIPALITIES_FILEPATH,
        ceo_bop=CEO_BOP_FILEPATH,
    output:
        notebook=NOTEBOOKS_OUTPUT_DIR / "window-{unit_set}.ipynb",
        tables=expand(RESULTS_DIR / "{{unit_set}}" / "{table}.csv", table=WINDOW_TABLES),
    wildcard_constraints:
        unit_set="|".join(WINDOWS),
    params:
        t0_election_id=lambda wildcards: UNIT_SETS[wildcards.unit_set][0],
        t1_election_id=lambda wildcards: UNIT_SETS[wildcards.unit_set][-1],
        ceo_t0_column=lambda wildcards: WINDOWS[wildcards.unit_set]["ceo_t0_column"],
        ceo_t1_column=lambda wildcards: WINDOWS[wildcards.unit_set]["ceo_t1_column"],
        ceo_t1_after=lambda wildcards: WINDOWS[wildcards.unit_set]["ceo_t1_after"],
        blocs=lambda wildcards: ", ".join(WINDOWS[wildcards.unit_set]["blocs"]),
        dst_dir=lambda wildcards: RESULTS_DIR / wildcards.unit_set,
    shell:
        "papermill {input.notebook} {output.notebook} "
        "-p unit_set {wildcards.unit_set} "
        "-p t0_election_id {params.t0_election_id} "
        "-p t1_election_id {params.t1_election_id} "
        "-p ceo_t0_column {params.ceo_t0_column} "
        "-p ceo_t1_column {params.ceo_t1_column} "
        "-p ceo_t1_after {params.ceo_t1_after} "
        "-y 'blocs: [{params.blocs}]' "
        "-p unit_panel_filepath {input.unit_panel} "
        "-p unit_typology_filepath {input.unit_typology} "
        "-p unit_arrivals_filepath {input.unit_arrivals} "
        "-p census_filepath {input.census} "
        "-p migrations_filepath {input.migrations} "
        "-p mortality_filepath {input.mortality} "
        "-p municipalities_filepath {input.municipalities} "
        "-p ceo_bop_filepath {input.ceo_bop} "
        "-p dst_dir {params.dst_dir}"


rule event_study:
    input:
        notebook=NOTEBOOKS_DIR / "event-study.ipynb",
        unit_panel=UNIT_PANELS_DIR / "all.csv",
        unit_typology=UNIT_TYPOLOGIES_DIR / "all.csv",
        municipalities=MUNICIPALITIES_FILEPATH,
    output:
        notebook=NOTEBOOKS_OUTPUT_DIR / "event-study.ipynb",
        tables=expand(
            RESULTS_DIR / "all" / "{table}.csv", table=["shares", "event-study"]
        ),
    params:
        dst_dir=RESULTS_DIR / "all",
    shell:
        "papermill {input.notebook} {output.notebook} "
        "-p unit_panel_filepath {input.unit_panel} "
        "-p unit_typology_filepath {input.unit_typology} "
        "-p municipalities_filepath {input.municipalities} "
        "-p dst_dir {params.dst_dir}"


# where the Catalan and Spanish right vote, within municipalities
rule geography:
    input:
        notebook=NOTEBOOKS_DIR / "geography.ipynb",
        unit_panel=UNIT_PANELS_DIR / "all.csv",
        unit_typology=UNIT_TYPOLOGIES_DIR / "all.csv",
    output:
        notebook=NOTEBOOKS_OUTPUT_DIR / "geography.ipynb",
        tables=expand(
            RESULTS_DIR / "all" / "{table}.csv",
            table=["geography-shares", "geography"],
        ),
    params:
        dst_dir=RESULTS_DIR / "all",
    shell:
        "papermill {input.notebook} {output.notebook} "
        "-p unit_panel_filepath {input.unit_panel} "
        "-p unit_typology_filepath {input.unit_typology} "
        "-p dst_dir {params.dst_dir}"


# ACHTUNG: papermill would read the year of the sections as an integer, but it names a
# column of the building sections, hence the `-r` (raw) parameter
rule morphology:
    input:
        notebook=NOTEBOOKS_DIR / "morphology.ipynb",
        buildings=DATA_PROCESSED_DIR / "buildings.parquet",
        building_context=BUILDING_CONTEXT_FILEPATH,
        building_pois=BUILDING_POIS_FILEPATH,
        building_sections=DATA_INTERIM_DIR / "building-sections.parquet",
        window_units=UNITS_DIR / f"{MORPHOLOGY_WINDOW}.csv",
        window_panel=UNIT_PANELS_DIR / f"{MORPHOLOGY_WINDOW}.csv",
        window_unit_results=RESULTS_DIR / MORPHOLOGY_WINDOW / "units.csv",
        all_units=UNITS_DIR / "all.csv",
        all_panel=UNIT_PANELS_DIR / "all.csv",
        section_elections=DATA_PROCESSED_DIR / "section-elections.csv",
        unit_arrivals=UNIT_ARRIVALS_DIR / f"{MORPHOLOGY_WINDOW}.csv",
        census=DATA_PROCESSED_DIR / "section-census.csv",
        migrations=DATA_PROCESSED_DIR / "municipality-migrations.csv",
        mortality=DATA_PROCESSED_DIR / "province-mortality.csv",
        unit_tenure=UNIT_TENURE_DIR / f"{MORPHOLOGY_WINDOW}.csv",
        ceo_bop=CEO_BOP_FILEPATH,
    output:
        notebook=NOTEBOOKS_OUTPUT_DIR / "morphology.ipynb",
        tables=expand(
            RESULTS_DIR / "morphology" / "{table}.csv", table=MORPHOLOGY_TABLES
        ),
    params:
        t0_election_id=UNIT_SETS[MORPHOLOGY_WINDOW][0],
        t0_section_year=ELECTION_SECTION_YEARS[UNIT_SETS[MORPHOLOGY_WINDOW][0]],
        dst_dir=RESULTS_DIR / "morphology",
    shell:
        "papermill {input.notebook} {output.notebook} "
        "-p election_id {MORPHOLOGY_ELECTION_ID} "
        "-p t0_election_id {params.t0_election_id} "
        "-r t0_section_year {params.t0_section_year} "
        "-p buildings_filepath {input.buildings} "
        "-p building_context_filepath {input.building_context} "
        "-p building_pois_filepath {input.building_pois} "
        "-p building_sections_filepath {input.building_sections} "
        "-p window_units_filepath {input.window_units} "
        "-p window_panel_filepath {input.window_panel} "
        "-p window_unit_results_filepath {input.window_unit_results} "
        "-p all_units_filepath {input.all_units} "
        "-p all_panel_filepath {input.all_panel} "
        "-p section_elections_filepath {input.section_elections} "
        "-p unit_arrivals_filepath {input.unit_arrivals} "
        "-p census_filepath {input.census} "
        "-p migrations_filepath {input.migrations} "
        "-p mortality_filepath {input.mortality} "
        "-p unit_tenure_filepath {input.unit_tenure} "
        "-p ceo_bop_filepath {input.ceo_bop} "
        "-p dst_dir {params.dst_dir}"


rule unit_map:
    input:
        units=UNITS_DIR / "{unit_set}.csv",
        sections=lambda wildcards: SECTIONS_DIR
        / f"{ELECTION_SECTION_YEARS[UNIT_SETS[wildcards.unit_set][0]]}.parquet",
        building_sections=DATA_INTERIM_DIR / "building-sections.parquet",
        buildings=DATA_PROCESSED_DIR / "buildings.parquet",
        unit_shares=RESULTS_DIR / "{unit_set}" / "units.csv",
        unit_tenure=UNIT_TENURE_DIR / "{unit_set}.csv",
        unit_clusters=lambda wildcards: (
            [RESULTS_DIR / "morphology" / "clusters-units.csv"]
            if wildcards.unit_set == MORPHOLOGY_WINDOW
            else []
        ),
        municipalities=MUNICIPALITIES_FILEPATH,
    output:
        units=UNIT_MAPS_DIR / "{unit_set}.fgb",
        outlines=UNIT_MAPS_DIR / "{unit_set}-outlines.fgb",
    wildcard_constraints:
        unit_set="|".join(WINDOWS),
    params:
        election_id=lambda wildcards: UNIT_SETS[wildcards.unit_set][0],
        section_year=lambda wildcards: ELECTION_SECTION_YEARS[
            UNIT_SETS[wildcards.unit_set][0]
        ],
        new_dwellings_year=NEW_DWELLINGS_YEAR,
        clusters_arg=lambda wildcards, input: (
            f"--unit-clusters-filepath {input.unit_clusters[0]} "
            if input.unit_clusters
            else ""
        ),
    shell:
        "python scripts/get_unit_map.py {params.election_id} "
        "--section-year {params.section_year} "
        "--new-dwellings-year {params.new_dwellings_year} "
        "--units-filepath {input.units} --sections-filepath {input.sections} "
        "--building-sections-filepath {input.building_sections} "
        "--buildings-filepath {input.buildings} "
        "--unit-shares-filepath {input.unit_shares} "
        "--unit-tenure-filepath {input.unit_tenure} "
        "{params.clusters_arg}"
        "--municipalities-filepath {input.municipalities} "
        "--dst-filepath {output.units} --outlines-dst-filepath {output.outlines}"


rule figures:
    input:
        notebook=NOTEBOOKS_DIR / "figures.ipynb",
        morphology=expand(
            RESULTS_DIR / "morphology" / "{table}.csv", table=MORPHOLOGY_TABLES
        ),
        unit_map=UNIT_MAPS_DIR / f"{VIZ_UNIT_SET}.fgb",
        unit_outlines=UNIT_MAPS_DIR / f"{VIZ_UNIT_SET}-outlines.fgb",
    output:
        notebook=NOTEBOOKS_OUTPUT_DIR / "figures.ipynb",
        charts=expand(VIZ_DIR / "charts" / "{chart}.vl.json", chart=CHARTS),
        cluster_maps=VIZ_DIR / "charts" / "cluster-maps.png",
        geojson=VIZ_DIR / "clusters-map.geojson",
        map=VIZ_DIR / "map.json",
    shell:
        "papermill {input.notebook} {output.notebook} "
        "-p unit_set {VIZ_UNIT_SET} "
        "-p results_dir {RESULTS_DIR} "
        "-p unit_map_filepath {input.unit_map} "
        "-p unit_outlines_filepath {input.unit_outlines} "
        "-p dst_dir {VIZ_DIR}"
