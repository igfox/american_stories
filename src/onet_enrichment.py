"""
O*NET occupation enrichment for American Stories character generator.

Maps Census OCC codes to O*NET SOC codes and provides rich occupation
details: tasks, skills, work activities, and work context.
"""

from pathlib import Path

import pandas as pd

ONET_DIR = Path(__file__).parent.parent / "data" / "onet" / "db_23_1_text"
CROSSWALK_PATH = Path(__file__).parent.parent / "data" / "onet" / "census_occ_soc_crosswalk.xlsx"


def _load_crosswalk() -> dict[int, str]:
    """
    Load Census OCC -> SOC code mapping.

    Returns:
        Dict mapping Census OCC int codes to SOC code strings (e.g. "11-1011")
    """
    df = pd.read_excel(
        CROSSWALK_PATH,
        sheet_name="2018 Census Occ Code List",
        header=None,
        skiprows=5,
    )
    df.columns = ["group", "title", "census_occ", "soc_code"]
    df = df.dropna(subset=["census_occ"])
    df["census_occ"] = pd.to_numeric(df["census_occ"], errors="coerce")
    df = df.dropna(subset=["census_occ"])
    df["census_occ"] = df["census_occ"].astype(int)
    df = df[df["soc_code"].notna() & df["soc_code"].str.contains(r"\d{2}-\d{4}", na=False)]
    return dict(zip(df["census_occ"], df["soc_code"]))


def _read_onet_file(filename: str) -> pd.DataFrame:
    """Read a tab-delimited O*NET database file."""
    return pd.read_csv(ONET_DIR / filename, sep="\t")


class OnetEnricher:
    """Provides rich occupation data from the O*NET database."""

    def __init__(self):
        self._crosswalk = _load_crosswalk()
        self._occupation_data = _read_onet_file("Occupation Data.txt")
        self._tasks = _read_onet_file("Task Statements.txt")
        self._skills = _read_onet_file("Skills.txt")
        self._work_activities = _read_onet_file("Work Activities.txt")
        self._work_context = _read_onet_file("Work Context.txt")
        self._job_zones = _read_onet_file("Job Zones.txt")

        # Build SOC prefix index for matching (Census uses 7-char, O*NET uses 10-char)
        # Index by exact 7-char prefix AND by 6-char broad group prefix
        # because Census often uses broad codes like "53-3030" while O*NET
        # has detailed codes like "53-3031.00", "53-3032.00"
        self._soc_exact_map: dict[str, list[str]] = {}
        self._soc_broad_map: dict[str, list[str]] = {}
        for code in self._occupation_data["O*NET-SOC Code"]:
            prefix7 = code[:7]  # e.g. "53-3031"
            prefix6 = code[:6]  # e.g. "53-303"
            self._soc_exact_map.setdefault(prefix7, []).append(code)
            self._soc_broad_map.setdefault(prefix6, []).append(code)

    def census_occ_to_soc(self, census_occ: int) -> str | None:
        """Map a Census OCC code to a SOC code prefix (7-char)."""
        return self._crosswalk.get(census_occ)

    def get_onet_codes(self, soc_prefix: str) -> list[str]:
        """
        Get all O*NET-SOC codes matching a SOC prefix.

        First tries exact 7-char match. If no match and the code is a
        broad group (ends in 0), falls back to 6-char prefix matching.
        """
        exact = self._soc_exact_map.get(soc_prefix, [])
        if exact:
            return exact
        # Broad group fallback: "25-2020" -> try all "25-202X" codes
        if soc_prefix.endswith("0"):
            return self._soc_broad_map.get(soc_prefix[:6], [])
        return []

    def enrich(self, census_occ: int) -> dict | None:
        """
        Get full occupation enrichment for a Census OCC code.

        Returns dict with keys: title, description, tasks, skills,
        work_activities, work_context, job_zone. Returns None if
        no match found.
        """
        soc_prefix = self.census_occ_to_soc(census_occ)
        if not soc_prefix:
            return None

        onet_codes = self.get_onet_codes(soc_prefix)
        if not onet_codes:
            return None

        # Use the base code (ending in .00) if available
        base_code = f"{soc_prefix}.00"
        code = base_code if base_code in onet_codes else onet_codes[0]

        return {
            "soc_code": soc_prefix,
            "onet_code": code,
            **self._get_occupation_info(code),
            "tasks": self._get_tasks(code),
            "skills": self._get_skills(code),
            "work_activities": self._get_work_activities(code),
            "work_context": self._get_work_context(code),
            "job_zone": self._get_job_zone(code),
        }

    def _get_occupation_info(self, onet_code: str) -> dict:
        """Get title and description for an O*NET code."""
        row = self._occupation_data[
            self._occupation_data["O*NET-SOC Code"] == onet_code
        ]
        if row.empty:
            return {"title": None, "description": None}
        row = row.iloc[0]
        return {"title": row["Title"], "description": row["Description"]}

    def _get_tasks(self, onet_code: str, top_n: int = 5) -> list[str]:
        """Get top tasks for an occupation (core tasks, most commonly reported)."""
        df = self._tasks[self._tasks["O*NET-SOC Code"] == onet_code]
        # Prefer core tasks, sorted by number of respondents
        core = df[df["Task Type"] == "Core"]
        if not core.empty:
            core = core.sort_values("Incumbents Responding", ascending=False)
            return core["Task"].head(top_n).tolist()
        return df["Task"].head(top_n).tolist()

    def _get_skills(self, onet_code: str, top_n: int = 5) -> list[dict]:
        """Get top skills by importance for an occupation."""
        df = self._skills[
            (self._skills["O*NET-SOC Code"] == onet_code)
            & (self._skills["Scale ID"] == "IM")  # Importance scale
        ]
        df = df.sort_values("Data Value", ascending=False)
        return [
            {"name": row["Element Name"], "importance": round(row["Data Value"], 2)}
            for _, row in df.head(top_n).iterrows()
        ]

    def _get_work_activities(self, onet_code: str, top_n: int = 5) -> list[dict]:
        """Get top work activities by importance."""
        df = self._work_activities[
            (self._work_activities["O*NET-SOC Code"] == onet_code)
            & (self._work_activities["Scale ID"] == "IM")
        ]
        df = df.sort_values("Data Value", ascending=False)
        return [
            {"name": row["Element Name"], "importance": round(row["Data Value"], 2)}
            for _, row in df.head(top_n).iterrows()
        ]

    def _get_work_context(self, onet_code: str, top_n: int = 5) -> list[dict]:
        """Get notable work context elements."""
        df = self._work_context[
            (self._work_context["O*NET-SOC Code"] == onet_code)
            & (self._work_context["Scale ID"] == "CX")
        ]
        df = df.sort_values("Data Value", ascending=False)
        return [
            {"name": row["Element Name"], "value": round(row["Data Value"], 2)}
            for _, row in df.head(top_n).iterrows()
        ]

    def _get_job_zone(self, onet_code: str) -> int | None:
        """Get job zone (1-5 scale of education/experience needed)."""
        df = self._job_zones[self._job_zones["O*NET-SOC Code"] == onet_code]
        if df.empty:
            return None
        return int(df.iloc[0]["Job Zone"])

    def format_narrative(self, enrichment: dict) -> str:
        """
        Format O*NET enrichment data into narrative text.

        Returns a paragraph describing what the person does at work.
        """
        if not enrichment:
            return ""

        parts = []

        title = enrichment.get("title")
        desc = enrichment.get("description")
        if title and desc:
            parts.append(f"As a {title.lower()}, they {desc[0].lower()}{desc[1:]}")

        tasks = enrichment.get("tasks", [])
        if tasks:
            task_list = tasks[:3]
            task_str = ", ".join(t.rstrip(".").lower() for t in task_list)
            parts.append(f"Day to day, they {task_str}.")

        skills = enrichment.get("skills", [])
        if skills:
            skill_names = [s["name"].lower() for s in skills[:3]]
            parts.append(f"The work demands {', '.join(skill_names)}.")

        context = enrichment.get("work_context", [])
        if context:
            top_ctx = context[0]
            parts.append(f"Their work environment involves significant {top_ctx['name'].lower()}.")

        return " ".join(parts)


if __name__ == "__main__":
    enricher = OnetEnricher()

    # Test with a few Census OCC codes
    test_codes = [
        (3255, "Registered Nurses"),
        (100, "Management"),
        (5000, "Office and Administrative"),
        (6230, "Construction"),
        (4700, "Sales"),
    ]

    for occ, label in test_codes:
        print(f"\n{'='*60}")
        print(f"Census OCC {occ} ({label})")
        result = enricher.enrich(occ)
        if result:
            print(f"  O*NET: {result['onet_code']} — {result['title']}")
            print(f"  Description: {result['description'][:120]}...")
            print(f"  Job Zone: {result['job_zone']}")
            print(f"  Top tasks:")
            for t in result["tasks"][:3]:
                print(f"    - {t}")
            print(f"  Top skills:")
            for s in result["skills"][:3]:
                print(f"    - {s['name']} ({s['importance']})")
            print(f"\n  Narrative: {enricher.format_narrative(result)[:200]}...")
        else:
            print("  No match found")
