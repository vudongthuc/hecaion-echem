<p><img src="assets/hecaion_logo.svg" alt="Hecaion" height="56"></p>

# Hecaion

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25159578.svg)](https://doi.org/10.5281/zenodo.25159578)

**Analysis of electrochemical measurements, from raw instrument files to figures.**

Hecaion reads the unedited exports of potentiostats and battery cyclers into one data model and analyses impedance
spectra, voltammetry, galvanostatic cycling, titration and pulse tests with documented, physics-aware methods. Every
result can be exported as an editable figure and as a data table.

- **Web app:** <https://hecaion.com>
- **Run it locally:** see [Installation](#installation)
- **Developer:** Dr. Vu Dong Thuc, Dalian Institute of Chemical Physics, Chinese Academy of Sciences

## Analysis tools

| Group | Tool | What it computes |
|---|---|---|
| Impedance & ion transport | **EIS & DRT** | Nyquist and Bode plots; equivalent-circuit fitting by complex non-linear least squares (multi-start, parameter uncertainties from the Jacobian, Brug effective capacitance); linear Kramers–Kronig test; distribution of relaxation times (Tikhonov regularisation, non-negative least squares, peak resistances); DRT maps of spectrum series in acquisition order |
| | **Transference number t⁺** | Bruce–Vincent method with the interfacial resistances fitted from the impedance spectra before and after polarisation; Evans ratio for comparison |
| Voltammetry | **CV** | Cycle splitting, peak potentials and currents, Randles–Sevcik analysis, b value, Dunn's capacitive / diffusion separation |
| | **LSV** | Electrochemical stability window (current threshold or tangent construction) |
| | **Tafel** | Tafel slopes, exchange current density, transfer coefficients; Butler–Volmer fit with optional uncompensated resistance |
| Cycling & diffusion | **GCD & dQ/dV** | Capacity, Coulombic and energy efficiency, retention, hysteresis, IR drop per cycle; dQ/dV and dV/dQ, dQ/dV maps over the cycles and peak tracking |
| | **GITT** | Diffusion coefficient of every pulse (Weppner–Huggins) with a check of τ ≪ L²/D, IR drop, overpotential, quasi-OCV |
| | **SoC · SoE · SoH** | State of charge and state of energy by charge and energy counting, initial state from an OCV curve; state of health from capacity, energy and DC resistance with the end-of-life cycle; HPPC pulse resistance, available power and OCV points |

Built-in physical safeguards include: points with Z″ > 0 (cable and instrument inductance) are left out of DRT and
circuit fits, which keeps the high-frequency resistance positive and below the series resistance; spectrum series are
inverted on a common time-constant grid and kept in acquisition order; GITT pulses that violate the Weppner–Huggins
condition are flagged; the SoE can be derived from the SoC so that it does not drift with charge losses.

Every tool page ends with a **Theory** section giving the equations, the assumptions and the references of its methods.

## Supported files

EC-Lab (`.mpt`, `.txt`), Gamry (`.DTA`), ZView (`.z`), Excel workbooks of Neware, Landt and Arbin cyclers (including
sheets written cycle by cycle and files that hold only capacity and voltage), and delimited text (`.csv`, `.txt`,
`.dat`) with any delimiter and decimal separator. Columns and units are detected automatically and can be corrected
before the analysis.

## Figures and data

All plots are interactive (Plotly) and share one plot style that can be changed in one place. Figures are exported as
editable SVG, EPS and PDF (re-drawn with Matplotlib, text kept as text) or as PNG; the data of every curve and every
result table can be downloaded as CSV.

## Installation

Python 3.9 to 3.12.

```bash
git clone https://github.com/vudongthuc/hecaion-echem.git
cd hecaion-echem
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/streamlit run app.py
```

On Windows use `.venv\Scripts\pip` and `.venv\Scripts\streamlit`. Alternatively double-click `run_app.command`
(macOS) or `run_app_windows.bat` (Windows), which create the environment on the first run.

With Docker:

```bash
docker build -t hecaion .
docker run -p 8501:8501 hecaion
```

The app opens at <http://localhost:8501>. Uploaded data stay in the memory of the user's session and are not written
to disk. An optional shared password can be set with the environment variable `APP_PASSWORD` (see
`.streamlit/secrets.toml.example`).

## Example data

The button **Try the example data** loads the files of `sample_data/`:

- measured: impedance spectrum of a Li||NCM811 cell, a series of 18 spectra of one cell at the voltage steps of a
  charge to 4.7 V and the following discharge (`DRT1/`), 736 cycles of an NCM811 cell (capacity and voltage only), a
  GITT test, a linear sweep, a Tafel curve of a Li||Li cell, and the chronoamperogram with impedance spectra before and
  after polarisation for the transference number;
- simulated with known parameters: cyclic voltammograms at five scan rates, 40 galvanostatic cycles, and an HPPC test
  of a 2.5 Ah cell.

Header lines of the instrument files that contained local folder paths, network addresses and serial numbers were
replaced by `(removed)`.

## Tests

```bash
.venv/bin/python tests/test_algorithms.py   # every method recovers the parameters of simulated data (87 checks)
.venv/bin/python tests/test_pages.py        # every page runs with one and several files, example data, uploads (179 checks)
.venv/bin/python tests/test_ui_helpers.py   # plot tools, figure export, tool registry (166 checks)
.venv/bin/python tests/test_i18n.py         # user-interface texts (30 checks)
```

## Repository layout

```
app.py              entry point and navigation
echem/              analysis core, no user-interface code (readers, EIS, DRT, CV, LSV, GCD, dQ/dV, GITT,
                    transference number, battery states, simulated data, figure export)
ui/                 pages, layout, plot tools and theory texts
tests/              automated tests
sample_data/        example files
assets/             logo
web/                browser version served at hecaion.com (the same Python code, run by Pyodide and stlite)
```

The analysis core can also be used from scripts, for example:

```python
from echem import drt, synthetic
df = synthetic.eis_soc_series()[5]["df"]
r = drt.compute_drt(df.freq, df.z_re, df.z_im, lam=1e-3)
print(r["R_inf"], r["R_pol"])
```

## Citation

If you use Hecaion, please cite it as described in [`CITATION.cff`](CITATION.cff) (GitHub shows it under
"Cite this repository"). Archived versions are on Zenodo: <https://doi.org/10.5281/zenodo.25159578> (all versions;
version 2.0: <https://doi.org/10.5281/zenodo.25159579>).

## License

MIT License, see [`LICENSE`](LICENSE).

## Contact

Questions and bug reports: please open an issue in this repository.
