"""
MatScout Search Package
=======================
This file makes the 'search' folder a Python package.

WHAT IS __init__.py?
In Python, a folder is just a folder. But if you put an __init__.py file
inside it, Python treats it as a "package" — meaning you can import from it.

Without this file:
    from search import mp_search  ← ERROR: 'search' is not a package

With this file:
    from search import mp_search  ← Works!

This file can be empty, but we use it to make imports cleaner.
Instead of:
    from search.mp_search import search_materials_project
    from search.optimade_search import search_optimade

Users of our package can do:
    from search import search_materials_project, search_optimade
"""

from search.mp_search import search_materials_project
from search.optimade_search import search_optimade
from search.normalizer import normalize_mp_results, normalize_optimade_results