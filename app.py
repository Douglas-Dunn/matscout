"""
MatScout — Unified Materials Screening Tool
=============================================
Layer 1: Multi-Database Search

This is the main entry point of the application.
Run it with: streamlit run app.py

WHAT THIS FILE DOES:
This creates the entire web interface using Streamlit. It has:
  1. A sidebar with search filters (elements, properties, database selection)
  2. A main area that displays search results in an interactive table
  3. A detail panel that shows more info when you click on a material
  4. Export functionality to download results as CSV

HOW STREAMLIT WORKS (important for understanding this code):
Streamlit is DIFFERENT from normal web apps. Here's the key concept:

  *** Every time the user interacts with ANY widget (clicks a button,  ***
  *** moves a slider, checks a checkbox), Streamlit RERUNS THIS ENTIRE ***
  *** SCRIPT FROM TOP TO BOTTOM.                                        ***

This means:
  - Variables don't persist between reruns (unless you use st.session_state)
  - Expensive operations (API calls, model loading) should be cached
  - The order of your code matters — widgets must be defined before they're used

We use TWO caching strategies:
  - @st.cache_data: Caches function RESULTS (for API responses, data)
  - @st.cache_resource: Caches function RESOURCES (for objects that persist)
  - st.session_state: Stores data that persists between reruns
"""

import streamlit as st
import pandas as pd
import time

# Our modules
import config
from search.mp_search import search_materials_project
from search.optimade_search import search_optimade
from search.normalizer import merge_results, results_to_dataframe


# =============================================================================
# PAGE CONFIGURATION
# =============================================================================
# This MUST be the first Streamlit command in the script.
# It sets the page title, icon, and layout.
st.set_page_config(
    page_title="MatScout — Materials Search",
    page_icon="🔬",
    layout="wide",           # Use the full width of the browser
    initial_sidebar_state="expanded",
)


# =============================================================================
# CUSTOM STYLING
# =============================================================================
# Streamlit allows custom CSS to tweak the appearance.
# We keep it minimal — just cleaning up some defaults.
st.markdown("""
<style>
    /* Make the main content area a bit more readable */
    .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
    }
    /* Style the metric cards */
    [data-testid="stMetricValue"] {
        font-size: 1.8rem;
    }
    /* Make dataframe headers stand out */
    .stDataFrame thead th {
        background-color: #f0f2f6;
        font-weight: 700;
    }
</style>
""", unsafe_allow_html=True)


# =============================================================================
# HEADER
# =============================================================================
st.title("🔬 MatScout")
st.markdown(
    "*Unified materials database search — query Materials Project, AFLOW, "
    "OQMD, JARVIS, and more from one interface.*"
)
st.divider()


# =============================================================================
# SESSION STATE INITIALIZATION
# =============================================================================
# st.session_state is a dictionary that persists between reruns.
# We use it to store search results so they don't disappear when
# the user interacts with other widgets.
if "search_results" not in st.session_state:
    st.session_state.search_results = None
if "provider_status" not in st.session_state:
    st.session_state.provider_status = None
if "search_performed" not in st.session_state:
    st.session_state.search_performed = False


# =============================================================================
# SIDEBAR — SEARCH FILTERS
# =============================================================================
with st.sidebar:
    st.header("🔍 Search Filters")

    # ---- Database Selection ----
    st.subheader("Databases")
    search_mp = st.checkbox(
        "Materials Project (rich data)",
        value=True,
        help="Searches Materials Project via its dedicated API. "
             "Returns rich property data: band gap, formation energy, "
             "density, stability, crystal system, etc."
    )
    search_optimade_flag = st.checkbox(
        "Multi-Database (OPTIMADE)",
        value=False,
        help="Searches across 8+ databases simultaneously via OPTIMADE. "
             "Returns structural data (formula, elements, sites) but fewer "
             "computed properties."
    )

    # Show which OPTIMADE providers will be queried
    if search_optimade_flag:
        with st.expander("OPTIMADE Providers", expanded=False):
            st.caption("These databases will be searched:")
            for provider_name in config.OPTIMADE_PROVIDERS:
                st.markdown(f"- {provider_name}")
            st.caption(
                f"⏱️ Timeout: {config.OPTIMADE_TIMEOUT}s per provider"
            )

    st.divider()

    # ---- Element Selection ----
    st.subheader("Elements")

    # Quick-select element groups
    selected_group = st.selectbox(
        "Quick select group",
        options=["(Custom selection)"] + list(config.ELEMENT_GROUPS.keys()),
        help="Choose a preset group of elements, or select custom ones below."
    )

    # Determine default elements based on group selection
    if selected_group != "(Custom selection)":
        default_elements = config.ELEMENT_GROUPS[selected_group]
    else:
        default_elements = []

    # Element multi-select
    selected_elements = st.multiselect(
        "Select elements (material MUST contain ALL of these)",
        options=config.ELEMENTS,
        default=default_elements,
        help="The material must contain ALL selected elements. "
             "For example, selecting Si and O will find SiO2, Si2O3, etc. "
             "— any material with both Si and O."
    )

    # Exclude elements
    exclude_elements = st.multiselect(
        "Exclude elements (optional)",
        options=config.ELEMENTS,
        default=[],
        help="Materials containing ANY of these elements will be excluded. "
             "Useful for avoiding rare/toxic/expensive elements."
    )

    st.divider()

    # ---- Property Filters (Materials Project only) ----
    st.subheader("Property Filters")
    st.caption("⚠️ These filters only apply to Materials Project searches")

    # Band gap
    use_band_gap = st.checkbox("Filter by band gap", value=False)
    if use_band_gap:
        band_gap_range = st.slider(
            "Band gap (eV)",
            min_value=config.DEFAULTS["band_gap_min"],
            max_value=config.DEFAULTS["band_gap_max"],
            value=(0.5, 3.5),
            step=0.1,
            help="0 eV = metal | 0.1–3.0 eV = semiconductor | >3 eV = insulator"
        )
    else:
        band_gap_range = None

    # Formation energy
    use_form_energy = st.checkbox("Filter by formation energy", value=False)
    if use_form_energy:
        form_energy_range = st.slider(
            "Formation energy (eV/atom)",
            min_value=config.DEFAULTS["formation_energy_min"],
            max_value=config.DEFAULTS["formation_energy_max"],
            value=(-3.0, 0.0),
            step=0.1,
            help="Negative = energetically favorable to form. "
                 "More negative = more stable."
        )
    else:
        form_energy_range = None

    # Stability
    stability_option = st.radio(
        "Stability filter",
        options=["Any", "Stable only", "Energy above hull cutoff"],
        help="'Stable only' = on the convex hull. "
             "'Energy above hull cutoff' = allows metastable materials."
    )

    e_above_hull_max = None
    is_stable_filter = None
    if stability_option == "Stable only":
        is_stable_filter = True
    elif stability_option == "Energy above hull cutoff":
        e_above_hull_max = st.slider(
            "Max energy above hull (eV/atom)",
            min_value=0.0,
            max_value=0.5,
            value=0.05,
            step=0.005,
            format="%.3f",
            help="0.0 = only ground states | 0.025 = likely synthesizable | "
                 "0.1 = possibly metastable"
        )

    # Crystal system
    use_crystal_system = st.checkbox("Filter by crystal system", value=False)
    if use_crystal_system:
        crystal_system_filter = st.selectbox(
            "Crystal system",
            options=config.CRYSTAL_SYSTEMS,
        )
    else:
        crystal_system_filter = None

    # Density
    use_density = st.checkbox("Filter by density", value=False)
    if use_density:
        density_range = st.slider(
            "Density (g/cm³)",
            min_value=config.DEFAULTS["density_min"],
            max_value=config.DEFAULTS["density_max"],
            value=(1.0, 10.0),
            step=0.5,
        )
    else:
        density_range = None

    # Number of sites
    use_nsites = st.checkbox("Limit unit cell size", value=False)
    if use_nsites:
        nsites_max = st.slider(
            "Max atoms per unit cell",
            min_value=1,
            max_value=config.DEFAULTS["nsites_max"],
            value=50,
            step=5,
        )
    else:
        nsites_max = None

    # Max results
    st.divider()
    max_results = st.slider(
        "Max results",
        min_value=10,
        max_value=500,
        value=50,
        step=10,
        help="Maximum number of results to return from each database."
    )

    st.divider()

    # ---- SEARCH BUTTON ----
    search_clicked = st.button(
        "🔍 Search",
        type="primary",
        use_container_width=True,
    )


# =============================================================================
# SEARCH EXECUTION
# =============================================================================
if search_clicked:
    # Validation: need at least one database and one element
    if not search_mp and not search_optimade_flag:
        st.error("Please select at least one database to search.")
        st.stop()

    if not selected_elements:
        st.error("Please select at least one element.")
        st.stop()

    # Remove any overlap between selected and excluded elements
    effective_elements = [e for e in selected_elements if e not in exclude_elements]
    if not effective_elements:
        st.error("All selected elements are excluded. Please adjust your filters.")
        st.stop()

    # Start searching
    mp_results = None
    optimade_raw = None

    # ---- Materials Project Search ----
    if search_mp:
        with st.spinner("Searching Materials Project..."):
            try:
                mp_results = search_materials_project(
                    elements=effective_elements,
                    band_gap_min=band_gap_range[0] if band_gap_range else None,
                    band_gap_max=band_gap_range[1] if band_gap_range else None,
                    formation_energy_min=form_energy_range[0] if form_energy_range else None,
                    formation_energy_max=form_energy_range[1] if form_energy_range else None,
                    e_above_hull_max=e_above_hull_max,
                    is_stable=is_stable_filter,
                    crystal_system=crystal_system_filter,
                    density_min=density_range[0] if density_range else None,
                    density_max=density_range[1] if density_range else None,
                    nsites_max=nsites_max,
                    num_results=max_results,
                )
                st.success(f"Materials Project: found {len(mp_results)} materials")
            except Exception as e:
                st.error(f"Materials Project error: {str(e)}")
                mp_results = []

    # ---- OPTIMADE Search ----
    if search_optimade_flag:
        with st.spinner("Searching OPTIMADE databases (this may take 10-30 seconds)..."):
            try:
                optimade_raw = search_optimade(
                    elements=effective_elements,
                    exclude_elements=exclude_elements if exclude_elements else None,
                    nsites_max=nsites_max,
                    max_results_per_provider=max_results,
                )
                st.session_state.provider_status = optimade_raw["provider_status"]
                optimade_results = optimade_raw["results"]
                st.success(
                    f"OPTIMADE: found {optimade_raw['total_count']} materials "
                    f"from {optimade_raw['providers_succeeded']}/{optimade_raw['providers_queried']} providers"
                )
            except Exception as e:
                st.error(f"OPTIMADE error: {str(e)}")
                optimade_results = []
    else:
        optimade_results = None

    # ---- Merge and store results ----
    combined_df = merge_results(
        mp_results=mp_results,
        optimade_results=optimade_results,
    )

    st.session_state.search_results = combined_df
    st.session_state.search_performed = True


# =============================================================================
# RESULTS DISPLAY
# =============================================================================
if st.session_state.search_performed and st.session_state.search_results is not None:
    df = st.session_state.search_results

    if df.empty:
        st.warning("No materials found matching your criteria. Try broadening your filters.")
    else:
        # ---- Summary Metrics ----
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total Results", len(df))
        with col2:
            source_counts = df["source"].value_counts()
            st.metric("Databases", len(source_counts))
        with col3:
            if "band_gap" in df.columns and df["band_gap"].notna().any():
                avg_bg = df["band_gap"].mean()
                st.metric("Avg Band Gap", f"{avg_bg:.2f} eV")
            else:
                st.metric("Avg Band Gap", "N/A")
        with col4:
            if "is_stable" in df.columns and df["is_stable"].notna().any():
                stable_count = df["is_stable"].sum()
                st.metric("Stable Materials", int(stable_count))
            else:
                st.metric("Stable Materials", "N/A")

        st.divider()

        # ---- OPTIMADE Provider Status ----
        if st.session_state.provider_status:
            with st.expander("📡 OPTIMADE Provider Status", expanded=False):
                for name, status in st.session_state.provider_status.items():
                    if status["success"]:
                        st.markdown(f"✅ **{name}**: {status['count']} results")
                    else:
                        st.markdown(f"❌ **{name}**: {status['error']}")

        # ---- Results Table ----
        st.subheader(f"📊 Results ({len(df)} materials)")

        # Create a display-friendly version of the DataFrame
        display_df = df.copy()

        # Convert elements list to string for display
        if "elements" in display_df.columns:
            display_df["elements"] = display_df["elements"].apply(
                lambda x: ", ".join(x) if isinstance(x, list) else str(x)
            )

        # Rename columns for readability
        rename_map = {k: v for k, v in config.COLUMN_LABELS.items() if k in display_df.columns}
        display_df = display_df.rename(columns=rename_map)

        # Show the interactive table
        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True,
            height=500,
        )

        # ---- Export ----
        st.divider()
        col_left, col_right = st.columns([3, 1])

        with col_right:
            # Convert to CSV for download
            csv_data = display_df.to_csv(index=False)
            st.download_button(
                label="📥 Download CSV",
                data=csv_data,
                file_name="matscout_results.csv",
                mime="text/csv",
                use_container_width=True,
            )

        with col_left:
            st.caption(
                f"Showing {len(df)} materials. "
                "Click column headers to sort. Use the download button to export."
            )

elif not st.session_state.search_performed:
    # ---- Welcome / Instructions ----
    st.markdown("""
    ### Getting Started

    Use the **sidebar filters** to define your search criteria, then click **Search**.

    **Quick start:**
    1. Select elements your material must contain (e.g., Si and O)
    2. Optionally set property filters (band gap, stability, etc.)
    3. Choose which databases to search
    4. Click 🔍 Search

    **Database comparison:**

    | Feature | Materials Project | OPTIMADE (Multi-DB) |
    |---|---|---|
    | Databases searched | 1 (Materials Project) | 8+ simultaneously |
    | Band gap data | ✅ | ❌ |
    | Formation energy | ✅ | ❌ |
    | Stability data | ✅ | ❌ |
    | Density | ✅ | ❌ |
    | Crystal structure | ✅ | ✅ |
    | Formula & elements | ✅ | ✅ |
    | Speed | Fast (2-5 sec) | Slower (10-30 sec) |

    **Tip:** Start with Materials Project for rich data, then use OPTIMADE
    to find materials in other databases that MP might not have.
    """)


# =============================================================================
# FOOTER
# =============================================================================
st.divider()
st.caption(
    "MatScout v0.1.0 — Layer 1: Unified Database Search | "
    "Built with Streamlit, Pymatgen, mp-api, and OPTIMADE | "
    "Data from Materials Project, AFLOW, OQMD, JARVIS, COD, NOMAD, and more"
)