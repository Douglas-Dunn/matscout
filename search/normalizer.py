"""
Result Normalizer
==================
Converts results from different data sources into a unified format.

THE PROBLEM THIS SOLVES:
Materials Project returns results with fields like:
    {"material_id": "mp-149", "formula_pretty": "Si", "band_gap": 0.61, ...}

OPTIMADE returns results with fields like:
    {"id": "12345", "attributes": {"chemical_formula_reduced": "Si", ...}}

JARVIS returns results with fields like:
    {"jid": "JVASP-1234", "formula": "Si", "optb88vdw_bandgap": 0.61, ...}

Our app shouldn't care WHERE data came from — it just wants a table of
materials with standardized column names. This file handles that conversion.

THE NORMALIZED FORMAT:
Every material, regardless of source, gets converted to a dictionary with
these keys:

    {
        "material_id": str,                    # Unique ID (prefixed with source)
        "formula": str,                        # Chemical formula (e.g., "SiO2")
        "elements": list[str],                 # ["Si", "O"]
        "crystal_system": str or None,         # "Cubic", "Hexagonal", etc.
        "space_group": str or None,            # "Fm-3m", "P6_3/mmc", etc.
        "band_gap": float or None,             # eV
        "formation_energy_per_atom": float or None,  # eV/atom
        "energy_above_hull": float or None,    # eV/atom
        "is_stable": bool or None,             # On the convex hull?
        "density": float or None,              # g/cm³
        "volume": float or None,               # ų per unit cell
        "nsites": int or None,                 # Atoms per unit cell
        "source": str,                         # "Materials Project", "AFLOW", etc.
    }

Fields that a source doesn't provide are set to None.
"""

import pandas as pd
from typing import Optional


def normalize_mp_results(raw_results: list[dict]) -> list[dict]:
    """
    Normalize Materials Project results.

    Since our mp_search.py already outputs clean dictionaries, this
    function mainly validates and ensures consistency.

    In the future, if the MP API changes its output format, we only
    need to update THIS function — the rest of the app keeps working.
    """
    normalized = []
    for r in raw_results:
        normalized.append({
            "material_id": r.get("material_id", "unknown"),
            "formula": r.get("formula", "Unknown"),
            "elements": r.get("elements", []),
            "crystal_system": r.get("crystal_system"),
            "space_group": r.get("space_group"),
            "band_gap": r.get("band_gap"),
            "formation_energy_per_atom": r.get("formation_energy_per_atom"),
            "energy_above_hull": r.get("energy_above_hull"),
            "is_stable": r.get("is_stable"),
            "is_metal": r.get("is_metal"),
            "density": r.get("density"),
            "volume": r.get("volume"),
            "nsites": r.get("nsites"),
            "source": "Materials Project",
        })
    return normalized


def normalize_optimade_results(raw_results: list[dict]) -> list[dict]:
    """
    Normalize OPTIMADE results.

    OPTIMADE results are already cleaned up in optimade_search.py,
    but this function ensures the format is identical to MP results.
    """
    normalized = []
    for r in raw_results:
        normalized.append({
            "material_id": r.get("material_id", "unknown"),
            "formula": r.get("formula", "Unknown"),
            "elements": r.get("elements", []),
            "crystal_system": r.get("crystal_system"),
            "space_group": r.get("space_group"),
            "band_gap": r.get("band_gap"),
            "formation_energy_per_atom": r.get("formation_energy_per_atom"),
            "energy_above_hull": r.get("energy_above_hull"),
            "is_stable": r.get("is_stable"),
            "is_metal": r.get("is_metal"),
            "density": r.get("density"),
            "volume": r.get("volume"),
            "nsites": r.get("nsites"),
            "source": r.get("source", "OPTIMADE"),
        })
    return normalized


def results_to_dataframe(results: list[dict]) -> pd.DataFrame:
    """
    Convert a list of normalized result dicts into a pandas DataFrame.

    WHY USE A DATAFRAME?
    DataFrames are like spreadsheets in Python. They let you:
      - Display data as a table (Streamlit does this natively)
      - Sort by any column
      - Filter rows by condition
      - Export to CSV/Excel
      - Compute statistics (mean, median, etc.)

    Streamlit's st.dataframe() can display a DataFrame as an interactive
    table with sorting, searching, and resizing built in.
    """
    if not results:
        return pd.DataFrame()

    df = pd.DataFrame(results)

    # Reorder columns for readability
    column_order = [
        "material_id",
        "formula",
        "source",
        "crystal_system",
        "space_group",
        "band_gap",
        "formation_energy_per_atom",
        "energy_above_hull",
        "is_stable",
        "density",
        "volume",
        "nsites",
        "elements",
    ]

    # Only include columns that actually exist in the data
    existing_columns = [c for c in column_order if c in df.columns]
    df = df[existing_columns]

    return df


def merge_results(
    mp_results: Optional[list[dict]] = None,
    optimade_results: Optional[list[dict]] = None,
) -> pd.DataFrame:
    """
    Merge results from multiple sources into a single DataFrame.

    This handles deduplication — if the same material appears in both
    Materials Project (via mp-api) AND Materials Project (via OPTIMADE),
    we keep the mp-api version because it has richer data.

    DEDUPLICATION LOGIC:
    We can't just check material_id because different databases use
    different ID schemes. Instead, we deduplicate by FORMULA + SOURCE.
    If the same formula appears from the same source via two search
    paths, we keep the one with more data (more non-None fields).
    """
    all_results = []

    if mp_results:
        all_results.extend(normalize_mp_results(mp_results))

    if optimade_results:
        all_results.extend(normalize_optimade_results(optimade_results))

    if not all_results:
        return pd.DataFrame()

    df = results_to_dataframe(all_results)

    # Deduplicate: if we have the same formula from the same source,
    # keep the row with the most non-null values (richer data)
    if not df.empty and "formula" in df.columns and "source" in df.columns:
        # Count non-null values per row
        df["_data_richness"] = df.notna().sum(axis=1)
        # Sort so richest data is first, then drop duplicates
        df = df.sort_values("_data_richness", ascending=False)
        df = df.drop_duplicates(subset=["formula", "source"], keep="first")
        df = df.drop(columns=["_data_richness"])
        df = df.reset_index(drop=True)

    return df