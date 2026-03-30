# 🔬 MatScout

**Materials Search, Compute, Optimize, Unify, and Track toolkit**

MatScout is an open-source materials screening tool that unifies multi-database search, ML property prediction, and literature mining into a single web interface. It searches across Materials Project, OQMD, Alexandria, JARVIS, AFLOW, NOMAD, COD, and Materials Cloud simultaneously — something no existing tool provides.

> ⚠️ **Early Development** — MatScout is under active development. Layer 1 (multi-database search) is functional. Layers 2–5 are in progress.

---

## What MatScout Does

Most materials databases exist in isolation. A researcher searching for candidate semiconductors must learn multiple APIs, write separate scripts for each database, and manually cross-reference results. MatScout eliminates this by providing:

- **Unified multi-database search** — Query Materials Project (rich DFT properties) and 7 OPTIMADE databases (structural data from OQMD, Alexandria, JARVIS, AFLOW, NOMAD, COD, Materials Cloud) from one interface
- **ML property prediction** *(coming soon)* — Fill in missing properties for sparse OPTIMADE results using CHGNet and ALIGNN with uncertainty quantification
- **Stability screening** *(coming soon)* — Automated convex hull analysis and interactive phase diagrams via pymatgen
- **Literature context** *(coming soon)* — Automatic literature search for screened candidates via Semantic Scholar
- **DFT input generation** *(coming soon)* — Export VASP/Quantum ESPRESSO input files for top candidates

## Architecture

```
Layer 1 — Search:    Materials Project (mp-api) + 7 OPTIMADE providers
                              ↓
         — Unify:    Normalizer (unified format across all sources)
                              ↓
Layer 2 — Compute:   CHGNet + ALIGNN prediction with uncertainty (ensemble)
                              ↓
Layer 3 — Optimize:  Convex hull stability screening + phase diagrams
                              ↓
Layer 4 — Track:     Literature RAG (Semantic Scholar + Claude API)
                              ↓
Layer 5 — Export:    VASP/QE input files, CIF/POSCAR/CSV/JSON export
```

## Current Status

| Layer | Feature | Status |
|-------|---------|--------|
| 1 | Multi-database search (MP + OPTIMADE) | ✅ Functional |
| 1 | Result normalization | ✅ Functional |
| 1 | CSV export | ✅ Functional |
| 2 | ML property prediction (CHGNet/ALIGNN) | 🔨 In progress |
| 2 | Uncertainty quantification | 📋 Planned |
| 3 | Convex hull stability screening | 📋 Planned |
| 3 | Interactive phase diagrams | 📋 Planned |
| 4 | Literature RAG | 📋 Planned |
| 5 | VASP/QE input file generation | 📋 Planned |
| 5 | CIF/POSCAR export | 📋 Planned |

## Quick Start

### Prerequisites

- Python 3.10+
- A free [Materials Project API key](https://materialsproject.org)

### Installation

```bash
git clone https://github.com/YOUR_USERNAME/matscout.git
cd matscout
python -m venv venv
source venv/bin/activate        # Mac/Linux
.\venv\Scripts\Activate.ps1     # Windows PowerShell
pip install -r requirements.txt
```

### Configuration

```bash
cp .env.example .env
```

Open `.env` and add your Materials Project API key:

```
MP_API_KEY=your_key_here
```

### Run

```bash
streamlit run app.py
```

Open `http://localhost:8501` in your browser.

## Project Structure

```
matscout/
├── app.py                      # Streamlit web interface
├── config.py                   # Settings, constants, provider URLs
├── requirements.txt            # Python dependencies
├── .env.example                # API key template
├── .gitignore                  # Files excluded from Git
├── search/                     # Database search modules
│   ├── __init__.py
│   ├── mp_search.py            # Materials Project API search
│   ├── optimade_search.py      # OPTIMADE multi-database search
│   └── normalizer.py           # Result normalization + merging
└── docs/
    └── SETUP_GUIDE.md          # Detailed setup instructions
```

## Databases

MatScout queries these databases:

| Database | Method | Data Richness | Structures |
|----------|--------|---------------|------------|
| [Materials Project](https://materialsproject.org) | mp-api (direct) | Band gap, formation energy, stability, density, crystal system | 154,000+ |
| [OQMD](https://oqmd.org) | OPTIMADE | Structural | 1,000,000+ |
| [Alexandria](https://alexandria.icams.rub.de) | OPTIMADE | Structural + band gap, formation energy | 2,500,000+ |
| [JARVIS](https://jarvis.nist.gov) | OPTIMADE | Structural | 75,000+ |
| [AFLOW](https://aflow.org) | OPTIMADE | Structural | 3,500,000+ |
| [NOMAD](https://nomad-lab.eu) | OPTIMADE | Structural | 18,700,000+ |
| [COD](https://www.crystallography.net/cod) | OPTIMADE | Structural (experimental) | 530,000+ |
| [Materials Cloud](https://www.materialscloud.org) | OPTIMADE | Structural | 200,000+ |

*Note: OPTIMADE provider availability varies. Some endpoints may be temporarily unreliable.*

## Built With

- [Streamlit](https://streamlit.io) — Web interface
- [Pymatgen](https://pymatgen.org) — Materials analysis
- [mp-api](https://github.com/materialsproject/api) — Materials Project client
- [OPTIMADE](https://www.optimade.org) — Multi-database API standard
- [pandas](https://pandas.pydata.org) — Data handling

## License

MIT

## Acknowledgments

MatScout is built on the work of the [Materials Project](https://materialsproject.org), [OPTIMADE consortium](https://www.optimade.org), and the broader computational materials science community.