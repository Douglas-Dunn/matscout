"""
MatScout Configuration
======================
Central place for all settings, constants, and defaults.

WHY THIS FILE EXISTS:
Instead of scattering numbers and strings throughout our code (called
"magic numbers"), we put them all here. This means:
  1. If you want to change a default, you change ONE file
  2. You can see all settings at a glance
  3. Other files just import what they need: `from config import ELEMENTS`
"""

import os
from dotenv import load_dotenv

# Load environment variables from .env file
# This reads the .env file and makes its contents available via os.getenv()
load_dotenv()

# =============================================================================
# API KEYS
# =============================================================================
# These are loaded from your .env file, NOT hardcoded here.
# If MP_API_KEY is None, the Materials Project search won't work.
MP_API_KEY = os.getenv("MP_API_KEY")

# =============================================================================
# OPTIMADE CONFIGURATION
# =============================================================================
# We don't query ALL 27 OPTIMADE providers every time — that would be slow
# and some providers are unreliable. These are the most useful, stable ones.
#
# Each entry is:
#   "Provider Name": "base_url"
#
# You can find the full list at: https://providers.optimade.org/
# We start with a curated set of the most reliable and data-rich providers.

OPTIMADE_PROVIDERS = {
    "AFLOW": "https://aflow.org/API/optimade",
    "OQMD": "https://oqmd.org/optimade",
    "JARVIS": "https://jarvis.nist.gov/optimade/jarvisdft",
    "COD": "https://www.crystallography.net/cod/optimade",
    "NOMAD": "https://nomad-lab.eu/prod/v1/optimade",
    "Alexandria": "https://alexandria.icams.rub.de/pbe",
    "Materials Cloud": "https://optimade.materialscloud.org/main/mc3d-pbe-v1",
}

OPTIMADE_TIMEOUT = 90

# Timeout for OPTIMADE queries (seconds per provider)
# Some providers are slow — we don't want to wait forever
OPTIMADE_TIMEOUT = 60

# Maximum results to request per provider
OPTIMADE_MAX_RESULTS = 50

# =============================================================================
# MATERIALS PROJECT CONFIGURATION
# =============================================================================
# Default fields to retrieve from Materials Project
# These are the most useful properties for screening
MP_DEFAULT_FIELDS = [
    "material_id",
    "formula_pretty",
    "composition",
    "symmetry",
    "structure",
    "formation_energy_per_atom",
    "energy_above_hull",
    "is_stable",
    "band_gap",
    "is_metal",
    "density",
    "volume",
    "nsites",
    "elements",
]

# Maximum results from Materials Project per query
MP_MAX_RESULTS = 100

# =============================================================================
# PERIODIC TABLE DATA
# =============================================================================
# All elements, grouped by category for the UI element selector
ELEMENTS = [
    "H", "He", "Li", "Be", "B", "C", "N", "O", "F", "Ne",
    "Na", "Mg", "Al", "Si", "P", "S", "Cl", "Ar",
    "K", "Ca", "Sc", "Ti", "V", "Cr", "Mn", "Fe", "Co", "Ni", "Cu", "Zn",
    "Ga", "Ge", "As", "Se", "Br", "Kr",
    "Rb", "Sr", "Y", "Zr", "Nb", "Mo", "Tc", "Ru", "Rh", "Pd", "Ag", "Cd",
    "In", "Sn", "Sb", "Te", "I", "Xe",
    "Cs", "Ba", "La", "Ce", "Pr", "Nd", "Pm", "Sm", "Eu", "Gd", "Tb", "Dy",
    "Ho", "Er", "Tm", "Yb", "Lu",
    "Hf", "Ta", "W", "Re", "Os", "Ir", "Pt", "Au", "Hg",
    "Tl", "Pb", "Bi", "Po", "At", "Rn",
    "Fr", "Ra", "Ac", "Th", "Pa", "U", "Np", "Pu",
]

# Common element groups for quick selection in the UI
ELEMENT_GROUPS = {
    "Alkali Metals": ["Li", "Na", "K", "Rb", "Cs"],
    "Alkaline Earth Metals": ["Be", "Mg", "Ca", "Sr", "Ba"],
    "Transition Metals (3d)": ["Sc", "Ti", "V", "Cr", "Mn", "Fe", "Co", "Ni", "Cu", "Zn"],
    "Transition Metals (4d)": ["Y", "Zr", "Nb", "Mo", "Ru", "Rh", "Pd", "Ag", "Cd"],
    "Transition Metals (5d)": ["Hf", "Ta", "W", "Re", "Os", "Ir", "Pt", "Au", "Hg"],
    "Post-Transition Metals": ["Al", "Ga", "In", "Sn", "Tl", "Pb", "Bi"],
    "Metalloids": ["B", "Si", "Ge", "As", "Sb", "Te"],
    "Nonmetals": ["H", "C", "N", "O", "P", "S", "Se"],
    "Halogens": ["F", "Cl", "Br", "I"],
    "Noble Gases": ["He", "Ne", "Ar", "Kr", "Xe"],
    "Lanthanides": ["La", "Ce", "Pr", "Nd", "Sm", "Eu", "Gd", "Tb", "Dy", "Ho", "Er", "Tm", "Yb", "Lu"],
    "Actinides": ["Ac", "Th", "Pa", "U"],
}

# =============================================================================
# CRYSTAL SYSTEM OPTIONS
# =============================================================================
CRYSTAL_SYSTEMS = [
    "Cubic",
    "Hexagonal",
    "Trigonal",
    "Tetragonal",
    "Orthorhombic",
    "Monoclinic",
    "Triclinic",
]

# =============================================================================
# DEFAULT SEARCH RANGES
# =============================================================================
# These define the slider ranges in the UI
DEFAULTS = {
    "band_gap_min": 0.0,
    "band_gap_max": 12.0,          # eV — widest band gaps are ~12 eV (e.g., LiF)
    "formation_energy_min": -5.0,   # eV/atom — very stable materials
    "formation_energy_max": 1.0,    # eV/atom — positive means unstable
    "e_above_hull_max": 0.1,        # eV/atom — typical stability threshold
    "density_min": 0.0,
    "density_max": 25.0,            # g/cm³ — osmium is ~22.6
    "nsites_min": 1,
    "nsites_max": 200,              # atoms per unit cell
}

# =============================================================================
# DISPLAY SETTINGS
# =============================================================================
# How many decimal places to show for different properties
DISPLAY_PRECISION = {
    "formation_energy_per_atom": 4,
    "energy_above_hull": 4,
    "band_gap": 3,
    "density": 3,
    "volume": 2,
}

# Column display names (maps internal names to human-readable labels)
COLUMN_LABELS = {
    "material_id": "ID",
    "formula": "Formula",
    "crystal_system": "Crystal System",
    "space_group": "Space Group",
    "band_gap": "Band Gap (eV)",
    "formation_energy_per_atom": "Form. Energy (eV/atom)",
    "energy_above_hull": "E Above Hull (eV/atom)",
    "is_stable": "Stable?",
    "density": "Density (g/cm³)",
    "volume": "Volume (ų)",
    "nsites": "Sites",
    "source": "Database",
}