"""Settings."""

from pathlib import Path

# Catalan open data portal (Socrata)
SOCRATA_DOMAIN = "analisi.transparenciacatalunya.cat"
VOTES_DATASET_ID = "ntc4-rnwr"
PARTICIPATION_DATASET_ID = "irrv-2mfc"
# ACHTUNG: the SODA endpoints paginate silently, so the limit must exceed the number of
# rows of any query (an election at the section level has < 100k rows)
SOCRATA_LIMIT = 1_000_000
SECTION_LEVEL = "SE"
# votes from residents abroad (CERA) are counted in fictitious municipalities whose
# code ends with this suffix (one per province) and cannot be located
CERA_MUN_CODE_SUFFIX = "998"

# elections that are not (yet) in the Catalan open data portal are taken from
# mapaelectoral.es (Nacho G. del Álamo, CC BY 4.0), which aggregates the polling-station
# files of the Spanish Ministry of the Interior by census section. For the 29N-2026
# Congrés election, these are the snapshot of the final provisional count, served as one
# file per province
MAPAELECTORAL_URL_TEMPLATES = {
    "G20261": (
        "https://mapaelectoral.es/generales-2026/data/directo/secciones/"
        "{province_code}.json"
    ),
}
PROVINCE_CODES = ["08", "17", "25", "43"]
# election days, by election identifier
ELECTION_DATES = {
    "G20151": "2015-12-20",
    "G20161": "2016-06-26",
    "G20191": "2019-04-28",
    "G20192": "2019-11-10",
    "G20231": "2023-07-23",
    "G20261": "2026-11-29",
    "A20151": "2015-09-27",
    "A20171": "2017-12-21",
    "A20211": "2021-02-14",
    "A20241": "2024-05-12",
}

# party harmonization
PARTY_FAMILIES_FILEPATH = (
    Path(__file__).resolve().parent.parent / "references" / "party-families.csv"
)
PARTIES = [
    "vox",
    "ac",
    "pxc",
    "salf",
    "pp",
    "cs",
    "junts",
    "cat_right_other",
    "jxsi",
    "psc",
    "comuns",
    "erc",
    "cup",
    "other",
]
# blocs may overlap (e.g., Aliança Catalana is both far right and Catalan right).
# Ciutadans is counted as Spanish right. Junts pel Sí (2015 Parlament) joined CDC and
# ERC, so it is not assigned to any bloc
PARTY_BLOCS = {
    "far_right": ["vox", "ac", "pxc", "salf"],
    "spanish_right": ["pp", "cs", "vox", "pxc", "salf"],
    "catalan_right": ["junts", "cat_right_other", "ac"],
    "right": ["pp", "cs", "vox", "pxc", "salf", "junts", "cat_right_other", "ac"],
}

# participation columns (Socrata name: our name)
PARTICIPATION_COLUMNS = {
    "cens_electoral": "electors",
    "votants": "voters",
    "vots_valids": "valid",
    "vots_blancs": "blank",
    "vots_nuls": "null",
    "vots_candidatures": "candidacies",
}

# Catastro INSPIRE download service: one ATOM feed per dataset and province, which
# links the zip file of each municipality
CATASTRO_ATOM_URL_TEMPLATES = {
    "buildings": (
        "https://www.catastro.hacienda.gob.es/INSPIRE/buildings/{province_code}/"
        "ES.SDGC.bu.atom_{province_code}.xml"
    ),
    "parcels": (
        "https://www.catastro.hacienda.gob.es/INSPIRE/CadastralParcels/"
        "{province_code}/ES.SDGC.CP.atom_{province_code}.xml"
    ),
}
# maximum distance (in meters) between two footprints for their walls to be considered
# shared, i.e., the stated accuracy of the footprints
SHARED_WALL_TOLERANCE = 0.1

# street network (OpenStreetMap): the extract of Catalonia by Geofabrik, reduced to the
# streets with these values of the `highway` tag, i.e., the streets and roads of the
# urban fabric (without motorways, ramps, service roads, tracks nor paths). ACHTUNG: the
# extract is updated daily, so the streets are those of the download date
OSM_PBF_URL = "https://download.geofabrik.de/europe/spain/cataluna-latest.osm.pbf"
STREET_HIGHWAY_VALUES = [
    "trunk",
    "primary",
    "secondary",
    "tertiary",
    "unclassified",
    "residential",
    "living_street",
    "pedestrian",
]
# everyday-use points of interest and transit stops (OpenStreetMap), grouped into
# mutually exclusive categories (excluding `leisure=swimming_pool` so private backyard
# pools are not counted as public recreation)
OSM_POI_CATEGORIES = [
    "retail",
    "food_drink",
    "civic",
    "health",
    "parks_sport",
    "office_craft",
    "transit",
]
OSM_DAILY_POI_CATEGORIES = ["retail", "food_drink", "civic", "health"]
OSM_SERVICE_PILLAR_CATEGORIES = [
    "retail",
    "food_drink",
    "civic",
    "health",
    "parks_sport",
    "transit",
]
OSM_NONRES_ENTROPY_CATEGORIES = [
    "retail",
    "food_drink",
    "civic",
    "health",
    "parks_sport",
    "office_craft",
]
OSM_POI_FOOD_DRINK_AMENITIES = [
    "cafe",
    "bar",
    "pub",
    "restaurant",
    "fast_food",
    "ice_cream",
    "biergarten",
]
OSM_POI_CIVIC_AMENITIES = [
    "school",
    "kindergarten",
    "college",
    "university",
    "library",
    "community_centre",
    "social_centre",
    "arts_centre",
    "theatre",
    "cinema",
    "townhall",
    "place_of_worship",
    "public_building",
    "youth_centre",
    "childcare",
    "music_school",
    "language_school",
]
OSM_POI_HEALTH_AMENITIES = [
    "pharmacy",
    "clinic",
    "hospital",
    "doctors",
    "dentist",
    "veterinary",
    "nursing_home",
    "social_facility",
]
OSM_POI_RETAIL_AMENITIES = ["marketplace", "bank", "post_office"]
OSM_POI_EXCLUDED_SHOPS = ["no", "vacant", "empty"]
OSM_POI_PARKS_SPORT_LEISURE = [
    "park",
    "playground",
    "garden",
    "pitch",
    "sports_centre",
    "fitness_centre",
    "recreation_ground",
    "track",
    "dog_park",
]
OSM_POI_RAIL_VALUES = ["station", "halt", "tram_stop", "subway_entrance"]
# exclude giant multipolygons (e.g., > 1 km2 parks) whose single representative point
# does not reflect walk-up access at their perimeter
OSM_POI_MAX_POLYGON_AREA = 1_000_000
# contextual morphometric characters: radius (in meters) of the neighbourhood of each
# building, i.e., a short walk, and size (in meters) of the cells of the grid where the
# dwellings and street nodes are counted
MORPHOMETRIC_RADIUS = 500
MORPHOMETRIC_RESOLUTION = 50

# census sections (INE): one file for all of Spain as of January 1 of each year
INE_SECTIONS_URL_TEMPLATE = (
    "https://www.ine.es/prodyser/cartografia/seccionado_{year}.zip"
)
# ACHTUNG: www.ine.es does not serve the intermediate certificate of its chain, so it is
# downloaded from the issuer (FNMT) to verify the connection
INE_INTERMEDIATE_CERT_URL = "http://www.cert.fnmt.es/certs/ACCOMP.crt"
INE_INTERMEDIATE_CERT_HASH = (
    "sha256:f038421f07f20d63a20d3691e5a178ab8459ebe570c1647b7690554ef23876ab"
)
# timeout (in seconds) of the downloads from www.ine.es
INE_TIMEOUT = 300
# minimum share of the dwellings of a section (in either year) that must lie in another
# section for both to be merged into the same spatial unit
MIN_DWELLING_OVERLAP = 0.05

# projected CRS of the outputs (that of the Catastro data in Catalonia)
CRS = "epsg:25831"

# INEbase tables, served as CSV files in long format, i.e., one column per dimension and
# the values in the last column
INE_TABLE_URL_TEMPLATE = "https://www.ine.es/jaxiT3/files/t/es/csv_bdsc/{table_id}.csv"
# datasets made of several INEbase tables, by territorial unit and year. For each table,
# either one identifier per province (`table_ids`) or a single national one
# (`table_id`), the labels of the rows to keep (`filters`), and the dimension whose
# labels become the columns of the dataset (and their names)
_SEX_TOTAL_FILTERS = {"Sexo": "Total"}
_AGE_COLUMNS = {
    **{
        f"De {age} a {age + 4} años": f"age_{age}_{age + 4}" for age in range(0, 100, 5)
    },
    "100 y más años": "age_100_plus",
}
INE_DATASETS = {
    # annual census (as of January 1 of each year, with the sections in force at that
    # date), 2021 onwards
    "section-census": {
        "level": "Secciones",
        "index_name": "cusec",
        "tables": [
            {
                "table_ids": {"08": 69126, "17": 69174, "25": 69202, "43": 69266},
                "filters": _SEX_TOTAL_FILTERS,
                "dimension": "Nacionalidad",
                "columns": {
                    "Total": "population",
                    "Española": "spanish",
                    "Extranjera": "foreign",
                },
            },
            {
                "table_ids": {"08": 69127, "17": 69175, "25": 69203, "43": 69267},
                "filters": _SEX_TOTAL_FILTERS,
                "dimension": "Lugar de nacimiento",
                "columns": {"España": "born_spain", "Extranjero": "born_abroad"},
            },
            {
                "table_ids": {"08": 69128, "17": 69176, "25": 69204, "43": 69268},
                "filters": _SEX_TOTAL_FILTERS,
                "dimension": "Relación entre lugar de nacimiento y lugar de residencia",
                "columns": {
                    "Mismo municipio al de residencia": "born_same_mun",
                    "Distinto municipio de la misma provincia": "born_same_province",
                    "Distinta provincia de la misma comunidad": "born_same_region",
                    "Distinta comunidad": "born_other_region",
                },
            },
            {
                "table_ids": {"08": 69129, "17": 69177, "25": 69205, "43": 69269},
                "filters": _SEX_TOTAL_FILTERS,
                "dimension": "Edad",
                "columns": _AGE_COLUMNS,
            },
        ],
    },
    # household income distribution atlas (ADRH), 2015 onwards. ACHTUNG: the year is
    # that of the income, and the sections are those in force on January 1 of the next
    # year
    "section-income": {
        "level": "Secciones",
        "index_name": "cusec",
        "tables": [
            {
                "table_ids": {"08": 30896, "17": 31016, "25": 31079, "43": 31223},
                "dimension": "Indicadores de renta media y mediana",
                "columns": {
                    "Renta neta media por persona": "net_income_per_person",
                    "Renta neta media por hogar": "net_income_per_household",
                    "Media de la renta por unidad de consumo": (
                        "mean_income_per_consumption_unit"
                    ),
                    "Mediana de la renta por unidad de consumo": (
                        "median_income_per_consumption_unit"
                    ),
                    "Renta bruta media por persona": "gross_income_per_person",
                    "Renta bruta media por hogar": "gross_income_per_household",
                },
            },
            {
                "table_ids": {"08": 30904, "17": 31024, "25": 31087, "43": 31231},
                "dimension": "Indicadores demográficos",
                "columns": {
                    "Edad media de la población": "mean_age",
                    "Porcentaje de población menor de 18 años": "pct_under_18",
                    "Porcentaje de población de 65 y más años": "pct_65_plus",
                    "Tamaño medio del hogar": "household_size",
                    "Porcentaje de hogares unipersonales": (
                        "pct_single_person_households"
                    ),
                    "Población": "population",
                    "Porcentaje de población española": "pct_spanish",
                },
            },
        ],
    },
    # migrations between municipalities (by nationality) and from or to abroad (all
    # nationalities), 2021 onwards
    "municipality-migrations": {
        "level": "Municipios",
        "index_name": "mun_code",
        "tables": [
            {
                "table_id": 69743,
                "filters": {"Sexo": "Ambos sexos"},
                "dimension": "Nacionalidad",
                "columns": {"Española": "in_spanish", "Extranjero": "in_foreign"},
            },
            {
                "table_id": 69745,
                "filters": {"Sexo": "Ambos sexos"},
                "dimension": "Nacionalidad",
                "columns": {"Española": "out_spanish", "Extranjero": "out_foreign"},
            },
            {
                "table_id": 69696,
                "dimension": "Sexo",
                "columns": {"Ambos sexos": "in_abroad"},
            },
            {
                "table_id": 69711,
                "dimension": "Sexo",
                "columns": {"Ambos sexos": "out_abroad"},
            },
        ],
    },
    # mortality rates (deaths per 1000 inhabitants of each age group) by province,
    # 1991 onwards. Only the age groups of the electorate are kept
    "province-mortality": {
        "level": "Provincias",
        "index_name": "province_code",
        "tables": [
            {
                "table_id": 1467,
                "filters": {"Sexo": "Ambos sexos"},
                "dimension": "Edad",
                "columns": {
                    **{
                        f"De {age} a {age + 4} años": f"age_{age}_{age + 4}"
                        for age in range(15, 95, 5)
                    },
                    "95 y más años": "age_95_plus",
                },
            },
        ],
    },
}

# municipalities and comarques (Catalan open data portal)
MUNICIPALITIES_DATASET_ID = "9aju-tpwc"

# opinion surveys (Centre d'Estudis d'Opinió, CEO): accumulated microdata of the
# face-to-face political opinion barometer (BOP), 2014 onwards. Its universe is the
# electorate (Spanish citizens aged 18 or more living in Catalonia)
CEO_BOP_URL = (
    "https://documents.dadesobertes.gencat.cat/ceo/docs/"
    "microdades_anonimitzades_bop_presencial.csv"
)
# columns kept (CEO name: our name). Votes are the recoded variables, the recalled ones
# being those that include abstention ("_CENS")
CEO_BOP_COLUMNS = {
    "BOP_NUM": "wave",
    "ANY": "year",
    "MES": "month",
    "PONDERA": "weight",
    "EDAT": "age",
    "LLOC_NAIX": "birthplace",
    "RELACIO_HABITATGE": "tenure",
    "REC_CONGRES_VOT_CENS_R": "rec_congres",
    "INT_CONGRES_VOT_R": "int_congres",
    "REC_PARLAMENT_VOT_CENS_R": "rec_parlament",
    "INT_PARLAMENT_VOT_R": "int_parlament",
}
CEO_VOTE_COLUMNS = ["rec_congres", "int_congres", "rec_parlament", "int_parlament"]
# vote labels (of any election and wave) to harmonized parties (see `PARTIES`), plus
# "blank_other", "null" and "abstention". ACHTUNG: the CEO lumps blank votes with the
# parties that it does not list, e.g., SALF in the 29N-2026 Congrés election
CEO_VOTE_LABELS = {
    "VOX": "vox",
    "Aliança Catalana": "ac",
    "PP": "pp",
    "C's": "cs",
    "Ciutadans/Ciudadanos": "cs",
    "CiU": "junts",
    "CDC": "junts",
    "Democràcia i Llibertat": "junts",
    "Junts per Catalunya": "junts",
    "Junts pel Sí": "jxsi",
    "PSC": "psc",
    "PSC-PSOE": "psc",
    "PSC/PSOE": "psc",
    "ICV-EUiA": "comuns",
    "Catalunya sí que es pot": "comuns",
    "Comuns": "comuns",
    "Comuns Sumar": "comuns",
    "En Comú Podem Sumar": "comuns",
    "Sumar - En Comú Podem": "comuns",
    "ERC": "erc",
    "CUP": "cup",
    "Altres blanc": "blank_other",
    "Nul": "null",
    "No va votar": "abstention",
    "No votaria": "abstention",
}
CEO_BIRTHPLACE_LABELS = {
    "Catalunya": "catalonia",
    "Altres comunitats autònomes": "rest_of_spain",
    "Fora d'Espanya": "abroad",
    "Unió Europea": "abroad",
    "Resta del món": "abroad",
}
CEO_TENURE_LABELS = {
    "És propietari/ària, pagant hipoteca": "owner_mortgage",
    "És propietari/ària, amb l’habitatge ja pagat": "owner_outright",
    "És propietari/ària, havent rebut l’habitatge en herència o donació": (
        "owner_outright"
    ),
    "És llogater/a": "renter",
    "Comparteix habitatge (lloguer compartit)": "renter",
    "Viu en un habitatge propietat dels seus pares (o altres familiars o amics)": (
        "family"
    ),
    (
        "Viu en un habitatge que tenen llogat els seus pares "
        "(o altres familiars o amics)"
    ): "family",
}
# labels that become missing values: non-responses and other tenures
CEO_MISSING_LABELS = [" ", "No ho sap", "No contesta", "Altres"]

# typology (Catastro buildings). Buildings with one dwelling are single-family, and
# they are traditional (village houses, farmhouses) if built before the suburban era,
# otherwise detached if they share less than a given share of their perimeter with other
# footprints and attached (terraced) if not. Multi-family buildings are high-rise above
# a number of floors, and low-rise condominiums with a pool on the plot up to another
BUILDING_TYPES = [
    "sf_detached",
    "sf_attached",
    "sf_traditional",
    "mf_pool",
    "mf_compact",
    "mf_high",
]
BUILDING_ARCHETYPES = [
    "sf_traditional",
    "sf_detached",
    "sf_attached",
    "mf_pool",
    "mf_historic",
    "mf_1950_79",
    "mf_1980_plus",
    "mf_high",
]
# six data-driven urban fabric clusters (pure morphology K-means across all units)
MORPH_CLUSTERS = [
    "historic_core",
    "compact_60_70",
    "recent_periphery",
    "traditional_village",
    "pool_blocks",
    "isolated_urbanization",
]
MAX_HISTORIC_MF_YEAR = 1950
MIN_RECENT_MF_YEAR = 1980
MAX_DETACHED_SHARED_WALL_RATIO = 0.1
MIN_SUBURBAN_YEAR = 1960
MAX_LOW_RISE_FLOORS = 4
MIN_HIGH_RISE_FLOORS = 8
# unit types, by the share of dwellings of each building type (at the start of the
# compared period): urbanizations (suburban single-family), villages (any single-family)
# and mixed (suburban single-family above a lower share), the rest being compact
SUBURBAN_BUILDING_TYPES = ["sf_detached", "sf_attached"]
SINGLE_FAMILY_BUILDING_TYPES = ["sf_detached", "sf_attached", "sf_traditional"]
UNIT_TYPES = ["urbanization", "mixed", "village", "compact"]
MIN_URBANIZATION_SHARE = 0.75
MIN_MIXED_SHARE = 0.25
# units with fewer electors (in any of the compared elections) are dropped
MIN_UNIT_ELECTORS = 200

# churn: factor that scales the migration rates between municipalities, used if the
# arrivals of the units are not provided (1 assumes that there are no moves within
# municipalities nor from or to abroad)
MIGRATION_FACTOR = 1
# otherwise, the factor of each unit adds the moves within its municipality that cross
# its boundary. The share of the moves within the municipality into a unit that come
# from the unit itself is (P / M) ** kappa, with P and M the Spanish populations of the
# unit and of its municipality: 0 means that all of them do (factor 1) and 1 that
# destinations are random within the municipality (an upper bound if moves decay with
# distance). The value is calibrated with the moves between the neighbourhoods of
# Barcelona and L'Hospitalet de Llobregat in `notebooks/migration-factor.ipynb`
MIGRATION_KAPPA = 0.38

# census 2021 by the Statistical Institute of Catalonia (Idescat, Taules API v2):
# residents by year of arrival at their dwelling and at their municipality. By section
# only for all nationalities, and by nationality only for municipalities above a size.
# ACHTUNG: the API serves at most about 20,000 values per request, i.e., four categories
# of the year of arrival (three years and the total) for the sections of Catalonia
IDESCAT_TAULES_URL = "https://api.idescat.cat/taules/v2"
IDESCAT_ARRIVALS_TABLES = {
    "sec": {"dwelling": "censph/7725/19859", "municipality": "censph/7570/19863"},
    "mun": {"dwelling": "censph/7729/19962", "municipality": "censph/7572/19950"},
}
IDESCAT_NATIONALITIES = {"ESPA": "spanish", "ESTR": "foreign"}
# year of the census (and of its sections, as of January 1), and years of arrival that
# count as recent (at most three, see above)
ARRIVALS_YEAR = 2021
ARRIVALS_RECENT_YEARS = [2018, 2019, 2020]
# main dwellings by tenure regime (census 2021, Idescat), by census section (four
# categories fit under the ~20,000-value limit of the API; excludes small municipalities
# under 500 inhabitants where section tables are not published)
IDESCAT_TENURE_TABLE = "censph/310/20419"
IDESCAT_TENURE_CATEGORIES = {
    "PROPERTY": "owned",
    "RENTAL": "rented",
    "OTH": "other",
    "TOTAL": "total",
}

# moves into and out of the sub-city districts (Urban Audit) of large Spanish cities
# (INE, EMCR), by birthplace and age group, 2021 onwards. In Catalonia, the
# neighbourhoods of Barcelona and L'Hospitalet de Llobregat
INE_SCD_MIGRATIONS_TABLE_ID = 76268
INE_SCD_MIGRATIONS_BIRTHPLACES = {"Total": "total", "España": "spain"}
INE_SCD_MIGRATIONS_INDICATORS = {
    "Residen en la misma área submunicipal": "stay",
    "Entradas procedentes del mismo municipio y distinta área submunicipal": (
        "in_same_mun"
    ),
    "Entradas procedentes de la misma provincia y distinto municipio": (
        "in_same_province"
    ),
    "Entradas procedentes de España desde distinta provincia": "in_other_province",
    # ACHTUNG: the label has two spaces
    "Entradas procedentes  del extranjero": "in_abroad",
    "Salidas con destino en el mismo municipio y distinta área submunicipal": (
        "out_same_mun"
    ),
    "Salidas con destino en la misma provincia y distinto municipio": (
        "out_same_province"
    ),
    "Salidas con destino en España a distinta provincia": "out_other_province",
    "Salidas con destino en el extranjero": "out_abroad",
}

# downloads
POOCH_KWARGS = {}
