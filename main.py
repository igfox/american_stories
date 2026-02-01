#!/usr/bin/env python3
"""
American Stories Character Generator

Generate demographically plausible character profiles for podcast storytelling.

Usage:
    python main.py                  # Generate 3 random characters
    python main.py --count 5        # Generate 5 characters
    python main.py --state Texas    # Filter by state
    python main.py --min-age 30     # Filter by minimum age
    python main.py --employed       # Only employed characters
"""

import argparse
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from src.character_generator import CharacterGenerator


def main():
    parser = argparse.ArgumentParser(
        description="Generate demographically plausible character profiles"
    )
    parser.add_argument(
        "-n", "--count",
        type=int,
        default=3,
        help="Number of characters to generate (default: 3)"
    )
    parser.add_argument(
        "--state",
        type=str,
        help="Filter by state (e.g., 'California', 'Texas')"
    )
    parser.add_argument(
        "--min-age",
        type=int,
        help="Minimum age filter"
    )
    parser.add_argument(
        "--max-age",
        type=int,
        help="Maximum age filter"
    )
    parser.add_argument(
        "--sex",
        type=str,
        choices=["male", "female"],
        help="Filter by sex"
    )
    parser.add_argument(
        "--employed",
        action="store_true",
        help="Only include employed characters"
    )
    parser.add_argument(
        "--seed",
        type=int,
        help="Random seed for reproducibility"
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output as JSON instead of narrative"
    )
    parser.add_argument(
        "--no-atus",
        action="store_true",
        help="Disable ATUS time use enrichment"
    )
    parser.add_argument(
        "--no-scf",
        action="store_true",
        help="Disable SCF financial enrichment"
    )
    parser.add_argument(
        "--no-names",
        action="store_true",
        help="Disable name generation"
    )
    parser.add_argument(
        "--data-file",
        type=str,
        help="Path to IPUMS data file (uses synthetic data if not provided)"
    )

    args = parser.parse_args()

    # Build filters
    filters = {}
    if args.state:
        filters["state"] = args.state
    if args.min_age:
        filters["min_age"] = args.min_age
    if args.max_age:
        filters["max_age"] = args.max_age
    if args.sex:
        filters["sex"] = args.sex
    if args.employed:
        filters["employed"] = True

    # Initialize generator — auto-detect downloaded data if no file specified
    atus_enabled = not args.no_atus
    scf_enabled = not args.no_scf
    names_enabled = not args.no_names
    if args.data_file:
        gen = CharacterGenerator.from_ipums_file(args.data_file, enrich_atus=atus_enabled, enrich_scf=scf_enabled, generate_names=names_enabled)
    else:
        data_dir = Path(__file__).parent / "data"
        data_files = sorted(data_dir.glob("*.dat.gz")) if data_dir.exists() else []
        if data_files:
            gen = CharacterGenerator.from_ipums_file(data_files[-1], enrich_atus=atus_enabled, enrich_scf=scf_enabled, generate_names=names_enabled)
        else:
            gen = CharacterGenerator(enrich_atus=atus_enabled, enrich_scf=scf_enabled, generate_names=names_enabled)

    if gen._using_synthetic:
        print("Note: Using synthetic sample data.", file=sys.stderr)
        print("For real census data, run:", file=sys.stderr)
        print("  python -m src.ipums_downloader download", file=sys.stderr)
        print(file=sys.stderr)

    # Generate profiles
    try:
        profiles = gen.sample(n=args.count, filters=filters if filters else None, seed=args.seed)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    # Output
    if args.json:
        output = [p.to_dict() for p in profiles]
        print(json.dumps(output, indent=2))
    else:
        for i, profile in enumerate(profiles, 1):
            if args.count > 1:
                print(f"--- Character {i} ---")
            print(profile)
            print(profile.to_narrative())
            print()


if __name__ == "__main__":
    main()
