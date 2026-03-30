"""
Materials Project Search Module
================================
This file handles all communication with the Materials Project database.

WHAT IS THE MATERIALS PROJECT?
Materials Project (materialsproject.org) is the largest open computational
materials database, containing 154,000+ materials with properties calculated
using Density Functional Theory (DFT). It's run by Lawrence Berkeley National
Laboratory and funded by the U.S. Department of Energy.

WHY DO WE QUERY IT SEPARATELY FROM OPTIMADE?
OPTIMADE gives us basic structural data (formula, elements, lattice).
The Materials Project API (mp-api) gives us MUCH richer data:
  - Formation energy (is this material energetically favorable to form?)
  - Energy above convex hull (is it thermodynamically stable?)
  - Band gap (is it a metal, semiconductor, or insulator?)
  - Density, crystal system, space group, magnetic ordering, etc.

So we use OPTIMADE for breadth (27 databases) and mp-api for depth
(rich properties from one database).

HOW THE mp-api LIBRARY WORKS:
The `MPRester` class is our interface. It's a "context manager" — we use it
with Python's `with` statement, which automatically handles opening and closing
the connection:

    with MPRester("API_KEY") as mpr:
        results = mpr.summary.search(elements=["Si", "O"])

The `.summary.search()` method is the main workhorse. It accepts filters like:
  - elements: list of elements that MUST be in the material
  - band_gap: tuple of (min, max) in eV
  - is_stable: True/False
  - crystal_system: "Cubic", "Hexagonal", etc.
  - And many more (see mp-api docs)
"""

from mp_api.client import MPRester
from typing import Optional
import config


def search_materials_project(
    elements: list[str],
    band_gap_min: Optional[float] = None,
    band_gap_max: Optional[float] = None,
    formation_energy_min: Optional[float] = None,
    formation_energy_max: Optional[float] = None,
    e_above_hull_max: Optional[float] = None,
    is_stable: Optional[bool] = None,
    crystal_system: Optional[str] = None,
    density_min: Optional[float] = None,
    density_max: Optional[float] = None,
    nsites_max: Optional[int] = None,
    num_results: int = config.MP_MAX_RESULTS,
) -> list[dict]:
    """
    Search Materials Project for materials matching the given criteria.

    WHAT THIS FUNCTION DOES:
    1. Takes in filter parameters from the user interface
    2. Builds the appropriate query for the Materials Project API
    3. Sends the query and receives results
    4. Converts each result into a clean Python dictionary
    5. Returns a list of those dictionaries

    PARAMETERS EXPLAINED:
    ---------------------
    elements : list[str]
        Elements that MUST be present. e.g., ["Si", "O"] finds SiO2, Si2O3, etc.
        This is a "contains" search, not "exact match."

    band_gap_min, band_gap_max : float, optional
        Band gap range in electron-volts (eV).
        - 0 eV = metal (conducts electricity)
        - 0.1-3.0 eV = semiconductor (used in electronics, solar cells)
        - >3.0 eV = insulator (doesn't conduct)

    formation_energy_min, formation_energy_max : float, optional
        Formation energy per atom in eV/atom.
        - Negative values = material is energetically favorable to form
        - More negative = more stable
        - Positive = unlikely to form spontaneously

    e_above_hull_max : float, optional
        Maximum energy above the convex hull in eV/atom.
        This is the MOST IMPORTANT stability metric.
        - 0.0 = on the hull (thermodynamically stable ground state)
        - <0.025 = likely synthesizable
        - <0.1 = possibly metastable
        - >0.1 = probably decomposes into other phases

    is_stable : bool, optional
        If True, only return materials on the convex hull (e_above_hull = 0).
        This is the strictest stability filter.

    crystal_system : str, optional
        One of: "Cubic", "Hexagonal", "Trigonal", "Tetragonal",
                "Orthorhombic", "Monoclinic", "Triclinic"

    density_min, density_max : float, optional
        Density range in g/cm³.

    nsites_max : int, optional
        Maximum number of atoms in the unit cell. Smaller = simpler structure.

    num_results : int
        Maximum number of results to return.

    RETURNS:
    --------
    list[dict] : Each dict contains material properties. See the code below
                 for exactly which fields are included.
    """

    # -------------------------------------------------------------------------
    # Step 1: Check that we have an API key
    # -------------------------------------------------------------------------
    if not config.MP_API_KEY:
        raise ValueError(
            "No Materials Project API key found!\n"
            "Please add your key to the .env file:\n"
            "  MP_API_KEY=your_key_here\n"
            "Get a free key at: https://materialsproject.org"
        )

    # -------------------------------------------------------------------------
    # Step 2: Build the search parameters
    # -------------------------------------------------------------------------
    # We only include parameters that the user actually set.
    # If a parameter is None, we don't pass it to the API (no filter).
    search_kwargs = {}

    # Elements filter
    if elements and len(elements) > 0:
        search_kwargs["elements"] = elements

    # Band gap range
    # The API expects a tuple: (min, max)
    if band_gap_min is not None or band_gap_max is not None:
        bg_min = band_gap_min if band_gap_min is not None else 0.0
        bg_max = band_gap_max if band_gap_max is not None else 999.0
        search_kwargs["band_gap"] = (bg_min, bg_max)

    # Stability filter
    if is_stable is not None:
        search_kwargs["is_stable"] = is_stable

    # Energy above hull
    if e_above_hull_max is not None:
        search_kwargs["energy_above_hull"] = (0.0, e_above_hull_max)

    # Crystal system
    if crystal_system:
        # mp-api expects the crystal system as a CrystalSystem enum,
        # but it also accepts string values
        search_kwargs["crystal_system"] = crystal_system

    # Number of sites
    if nsites_max:
        search_kwargs["nsites"] = (1, nsites_max)

    # Always specify which fields we want back (saves bandwidth)
    search_kwargs["fields"] = config.MP_DEFAULT_FIELDS
    search_kwargs["num_chunks"] = None  # Get all results at once

    # -------------------------------------------------------------------------
    # Step 3: Execute the search
    # -------------------------------------------------------------------------
    # MPRester is a "context manager" — the `with` block automatically
    # opens and closes the API connection.
    results = []

    try:
        with MPRester(config.MP_API_KEY) as mpr:
            docs = mpr.summary.search(**search_kwargs)

            # Limit results
            docs = docs[:num_results]

            # -----------------------------------------------------------------
            # Step 4: Convert each result to a clean dictionary
            # -----------------------------------------------------------------
            for doc in docs:
                # Extract symmetry info safely
                # (some materials might not have symmetry data)
                crystal_sys = None
                space_group = None
                if hasattr(doc, "symmetry") and doc.symmetry is not None:
                    crystal_sys = str(doc.symmetry.crystal_system) if doc.symmetry.crystal_system else None
                    space_group = doc.symmetry.symbol if hasattr(doc.symmetry, "symbol") else None

                # Build the result dictionary
                material = {
                    "material_id": str(doc.material_id),
                    "formula": doc.formula_pretty if hasattr(doc, "formula_pretty") else str(doc.composition),
                    "crystal_system": crystal_sys,
                    "space_group": space_group,
                    "formation_energy_per_atom": (
                        round(doc.formation_energy_per_atom, 4)
                        if doc.formation_energy_per_atom is not None
                        else None
                    ),
                    "energy_above_hull": (
                        round(doc.energy_above_hull, 4)
                        if doc.energy_above_hull is not None
                        else None
                    ),
                    "is_stable": doc.is_stable if hasattr(doc, "is_stable") else None,
                    "band_gap": (
                        round(doc.band_gap, 3)
                        if doc.band_gap is not None
                        else None
                    ),
                    "is_metal": doc.is_metal if hasattr(doc, "is_metal") else None,
                    "density": (
                        round(doc.density, 3)
                        if hasattr(doc, "density") and doc.density is not None
                        else None
                    ),
                    "volume": (
                        round(doc.volume, 2)
                        if hasattr(doc, "volume") and doc.volume is not None
                        else None
                    ),
                    "nsites": doc.nsites if hasattr(doc, "nsites") else None,
                    "elements": (
                        [str(e) for e in doc.elements]
                        if hasattr(doc, "elements") and doc.elements
                        else []
                    ),
                    "source": "Materials Project",
                }

                # Post-filter: density range
                # The MP API doesn't directly support density filtering,
                # so we filter after retrieval
                if density_min is not None and material["density"] is not None:
                    if material["density"] < density_min:
                        continue
                if density_max is not None and material["density"] is not None:
                    if material["density"] > density_max:
                        continue

                # Post-filter: formation energy range
                if formation_energy_min is not None and material["formation_energy_per_atom"] is not None:
                    if material["formation_energy_per_atom"] < formation_energy_min:
                        continue
                if formation_energy_max is not None and material["formation_energy_per_atom"] is not None:
                    if material["formation_energy_per_atom"] > formation_energy_max:
                        continue

                results.append(material)

    except Exception as e:
        # If the API call fails, we raise the error with a helpful message
        raise ConnectionError(
            f"Materials Project search failed: {str(e)}\n"
            "Possible causes:\n"
            "  1. Invalid API key (check your .env file)\n"
            "  2. No internet connection\n"
            "  3. Materials Project servers are down\n"
            "  4. Rate limit exceeded (wait a minute and try again)"
        ) from e

    return results