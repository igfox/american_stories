#!/usr/bin/env python3
"""
Automated setup for the American Stories project.

Creates a virtual environment, installs dependencies, configures the
IPUMS API key, and downloads freely available datasets.

Usage:
    python setup_project.py              # Full setup with data downloads
    python setup_project.py --skip-data  # Setup without downloading datasets
"""

import argparse
import os
import platform
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent
DATA_DIR = PROJECT_ROOT / "data"
VENV_DIR = PROJECT_ROOT / ".venv"
ENV_FILE = PROJECT_ROOT / ".env"
ENV_EXAMPLE = PROJECT_ROOT / ".env.example"
REQUIREMENTS = PROJECT_ROOT / "requirements.txt"

IS_WINDOWS = platform.system() == "Windows"
PYTHON_BIN = VENV_DIR / ("Scripts" if IS_WINDOWS else "bin") / ("python.exe" if IS_WINDOWS else "python")
PIP_BIN = VENV_DIR / ("Scripts" if IS_WINDOWS else "bin") / ("pip.exe" if IS_WINDOWS else "pip")


def run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    """Run a subprocess, printing the command first."""
    print(f"  $ {' '.join(str(c) for c in cmd)}")
    return subprocess.run(cmd, check=True, **kwargs)


def create_venv():
    """Create a virtual environment if it doesn't already exist."""
    if VENV_DIR.exists():
        print(f"Virtual environment already exists: {VENV_DIR}")
        return

    print("Creating virtual environment...")
    run([sys.executable, "-m", "venv", str(VENV_DIR)])
    print(f"Created: {VENV_DIR}")


def install_dependencies():
    """Install project dependencies into the virtual environment."""
    print("\nInstalling dependencies...")
    run([str(PIP_BIN), "install", "--upgrade", "pip"], capture_output=True)
    run([str(PIP_BIN), "install", "-r", str(REQUIREMENTS)])


def configure_env():
    """Prompt for IPUMS API key and write .env file."""
    if ENV_FILE.exists():
        print(f"\n.env file already exists: {ENV_FILE}")
        return

    print("\n--- IPUMS API Key ---")
    print("An IPUMS API key is needed to download Census/ACS microdata.")
    print("Get a free key at: https://account.ipums.org/api_keys")
    print("(Press Enter to skip — you can add it to .env later)")

    api_key = input("\nIPUMS API key: ").strip()

    if api_key:
        ENV_FILE.write_text(f"IPUMS_API_KEY={api_key}\n", encoding="utf-8")
        print(f"Saved API key to {ENV_FILE}")
    else:
        # Copy example file so .env exists with placeholder
        if ENV_EXAMPLE.exists():
            ENV_FILE.write_text(ENV_EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
            print(f"Created {ENV_FILE} from template — edit it to add your key.")
        else:
            ENV_FILE.write_text("IPUMS_API_KEY=your_api_key_here\n", encoding="utf-8")
            print(f"Created {ENV_FILE} with placeholder — edit it to add your key.")


def create_data_dirs():
    """Create the data directory structure."""
    dirs = [
        DATA_DIR / "atus" / "raw",
        DATA_DIR / "scf",
        DATA_DIR / "names" / "raw",
        DATA_DIR / "onet",
    ]
    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)
    print(f"\nCreated data directories under {DATA_DIR}/")


def download_datasets():
    """Download freely available datasets using project modules."""
    print("\n" + "=" * 60)
    print("DOWNLOADING DATASETS")
    print("=" * 60)

    # We run each download in the venv's Python so imports work
    python = str(PYTHON_BIN)

    # 1. ATUS (BLS — no auth required)
    print("\n--- ATUS (American Time Use Survey) ---")
    try:
        run([python, "-c", "from src.atus_enrichment import download_atus_data; download_atus_data()"])
        print("ATUS download complete.")
    except subprocess.CalledProcessError:
        print("WARNING: ATUS download failed. You can retry later:")
        print("  python -c \"from src.atus_enrichment import download_atus_data; download_atus_data()\"")

    # 2. SCF (Federal Reserve — no auth required)
    print("\n--- SCF (Survey of Consumer Finances) ---")
    try:
        run([python, "-c", "from src.scf_enrichment import download_scf_data; download_scf_data()"])
        print("SCF download complete.")
    except subprocess.CalledProcessError:
        print("WARNING: SCF download failed. You can retry later:")
        print("  python -c \"from src.scf_enrichment import download_scf_data; download_scf_data()\"")

    # 3. Census Surnames (Census Bureau — no auth required)
    print("\n--- Census 2010 Surnames ---")
    try:
        run([python, "-c", "from src.name_enrichment import download_census_surnames; download_census_surnames()"])
        print("Census surnames download complete.")
    except subprocess.CalledProcessError:
        print("WARNING: Census surnames download failed. You can retry later:")
        print("  python -c \"from src.name_enrichment import download_census_surnames; download_census_surnames()\"")

    # 4. SSA Baby Names (SSA — no auth required)
    print("\n--- SSA Baby Names ---")
    try:
        run([python, "-c", "from src.name_enrichment import download_ssa_names; download_ssa_names()"])
        print("SSA baby names download complete.")
    except subprocess.CalledProcessError:
        print("WARNING: SSA names download failed. You can retry later:")
        print("  python -c \"from src.name_enrichment import download_ssa_names; download_ssa_names()\"")


def print_manual_steps():
    """Print instructions for datasets that require manual download."""
    print("\n" + "=" * 60)
    print("MANUAL STEPS REQUIRED")
    print("=" * 60)

    print("""
1. IPUMS Census/ACS Data
   - Ensure your API key is set in .env
   - Run: python -m src.ipums_downloader download
   - Or visit https://usa.ipums.org/ to create a custom extract

2. O*NET Database
   - Visit: https://www.onetcenter.org/database.html
   - Download: "All text files" (db_xx_x_text.zip)
   - Extract to: data/onet/db_xx_x_text/
   - Also download the Census → SOC crosswalk:
     https://www.onetcenter.org/taxonomy/2019/soc.html

3. Harvard Dataverse First Names (optional, improves name generation)
   - Visit: https://dataverse.harvard.edu/dataset.xhtml?persistentId=doi:10.7910/DVN/SGKW0K
   - Download first name race/ethnicity distribution files
   - Save CSV files to: data/names/
""")


def main():
    parser = argparse.ArgumentParser(description="Set up the American Stories project")
    parser.add_argument(
        "--skip-data",
        action="store_true",
        help="Skip downloading datasets",
    )
    args = parser.parse_args()

    print("=" * 60)
    print("American Stories — Project Setup")
    print("=" * 60)

    create_venv()
    install_dependencies()
    configure_env()
    create_data_dirs()

    if args.skip_data:
        print("\nSkipping dataset downloads (--skip-data).")
    else:
        download_datasets()

    print_manual_steps()

    # Activation instructions
    print("=" * 60)
    print("SETUP COMPLETE")
    print("=" * 60)
    if IS_WINDOWS:
        print(f"\nActivate the virtual environment:")
        print(f"  .venv\\Scripts\\activate")
    else:
        print(f"\nActivate the virtual environment:")
        print(f"  source .venv/bin/activate")

    print("\nGenerate characters:")
    print("  python main.py")
    print("  python main.py -n 5 --state Texas --json")
    print()


if __name__ == "__main__":
    main()
