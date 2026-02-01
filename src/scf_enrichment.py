"""
SCF (Survey of Consumer Finances) enrichment for American Stories character generator.

Downloads Federal Reserve SCF microdata and provides financial profiles
matched to character demographics. Adjusts dollar amounts for regional
cost-of-living using BEA Regional Price Parities.
"""

import io
import sys
import zipfile
from pathlib import Path

import pandas as pd
import requests

SCF_DIR = Path(__file__).parent.parent / "data" / "scf"
SCF_PROFILES_PATH = SCF_DIR / "scf_profiles.parquet"

# SCF 2022 Summary Extract (CSV inside zip)
SCF_URL = "https://www.federalreserve.gov/econres/files/scfp2022excel.zip"

# Financial variables to keep from SCF
FINANCIAL_VARS = [
    "NETWORTH",   # Net worth
    "INCOME",     # Total household income
    "LIQ",        # Liquid assets (checking + savings + CDs)
    "CHECKING",   # Checking account balance
    "SAVING",     # Savings account balance
    "IRAKH",      # IRA/Keogh accounts
    "THRIFT",     # 401(k)-type pension plans
    "HOUSES",     # Primary residence value
    "HOMEEQ",     # Home equity
    "VEHIC",      # Vehicle value
    "CCBAL",      # Credit card balance
    "EDN_INST",   # Student loan balance
    "DEBT",       # Total debt
    "ASSET",      # Total assets
]

# Demographic variables for matching
DEMO_VARS = [
    "Y1",         # Implicate number
    "WGT",        # Survey weight
    "AGE",        # Age of reference person
    "EDCL",       # Education category (1-4)
    "MARRIED",    # Marital status (1=married)
    "HHSEX",      # Sex of reference person
    "KIDS",       # Number of children
    "LF",         # Labor force participation
    "HOUSECL",    # Homeownership (1=owns)
    "INCCAT",     # Income percentile category
    "RACECL4",    # Race (4 categories)
]

# BEA Regional Price Parities — All Items, 2023
# Source: BEA Table SARPP, Dec 2024 release
# National average = 100.0
STATE_RPP = {
    "Alabama": 90.0,
    "Alaska": 101.7,
    "Arizona": 101.1,
    "Arkansas": 86.5,
    "California": 112.6,
    "Colorado": 101.4,
    "Connecticut": 103.7,
    "Delaware": 99.3,
    "District of Columbia": 110.8,
    "Florida": 103.5,
    "Georgia": 96.7,
    "Hawaii": 108.6,
    "Idaho": 91.4,
    "Illinois": 98.9,
    "Indiana": 92.2,
    "Iowa": 88.8,
    "Kansas": 90.0,
    "Kentucky": 90.5,
    "Louisiana": 88.3,
    "Maine": 97.1,
    "Maryland": 104.0,
    "Massachusetts": 108.2,
    "Michigan": 94.2,
    "Minnesota": 98.4,
    "Mississippi": 87.3,
    "Missouri": 91.8,
    "Montana": 90.2,
    "Nebraska": 90.4,
    "Nevada": 97.0,
    "New Hampshire": 105.3,
    "New Jersey": 108.9,
    "New Mexico": 90.4,
    "New York": 107.6,
    "North Carolina": 94.1,
    "North Dakota": 88.6,
    "Ohio": 91.8,
    "Oklahoma": 88.3,
    "Oregon": 104.7,
    "Pennsylvania": 97.5,
    "Rhode Island": 101.4,
    "South Carolina": 93.2,
    "South Dakota": 88.1,
    "Tennessee": 92.5,
    "Texas": 97.2,
    "Utah": 95.0,
    "Vermont": 96.6,
    "Virginia": 100.7,
    "Washington": 108.6,
    "West Virginia": 89.8,
    "Wisconsin": 93.1,
    "Wyoming": 90.8,
}

# Dollar-denominated fields that should be adjusted by RPP
RPP_ADJUSTED_FIELDS = [
    "net_worth", "income", "liquid_assets", "checking", "savings",
    "retirement", "home_value", "home_equity", "vehicle_value",
    "credit_card_debt", "student_debt", "total_debt", "total_assets",
]


def download_scf_data(output_dir: Path = SCF_DIR) -> Path:
    """
    Download SCF 2022 Summary Extract from the Federal Reserve.

    Filters to implicate 1 only, creates demographic bins for matching,
    and saves as Parquet.

    Returns:
        Path to the processed Parquet file.
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    print("Downloading SCF 2022 Summary Extract from Federal Reserve...")
    headers = {"User-Agent": "AmericanStories/1.0 (research project)"}
    resp = requests.get(SCF_URL, headers=headers, timeout=120)
    resp.raise_for_status()

    # Extract from zip
    with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
        # Find the data file (could be .csv or .dta)
        names = zf.namelist()
        print(f"  Zip contents: {names}")

        # Try Stata file first, then CSV
        dta_files = [f for f in names if f.endswith(".dta")]
        csv_files = [f for f in names if f.endswith(".csv")]

        if dta_files:
            print(f"  Reading Stata file: {dta_files[0]}")
            with zf.open(dta_files[0]) as f:
                df = pd.read_stata(f)
        elif csv_files:
            print(f"  Reading CSV file: {csv_files[0]}")
            with zf.open(csv_files[0]) as f:
                df = pd.read_csv(f)
        else:
            raise FileNotFoundError(f"No .dta or .csv file found in zip: {names}")

    print(f"  Raw SCF data: {len(df):,} records, {len(df.columns)} columns")

    # Normalize column names to uppercase for consistent access
    df.columns = df.columns.str.upper()

    # Filter to implicate 1 only.
    # Y1 encodes case_id * 10 + implicate_number (e.g. 11=case1-imp1, 12=case1-imp2)
    # YY1 is the case ID. Each case has 5 rows (implicates 1-5).
    if "Y1" in df.columns:
        df = df[df["Y1"] % 10 == 1].copy()
    elif "YY1" in df.columns:
        df = df.drop_duplicates(subset=["YY1"], keep="first").copy()
    else:
        print("  Warning: No implicate column found, keeping all records")

    print(f"  After filtering to implicate 1: {len(df):,} families")

    # Select relevant columns (available ones only)
    all_wanted = [v.upper() for v in FINANCIAL_VARS + DEMO_VARS]
    available = [c for c in all_wanted if c in df.columns]
    missing = [c for c in all_wanted if c not in df.columns]
    if missing:
        print(f"  Note: Missing columns (will use defaults): {missing}")

    profiles = df[available].copy()

    # Create demographic bins for matching

    # Age bins (matching SCF AGECL categories)
    profiles["age_bin"] = pd.cut(
        profiles["AGE"],
        bins=[0, 34, 44, 54, 64, 74, 120],
        labels=["under_35", "35_44", "45_54", "55_64", "65_74", "75_plus"],
    )

    # Education bins from EDCL (already categorical in SCF)
    # EDCL: 1=no HS diploma, 2=HS diploma, 3=some college, 4=college degree
    edcl_map = {1: "less_than_hs", 2: "hs", 3: "some_college", 4: "bachelors_plus"}
    if "EDCL" in profiles.columns:
        profiles["edu_bin"] = profiles["EDCL"].map(edcl_map).fillna("unknown")
    else:
        profiles["edu_bin"] = "unknown"

    # Marital status bin
    if "MARRIED" in profiles.columns:
        profiles["married_bin"] = profiles["MARRIED"].apply(
            lambda x: "married" if x == 1 else "not_married"
        )
    else:
        profiles["married_bin"] = "unknown"

    # Income quintile bins (from SCF INCOME)
    if "INCOME" in profiles.columns:
        profiles["income_quintile"] = pd.qcut(
            profiles["INCOME"],
            q=5,
            labels=["q1", "q2", "q3", "q4", "q5"],
            duplicates="drop",
        )
    else:
        profiles["income_quintile"] = "unknown"

    # Homeownership
    if "HOUSECL" in profiles.columns:
        profiles["owns_home"] = (profiles["HOUSECL"] == 1).astype(int)
    else:
        profiles["owns_home"] = 0

    # Save
    profiles.to_parquet(SCF_PROFILES_PATH, index=False)
    print(f"Saved SCF profiles: {SCF_PROFILES_PATH}")
    print(f"  {len(profiles):,} families with {len(FINANCIAL_VARS)} financial variables")

    return SCF_PROFILES_PATH


class ScfEnricher:
    """Provides financial profiles from SCF data, adjusted for regional cost-of-living."""

    MIN_DONORS = 3

    def __init__(self):
        self._profiles = self._load_profiles()
        self._income_quintile_edges = self._compute_income_quintiles()
        self._build_index()

    def _load_profiles(self) -> pd.DataFrame:
        """Load processed SCF profiles, downloading if needed."""
        if SCF_PROFILES_PATH.exists():
            return pd.read_parquet(SCF_PROFILES_PATH)
        print("SCF data not found. Downloading from Federal Reserve...", file=sys.stderr)
        download_scf_data()
        return pd.read_parquet(SCF_PROFILES_PATH)

    def _compute_income_quintiles(self) -> list[float]:
        """Compute income quintile boundaries from SCF data for mapping IPUMS income."""
        if "INCOME" not in self._profiles.columns:
            return [0, 28000, 52000, 85000, 141000, float("inf")]
        edges = self._profiles["INCOME"].quantile([0.2, 0.4, 0.6, 0.8]).tolist()
        return [float("-inf")] + edges + [float("inf")]

    def _income_to_quintile(self, income: int) -> str:
        """Map an income value to a quintile label."""
        labels = ["q1", "q2", "q3", "q4", "q5"]
        for i, (lo, hi) in enumerate(
            zip(self._income_quintile_edges[:-1], self._income_quintile_edges[1:])
        ):
            if income <= hi:
                return labels[i]
        return "q5"

    def _build_index(self):
        """Pre-group SCF families by demographic bins for fast lookup."""
        p = self._profiles

        p["_key_full"] = list(zip(
            p["age_bin"].astype(str),
            p["edu_bin"],
            p["married_bin"],
            p["income_quintile"].astype(str),
        ))
        p["_key_no_income"] = list(zip(
            p["age_bin"].astype(str),
            p["edu_bin"],
            p["married_bin"],
        ))
        p["_key_basic"] = list(zip(
            p["age_bin"].astype(str),
            p["edu_bin"],
        ))

        self._index_full = p.groupby("_key_full").indices
        self._index_no_income = p.groupby("_key_no_income").indices
        self._index_basic = p.groupby("_key_basic").indices

    def _age_to_bin(self, age: int) -> str:
        if age <= 34:
            return "under_35"
        if age <= 44:
            return "35_44"
        if age <= 54:
            return "45_54"
        if age <= 64:
            return "55_64"
        if age <= 74:
            return "65_74"
        return "75_plus"

    def _educ_to_bin(self, educ_code: int) -> str:
        """Map IPUMS EDUC code to SCF education bin."""
        if educ_code <= 6:
            return "less_than_hs"
        if educ_code == 7:
            return "hs"
        if educ_code <= 9:
            return "some_college"
        return "bachelors_plus"

    def _marst_to_bin(self, marst_code: int) -> str:
        """Map IPUMS MARST code to married/not_married."""
        if marst_code in (1, 2):
            return "married"
        return "not_married"

    def _find_donors(
        self, age_bin: str, edu_bin: str, married_bin: str, income_quintile: str
    ) -> pd.DataFrame | None:
        """Find matching SCF donors with fallback relaxation."""
        # Level 1: Full match
        key = (age_bin, edu_bin, married_bin, income_quintile)
        indices = self._index_full.get(key)
        if indices is not None and len(indices) >= self.MIN_DONORS:
            return self._profiles.iloc[indices]

        # Level 2: Drop income quintile
        key = (age_bin, edu_bin, married_bin)
        indices = self._index_no_income.get(key)
        if indices is not None and len(indices) >= self.MIN_DONORS:
            return self._profiles.iloc[indices]

        # Level 3: Age + education only
        key = (age_bin, edu_bin)
        indices = self._index_basic.get(key)
        if indices is not None and len(indices) > 0:
            return self._profiles.iloc[indices]

        return None

    def enrich(
        self,
        age: int,
        educ_code: int,
        marst_code: int,
        income: int,
        state: str,
    ) -> dict | None:
        """
        Sample a financial profile for a character.

        Matches character demographics to SCF families and samples one
        real survey record, then adjusts dollar amounts for regional
        cost-of-living using BEA RPPs.

        Returns dict with financial details, or None if no match found.
        """
        if age < 18:
            return None

        age_bin = self._age_to_bin(age)
        edu_bin = self._educ_to_bin(educ_code)
        married_bin = self._marst_to_bin(marst_code)
        income_quintile = self._income_to_quintile(income)

        donors = self._find_donors(age_bin, edu_bin, married_bin, income_quintile)
        if donors is None or len(donors) == 0:
            return None

        # Sample one real SCF family
        donor = donors.sample(1).iloc[0]

        # RPP adjustment factor
        rpp = STATE_RPP.get(state, 100.0)
        rpp_factor = rpp / 100.0

        def get_val(col: str) -> float:
            return float(donor.get(col, 0) or 0)

        def adj(val: float) -> int:
            """Round to nearest dollar after RPP adjustment."""
            return int(round(val * rpp_factor))

        retirement = get_val("IRAKH") + get_val("THRIFT")

        result = {
            "net_worth": adj(get_val("NETWORTH")),
            "income": adj(get_val("INCOME")),
            "liquid_assets": adj(get_val("LIQ")),
            "checking": adj(get_val("CHECKING")),
            "savings": adj(get_val("SAVING")),
            "retirement": adj(retirement),
            "home_value": adj(get_val("HOUSES")),
            "home_equity": adj(get_val("HOMEEQ")),
            "vehicle_value": adj(get_val("VEHIC")),
            "credit_card_debt": adj(get_val("CCBAL")),
            "student_debt": adj(get_val("EDN_INST")),
            "total_debt": adj(get_val("DEBT")),
            "total_assets": adj(get_val("ASSET")),
            "owns_home": bool(get_val("HOUSES") > 0),
            "rpp_factor": round(rpp_factor, 3),
            "state_rpp": rpp,
        }

        return result

    @staticmethod
    def format_narrative(enrichment: dict, pronoun: str = "They") -> str:
        """
        Format financial data into a qualitative narrative sentence.

        Uses descriptive brackets rather than exact dollar amounts.
        """
        if not enrichment:
            return ""

        parts = []
        net_worth = enrichment.get("net_worth", 0)
        owns_home = enrichment.get("owns_home", False)
        retirement = enrichment.get("retirement", 0)
        cc_debt = enrichment.get("credit_card_debt", 0)
        student_debt = enrichment.get("student_debt", 0)
        total_debt = enrichment.get("total_debt", 0)

        # Net worth description
        if net_worth < 0:
            parts.append(f"{pronoun} is financially underwater, owing more than they own")
        elif net_worth < 10_000:
            parts.append(f"{pronoun} has very little savings")
        elif net_worth < 50_000:
            parts.append(f"{pronoun} has modest savings")
        elif net_worth < 250_000:
            parts.append(f"{pronoun} is financially stable")
        elif net_worth < 1_000_000:
            parts.append(f"{pronoun} is financially comfortable")
        else:
            parts.append(f"{pronoun} has substantial wealth")

        # Homeownership
        if owns_home:
            parts.append("and owns their home")
        else:
            parts.append("and rents")

        # Combine first two parts
        sentence = f"{parts[0]} {parts[1]}."

        # Debt details (only mention if notable)
        debt_notes = []
        if student_debt > 10_000:
            debt_notes.append("student loans")
        if cc_debt > 5_000:
            debt_notes.append("credit card debt")

        if debt_notes:
            sentence += f" {pronoun} carries {' and '.join(debt_notes)}."
        elif total_debt > 0 and net_worth < 0:
            sentence += f" {pronoun} carries significant debt."

        # Retirement
        if retirement > 100_000:
            sentence += f" {pronoun} has built up retirement savings."
        elif retirement == 0 and enrichment.get("income", 0) > 0:
            sentence += f" {pronoun} has no retirement savings."

        return sentence


if __name__ == "__main__":
    enricher = ScfEnricher()

    test_cases = [
        {"label": "Young professional, 28", "age": 28, "educ_code": 10, "marst_code": 6, "income": 65000, "state": "California"},
        {"label": "Retired couple, 70", "age": 70, "educ_code": 7, "marst_code": 1, "income": 40000, "state": "Ohio"},
        {"label": "Working family, 42", "age": 42, "educ_code": 8, "marst_code": 1, "income": 85000, "state": "Texas"},
        {"label": "Single mom, 35", "age": 35, "educ_code": 7, "marst_code": 4, "income": 32000, "state": "Alabama"},
    ]

    for case in test_cases:
        label = case.pop("label")
        print(f"\n{'='*50}")
        print(f"{label}")
        result = enricher.enrich(**case)
        if result:
            print(f"  Net worth: ${result['net_worth']:,}")
            print(f"  Income: ${result['income']:,}")
            print(f"  Liquid assets: ${result['liquid_assets']:,}")
            print(f"  Retirement: ${result['retirement']:,}")
            print(f"  Home value: ${result['home_value']:,}")
            print(f"  Total debt: ${result['total_debt']:,}")
            print(f"  Owns home: {result['owns_home']}")
            print(f"  RPP factor: {result['rpp_factor']}")
            print(f"\n  Narrative: {ScfEnricher.format_narrative(result, 'She' if 'mom' in label.lower() else 'He')}")
        else:
            print("  No match found")
