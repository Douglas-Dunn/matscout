"""
OPTIMADE Multi-Database Search Module
=======================================
This file handles searching across multiple materials databases using the
OPTIMADE (Open Databases Integration for Materials Design) API.

WHAT IS OPTIMADE?
OPTIMADE is a standardized REST API that lets you query 27+ materials databases
using the SAME query language. Before OPTIMADE, if you wanted to search
Materials Project, AFLOW, OQMD, and JARVIS, you'd need to learn 4 different
APIs with 4 different query formats. OPTIMADE gives you ONE format that works
everywhere.

WHAT DATA DOES OPTIMADE RETURN?
OPTIMADE returns primarily STRUCTURAL data:
  - Chemical formula
  - Elements and their proportions
  - Number of atoms (sites) in the unit cell
  - Lattice vectors (the shape of the repeating unit)
  - Atomic positions
  - Space group (sometimes)

It does NOT typically return:
  - Band gap
  - Formation energy
  - Density
  - Elastic properties

This is why we use OPTIMADE for BREADTH (search many databases) and
Materials Project for DEPTH (get rich properties).

THE OPTIMADE FILTER LANGUAGE:
OPTIMADE uses a simple filter syntax:
  - elements HAS "Si"                    → contains silicon
  - elements HAS ALL "Si","O"            → contains both Si and O
  - elements HAS ANY "Si","Ge"           → contains Si or Ge
  - nelements = 2                        → exactly 2 elements (binary)
  - nelements >= 3                       → 3 or more elements
  - nsites <= 20                         → 20 or fewer atoms in unit cell
  - chemical_formula_reduced = "SiO2"    → exact reduced formula
  - NOT elements HAS "Pb"               → excludes lead

Filters can be combined with AND/OR:
  - elements HAS ALL "Si","O" AND nelements = 2

IMPORTANT CAVEATS:
  - Not all providers support all filters (some will return errors)
  - Response times vary wildly (1 second to 30+ seconds)
  - Some providers may be temporarily down
  - Data completeness varies by provider
  We handle ALL of this with error handling and timeouts.
"""

import requests
import json
from typing import Optional
from concurrent.futures import ThreadPoolExecutor, as_completed
import config


def _build_optimade_filter(
    elements: list[str],
    exclude_elements: Optional[list[str]] = None,
    nelements_min: Optional[int] = None,
    nelements_max: Optional[int] = None,
    nsites_max: Optional[int] = None,
    formula: Optional[str] = None,
) -> str:
    """
    Build an OPTIMADE filter string from user-friendly parameters.

    WHAT THIS DOES:
    Converts Python parameters into the OPTIMADE filter language.
    For example:
        elements=["Si", "O"], nelements_max=3
    becomes:
        'elements HAS ALL "Si","O" AND nelements <= 3'

    This function exists so the rest of our code doesn't need to know
    the OPTIMADE filter syntax — it just passes Python objects.
    """
    filters = []

    # --- Elements that MUST be present ---
    if elements and len(elements) > 0:
        # Format: elements HAS ALL "Si","O","N"
        element_list = ",".join(f'"{e}"' for e in elements)
        if len(elements) == 1:
            filters.append(f'elements HAS {element_list}')
        else:
            filters.append(f'elements HAS ALL {element_list}')

    # --- Elements to EXCLUDE ---
    if exclude_elements:
        for el in exclude_elements:
            filters.append(f'NOT elements HAS "{el}"')

    # --- Number of elements ---
    if nelements_min is not None:
        filters.append(f'nelements >= {nelements_min}')
    if nelements_max is not None:
        filters.append(f'nelements <= {nelements_max}')

    # --- Number of sites (atoms in unit cell) ---
    if nsites_max is not None:
        filters.append(f'nsites <= {nsites_max}')

    # --- Exact formula match ---
    if formula:
        filters.append(f'chemical_formula_reduced = "{formula}"')

    # Join all filters with AND
    return " AND ".join(filters) if filters else ""


def _query_single_provider(
    provider_name: str,
    base_url: str,
    filter_string: str,
    max_results: int = config.OPTIMADE_MAX_RESULTS,
    timeout: int = config.OPTIMADE_TIMEOUT,
) -> dict:
    """
    Query a single OPTIMADE provider and return results.

    WHY IS THIS A SEPARATE FUNCTION?
    Because we query multiple providers IN PARALLEL (at the same time).
    Each provider query runs in its own thread. This function handles
    one provider, and the main function spawns multiple threads.

    RETURNS:
    A dictionary with:
      - "provider": name of the database
      - "success": True/False
      - "results": list of structure dictionaries (if success)
      - "error": error message (if failure)
      - "count": number of results
    """
    try:
        # Build the full URL
        # OPTIMADE endpoints follow this pattern:
        #   {base_url}/v1/structures?filter={filter}&page_limit={limit}
        url = f"{base_url}/v1/structures"
        params = {
            "page_limit": max_results,
            "response_fields": "chemical_formula_reduced,elements,nelements,nsites,lattice_vectors,dimension_types",
        }

        if filter_string:
            params["filter"] = filter_string

        # Make the HTTP request
        # requests.get() sends an HTTP GET request to the URL
        # timeout= prevents waiting forever if a server is slow
        response = requests.get(
    url,
    params=params,
    timeout=timeout,
    headers={
        "User-Agent": "MatScout/0.1 (materials screening tool; Python/requests)",
        "Accept": "application/json",
    },
)

        # Check if the request was successful
        # HTTP 200 = success, anything else = error
        if response.status_code != 200:
            return {
                "provider": provider_name,
                "success": False,
                "results": [],
                "error": f"HTTP {response.status_code}",
                "count": 0,
            }

        # Parse the JSON response
        data = response.json()

        # OPTIMADE responses have this structure:
        # {
        #   "data": [
        #     {
        #       "type": "structures",
        #       "id": "some_id",
        #       "attributes": {
        #         "chemical_formula_reduced": "SiO2",
        #         "elements": ["O", "Si"],
        #         "nsites": 9,
        #         ...
        #       }
        #     },
        #     ...
        #   ]
        # }

        structures = []
        for entry in data.get("data", []):
            attrs = entry.get("attributes", {})

            structure = {
                "material_id": f"{provider_name}:{entry.get('id', 'unknown')}",
                "formula": attrs.get("chemical_formula_reduced", "Unknown"),
                "elements": attrs.get("elements", []),
                "nelements": attrs.get("nelements"),
                "nsites": attrs.get("nsites"),
                "source": provider_name,
                # These fields aren't in OPTIMADE but we include them
                # as None for compatibility with the normalized format
                "crystal_system": None,
                "space_group": None,
                "band_gap": None,
                "formation_energy_per_atom": None,
                "energy_above_hull": None,
                "is_stable": None,
                "density": None,
                "volume": None,
                "is_metal": None,
            }
            structures.append(structure)

        return {
            "provider": provider_name,
            "success": True,
            "results": structures,
            "error": None,
            "count": len(structures),
        }

    except requests.exceptions.Timeout:
        return {
            "provider": provider_name,
            "success": False,
            "results": [],
            "error": "Timeout (server too slow)",
            "count": 0,
        }
    except requests.exceptions.ConnectionError:
        return {
            "provider": provider_name,
            "success": False,
            "results": [],
            "error": "Connection failed (server may be down)",
            "count": 0,
        }
    except json.JSONDecodeError:
        return {
            "provider": provider_name,
            "success": False,
            "results": [],
            "error": "Invalid response (not valid JSON)",
            "count": 0,
        }
    except Exception as e:
        return {
            "provider": provider_name,
            "success": False,
            "results": [],
            "error": str(e),
            "count": 0,
        }


def search_optimade(
    elements: list[str],
    exclude_elements: Optional[list[str]] = None,
    nelements_min: Optional[int] = None,
    nelements_max: Optional[int] = None,
    nsites_max: Optional[int] = None,
    formula: Optional[str] = None,
    providers: Optional[dict[str, str]] = None,
    max_results_per_provider: int = config.OPTIMADE_MAX_RESULTS,
) -> dict:
    """
    Search multiple OPTIMADE providers in parallel.

    HOW PARALLEL SEARCHING WORKS:
    Instead of querying databases one at a time (which could take
    8 × 30 seconds = 4 minutes), we query them ALL AT ONCE using
    Python's ThreadPoolExecutor. This means all 8 queries happen
    simultaneously, and the total time is just the time of the
    SLOWEST provider (maybe 30 seconds max instead of 4 minutes).

    RETURNS:
    A dictionary containing:
      - "results": list of all materials found (combined from all providers)
      - "provider_status": dict of {provider_name: {success, count, error}}
      - "total_count": total number of materials found
      - "providers_queried": number of providers we tried
      - "providers_succeeded": number that returned results
    """
    if providers is None:
        providers = config.OPTIMADE_PROVIDERS

    # Build the filter string
    filter_string = _build_optimade_filter(
        elements=elements,
        exclude_elements=exclude_elements,
        nelements_min=nelements_min,
        nelements_max=nelements_max,
        nsites_max=nsites_max,
        formula=formula,
    )

    # =========================================================================
    # PARALLEL EXECUTION
    # =========================================================================
    # ThreadPoolExecutor creates a "pool" of worker threads.
    # max_workers=len(providers) means one thread per provider.
    # Each thread runs _query_single_provider() independently.
    #
    # as_completed() yields results as they finish, not in submission order.
    # This means we can show results from fast providers while slow ones
    # are still loading — useful for the UI later.
    # =========================================================================

    all_results = []
    provider_status = {}

    with ThreadPoolExecutor(max_workers=len(providers)) as executor:
        # Submit all queries
        # future_to_provider maps each "future" (a pending result) to its
        # provider name, so we can track which result came from where.
        future_to_provider = {}
        for name, url in providers.items():
            future = executor.submit(
                _query_single_provider,
                provider_name=name,
                base_url=url,
                filter_string=filter_string,
                max_results=max_results_per_provider,
            )
            future_to_provider[future] = name

        # Collect results as they complete
        for future in as_completed(future_to_provider):
            provider_name = future_to_provider[future]
            try:
                result = future.result()
                provider_status[provider_name] = {
                    "success": result["success"],
                    "count": result["count"],
                    "error": result["error"],
                }
                if result["success"]:
                    all_results.extend(result["results"])
            except Exception as e:
                provider_status[provider_name] = {
                    "success": False,
                    "count": 0,
                    "error": str(e),
                }

    # Count successes
    providers_succeeded = sum(
        1 for s in provider_status.values() if s["success"]
    )

    return {
        "results": all_results,
        "provider_status": provider_status,
        "total_count": len(all_results),
        "providers_queried": len(providers),
        "providers_succeeded": providers_succeeded,
        "filter_used": filter_string,
    }