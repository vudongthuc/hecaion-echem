"""Electrochemistry data-processing core (no UI code here).

Modules
-------
io            : reading instrument files, column mapping, dataset container
plotting      : publication-style Plotly helpers, contour maps
eis           : equivalent-circuit fitting, Lin-KK validity test
drt           : distribution of relaxation times (Tikhonov + NNLS, Gaussian RBF)
cv            : cyclic voltammetry (cycles, peaks, Randles-Sevcik, b-value, Dunn)
lsv           : linear sweep (stability window), Tafel analysis, Butler-Volmer fit
gcd           : galvanostatic charge-discharge (segments, capacity, CE, energy)
dqdv          : incremental capacity dQ/dV and dV/dQ
gitt          : galvanostatic intermittent titration (diffusion coefficient)
transference  : cation transference number (Bruce-Vincent method)
synthetic     : realistic demo data for every technique
"""

__version__ = "1.0.0"
