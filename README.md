# eei_trends_cmip — CMIP7 amip water-vapour trend profiles

Contribution to S. P. Raghuraman's CMIP6 / CMIP7 / CERESMIP paper on Earth's energy imbalance (EEI) trends.
This repository computes **2001–2021 trends in the vertical profiles of specific humidity (q), relative humidity (RH)
and temperature (T)**, as **global** and **tropical (30°S–30°N)** means, for CMIP7 *amip* simulations. It compares
them with **ERA5** and **MERRA-2**.

Full method, data sources and caveats: [`doc/methods.md`](doc/methods.md).

## Models and members (CMIP7 amip)

| Model | Members | n |
|---|---|---|
| ACCESS-ESM1-6 | r1–10i1p1f1 | 10 |
| CanESM5-1 | r1–3i1p2f1 | 3 |
| UKCM2-0-LL | r1–5i1p1f1 | 5 |
| UKCM2a-0-HH | r1i1p1f1 | 1 |

Reference data: ERA5 2001–2021 (ERA5.1 for 2001–2006), MERRA-2 2001–2019 (the CREATE-IP copy on NCI ends in Dec 2019).

## Layout

```
00_checks.ipynb            data inventory (what exists on Gadi), single-member test, masking check
01_reduce_profiles.ipynb   heavy step: read 4-D fields -> regional profiles, zonal means, annual 2.5° fields
02_trends_plots.ipynb      trends, figures, sensitivity tests (fast; re-run freely)
functions/
  config.py                paths, period, model/member list   <- edit here
  cmip7_io.py              CMIP7 (MIP-DRS7) file discovery on Gadi
  profile_funcs.py         loaders, RH recomputation, reductions, parallel drivers, trends
  preproc_funcs.py         generic helpers (area mean, anomalies, Theil-Sen trends)
  plot_funcs.py            plotting (plot_wv_trend_profiles)
```

Larger intermediate products are written to `/g/data` (the `GDATA` path in `functions/config.py`):

- `zonal_mon/`: monthly zonal means (time, plev, lat) on each dataset's native latitudes
- `annual_2p5deg/`: annual means (year, plev, lat, lon) on a common 2.5° grid

These are kept so that other latitude bands, latitude–pressure sections or trend maps can be made later without re-reading the raw data.

## Running on Gadi

Environment: `analysis3-26.10` (`/g/data/xp65/public/apps/med_conda`).
ARE / PBS storage: `gdata/ib12+gdata/im55+gdata/rt52+gdata/qu79+gdata/xp65+gdata/ob22`.

1. `00_checks.ipynb`: builds `data/cmip7_amip_inventory.csv`.
2. `01_reduce_profiles.ipynb`: starts a dask cluster sized to the session's memory (about 10 GB per worker),
   then runs `run_cmip7`, `run_era5`, `run_merra2` (and `patch_era5_years` for ERA5.1). Every step skips outputs
   that already exist, and failed members or years can be retried by re-running the cell.
   Allow about 1–2 h for ERA5 on a 16-core / 64 GB session.
3. `02_trends_plots.ipynb`: trends and figures (minutes).