# === functions/preproc_funcs.py ========================================
'''
General preprocessing, statistics and trend helpers.
All 1-D kernels are NaN-tolerant (pairwise / valid-sample deletion) so the
same functions work on sparse (HadCRUT4) and infilled products.
'''
import numpy as np
import pandas as pd
import xarray as xr
from scipy import stats
from statsmodels.tsa.seasonal import STL
import pymannkendall as mk


# ======================================================================
# dataset / coordinate helpers
# ======================================================================
DATA_VARS = ('temperature_anomaly', 'tas', 'tos', 'sst')


def _as_da(ds, var_names=DATA_VARS):
    """Return the temperature DataArray from a Dataset (or pass a DataArray through)."""
    if isinstance(ds, xr.DataArray):
        return ds
    for v in var_names:
        if v in ds.data_vars:
            return ds[v]
    raise KeyError(f"none of {var_names} found; variables are {list(ds.data_vars)}")


_get_da = _as_da          # backwards-compatible alias


def _tname(da):
    candidates = ['time', 't', 'date']
    for d in da.dims:
        d_lower = str(d).lower().replace(' ', '_')
        if d_lower in candidates:
            return d
    for d in da.dims:
        d_lower = str(d).lower().replace(' ', '_')
        if 'time' in d_lower or d_lower in ('month', 'year'):
            return d
    raise KeyError(f"No time-like dimension found in {da.dims}")


def _latlon(da):
    lat_candidates = ['lat', 'latitude', 'y', 'ycoord']
    lon_candidates = ['lon', 'longitude', 'x', 'xcoord']

    lat_dim = next((d for d in da.dims if str(d).lower().replace(' ', '_') in lat_candidates), None)
    lon_dim = next((d for d in da.dims if str(d).lower().replace(' ', '_') in lon_candidates), None)

    if lat_dim is None:
        for d in da.dims:
            d_lower = str(d).lower().replace(' ', '_')
            if 'lat' in d_lower or d_lower.endswith('_y'):
                lat_dim = d
                break
    if lon_dim is None:
        for d in da.dims:
            d_lower = str(d).lower().replace(' ', '_')
            if 'lon' in d_lower or d_lower.endswith('_x'):
                lon_dim = d
                break

    if lat_dim is None or lon_dim is None:
        raise KeyError(f"Could not find latitude/longitude dims in {da.dims}")
    return lat_dim, lon_dim


def standardize(da):
    """Normalize common lat/lon and time naming conventions to the project defaults."""
    da = _as_da(da)

    ren = {}
    for d in list(da.dims):
        d_lower = str(d).lower().replace(' ', '_')
        if d_lower in ('latitude', 'lat'):
            ren[d] = 'lat'
        elif d_lower in ('longitude', 'lon'):
            ren[d] = 'lon'
        elif d_lower in ('y', 'ycoord'):
            ren[d] = 'lat'
        elif d_lower in ('x', 'xcoord'):
            ren[d] = 'lon'
    if ren:
        da = da.rename(ren)

    if 'lon' in da.dims and float(da['lon'].min()) < 0:
        da = da.assign_coords(lon=(da['lon'] % 360)).sortby('lon')
    if 'lat' in da.dims:
        da = da.sortby('lat')
    return da


def area_mean(da):
    """cos(lat)-weighted mean over lat/lon (skips NaNs)."""
    lat, lon = _latlon(da)
    w = np.cos(np.deg2rad(da[lat]))
    return da.weighted(w).mean(dim=[lat, lon])


def rebaseline(da, ref=slice('1900', '1950')):
    """Shift an anomaly product to a new baseline period.
    Cells with no data in `ref` fall back to their full-record mean instead of
    becoming NaN everywhere. NB: tau is offset-invariant, so this is only
    needed for plotting absolute anomalies, not for the memory pipeline."""
    t = _tname(da)
    offset = da.sel({t: ref}).mean(t).fillna(da.mean(t))
    return da - offset


def deseason_detrend(da, poly_order=2):
    """Calendar-aware deseasonalization + polynomial detrend along time.
    poly_order=2 is the headline choice."""
    t = _tname(da)
    try:
        month = da[t].dt.month
    except (AttributeError, TypeError):
        month = xr.DataArray((np.arange(da.sizes[t]) % 12) + 1, dims=t)
    da = da.assign_coords(_m=(t, np.asarray(month)))
    da = (da.groupby('_m') - da.groupby('_m').mean(t)).drop_vars('_m')
    coeffs = da.polyfit(dim=t, deg=poly_order)
    fit = xr.polyval(da[t], coeffs.polyfit_coefficients)
    return da - fit


# ======================================================================
# detrending and anomaly calculation
# ======================================================================
def detrend1d_check(arr, period):
    """STL trend removal. STL cannot handle gaps: returns all-NaN for a
    series containing NaNs rather than raising inside apply_ufunc."""
    arr = np.array(arr, dtype=float)     # copy: avoids read-only buffer error
    if not np.all(np.isfinite(arr)):
        return np.full_like(arr, np.nan)
    res = STL(arr, period=period).fit()
    return arr - res.trend


def detrend_separate_check(da, dim, period):
    return xr.apply_ufunc(detrend1d_check, da, input_core_dims=[[dim]],
                          output_core_dims=[[dim]], kwargs=dict(period=period),
                          vectorize=True, dask='parallelized')


def detrend_dim(da, dim, deg=1):
    """Polynomial detrend along a single dimension."""
    p = da.polyfit(dim=dim, deg=deg)
    fit = xr.polyval(da.coords[dim], p.polyfit_coefficients)
    return da - fit


def detrend_rolling_window(da, window_size=30, min_periods=None):
    """Subtract a centred running mean (edge-padded). min_periods defaults to
    half the window so isolated gaps don't blank out whole windows."""
    if min_periods is None:
        min_periods = max(1, window_size // 2)
    pad = window_size // 2
    padded = da.pad(time=(pad, pad), mode='edge')
    smoothed = (padded.rolling(time=window_size, center=True, min_periods=min_periods)
                .mean().isel(time=slice(pad, -pad)))
    return da - smoothed


def calc_anom(input_da, base_clim):
    """Monthly anomalies relative to the monthly climatology of base_clim."""
    da_clim = base_clim.groupby('time.month').mean('time')
    return input_da.groupby('time.month') - da_clim


def calc_anom_annual(input_da, base_clim):
    """Annual anomalies relative to the time-mean of base_clim."""
    return input_da - base_clim.mean('time')


# ======================================================================
# correlation / regression (NaN-tolerant, pairwise deletion)
# ======================================================================
def _pairs(x, y, min_n=3):
    x, y = np.asarray(x, float), np.asarray(y, float)
    m = np.isfinite(x) & np.isfinite(y)
    return (x[m], y[m]) if m.sum() >= min_n else (None, None)


def get_corr_1d(x, y):
    """Spearman rank correlation."""
    x, y = _pairs(x, y)
    return np.nan if x is None else stats.spearmanr(x, y).statistic


def get_pval_1d(x, y):
    """p-value of the Spearman rank correlation."""
    x, y = _pairs(x, y)
    return np.nan if x is None else stats.spearmanr(x, y).pvalue


def get_regr_1d(x, y):
    """OLS slope of y on x."""
    x, y = _pairs(x, y)
    return np.nan if x is None else stats.linregress(x, y).slope


def get_corr(x, y, dim):
    """Spearman correlation along dim."""
    return xr.apply_ufunc(get_corr_1d, x, y, input_core_dims=[[dim], [dim]],
                          vectorize=True, dask='parallelized', output_dtypes=[float])


def get_regr(x, y, dim):
    return xr.apply_ufunc(get_regr_1d, x, y, input_core_dims=[[dim], [dim]],
                          vectorize=True, dask='parallelized', output_dtypes=[float])


def get_pval(x, y, dim):
    return xr.apply_ufunc(get_pval_1d, x, y, input_core_dims=[[dim], [dim]],
                          vectorize=True, dask='parallelized', output_dtypes=[float])


# ======================================================================
# Mann-Whitney U (NaNs dropped from each sample)
# ======================================================================
def mannwhitneyu1d(dist1, dist2):
    d1 = np.asarray(dist1, float); d2 = np.asarray(dist2, float)
    d1, d2 = d1[np.isfinite(d1)], d2[np.isfinite(d2)]
    if d1.size < 3 or d2.size < 3:
        return np.nan
    return float(stats.mannwhitneyu(d1, d2).pvalue)


def mannwhitneyu3d(da1, da2, dim):
    return xr.apply_ufunc(mannwhitneyu1d, da1, da2, input_core_dims=[[dim], [dim]],
                          exclude_dims={dim}, vectorize=True, dask='parallelized',
                          output_dtypes=[float])


# ======================================================================
# trends: Theil-Sen slope on true time positions + Hamed-Rao MK p-value
# ======================================================================
def _valid_series(x):
    x = np.asarray(x, float)
    t = np.arange(x.size, dtype=float)
    ok = np.isfinite(x)
    if ok.sum() < 3 or np.nanstd(x) == 0:
        return None, None
    return t[ok], x[ok]


def calc_trend1d(x, scale=10):
    """Theil-Sen slope per time step * scale, using the real time positions so
    gaps don't compress the time axis. Identical to pymannkendall's Sen slope
    for gap-free series. scale=10 -> per decade for ANNUAL data
    (use scale=120 for monthly data)."""
    t, v = _valid_series(x)
    if t is None:
        return np.nan
    return stats.theilslopes(v, t).slope * scale


def calc_trend_pval1d(x):
    """Hamed-Rao modified Mann-Kendall p-value (autocorrelation-corrected)."""
    t, v = _valid_series(x)
    if t is None:
        return np.nan
    try:
        return mk.hamed_rao_modification_test(v).p
    except ZeroDivisionError:
        return np.nan


def calc_trend3d(da, dim, scale=10):
    if not isinstance(da, xr.DataArray):
        raise TypeError(f"'xr.DataArray' input is required, not {type(da)}")
    return xr.apply_ufunc(calc_trend1d, da, input_core_dims=[[dim]],
                          kwargs=dict(scale=scale), vectorize=True,
                          dask='parallelized', output_dtypes=[float])


def calc_trend_pval3d(da, dim):
    if not isinstance(da, xr.DataArray):
        raise TypeError(f"'xr.DataArray' input is required, not {type(da)}")
    return xr.apply_ufunc(calc_trend_pval1d, da, input_core_dims=[[dim]],
                          vectorize=True, dask='parallelized', output_dtypes=[float])


# ======================================================================
# Coral attribution project helpers
# ======================================================================

DEF_EMISSIONS_COLUMNS = {
    'country': ['country', 'entity', 'name', 'nation'],
    'year': ['year', 'Year'],
    'emissions': ['emissions', 'co2', 'co2e', 'ghg', 'total_emissions'],
    'source': ['source', 'company', 'major', 'emitter'],
}


def clean_emissions_df(df, source_col='source', year_col='year', value_col='emissions'):
    """Standardise a generic emissions table for analysis.

    This is intentionally lightweight: the project uses several emissions
    datasets with slightly different naming conventions, so the goal here is
    consistent downstream handling rather than a strict schema.
    """
    out = df.copy()
    out.columns = [str(c).strip().lower() for c in out.columns]

    if source_col in out.columns:
        out[source_col] = out[source_col].astype(str).str.strip()
    if year_col in out.columns:
        out[year_col] = pd.to_numeric(out[year_col], errors='coerce')
    if value_col in out.columns:
        out[value_col] = pd.to_numeric(out[value_col], errors='coerce')

    return out.dropna(subset=[year_col, value_col], how='any')


def align_years_to_series(df, year_col='year', value_col='emissions', start_year=None, end_year=None):
    """Restrict a country/source emissions table to a valid observation window."""
    out = df.copy()
    if start_year is not None:
        out = out[out[year_col] >= start_year]
    if end_year is not None:
        out = out[out[year_col] <= end_year]
    return out.sort_values(year_col)


def subset_australia_regions(df, region_col='region', region_names=None):
    """Convenience wrapper for Australia subregion filtering.

    Intended for reef region analysis across western and eastern Australian
    reef systems.
    """
    if region_names is None:
        return df
    sel = region_col in df.columns
    if not sel:
        raise KeyError(f"'{region_col}' not found in columns: {list(df.columns)}")
    return df[df[region_col].isin(region_names)].copy()


def average_annual_series(da, time_dim='time'):
    """Convert a monthly or higher-frequency time series to annual means."""
    if time_dim not in da.dims:
        raise KeyError(f"'{time_dim}' not found in dims: {da.dims}")
    return da.resample({time_dim: 'YE'}).mean()


def build_dhw_from_sst(sst_da, threshold_c=1.0, rolling_window=12):
    """Quick DHW-style helper for reef thermal exposure calculations.

    This is intentionally simple and should be used as a project helper for
    exploratory analysis before the final reef-specific calibration is applied.
    """
    sst = sst_da.copy()
    anom = sst - sst.mean(dim='time')
    heat = anom.where(anom > threshold_c, 0)
    return heat.rolling(time=rolling_window, center=False, min_periods=1).sum()


def region_index_from_latlon(lat, lon, lat_bounds, lon_bounds):
    """Return a boolean mask for a region defined in lat/lon bounds."""
    return (lat >= lat_bounds[0]) & (lat <= lat_bounds[1]) & (lon >= lon_bounds[0]) & (lon <= lon_bounds[1])