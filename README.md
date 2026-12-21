[![GitHub license](https://img.shields.io/github/license/martibosch/catalan-sprawl-vote.svg)](https://github.com/martibosch/catalan-sprawl-vote/blob/main/LICENSE)

**AI;DR: this computational pipeline was built with AI coding agents (under human direction and review).**

# Catalan sprawl vote

Did Catalan urbanizations turn right, or did right-wing voters move in? Section-level analysis of electoral change and built form in Catalonia.

## Requirements

The only requirement is to [install pixi](https://pixi.sh/latest/installation). Then install the project environment:

```bash
pixi install
```

## Workflow

The whole workflow is orchestrated with snakemake:

```bash
pixi run snakemake -c4 --keep-going
```

Election results by census section are retrieved from the [Catalan open data portal](https://analisi.transparenciacatalunya.cat) (datasets `ntc4-rnwr` and `irrv-2mfc`). The 29N-2026 Congrés election is not yet in the portal, so its provisional count by section is taken from [mapaelectoral.es](https://mapaelectoral.es) (Nacho G. del Álamo, CC BY 4.0), which aggregates the polling-station files of the Spanish Ministry of the Interior. Candidacies are mapped to harmonized parties in [`references/party-families.csv`](references/party-families.csv), which must be extended whenever an election is added to `ELECTION_SECTION_YEARS` in the `Snakefile`.

Buildings are retrieved from the [Catastro INSPIRE download service](https://www.catastro.hacienda.gob.es/webinspire/index.html) (© Dirección General del Catastro). The buildings and parcels of each municipality (947 in Catalonia) are downloaded to a temporary directory, aggregated into one point per building with dwellings (year of construction, use, dwellings, floors, footprint and parcel area, shared walls and pools), and removed. Only the merged result is kept (`data/processed/buildings.parquet`).

The street network and everyday-use points of interest are retrieved from [OpenStreetMap](https://www.openstreetmap.org/copyright) (© OpenStreetMap contributors, ODbL), through the extract of Catalonia by [Geofabrik](https://download.geofabrik.de), which is downloaded to a temporary directory, reduced to the dead ends and intersections of the streets (`STREET_HIGHWAY_VALUES` in [`settings.py`](catalan_sprawl_vote/settings.py)) with their degree (`street-nodes.parquet`) and to everyday-use amenities and transit stops (`pois.parquet`), and removed. The neighbourhood of each building, i.e., within 500 m, is then characterized by its density of dwellings and intersections and its shares of dead ends and four-way intersections (`building-context.parquet`), as well as nearby amenities and transit stops (`building-pois.parquet`), counted on a 50 m grid (`MORPHOMETRIC_RADIUS` and `MORPHOMETRIC_RESOLUTION`).

Census sections are retrieved from the [INE digital cartography](https://www.ine.es/ss/Satellite?L=es_ES&c=Page&cid=1259952026632&p=1259952026632&pagename=ProductosYServicios%2FPYSLayout) (as of January 1 of each year). The file of all of Spain is downloaded to a temporary directory, filtered to Catalonia and removed. Each election is mapped to the year whose section codes match its results (`ELECTION_SECTION_YEARS` in the `Snakefile`), and each building is assigned to its section in each of these years. Since sections are split and merged over time, the sections of the elections compared in the analysis (`UNIT_SETS` in the `Snakefile`) are grouped into stable spatial units: two sections of different elections are merged when they share at least 5% of the dwellings of either of them, and all the sections of a district are merged when the codes of an election do not match those of its year. The unit of each section of each election is in `data/processed/units/{unit_set}.csv`.

Demographic data are retrieved from [INEbase](https://www.ine.es/dyngs/INEbase/listaoperaciones.htm) tables (`INE_DATASETS` in [`settings.py`](catalan_sprawl_vote/settings.py)), which are downloaded, reduced to Catalonia and removed:

- `section-census.csv`: population by nationality, birthplace and five-year age group, by section, from the annual census (2021 onwards, as of January 1 of each year, with the sections in force at that date).
- `section-income.csv`: income and demographic indicators by section, from the household income distribution atlas (ADRH, 2015 onwards). The year is that of the income, and the sections are those in force on January 1 of the next year.
- `municipality-migrations.csv`: migrations between municipalities (by nationality) and from or to abroad, by municipality (2021 onwards).
- `province-mortality.csv`: mortality rates by five-year age group, by province (1991 onwards).
- `scd-migrations.csv`: moves into and out of the neighbourhoods (Urban Audit sub-city districts) of 17 large Spanish cities, including Barcelona and L'Hospitalet de Llobregat, by origin and destination (same city, same province, rest of Spain, abroad), for all residents and those born in Spain (2021 onwards).

Residents who arrived at their dwelling and at their municipality in 2018–2020 and housing tenure regimes are retrieved from the 2021 census tables of [Idescat](https://www.idescat.cat/pub/?id=censph) (Taules API v2, `IDESCAT_ARRIVALS_TABLES` and `IDESCAT_TENURE_TABLE` in [`settings.py`](catalan_sprawl_vote/settings.py)): recent arrivals by section for all nationalities (`section-arrivals.csv`) and by municipality and nationality (`municipality-arrivals.csv`), and housing tenure by section (`section-tenure.csv`).

The comarca of each municipality (`municipalities.csv`) is retrieved from the Catalan open data portal (dataset `9aju-tpwc`), and the accumulated microdata of the face-to-face political opinion barometer of the [Centre d'Estudis d'Opinió](https://ceo.gencat.cat) (2014 onwards) are downloaded, reduced to the respondents' weight, age, birthplace, tenure and recalled and intended votes (mapped to harmonized parties) and removed (`ceo-bop.csv`).

For each set of units:

- `unit-typologies/{unit_set}.csv`: built form of each unit at the first election of the set. Residential buildings are classified as single-family (detached, attached or traditional, i.e., built before 1960) or multi-family (low-rise with a pool, compact or high-rise), and units are urbanizations if at least 75% of their dwellings are in suburban single-family buildings, villages if at least 75% are in any single-family building, mixed if at least 25% are in suburban single-family buildings and compact otherwise (thresholds in [`settings.py`](catalan_sprawl_vote/settings.py)).
- `unit-panels/{unit_set}.csv`: election results (parties and blocs), census and income of each unit at each election.
- `unit-arrivals/{unit_set}.csv` (only for the analysis windows): Spanish nationals and their recent arrivals at their dwelling and at their municipality. The arrivals of the Spanish nationals of each section are estimated from those of all residents, assuming that the arrival rates of foreign nationals are those of Spanish ones times the ratio between both in the municipality, and split among the units by the dwellings of their buildings.
- `unit-tenure/{unit_set}.csv`: housing tenure (owner-occupied, rented and other) harmonized to the spatial units of the headline window.

The analysis notebooks are executed with papermill into `notebooks/output/`, and write their tables to `data/processed/results/`:

- [`migration-factor.ipynb`](notebooks/migration-factor.ipynb): calibration of the migration factor, which scales the municipal migration rates of each unit to add the moves within its municipality that cross its boundary. The factor of a unit is 1 + (D / A − 1)(1 − (P / M)^κ), where D / A is the ratio between the recent arrivals of its Spanish nationals at their dwelling and at their municipality, and (P / M)^κ the share of the moves within the municipality into the unit that come from the unit itself (P and M being the Spanish populations of the unit and its municipality). κ (`MIGRATION_KAPPA` in [`settings.py`](catalan_sprawl_vote/settings.py)) is calibrated by comparing the moves between the neighbourhoods of Barcelona and L'Hospitalet de Llobregat (INE) with all the moves within these cities (Idescat).
- [`window.ipynb`](notebooks/window.ipynb), for the Congrés 2023→2026 and Parlament 2021→2024 windows (`WINDOWS` in the `Snakefile`): shift of each bloc by unit type, turnover of the electorate (deaths and out-migrants estimated from age structures, provincial mortality and municipal migration rates scaled by the migration factor of each unit, with κ = 0, i.e., only moves between municipalities, the calibrated κ and κ = 1; newcomers from the change of the electorate), and its decomposition into conversion and composition with bounds and breakdown points (S1), a zero-churn extrapolation (S2) and a demographic standardization with CEO group rates (S3).
- [`event-study.ipynb`](notebooks/event-study.ipynb): excess shift of each unit type since 2015 at every election, splitting urbanizations by the growth of their electorate (S4).
- [`geography.ipynb`](notebooks/geography.ipynb): shares of Junts, the Spanish right and other parties by unit type at every election since 2015, and their difference with the compact units of the same municipality (municipality fixed effects).
- [`morphology.ipynb`](notebooks/morphology.ipynb): pure-morphology K-means clustering (`k = 6`) of Catalan stable electoral units using Catastro building traits and 500 m OpenStreetMap context and amenities, followed by per-cluster conversion-vs.-composition breakdown (S1), section-level housing tenure and income controls (Idescat 2021 census), and 2015–2026 electoral trajectories (`results/morphology/*.csv`).

The figures and map data are exported to `data/processed/viz/`:

- [`figures.ipynb`](notebooks/figures.ipynb): interactive Vega-Lite charts (`charts/*.vl.json`, made with Altair with their data inlined), static 6-panel cluster map (`charts/cluster-maps.png`), compact GeoJSON of the 6-cluster units (`clusters-map.geojson`), and map configuration (`map.json`).

[`viz/index.html`](viz/index.html) previews the charts and interactive map with vega-embed and MapLibre ([`viz/viz.js`](viz/viz.js) and [`viz/viz.css`](viz/viz.css)). Serve the repository with `pixi run serve-viz` and open <http://127.0.0.1:8000/viz/>.

## Acknowledgments

- Based on the [cookiecutter-data-snake :snake:](https://github.com/martibosch/cookiecutter-data-snake) template for reproducible data science.
