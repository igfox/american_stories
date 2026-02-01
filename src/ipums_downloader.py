"""
IPUMS USA data downloader for American Stories character generator.

Downloads census/ACS microdata with core demographic variables.
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from ipumspy import IpumsApiClient, MicrodataExtract, readers

load_dotenv()

# Core demographic variables for character generation
CORE_VARIABLES = [
    # Geographic
    "STATEFIP",    # State FIPS code
    "METRO",       # Metropolitan status
    "REGION",      # Census region

    # Demographics
    "AGE",         # Age
    "SEX",         # Sex
    "RACE",        # Race
    "HISPAN",      # Hispanic origin
    "MARST",       # Marital status
    "BIRTHYR",     # Birth year

    # Household
    "RELATE",      # Relationship to household head
    "FAMSIZE",     # Family size
    "NCHILD",      # Number of own children in household
    "HHTYPE",      # Household type

    # Education
    "EDUC",        # Educational attainment
    "EDUCD",       # Educational attainment (detailed)

    # Employment
    "EMPSTAT",     # Employment status
    "OCC",         # Occupation
    "IND",         # Industry
    "CLASSWKR",    # Class of worker
    "INCTOT",      # Total personal income
    "INCWAGE",     # Wage and salary income

    # Migration
    "BPL",         # Birthplace
    "CITIZEN",     # Citizenship status
    "YRSUSA1",     # Years in the United States
]

# Use most recent ACS 5-year sample for robust estimates
DEFAULT_SAMPLE = "us2022a"  # 2022 ACS


def get_api_key() -> str:
    """Get IPUMS API key from environment."""
    key = os.environ.get("IPUMS_API_KEY")
    if not key:
        raise ValueError(
            "IPUMS_API_KEY environment variable not set.\n"
            "Get your key at: https://account.ipums.org/api_keys"
        )
    return key


def create_extract(
    description: str = "American Stories character generator",
    samples: list[str] | None = None,
    variables: list[str] | None = None,
) -> MicrodataExtract:
    """
    Create an IPUMS USA extract definition.

    Args:
        description: Description for the extract
        samples: List of sample IDs (default: 2022 ACS)
        variables: List of variable names (default: CORE_VARIABLES)

    Returns:
        MicrodataExtract object ready for submission
    """
    samples = samples or [DEFAULT_SAMPLE]
    variables = variables or CORE_VARIABLES

    return MicrodataExtract(
        collection="usa",
        description=description,
        samples=samples,
        variables=variables,
    )


def download_extract(
    output_dir: Path | str = "data",
    extract: MicrodataExtract | None = None,
) -> Path:
    """
    Submit and download an IPUMS USA extract.

    Args:
        output_dir: Directory to save the downloaded data
        extract: Extract definition (default: core demographic variables)

    Returns:
        Path to downloaded data file
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    api_key = get_api_key()
    client = IpumsApiClient(api_key)

    extract = extract or create_extract()

    print(f"Submitting extract: {extract.description}")
    print(f"Samples: {extract.samples}")
    print(f"Variables: {len(extract.variables)} variables")

    # Submit the extract request
    client.submit_extract(extract)
    print(f"Extract submitted. ID: {extract.extract_id}")

    # Wait for completion
    print("Waiting for extract to complete...")
    client.wait_for_extract(extract, timeout=3600)

    # Download the data
    print("Downloading...")
    client.download_extract(extract, download_dir=output_dir)

    # Find the downloaded file
    data_files = list(output_dir.glob("*.dat.gz")) + list(output_dir.glob("*.csv.gz"))
    if not data_files:
        raise FileNotFoundError(f"No data files found in {output_dir}")

    data_file = data_files[0]
    print(f"Downloaded: {data_file}")

    return data_file


def load_ipums_data(data_file: Path | str, ddi_file: Path | str | None = None):
    """
    Load downloaded IPUMS data into a pandas DataFrame.

    Args:
        data_file: Path to the data file (.dat.gz or .csv.gz)
        ddi_file: Path to the DDI codebook (.xml). If None, looks for it
                  in the same directory with matching name.

    Returns:
        pandas DataFrame with the microdata
    """
    data_file = Path(data_file)

    if ddi_file is None:
        # Look for DDI file with same base name
        ddi_candidates = list(data_file.parent.glob("*.xml"))
        if not ddi_candidates:
            raise FileNotFoundError(
                f"No DDI file found in {data_file.parent}. "
                "Download the DDI codebook with your extract."
            )
        ddi_file = ddi_candidates[0]

    ddi_file = Path(ddi_file)
    print(f"Loading data from {data_file}")
    print(f"Using DDI codebook: {ddi_file}")

    ddi = readers.read_ipums_ddi(ddi_file)
    df = readers.read_microdata(ddi, data_file)

    print(f"Loaded {len(df):,} records with {len(df.columns)} variables")
    return df


if __name__ == "__main__":
    # Example usage
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "download":
        data_file = download_extract()
        print(f"\nData saved to: {data_file}")
        print("Run 'python -m src.character_generator' to generate characters")
    else:
        print("IPUMS USA Downloader for American Stories")
        print("=" * 50)
        print("\nUsage:")
        print("  python -m src.ipums_downloader download")
        print("\nRequired:")
        print("  Set IPUMS_API_KEY environment variable")
        print("  Get your key at: https://account.ipums.org/api_keys")
        print("\nCore variables included:")
        for var in CORE_VARIABLES:
            print(f"  - {var}")
