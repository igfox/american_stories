# American Stories

Generate demographically plausible character profiles from real U.S. Census microdata. Each character comes with a name, occupation, finances, and daily routine — all statistically grounded in public survey data.

## Quick Start

```bash
# Clone and set up
git clone https://github.com/igfox/american_stories.git
cd american_stories
python setup_project.py

# Generate characters
python main.py
```

## Setup

### Automated (recommended)

```bash
python setup_project.py
```

This will:
1. Create a virtual environment (`.venv/`)
2. Install Python dependencies
3. Prompt for your [IPUMS API key](https://account.ipums.org/api_keys) and save it to `.env`
4. Create the `data/` directory structure
5. Download freely available datasets (ATUS, SCF, Census surnames, SSA baby names)
6. Print instructions for datasets that require manual download

Use `--skip-data` to skip dataset downloads:

```bash
python setup_project.py --skip-data
```

### Manual

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Unix:    source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Edit .env and add your IPUMS API key
```

Then download IPUMS census data:

```bash
python -m src.ipums_downloader download
```

## Usage

```bash
python main.py                      # Generate 3 random characters
python main.py -n 10                # Generate 10 characters
python main.py --state California   # Filter by state
python main.py --min-age 25 --max-age 40  # Age range
python main.py --sex female         # Filter by sex
python main.py --employed           # Only employed characters
python main.py --seed 42            # Reproducible output
python main.py --json               # JSON output
python main.py --no-atus            # Disable time-use enrichment
python main.py --no-scf             # Disable financial enrichment
python main.py --no-names           # Disable name generation
python main.py --data-file path/to/data.dat.gz  # Custom IPUMS file
```

## Data Sources

| Dataset | Source | Auto-download | Description |
|---------|--------|:---:|-------------|
| ACS/Census | [IPUMS USA](https://usa.ipums.org/) | Via API* | Core demographics (age, race, occupation, income, etc.) |
| ATUS | [BLS](https://www.bls.gov/tus/) | Yes | Daily time-use diaries (2019-2023) |
| SCF | [Federal Reserve](https://www.federalreserve.gov/econres/scfindex.htm) | Yes | Household financial profiles (2022) |
| Surnames | [Census Bureau](https://www.census.gov/topics/population/genealogy/data/2010_surnames.html) | Yes | Surname frequency by race/ethnicity |
| Baby Names | [SSA](https://www.ssa.gov/oact/babynames/) | Yes | First name frequency by sex (1880-present) |
| First Names | [Harvard Dataverse](https://dataverse.harvard.edu/dataset.xhtml?persistentId=doi:10.7910/DVN/SGKW0K) | No | First name distributions by race/ethnicity |
| O\*NET | [O\*NET Resource Center](https://www.onetcenter.org/database.html) | No | Occupation details (tasks, skills, work context) |

\* Requires free IPUMS account and API key.

## Project Structure

```
american_stories/
├── main.py                  # CLI entry point
├── setup_project.py         # Automated setup script
├── requirements.txt         # Python dependencies
├── pyproject.toml           # PEP 621 project metadata
├── .env.example             # Environment variable template
├── src/
│   ├── character_generator.py   # Core profile sampling and generation
│   ├── code_mappings.py         # IPUMS code-to-label lookups
│   ├── name_enrichment.py       # Demographically appropriate names
│   ├── onet_enrichment.py       # O*NET occupation enrichment
│   ├── atus_enrichment.py       # Time-use enrichment (BLS ATUS)
│   ├── scf_enrichment.py        # Financial enrichment (Fed SCF)
│   └── ipums_downloader.py      # IPUMS API integration
└── data/                        # Downloaded datasets (git-ignored)
    ├── atus/                    # ATUS time-use data
    ├── scf/                     # SCF financial data
    ├── names/                   # Name datasets
    └── onet/                    # O*NET occupation database
```
