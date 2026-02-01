"""
ATUS (American Time Use Survey) enrichment for American Stories character generator.

Downloads BLS ATUS microdata and provides daily time-use profiles
matched to character demographics.
"""

import io
import sys
import zipfile
from pathlib import Path

import pandas as pd
import requests

ATUS_DIR = Path(__file__).parent.parent / "data" / "atus"
ATUS_RAW_DIR = ATUS_DIR / "raw"
ATUS_PROFILES_PATH = ATUS_DIR / "atus_profiles.parquet"

# Use 5 recent years for a large donor pool (~50K respondents)
ATUS_YEARS = range(2019, 2024)
BLS_BASE_URL = "https://www.bls.gov/tus/datafiles"

# ATUS major activity categories (BLS coding — note: no category 17)
ACTIVITY_CATEGORIES = {
    1: "personal_care",
    2: "household_activities",
    3: "caring_for_household_members",
    4: "caring_for_nonhousehold_members",
    5: "work",
    6: "education",
    7: "consumer_purchases",
    8: "professional_personal_care_services",
    9: "household_services",
    10: "government_services",
    11: "eating_and_drinking",
    12: "socializing_relaxing_leisure",
    13: "sports_exercise_recreation",
    14: "religious_spiritual",
    15: "volunteer_activities",
    16: "telephone_calls",
    18: "traveling",
}

# Human-readable labels for narrative generation
CATEGORY_LABELS = {
    1: "personal care",
    2: "household chores",
    3: "caring for family members",
    4: "helping friends and neighbors",
    5: "work",
    6: "education",
    7: "shopping",
    8: "professional and personal care services",
    9: "household services",
    10: "government services",
    11: "eating and drinking",
    12: "socializing and leisure",
    13: "sports and exercise",
    14: "religious and spiritual activities",
    15: "volunteering",
    16: "phone calls",
    18: "traveling",
}


def _download_file(url: str, dest: Path) -> Path:
    """Download a file from a URL, extracting if it's a zip."""
    print(f"  Downloading {url}...")
    headers = {"User-Agent": "AmericanStories/1.0 (research project)"}
    resp = requests.get(url, headers=headers, timeout=60)
    resp.raise_for_status()

    if url.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
            # Extract only the .dat file (the actual data)
            dat_files = [f for f in zf.namelist() if f.endswith(".dat")]
            if dat_files:
                zf.extract(dat_files[0], dest.parent)
                return dest.parent / dat_files[0]
            # Fallback: extract all
            zf.extractall(dest.parent)
            return dest
    else:
        dest.write_bytes(resp.content)
        return dest


def download_atus_data(
    years: range = ATUS_YEARS,
    output_dir: Path = ATUS_DIR,
) -> Path:
    """
    Download ATUS activity summary files from BLS.

    The activity summary file already includes demographic columns
    (TEAGE, TESEX, PEEDUCA, TELFS, TRCHILDNUM) alongside the time-use
    data, so we only need this single file per year.

    Returns:
        Path to the processed Parquet file.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    raw_dir = output_dir / "raw"
    raw_dir.mkdir(exist_ok=True)

    all_summary = []

    for year in years:
        print(f"Downloading ATUS {year} activity summary...")

        # Download activity summary file (includes demographics)
        sum_url = f"{BLS_BASE_URL}/atussum-{year}.zip"
        try:
            sum_path = _download_file(sum_url, raw_dir / f"atussum-{year}.dat")
        except requests.HTTPError:
            sum_url = f"{BLS_BASE_URL}/atussum_{year}.zip"
            sum_path = _download_file(sum_url, raw_dir / f"atussum_{year}.dat")

        sum_df = pd.read_csv(sum_path)
        sum_df["_year"] = year
        all_summary.append(sum_df)

    # Concat across years
    combined = pd.concat(all_summary, ignore_index=True)
    print(f"Loaded {len(combined):,} respondent-days across {len(list(years))} years")

    # Aggregate activity summary columns into 17 major categories
    # Activity summary columns are named t###### where first 2 digits = major category
    activity_cols = [c for c in combined.columns if c.startswith("t") and c[1:].isdigit()]

    # Sum minutes by major category (first 2 digits of 6-digit code)
    # Keep demographic columns + aggregated category columns
    demo_cols = ["TUCASEID", "TEAGE", "TESEX", "TELFS", "PEEDUCA", "TRCHILDNUM", "_year"]
    available_demo = [c for c in demo_cols if c in combined.columns]
    profiles = combined[available_demo].copy()

    for cat_num in ACTIVITY_CATEGORIES:
        prefix = f"t{cat_num:02d}"
        matching_cols = [c for c in activity_cols if c.startswith(prefix)]
        if matching_cols:
            profiles[f"cat_{cat_num:02d}"] = combined[matching_cols].sum(axis=1)
        else:
            profiles[f"cat_{cat_num:02d}"] = 0

    # Create demographic bins for matching
    profiles["age_bin"] = pd.cut(
        profiles["TEAGE"],
        bins=[0, 24, 34, 44, 54, 64, 120],
        labels=["15-24", "25-34", "35-44", "45-54", "55-64", "65+"],
    )
    profiles["sex"] = profiles["TESEX"].map({1: 1, 2: 2})

    # Employment bin: 1-2=Employed, 3-4=Unemployed, 5=NILF
    def emp_bin(code):
        if code in (1, 2):
            return "employed"
        if code in (3, 4):
            return "unemployed"
        return "nilf"

    profiles["emp_bin"] = profiles["TELFS"].apply(emp_bin)

    # Education bin from PEEDUCA (CPS education codes)
    # 31-38: Less than HS, 39: HS grad, 40-42: Some college/Associate,
    # 43: Bachelor's, 44-46: Graduate
    def edu_bin(code):
        if pd.isna(code):
            return "unknown"
        code = int(code)
        if code <= 38:
            return "less_than_hs"
        if code == 39:
            return "hs"
        if code <= 42:
            return "some_college"
        return "bachelors_plus"

    if "PEEDUCA" in profiles.columns:
        profiles["edu_bin"] = profiles["PEEDUCA"].apply(edu_bin)
    else:
        profiles["edu_bin"] = "unknown"

    if "TRCHILDNUM" in profiles.columns:
        profiles["has_children"] = (profiles["TRCHILDNUM"] > 0).astype(int)
    else:
        profiles["has_children"] = 0

    # Save processed profiles
    profiles.to_parquet(ATUS_PROFILES_PATH, index=False)
    print(f"Saved ATUS profiles: {ATUS_PROFILES_PATH}")
    print(f"  {len(profiles):,} respondent-days with {len(ACTIVITY_CATEGORIES)} activity categories")

    return ATUS_PROFILES_PATH


class AtusEnricher:
    """Provides daily time-use profiles from ATUS data."""

    # Minimum donors before we relax matching criteria
    MIN_DONORS = 5

    def __init__(self):
        self._profiles = self._load_profiles()
        self._build_index()

    def _load_profiles(self) -> pd.DataFrame:
        """Load processed ATUS profiles, downloading if needed."""
        if ATUS_PROFILES_PATH.exists():
            return pd.read_parquet(ATUS_PROFILES_PATH)
        print("ATUS data not found. Downloading from BLS...", file=sys.stderr)
        download_atus_data()
        return pd.read_parquet(ATUS_PROFILES_PATH)

    def _build_index(self):
        """Pre-group respondents by demographic bins for fast lookup."""
        cat_cols = [f"cat_{i:02d}" for i in ACTIVITY_CATEGORIES]
        self._cat_cols = cat_cols

        # Build match key tuples
        self._profiles["_key_full"] = list(zip(
            self._profiles["age_bin"].astype(str),
            self._profiles["sex"],
            self._profiles["emp_bin"],
            self._profiles["edu_bin"],
            self._profiles["has_children"],
        ))
        self._profiles["_key_no_children"] = list(zip(
            self._profiles["age_bin"].astype(str),
            self._profiles["sex"],
            self._profiles["emp_bin"],
            self._profiles["edu_bin"],
        ))
        self._profiles["_key_basic"] = list(zip(
            self._profiles["age_bin"].astype(str),
            self._profiles["sex"],
            self._profiles["emp_bin"],
        ))

        self._index_full = self._profiles.groupby("_key_full").indices
        self._index_no_children = self._profiles.groupby("_key_no_children").indices
        self._index_basic = self._profiles.groupby("_key_basic").indices

    def _age_to_bin(self, age: int) -> str:
        if age <= 24:
            return "15-24"
        if age <= 34:
            return "25-34"
        if age <= 44:
            return "35-44"
        if age <= 54:
            return "45-54"
        if age <= 64:
            return "55-64"
        return "65+"

    def _empstat_to_bin(self, empstat_code: int) -> str:
        """Map IPUMS EMPSTAT code to ATUS employment bin."""
        if empstat_code == 1:
            return "employed"
        if empstat_code == 2:
            return "unemployed"
        return "nilf"

    def _educ_to_bin(self, educ_code: int) -> str:
        """Map IPUMS EDUC code to education bin."""
        # IPUMS EDUC: 0-5=Less than HS, 6=HS, 7-9=Some college/Assoc,
        # 10=Bachelor's, 11-12=Graduate
        if educ_code <= 5:
            return "less_than_hs"
        if educ_code == 6:
            return "hs"
        if educ_code <= 9:
            return "some_college"
        return "bachelors_plus"

    def _find_donors(
        self, age_bin: str, sex: int, emp_bin: str, edu_bin: str, has_children: int
    ) -> pd.DataFrame | None:
        """Find matching ATUS donors with fallback relaxation."""
        # Level 1: Full match
        key = (age_bin, sex, emp_bin, edu_bin, has_children)
        indices = self._index_full.get(key)
        if indices is not None and len(indices) >= self.MIN_DONORS:
            return self._profiles.iloc[indices]

        # Level 2: Drop has_children
        key = (age_bin, sex, emp_bin, edu_bin)
        indices = self._index_no_children.get(key)
        if indices is not None and len(indices) >= self.MIN_DONORS:
            return self._profiles.iloc[indices]

        # Level 3: Basic match (age + sex + employment)
        key = (age_bin, sex, emp_bin)
        indices = self._index_basic.get(key)
        if indices is not None and len(indices) > 0:
            return self._profiles.iloc[indices]

        return None

    def enrich(
        self,
        age: int,
        sex_code: int,
        empstat_code: int,
        educ_code: int,
        num_children: int,
    ) -> dict | None:
        """
        Sample a daily time-use profile for a character.

        Matches the character's demographics to ATUS respondents and
        samples one real diary day to preserve realistic daily structure.

        Returns dict with keys: minutes_by_category, top_activities,
        total_minutes. Returns None if no donors found.
        """
        age_bin = self._age_to_bin(age)
        sex = sex_code  # 1=Male, 2=Female (same coding)
        emp_bin = self._empstat_to_bin(empstat_code)
        edu_bin = self._educ_to_bin(educ_code)
        has_children = 1 if num_children > 0 else 0

        donors = self._find_donors(age_bin, sex, emp_bin, edu_bin, has_children)
        if donors is None or len(donors) == 0:
            return None

        # Sample one real diary day
        donor = donors.sample(1).iloc[0]

        # Build minutes dict
        minutes = {}
        for cat_num, cat_name in ACTIVITY_CATEGORIES.items():
            col = f"cat_{cat_num:02d}"
            minutes[cat_name] = int(donor.get(col, 0))

        # Rank non-personal-care activities by time spent
        ranked = sorted(
            [(cat, mins) for cat, mins in minutes.items()
             if mins > 0 and cat != "personal_care"],
            key=lambda x: -x[1],
        )

        return {
            "minutes_by_category": minutes,
            "top_activities": ranked[:5],
            "total_minutes": sum(minutes.values()),
        }

    @staticmethod
    def format_narrative(enrichment: dict, pronoun: str = "They") -> str:
        """
        Format time-use data into a readable sentence about a typical day.

        Picks the 2-3 most time-consuming non-work, non-sleep activities
        and describes them naturally.
        """
        if not enrichment:
            return ""

        top = enrichment.get("top_activities", [])
        # Filter out work (covered by employment section) and travel (not interesting alone)
        interesting = [
            (cat, mins) for cat, mins in top
            if cat not in ("work", "traveling", "traveling_detail", "not_elsewhere_classified")
        ][:3]

        if not interesting:
            return ""

        # Reverse lookup: category name -> category number -> label
        name_to_num = {v: k for k, v in ACTIVITY_CATEGORIES.items()}

        time_parts = []
        for cat_name, mins in interesting:
            cat_num = name_to_num.get(cat_name)
            label = CATEGORY_LABELS.get(cat_num, cat_name.replace("_", " "))
            hours = mins / 60
            if hours >= 1.5:
                time_parts.append(f"about {hours:.0f} hours on {label}")
            elif hours >= 0.75:
                time_parts.append(f"about an hour on {label}")
            else:
                time_parts.append(f"about {mins} minutes on {label}")

        if len(time_parts) == 1:
            return f"On a typical day, {pronoun.lower()} spends {time_parts[0]}."
        elif len(time_parts) == 2:
            return f"On a typical day, {pronoun.lower()} spends {time_parts[0]} and {time_parts[1]}."
        else:
            return (
                f"On a typical day, {pronoun.lower()} spends "
                f"{', '.join(time_parts[:-1])}, and {time_parts[-1]}."
            )


if __name__ == "__main__":
    # Download data and test enrichment
    enricher = AtusEnricher()

    test_cases = [
        {"label": "Working mother, 35", "age": 35, "sex_code": 2, "empstat_code": 1, "educ_code": 10, "num_children": 2},
        {"label": "Retired man, 70", "age": 70, "sex_code": 1, "empstat_code": 3, "educ_code": 6, "num_children": 0},
        {"label": "College student, 20", "age": 20, "sex_code": 1, "empstat_code": 3, "educ_code": 7, "num_children": 0},
        {"label": "Working man, 45", "age": 45, "sex_code": 1, "empstat_code": 1, "educ_code": 6, "num_children": 1},
    ]

    for case in test_cases:
        label = case.pop("label")
        print(f"\n{'='*50}")
        print(f"{label}")
        result = enricher.enrich(**case)
        if result:
            print(f"  Total minutes: {result['total_minutes']}")
            print(f"  Top activities:")
            for cat, mins in result["top_activities"]:
                hours = mins / 60
                print(f"    - {cat}: {mins} min ({hours:.1f} hrs)")
            print(f"\n  Narrative: {AtusEnricher.format_narrative(result, 'She' if case.get('sex_code') == 2 else 'He')}")
        else:
            print("  No match found")
