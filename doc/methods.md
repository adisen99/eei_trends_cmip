# Methods, data and caveats

## 1. Data

### CMIP7 amip (monthly, pressure levels, `p19` branding)

| Model | Members | Location on Gadi |
|---|---|---|
| ACCESS-ESM1-6 | r1–10i1p1f1 | `/g/data/im55/publications/MIP-DRS7/CMIP7/CMIP/ACCESS-Consortium/` |
| CanESM5-1 | r1–3i1p2f1 | `/g/data/ib12/replicas/MIP-DRS7/CMIP7/CMIP/CCCma/` |
| UKCM2-0-LL | r1–5i1p1f1 | `/g/data/ib12/replicas/MIP-DRS7/CMIP7/CMIP/UKNCSP/` |
| UKCM2a-0-HH | r1i1p1f1 | `/g/data/ib12/replicas/MIP-DRS7/CMIP7/CMIP/UKNCSP/` |

Variables: `hus`, `hur`, `ta`. The exact dataset versions used are listed in `data/cmip7_amip_inventory.csv`
(the latest version found at the time of processing). The NCI errata notice of 8 Dec 2026 (FGOALS-g3-5; EC-Earth3-ESM-1-1
r4i1p1f1) does not affect any dataset used here.

### Reanalyses

| Product | Period | Source |
|---|---|---|
| ERA5 | 2007–2021 | `/g/data/rt52/era5/pressure-levels/monthly-averaged/{q,r,t}` (37 levels) |
| ERA5.1 | 2001–2006 | `/g/data/rt52/era5-1/pressure-levels/monthly-averaged/{q,r,t}`, ECMWF's re-run correcting known ERA5 problems in 2000–2006 |
| MERRA-2 | 2001–2019 | CREATE-IP replica, `/g/data/qu79/replicas/CREATE-IP/reanalysis/NASA-GMAO/GEOS-5/MERRA2/atmos/mon/v20200608` (42 levels). This copy ends in Dec 2019; no newer copy with `hus`/`hur` was found on Gadi |

## 2. Processing

1. **Harmonisation.** Each dataset is subset to its period, and the time axis is replaced by month starts (360-day
   calendars handled). Pressure is converted to hPa, rounded to remove float noise between files, and ordered from
   the surface to the top. Latitudes run south to north.
2. **RH with respect to water.** Models and reanalyses use different conventions for RH (ERA5: relative to water above
   0 °C, ice below −23 °C, mixed in between; the models vary). So RH is also recomputed consistently from T and q
   **at every grid point, before averaging**: `RH_w = e / e_s,water(T)`, with `e = q p / (0.622 + 0.378 q)` and Bolton
   (1980) `e_s`. Both native RH and RH_w are shown.
3. **Regional means.** cos(lat)-weighted means over the globe and over 30°S–30°N, computed on each dataset's native
   grid (no horizontal regridding). Missing (below-ground) points are skipped.
4. **Trends.** The seasonal cycle is removed from the monthly area-mean series (monthly climatology over the trend
   period). A Theil–Sen slope is then fitted to the anomalies and expressed per decade.
   - q is shown both as g kg⁻¹ decade⁻¹ and as % decade⁻¹ relative to the period-mean q at that level.
   - RH trends are in %-points decade⁻¹.
5. **Ensembles.** Trends are computed per member. Figures show the ensemble mean (line) and the full member range (shading).
6. **Vertical levels.** No vertical interpolation is done. The models share the 19 CMIP levels (1000–1 hPa), and these are an exact
   subset of both reanalyses' levels. Main figures show the reanalyses at those 19 levels; one supplementary figure
   shows them at full resolution.

Stored side products, from the same pass over the data: monthly zonal means (native latitudes) and annual means on a
common 2.5° grid (fine grids block-averaged to about 1°, then bilinear interpolation).

## 3. Caveats

- **Short record.** Trends over 19–21 years of regional means are strongly affected by ENSO and other variability, and by
  the choice of end-points. No significance testing or confidence intervals have been applied yet.
- **Different periods.** MERRA-2 ends in 2019, so the like-for-like figure (all datasets 2001–2019) is the fair comparison.
- **Reanalysis humidity in the upper troposphere is weakly constrained.** ERA5 and MERRA-2 agree on mean T at all levels and on
  lower-tropospheric q, but MERRA-2 is about 25–35 % moister than ERA5 at 200–300 hPa in the tropical mean, and the
  two disagree on upper-tropospheric trends. Swapping ERA5 for ERA5.1 in 2001–2006 alone changes ERA5's
  upper-tropospheric q trend by about 2–3 % decade⁻¹.
- **ERA5 lower troposphere.** ERA5 (and ERA5.1) is about 2 % drier at 700 hPa than both MERRA-2 and ACCESS in
  about 2002–2008. This inflates ERA5's 700–850 hPa moistening trend.
- **Below-ground handling differs.** ACCESS-ESM1-6, UKCM2a-0-HH and MERRA-2 mask pressure levels below the
  surface, while CanESM5-1 and ERA5 extrapolate there (UKCM2-0-LL still to be confirmed). Global means at
  1000–850 hPa therefore cover slightly different areas. The effect on trends is expected to be small, and levels
  above about 700 hPa are unaffected.
- **Native RH** is not directly comparable across datasets (ice/water convention). Use RH_w for comparison.

## 4. Possible next steps

- Confidence intervals on reanalysis and model trends (from annual means, or allowing for autocorrelation).
- An independent upper-tropospheric reference (e.g. AIRS, 2003 onwards, available in obs4MIPs on Gadi `qv56`).
- `historical` / `esm-hist` and the CMIP6 counterparts (note: EC-Earth3-ESM-1-1 esm-hist r4i1p1f1 has been retracted).
- A common surface-pressure mask for all datasets if the boundary layer matters.