"""
Character profile generator for American Stories podcast.

Samples demographically plausible character profiles from IPUMS USA microdata.
"""

import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from . import code_mappings as codes


@dataclass
class CharacterProfile:
    """A generated character profile with demographic attributes."""

    # Core identity
    age: int
    sex: str
    race: str
    ethnicity: str

    # Location
    state: str
    region: str
    metro_status: str

    # Family
    marital_status: str
    household_role: str
    family_size: int
    num_children: int

    # Education & Work
    education: str
    employment_status: str
    occupation: str | None
    industry: str | None
    worker_class: str | None
    income: str | None

    # Background
    birthplace: str | None
    citizenship: str | None
    years_in_us: int | None

    # O*NET occupation enrichment
    onet: dict[str, Any] | None = None

    # ATUS time use enrichment
    atus: dict[str, Any] | None = None

    # SCF financial enrichment
    finances: dict[str, Any] | None = None

    # Name generation
    name: str | None = None

    # Raw data for reference
    _raw: dict[str, Any] | None = None

    def __str__(self) -> str:
        """String representation showing name if available."""
        if self.name:
            return f"{self.name}, {self.age}, {self.sex}, {self.state}"
        return f"{self.age}-year-old {self.sex.lower()} from {self.state}"

    def to_narrative(self) -> str:
        """Generate a narrative description of the character."""
        parts = []

        # Opening with age, sex, location
        pronoun = "He" if self.sex == "Male" else "She"
        pronoun_obj = "him" if self.sex == "Male" else "her"
        pronoun_poss = "his" if self.sex == "Male" else "her"

        location = self.state
        if "metro" in self.metro_status.lower() and "central city" in self.metro_status.lower():
            location = f"a city in {self.state}"
        elif "metro" in self.metro_status.lower():
            location = f"the suburbs of {self.state}"
        elif "not in metro" in self.metro_status.lower():
            location = f"rural {self.state}"

        # Opening line - use name if available
        if self.name:
            parts.append(f"{self.name} is a {self.age}-year-old {self.race.lower()} {self.sex.lower()} living in {location}.")
        else:
            parts.append(f"A {self.age}-year-old {self.race.lower()} {self.sex.lower()} living in {location}.")

        # Ethnicity if Hispanic
        if self.ethnicity != "Not Hispanic":
            parts.append(f"{pronoun} is of {self.ethnicity} heritage.")

        # Family situation
        if self.marital_status == "Married, spouse present":
            parts.append(f"{pronoun} is married")
            if self.num_children > 0:
                child_word = "child" if self.num_children == 1 else "children"
                parts[-1] = f"{pronoun} is married with {self.num_children} {child_word}."
            else:
                parts[-1] += "."
        elif self.marital_status == "Divorced":
            parts.append(f"{pronoun} is divorced.")
        elif self.marital_status == "Widowed":
            parts.append(f"{pronoun} is widowed.")
        elif self.marital_status == "Never married" and self.age >= 25:
            parts.append(f"{pronoun} has never been married.")

        # Education
        if self.education and "N/A" not in self.education:
            if "Bachelor" in self.education:
                parts.append(f"{pronoun} has a bachelor's degree.")
            elif "Master" in self.education:
                parts.append(f"{pronoun} has a master's degree.")
            elif "Professional or doctorate" in self.education:
                parts.append(f"{pronoun} has an advanced degree.")
            elif "Associate" in self.education:
                parts.append(f"{pronoun} has an associate's degree.")
            elif "High school" in self.education:
                parts.append(f"{pronoun} has a high school diploma.")
            elif "Some college" in self.education:
                parts.append(f"{pronoun} attended some college.")

        # Employment — use O*NET title if available, fall back to category
        if self.employment_status == "Employed":
            onet_title = self.onet.get("title") if self.onet else None
            # Clean up O*NET titles that are plural/generic (e.g. "Registered Nurses")
            if onet_title:
                job_label = onet_title.lower()
            elif self.occupation:
                job_label = self.occupation.lower()
            else:
                job_label = None

            if job_label:
                if self.worker_class == "Self-employed":
                    parts.append(f"{pronoun} is self-employed in {job_label}.")
                else:
                    parts.append(f"{pronoun} works in {job_label}.")
            elif self.industry and self.industry != "N/A":
                parts.append(f"{pronoun} works in the {self.industry.lower()} sector.")

            # O*NET task details — pick 2 for readability
            if self.onet and self.onet.get("tasks"):
                tasks = self.onet["tasks"][:2]
                task_str = " and ".join(t.rstrip(".").lower() for t in tasks)
                parts.append(f"Day to day, they {task_str}.")

            # O*NET top skills
            if self.onet and self.onet.get("skills"):
                skill_names = [s["name"].lower() for s in self.onet["skills"][:3]]
                parts.append(f"The work demands {', '.join(skill_names)}.")

            if self.income and self.income not in ("N/A", "No income"):
                parts.append(f"{pronoun_poss.capitalize()} income is {self.income}.")
        elif self.employment_status == "Unemployed":
            parts.append(f"{pronoun} is currently unemployed.")
        elif self.employment_status == "Not in labor force":
            if self.age >= 65:
                parts.append(f"{pronoun} is retired.")
            elif self.age < 22:
                parts.append(f"{pronoun} is a student.")

        # Immigration background
        if self.citizenship == "Naturalized citizen":
            if self.years_in_us and self.years_in_us > 0:
                parts.append(f"{pronoun} immigrated to the US {self.years_in_us} years ago and is now a citizen.")
        elif self.citizenship == "Not a citizen":
            parts.append(f"{pronoun} is not a US citizen.")

        # Time use — typical day
        if self.atus:
            from .atus_enrichment import AtusEnricher
            atus_narrative = AtusEnricher.format_narrative(self.atus, pronoun)
            if atus_narrative:
                parts.append(atus_narrative)

        # Financial situation
        if self.finances:
            from .scf_enrichment import ScfEnricher
            fin_narrative = ScfEnricher.format_narrative(self.finances, pronoun)
            if fin_narrative:
                parts.append(fin_narrative)

        return " ".join(parts)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "name": self.name,
            "age": self.age,
            "sex": self.sex,
            "race": self.race,
            "ethnicity": self.ethnicity,
            "state": self.state,
            "region": self.region,
            "metro_status": self.metro_status,
            "marital_status": self.marital_status,
            "household_role": self.household_role,
            "family_size": self.family_size,
            "num_children": self.num_children,
            "education": self.education,
            "employment_status": self.employment_status,
            "occupation": self.occupation,
            "industry": self.industry,
            "worker_class": self.worker_class,
            "income": self.income,
            "birthplace": self.birthplace,
            "citizenship": self.citizenship,
            "years_in_us": self.years_in_us,
            "onet": {
                "title": self.onet.get("title"),
                "description": self.onet.get("description"),
                "tasks": self.onet.get("tasks", [])[:5],
                "skills": self.onet.get("skills", [])[:5],
                "work_activities": self.onet.get("work_activities", [])[:5],
                "job_zone": self.onet.get("job_zone"),
            } if self.onet else None,
            "atus": {
                "minutes_by_category": self.atus.get("minutes_by_category"),
                "top_activities": self.atus.get("top_activities", [])[:5],
                "total_minutes": self.atus.get("total_minutes"),
            } if self.atus else None,
            "finances": {
                "net_worth": self.finances.get("net_worth"),
                "income": self.finances.get("income"),
                "liquid_assets": self.finances.get("liquid_assets"),
                "retirement": self.finances.get("retirement"),
                "home_value": self.finances.get("home_value"),
                "total_debt": self.finances.get("total_debt"),
                "owns_home": self.finances.get("owns_home"),
                "rpp_factor": self.finances.get("rpp_factor"),
            } if self.finances else None,
        }


class CharacterGenerator:
    """
    Generates demographically plausible character profiles.

    Uses IPUMS USA microdata to sample real demographic combinations,
    ensuring generated characters reflect actual population distributions.
    """

    def __init__(
        self,
        data: pd.DataFrame | None = None,
        enrich_onet: bool = True,
        enrich_atus: bool = True,
        enrich_scf: bool = True,
        generate_names: bool = True,
    ):
        """
        Initialize the generator.

        Args:
            data: IPUMS microdata DataFrame. If None, uses synthetic sample data.
            enrich_onet: Whether to load O*NET data for occupation enrichment.
            enrich_atus: Whether to load ATUS data for time-use enrichment.
            enrich_scf: Whether to load SCF data for financial enrichment.
            generate_names: Whether to generate demographically appropriate names.
        """
        if data is not None:
            self.data = data
            self._using_synthetic = False
        else:
            self.data = self._load_synthetic_data()
            self._using_synthetic = True

        self._onet = None
        if enrich_onet:
            try:
                from .onet_enrichment import OnetEnricher
                self._onet = OnetEnricher()
            except Exception as e:
                print(f"Warning: O*NET enrichment unavailable: {e}", file=__import__('sys').stderr)

        self._atus = None
        if enrich_atus:
            try:
                from .atus_enrichment import AtusEnricher
                self._atus = AtusEnricher()
            except Exception as e:
                print(f"Warning: ATUS enrichment unavailable: {e}", file=__import__('sys').stderr)

        self._scf = None
        if enrich_scf:
            try:
                from .scf_enrichment import ScfEnricher
                self._scf = ScfEnricher()
            except Exception as e:
                print(f"Warning: SCF enrichment unavailable: {e}", file=__import__('sys').stderr)

        self._names = None
        if generate_names:
            try:
                from .name_enrichment import NameEnricher
                self._names = NameEnricher()
            except Exception as e:
                print(f"Warning: Name generation unavailable: {e}", file=__import__('sys').stderr)

    def _load_synthetic_data(self) -> pd.DataFrame:
        """Load synthetic sample data for testing without IPUMS."""
        sample_path = Path(__file__).parent.parent / "data" / "sample_data.csv"
        if sample_path.exists():
            return pd.read_csv(sample_path)
        else:
            # Generate minimal synthetic data
            return self._generate_synthetic_data()

    def _generate_synthetic_data(self) -> pd.DataFrame:
        """Generate synthetic data that mimics IPUMS structure."""
        np.random.seed(42)
        n = 1000

        # Generate demographically correlated synthetic data
        data = {
            "PERWT": np.ones(n) * 100,  # Equal weights for synthetic
            "STATEFIP": np.random.choice(list(codes.STATE_FIPS.keys()), n),
            "REGION": np.random.choice([11, 12, 21, 22, 31, 32, 33, 41, 42], n),
            "METRO": np.random.choice([1, 2, 3], n, p=[0.2, 0.4, 0.4]),
            "AGE": np.clip(np.random.normal(40, 20, n).astype(int), 0, 95),
            "SEX": np.random.choice([1, 2], n),
            "RACE": np.random.choice([1, 2, 3, 6, 7, 8], n, p=[0.6, 0.13, 0.01, 0.06, 0.1, 0.1]),
            "HISPAN": np.random.choice([0, 1, 2, 3, 4], n, p=[0.81, 0.11, 0.02, 0.01, 0.05]),
            "MARST": np.random.choice([1, 3, 4, 5, 6], n, p=[0.5, 0.03, 0.1, 0.07, 0.3]),
            "RELATE": np.random.choice([1, 2, 3, 11], n, p=[0.4, 0.25, 0.25, 0.1]),
            "FAMSIZE": np.random.choice([1, 2, 3, 4, 5, 6], n, p=[0.15, 0.35, 0.2, 0.15, 0.1, 0.05]),
            "NCHILD": np.random.choice([0, 1, 2, 3, 4], n, p=[0.5, 0.2, 0.2, 0.07, 0.03]),
            "EDUC": np.random.choice(range(13), n),
            "EMPSTAT": np.random.choice([1, 2, 3], n, p=[0.6, 0.05, 0.35]),
            "OCC": np.random.choice([0, 100, 500, 1000, 2000, 3000, 4000, 5000, 6000, 7000], n),
            "IND": np.random.choice([0, 770, 1070, 4670, 6870, 8560, 8770, 9370], n),
            "CLASSWKR": np.random.choice([0, 1, 2], n, p=[0.35, 0.1, 0.55]),
            "INCTOT": np.clip(np.random.lognormal(10.5, 1, n).astype(int), 0, 500000),
            "BPL": np.random.choice([1, 100, 200, 300, 400, 500], n, p=[0.85, 0.03, 0.05, 0.02, 0.03, 0.02]),
            "CITIZEN": np.random.choice([0, 1, 2, 3], n, p=[0.85, 0.02, 0.08, 0.05]),
            "YRSUSA1": np.random.choice([0, 5, 10, 15, 20, 30], n),
        }

        return pd.DataFrame(data)

    def sample(
        self,
        n: int = 1,
        filters: dict[str, Any] | None = None,
        seed: int | None = None,
    ) -> list[CharacterProfile]:
        """
        Sample character profiles from the data.

        Args:
            n: Number of profiles to generate
            filters: Optional filters to apply (e.g., {"state": "California"})
            seed: Random seed for reproducibility

        Returns:
            List of CharacterProfile objects
        """
        if seed is not None:
            random.seed(seed)
            np.random.seed(seed)

        df = self.data.copy()

        # Apply filters
        if filters:
            for key, value in filters.items():
                if key == "state" and "STATEFIP" in df.columns:
                    # Reverse lookup state FIPS
                    fips = {v: k for k, v in codes.STATE_FIPS.items()}.get(value)
                    if fips:
                        df = df[df["STATEFIP"] == fips]
                elif key == "min_age" and "AGE" in df.columns:
                    df = df[df["AGE"] >= value]
                elif key == "max_age" and "AGE" in df.columns:
                    df = df[df["AGE"] <= value]
                elif key == "sex" and "SEX" in df.columns:
                    sex_code = 1 if value.lower() == "male" else 2
                    df = df[df["SEX"] == sex_code]
                elif key == "employed" and "EMPSTAT" in df.columns:
                    df = df[df["EMPSTAT"] == 1] if value else df[df["EMPSTAT"] != 1]

        if len(df) == 0:
            raise ValueError("No records match the specified filters")

        # Sample using person weights if available
        weights = df.get("PERWT", pd.Series(np.ones(len(df))))
        weights = weights / weights.sum()

        indices = np.random.choice(len(df), size=min(n, len(df)), replace=False, p=weights)
        samples = df.iloc[indices]

        profiles = []
        for _, row in samples.iterrows():
            profile = self._row_to_profile(row)
            profiles.append(profile)

        return profiles

    def _row_to_profile(self, row: pd.Series) -> CharacterProfile:
        """Convert a data row to a CharacterProfile."""

        def safe_get(col, default=0):
            return row.get(col, default) if pd.notna(row.get(col, default)) else default

        age = int(safe_get("AGE", 30))
        sex_code = int(safe_get("SEX", 1))
        race_code = int(safe_get("RACE", 1))
        hispan_code = int(safe_get("HISPAN", 0))
        state_code = int(safe_get("STATEFIP", 6))
        region_code = int(safe_get("REGION", 42))
        metro_code = int(safe_get("METRO", 0))
        marst_code = int(safe_get("MARST", 6))
        relate_code = int(safe_get("RELATE", 1))
        educ_code = int(safe_get("EDUC", 0))
        empstat_code = int(safe_get("EMPSTAT", 0))
        occ_code = int(safe_get("OCC", 0))
        ind_code = int(safe_get("IND", 0))
        classwkr_code = int(safe_get("CLASSWKR", 0))
        income = int(safe_get("INCTOT", 0))
        bpl_code = int(safe_get("BPL", 1))
        citizen_code = int(safe_get("CITIZEN", 0))
        yrsusa = int(safe_get("YRSUSA1", 0))

        # Determine birthplace
        birthplace = None
        if bpl_code <= 99:
            birthplace = codes.STATE_FIPS.get(bpl_code, "United States")
        elif bpl_code < 200:
            birthplace = "US Territory"
        elif bpl_code < 300:
            birthplace = "Latin America"
        elif bpl_code < 400:
            birthplace = "Europe"
        elif bpl_code < 500:
            birthplace = "Asia"
        elif bpl_code < 600:
            birthplace = "Africa"
        else:
            birthplace = "Other"

        return CharacterProfile(
            age=age,
            sex=codes.SEX.get(sex_code, "Unknown"),
            race=codes.RACE.get(race_code, "Unknown"),
            ethnicity=codes.HISPAN.get(hispan_code, "Not Hispanic"),
            state=codes.STATE_FIPS.get(state_code, "Unknown"),
            region=codes.REGION.get(region_code, "Unknown"),
            metro_status=codes.METRO.get(metro_code, "Unknown"),
            marital_status=codes.MARST.get(marst_code, "Unknown"),
            household_role=codes.RELATE.get(relate_code, "Unknown"),
            family_size=int(safe_get("FAMSIZE", 1)),
            num_children=int(safe_get("NCHILD", 0)),
            education=codes.EDUC.get(educ_code, "Unknown"),
            employment_status=codes.EMPSTAT.get(empstat_code, "Unknown"),
            occupation=codes.get_occupation_category(occ_code) if empstat_code == 1 else None,
            industry=codes.get_industry_category(ind_code) if empstat_code == 1 else None,
            worker_class=codes.CLASSWKR.get(classwkr_code) if empstat_code == 1 else None,
            income=codes.format_income(income) if empstat_code == 1 else None,
            birthplace=birthplace,
            citizenship=codes.CITIZEN.get(citizen_code) if citizen_code > 0 else None,
            years_in_us=yrsusa if yrsusa > 0 and citizen_code > 0 else None,
            onet=self._onet.enrich(occ_code) if self._onet and empstat_code == 1 and occ_code > 0 else None,
            atus=self._atus.enrich(
                age=age, sex_code=sex_code, empstat_code=empstat_code,
                educ_code=educ_code, num_children=int(safe_get("NCHILD", 0)),
            ) if self._atus else None,
            finances=self._scf.enrich(
                age=age, educ_code=educ_code, marst_code=marst_code,
                income=income, state=codes.STATE_FIPS.get(state_code, "Unknown"),
            ) if self._scf else None,
            name=self._names.format_full_name(
                *self._names.generate_name(
                    sex=codes.SEX.get(sex_code, "Male"),
                    race_code=race_code,
                    hispan_code=hispan_code,
                    birth_year=int(safe_get("BIRTHYR", 0)) or None,
                )
            ) if self._names else None,
            _raw=row.to_dict(),
        )

    @classmethod
    def from_ipums_file(
        cls,
        data_file: Path | str,
        ddi_file: Path | str | None = None,
        enrich_atus: bool = True,
        enrich_scf: bool = True,
        generate_names: bool = True,
    ):
        """
        Create generator from downloaded IPUMS data.

        On first load, converts the fixed-width IPUMS file to Parquet
        for fast subsequent loads.

        Args:
            data_file: Path to IPUMS data file
            ddi_file: Path to DDI codebook (optional, auto-detected)
            enrich_atus: Whether to load ATUS time-use enrichment
            enrich_scf: Whether to load SCF financial enrichment
            generate_names: Whether to generate demographically appropriate names
        """
        data_file = Path(data_file)
        parquet_path = data_file.with_suffix("").with_suffix(".parquet")

        if parquet_path.exists():
            print(f"Loading cached data from {parquet_path}")
            data = pd.read_parquet(parquet_path)
            print(f"Loaded {len(data):,} records")
        else:
            from .ipums_downloader import load_ipums_data

            data = load_ipums_data(data_file, ddi_file)
            print(f"Caching as Parquet for fast future loads...")
            data.to_parquet(parquet_path, index=False)
            print(f"Saved: {parquet_path}")

        return cls(data, enrich_atus=enrich_atus, enrich_scf=enrich_scf, generate_names=generate_names)


def demo():
    """Demonstrate the character generator."""
    print("American Stories Character Generator")
    print("=" * 50)
    print()

    gen = CharacterGenerator()

    if gen._using_synthetic:
        print("Note: Using synthetic sample data.")
        print("Run 'python -m src.ipums_downloader download' for real census data.")
        print()

    print("Generating 3 random character profiles...")
    print()

    profiles = gen.sample(n=3, seed=42)

    for i, profile in enumerate(profiles, 1):
        print(f"--- Character {i} ---")
        print(profile.to_narrative())
        print()

    print("--- Filtered sample: Employed adults in California ---")
    try:
        filtered = gen.sample(
            n=1,
            filters={"state": "California", "min_age": 25, "max_age": 55, "employed": True},
            seed=123,
        )
        print(filtered[0].to_narrative())
    except ValueError as e:
        print(f"Could not generate: {e}")

    print()
    print("--- Raw profile data ---")
    print(profiles[0].to_dict())


if __name__ == "__main__":
    demo()
