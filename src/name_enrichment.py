"""
Name generation enrichment for American Stories character generator.

Generates culturally appropriate first and last names conditioned on
demographics (race, ethnicity, sex, birth year) using Harvard Dataverse
first name distributions and Census 2010 surname distributions.
"""

import io
import sys
import zipfile
from pathlib import Path

import pandas as pd
import requests

NAME_DIR = Path(__file__).parent.parent / "data" / "names"
FIRST_NAMES_PATH = NAME_DIR / "first_names.parquet"
SURNAMES_PATH = NAME_DIR / "surnames.parquet"

# Census 2010 Surname File
CENSUS_SURNAMES_URL = "https://www2.census.gov/topics/genealogy/2010surnames/names.zip"

# SSA Baby Names
SSA_NAMES_URL = "https://www.ssa.gov/oact/babynames/names.zip"
SSA_NAMES_PATH = NAME_DIR / "ssa_names.parquet"

# Harvard Dataverse First Names
# Note: This requires manual download or dataverse API.
# Direct download URLs are not stable, so we provide instructions.
HARVARD_DOI = "doi:10.7910/DVN/SGKW0K"
HARVARD_INSTRUCTIONS = """
To download Harvard Dataverse first names data:
1. Visit: https://dataverse.harvard.edu/dataset.xhtml?persistentId=doi:10.7910/DVN/SGKW0K
2. Download the file 'first_race.csv' (or similar first name race distribution file)
3. Save to: {output_dir}/raw/first_names_harvard.csv

Alternatively, use the dataverse API or manually place the CSV in the expected location.
"""


def download_ssa_names(output_dir: Path = NAME_DIR) -> Path:
    """
    Download SSA baby names and aggregate across all years.

    Returns:
        Path to the processed SSA names parquet file.
    """
    raw_dir = output_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    print("Downloading SSA baby names...")
    headers = {"User-Agent": "AmericanStories/1.0 (research project)"}
    resp = requests.get(SSA_NAMES_URL, headers=headers, timeout=120)
    resp.raise_for_status()

    # Extract all year files from zip and aggregate
    all_data = []
    with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
        names = zf.namelist()
        print(f"  Zip contains {len(names)} files")

        # Process each year file (yob####.txt)
        year_files = [f for f in names if f.startswith("yob") and f.endswith(".txt")]

        for i, year_file in enumerate(year_files):
            if i % 20 == 0:  # Progress indicator
                print(f"  Processing file {i+1}/{len(year_files)}...", end="\r")

            year = int(year_file[3:7])  # Extract year from filename

            with zf.open(year_file) as f:
                df = pd.read_csv(f, names=["name", "sex", "count"])
                df["year"] = year
                all_data.append(df)

    print(f"\n  Loaded {len(year_files)} years of SSA data")

    # Combine all years
    combined = pd.concat(all_data, ignore_index=True)

    # Aggregate across years: sum counts by name+sex
    aggregated = combined.groupby(["name", "sex"], as_index=False)["count"].sum()

    # Normalize name to title case
    aggregated["name"] = aggregated["name"].str.title()

    print(f"  Aggregated to {len(aggregated):,} unique name+sex combinations")

    # Save as parquet
    aggregated.to_parquet(SSA_NAMES_PATH, index=False)
    print(f"Saved SSA names: {SSA_NAMES_PATH}")

    return SSA_NAMES_PATH


def download_census_surnames(output_dir: Path = NAME_DIR) -> Path:
    """
    Download Census 2010 surname file with race/ethnicity distributions.

    Returns:
        Path to the processed surname parquet file.
    """
    raw_dir = output_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    print("Downloading Census 2010 surnames...")
    headers = {"User-Agent": "AmericanStories/1.0 (research project)"}
    resp = requests.get(CENSUS_SURNAMES_URL, headers=headers, timeout=120)
    resp.raise_for_status()

    # Extract CSV from zip
    with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
        names = zf.namelist()
        print(f"  Zip contents: {names}")

        # Find the CSV file (should be Names_2010Census.csv or similar)
        csv_file = [f for f in names if f.endswith(".csv")][0]
        print(f"  Reading: {csv_file}")

        with zf.open(csv_file) as f:
            df = pd.read_csv(f, encoding="latin1")  # Census files use latin1

    print(f"  Loaded {len(df):,} surnames")

    # Normalize column names to lowercase
    df.columns = df.columns.str.lower()

    # Keep only necessary columns
    surname_cols = ["name", "pctwhite", "pctblack", "pctapi", "pctaian", "pct2prace", "pcthispanic"]
    available = [c for c in surname_cols if c in df.columns]
    df = df[available].copy()

    # Normalize name to title case
    df["name"] = df["name"].str.title()

    # Convert percentage columns to float
    pct_cols = ["pctwhite", "pctblack", "pctapi", "pctaian", "pct2prace", "pcthispanic"]
    for col in pct_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Save as parquet
    df.to_parquet(SURNAMES_PATH, index=False)
    print(f"Saved surnames: {SURNAMES_PATH}")
    print(f"  {len(df):,} surnames with race/ethnicity percentages")

    return SURNAMES_PATH


def download_harvard_first_names(output_dir: Path = NAME_DIR) -> Path:
    """
    Process Harvard Dataverse first names if available.

    Looks for first_raceNameProbs.csv or first_names_harvard.csv in the
    data/names directory.

    Returns:
        Path to the processed parquet file, or None if not found.
    """
    # Check for the file in the main names directory or raw subdirectory
    possible_paths = [
        output_dir / "first_raceNameProbs.csv",
        output_dir / "raw" / "first_names_harvard.csv",
        output_dir / "raw" / "first_raceNameProbs.csv",
    ]

    source_file = None
    for p in possible_paths:
        if p.exists():
            source_file = p
            break

    if not source_file:
        print("Harvard Dataverse first names data not found.")
        print("For now, using a simpler approach: generating first names from SSA data without race conditioning.")
        print("This is less accurate but requires no manual download.")
        return None

    # Process the Harvard data
    print(f"Loading Harvard first names from {source_file}...")
    df = pd.read_csv(source_file)

    print(f"  Loaded {len(df):,} first names")

    # Normalize column names
    df.columns = df.columns.str.lower()

    # Map Harvard Dataverse column names to standard names
    # Harvard format: name, whi, bla, his, asi, oth (probabilities, not percentages)
    column_map = {
        "whi": "pct_white",
        "bla": "pct_black",
        "his": "pct_hispanic",
        "asi": "pct_asian",
        "oth": "pct_other",
    }
    df.rename(columns=column_map, inplace=True)

    # Normalize name to title case
    if "name" in df.columns:
        df["name"] = df["name"].str.title()
    elif "firstname" in df.columns:
        df.rename(columns={"firstname": "name"}, inplace=True)
        df["name"] = df["name"].str.title()

    # Convert probability columns to numeric (already probabilities, no need to divide by 100)
    prob_cols = ["pct_white", "pct_black", "pct_hispanic", "pct_asian", "pct_other"]
    for col in prob_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Save as parquet
    df.to_parquet(FIRST_NAMES_PATH, index=False)
    print(f"Saved first names: {FIRST_NAMES_PATH}")

    return FIRST_NAMES_PATH


class NameEnricher:
    """Generates culturally appropriate names conditioned on demographics."""

    def __init__(self, use_simple_fallback: bool = True):
        """
        Initialize name enricher.

        Args:
            use_simple_fallback: If True and Harvard data is unavailable,
                use a simple sex-only name generator. If False, raise error.
        """
        self._surnames = self._load_surnames()
        self._ssa_names = self._load_ssa_names()
        self._first_names_race = self._load_first_names(use_simple_fallback)
        self._simple_mode = self._first_names_race is None

        # If we have both SSA and Harvard data, create a merged dataset
        if not self._simple_mode and self._ssa_names is not None:
            self._create_merged_first_names()

    def _load_surnames(self) -> pd.DataFrame:
        """Load Census surnames, downloading if needed."""
        if SURNAMES_PATH.exists():
            return pd.read_parquet(SURNAMES_PATH)
        print("Census surname data not found. Downloading...", file=sys.stderr)
        download_census_surnames()
        return pd.read_parquet(SURNAMES_PATH)

    def _load_first_names(self, use_simple_fallback: bool) -> pd.DataFrame | None:
        """Load Harvard first names, or return None for simple fallback."""
        if FIRST_NAMES_PATH.exists():
            return pd.read_parquet(FIRST_NAMES_PATH)

        # Try to download (will print instructions if manual download needed)
        result = download_harvard_first_names()

        if result and FIRST_NAMES_PATH.exists():
            return pd.read_parquet(FIRST_NAMES_PATH)

        if not use_simple_fallback:
            raise FileNotFoundError(
                "Harvard first names data not found. "
                "Please download manually or set use_simple_fallback=True."
            )

        # Use simple fallback
        print("Using simple first name generator (sex-based only, no race conditioning)", file=sys.stderr)
        return None

    def _load_ssa_names(self) -> pd.DataFrame | None:
        """Load SSA baby names, downloading if needed."""
        if SSA_NAMES_PATH.exists():
            return pd.read_parquet(SSA_NAMES_PATH)
        print("SSA baby names data not found. Downloading...", file=sys.stderr)
        download_ssa_names()
        if SSA_NAMES_PATH.exists():
            return pd.read_parquet(SSA_NAMES_PATH)
        return None

    def _create_merged_first_names(self):
        """Merge SSA (sex) and Harvard (race) data for two-stage filtering."""
        print("Merging SSA and Harvard first name data for sex+race filtering...", file=sys.stderr)

        # Inner join on name (case-insensitive)
        ssa = self._ssa_names.copy()
        harvard = self._first_names_race.copy()

        # Ensure consistent case
        ssa["name"] = ssa["name"].str.title()
        harvard["name"] = harvard["name"].str.title()

        # Merge
        merged = ssa.merge(harvard, on="name", how="inner")

        print(f"  Merged dataset: {len(merged):,} name+sex combinations with race data", file=sys.stderr)

        self._first_names_merged = merged

    def generate_name(
        self, sex: str, race_code: int, hispan_code: int, birth_year: int | None = None
    ) -> tuple[str, str]:
        """
        Generate (first_name, last_name) conditioned on demographics.

        Args:
            sex: "Male" or "Female"
            race_code: IPUMS RACE code
            hispan_code: IPUMS HISPAN code (0 = not Hispanic)
            birth_year: Year of birth (optional, for temporal accuracy)

        Returns:
            (first_name, last_name)
        """
        # Generate first name
        if self._simple_mode:
            first_name = self._generate_simple_first_name(sex)
        else:
            first_name = self._generate_first_name_weighted(sex, race_code, hispan_code)

        # Generate surname weighted by race/ethnicity
        surname = self._generate_surname_weighted(race_code, hispan_code)

        return (first_name, surname)

    def _generate_simple_first_name(self, sex: str) -> str:
        """Simple fallback: common first names by sex only."""
        # Hardcoded lists of common names (from SSA top 100)
        male_names = [
            "James", "Robert", "John", "Michael", "David", "William", "Richard", "Joseph",
            "Thomas", "Christopher", "Charles", "Daniel", "Matthew", "Anthony", "Mark",
            "Donald", "Steven", "Andrew", "Paul", "Joshua", "Kenneth", "Kevin", "Brian",
            "George", "Timothy", "Ronald", "Edward", "Jason", "Jeffrey", "Ryan", "Jacob",
            "Nicholas", "Eric", "Jonathan", "Stephen", "Larry", "Justin", "Scott", "Brandon",
            "Benjamin", "Samuel", "Raymond", "Gregory", "Alexander", "Patrick", "Frank",
            "Dennis", "Jerry", "Tyler", "Aaron", "Jose", "Adam", "Nathan", "Henry",
            "Douglas", "Zachary", "Peter", "Kyle", "Noah", "Ethan", "Jeremy", "Walter",
            "Christian", "Keith", "Roger", "Terry", "Austin", "Sean", "Gerald", "Carl",
        ]

        female_names = [
            "Mary", "Patricia", "Jennifer", "Linda", "Barbara", "Elizabeth", "Susan",
            "Jessica", "Sarah", "Karen", "Lisa", "Nancy", "Betty", "Margaret", "Sandra",
            "Ashley", "Kimberly", "Emily", "Donna", "Michelle", "Carol", "Amanda", "Melissa",
            "Deborah", "Stephanie", "Dorothy", "Rebecca", "Sharon", "Laura", "Cynthia",
            "Amy", "Kathleen", "Angela", "Shirley", "Brenda", "Emma", "Anna", "Pamela",
            "Nicole", "Samantha", "Katherine", "Christine", "Helen", "Debra", "Rachel",
            "Carolyn", "Janet", "Maria", "Catherine", "Heather", "Diane", "Olivia", "Julie",
            "Joyce", "Victoria", "Ruth", "Virginia", "Lauren", "Kathryn", "Judith", "Cheryl",
            "Megan", "Andrea", "Hannah", "Jacqueline", "Martha", "Madison", "Teresa", "Sophia",
        ]

        names = male_names if sex == "Male" else female_names
        return pd.Series(names).sample(1).iloc[0]

    def _generate_first_name_weighted(self, sex: str, race_code: int, hispan_code: int) -> str:
        """
        Generate first name with TWO-STAGE filtering: sex first, then race.

        This ensures names are BOTH sex-appropriate AND race-appropriate.
        """
        # Use merged dataset if available
        if hasattr(self, "_first_names_merged") and self._first_names_merged is not None:
            candidates = self._first_names_merged.copy()

            # Stage 1: Filter by sex
            sex_code = "M" if sex == "Male" else "F"
            candidates = candidates[candidates["sex"] == sex_code].copy()

            if len(candidates) == 0:
                # Fallback to SSA-only (sex-appropriate but not race-weighted)
                ssa_candidates = self._ssa_names[self._ssa_names["sex"] == sex_code].copy()
                if len(ssa_candidates) > 0:
                    # Weight by popularity
                    return ssa_candidates.sample(1, weights="count")["name"].iloc[0]
                return self._generate_simple_first_name(sex)

            # Stage 2: Weight by race
            race_weights = self._get_race_weight_columns(race_code, hispan_code, is_surname=False)

            candidates["weight"] = 0
            for col, weight in race_weights.items():
                if col in candidates.columns:
                    candidates["weight"] += candidates[col].fillna(0) * weight

            # Add popularity boost from SSA count
            if "count" in candidates.columns:
                # Normalize count to 0-1 range and add to weight
                candidates["weight"] += candidates["count"] / candidates["count"].max() * 0.1

            candidates = candidates[candidates["weight"] > 0]

            if len(candidates) == 0:
                # Fallback to SSA-only
                ssa_candidates = self._ssa_names[self._ssa_names["sex"] == sex_code].copy()
                return ssa_candidates.sample(1, weights="count")["name"].iloc[0]

            # Sample weighted by race + popularity
            sampled = candidates.sample(1, weights="weight")
            return sampled["name"].iloc[0]

        # Fallback if no merged data (Harvard-only, no sex filtering)
        # This is the old behavior - keep for backwards compatibility
        candidates = self._first_names_race.copy()
        race_weights = self._get_race_weight_columns(race_code, hispan_code, is_surname=False)

        candidates["weight"] = 0
        for col, weight in race_weights.items():
            if col in candidates.columns:
                candidates["weight"] += candidates[col].fillna(0) * weight

        candidates = candidates[candidates["weight"] > 0]

        if len(candidates) == 0:
            return self._generate_simple_first_name(sex)

        sampled = candidates.sample(1, weights="weight")
        return sampled["name"].iloc[0]

    def _generate_surname_weighted(self, race_code: int, hispan_code: int) -> str:
        """Generate surname weighted by race/ethnicity percentages."""
        # Get race weight columns
        race_weights = self._get_race_weight_columns(race_code, hispan_code, is_surname=True)

        # Compute combined weight
        surnames = self._surnames.copy()
        surnames["weight"] = 0
        for col, weight in race_weights.items():
            if col in surnames.columns:
                surnames["weight"] += surnames[col].fillna(0) * weight

        # Ensure positive weights
        surnames = surnames[surnames["weight"] > 0]

        if len(surnames) == 0:
            # Fallback to unweighted sampling
            return self._surnames.sample(1)["name"].iloc[0]

        # Sample weighted by race probability
        sampled = surnames.sample(1, weights="weight")
        return sampled["name"].iloc[0]

    def _get_race_weight_columns(
        self, race_code: int, hispan_code: int, is_surname: bool
    ) -> dict[str, float]:
        """
        Map IPUMS race/ethnicity to data column weights.

        Args:
            race_code: IPUMS RACE code
            hispan_code: IPUMS HISPAN code (0 = not Hispanic)
            is_surname: True for Census surname columns, False for Harvard first name columns

        Returns:
            Dict of {column_name: weight}
        """
        # Hispanic overrides race
        if hispan_code > 0:
            if is_surname:
                return {"pcthispanic": 1.0}
            else:
                return {"pct_hispanic": 1.0}

        # Non-Hispanic race categories
        if race_code == 1:  # White
            if is_surname:
                return {"pctwhite": 1.0}
            else:
                return {"pct_white": 1.0}

        if race_code == 2:  # Black
            if is_surname:
                return {"pctblack": 1.0}
            else:
                return {"pct_black": 1.0}

        if race_code in (4, 5, 6):  # Asian/Pacific Islander
            if is_surname:
                return {"pctapi": 1.0}
            else:
                return {"pct_asian": 1.0}

        if race_code == 3:  # American Indian/Alaska Native
            if is_surname:
                return {"pctaian": 1.0}
            else:
                return {"pct_other": 0.5, "pct_white": 0.5}  # Proxy

        if race_code == 7:  # Other race
            if is_surname:
                return {"pct2prace": 0.5, "pctwhite": 0.3, "pcthispanic": 0.2}
            else:
                return {"pct_other": 0.6, "pct_white": 0.4}

        # Fallback: proportional to US demographics
        if is_surname:
            return {
                "pctwhite": 0.6,
                "pctblack": 0.13,
                "pcthispanic": 0.18,
                "pctapi": 0.06,
                "pctaian": 0.01,
                "pct2prace": 0.02,
            }
        else:
            return {
                "pct_white": 0.6,
                "pct_black": 0.13,
                "pct_hispanic": 0.18,
                "pct_asian": 0.06,
                "pct_other": 0.03,
            }

    @staticmethod
    def format_full_name(first: str, last: str) -> str:
        """Format as 'First Last' with proper capitalization."""
        return f"{first.title()} {last.title()}"


if __name__ == "__main__":
    # Test the enricher
    enricher = NameEnricher()

    test_cases = [
        {"label": "White male", "sex": "Male", "race_code": 1, "hispan_code": 0, "birth_year": 1980},
        {"label": "Black female", "sex": "Female", "race_code": 2, "hispan_code": 0, "birth_year": 1995},
        {"label": "Hispanic male", "sex": "Male", "race_code": 1, "hispan_code": 4, "birth_year": 1990},
        {"label": "Asian female", "sex": "Female", "race_code": 4, "hispan_code": 0, "birth_year": 2000},
    ]

    for case in test_cases:
        label = case.pop("label")
        first, last = enricher.generate_name(**case)
        full_name = NameEnricher.format_full_name(first, last)
        print(f"{label}: {full_name}")
