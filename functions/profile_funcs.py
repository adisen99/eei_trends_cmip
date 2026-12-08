# === functions/profile_funcs.py ========================================
'''
From one read of the 4-D fields, write three products per dataset:
  prof : (region, time, plev)   regional cos-lat means      -> repo data/profiles
  zm   : (time, plev, lat)      monthly zonal means          -> GDATA/zonal_mon
  ann  : (year, plev, lat, lon) annual means on 2.5° grid   -> GDATA/annual_2p5deg
Each unit (model member / reanalysis year) runs inside ONE dask worker with
plain numpy, a year (or month) at a time; units run in parallel.
'''
import glob
import re
from pathlib import Path
import numpy as np
import pandas as pd
import xarray as xr
import gc
import glob
import re
import shutil

from functions.preproc_funcs import standardize, area_mean, calc_anom, calc_trend3d
from functions.config import PERIOD, PROFILES, ZONAL, ANNUAL

REGIONS     = {'global': (-90, 90), 'tropics': (-30, 30)}
VARS        = ('hus', 'hur', 'ta')
GRID        = dict(lat=np.arange(-88.75, 90, 2.5), lon=np.arange(1.25, 360, 2.5))
ERA5_ROOT   = '/g/data/rt52/era5/pressure-levels/monthly-averaged'
ERA51_ROOT  = '/g/data/rt52/era5-1/pressure-levels/monthly-averaged'
ERA51_YEARS = range(2000, 2007)
ERA5_VARS   = {'hus': 'q', 'hur': 'r', 'ta': 't'}          # out name -> in-file name
MERRA2_ROOT = '/g/data/qu79/replicas/CREATE-IP/reanalysis/NASA-GMAO/GEOS-5/MERRA2/atmos/mon'
_YR = re.compile(r'_(\d{4})\d{2}-(\d{4})\d{2}\.nc$')
_ENC = dict(zlib=True, complevel=4)


# ----------------------------------------------------------------------
# coordinate harmonisation
# ----------------------------------------------------------------------
def _norm_period(period):
    s, e = period
    return (s if len(s) > 4 else f'{s}-01', e if len(e) > 4 else f'{e}-12')


def _monthly_index(da, period):
    """Subset to period, replace calendar (cftime/360-day ok) with month starts."""
    s, e = _norm_period(period)
    da = da.sel(time=slice(s, e))
    t = pd.date_range(f'{s}-01', f'{e}-01', freq='MS')
    if da.sizes['time'] != len(t):
        raise ValueError(f"{da.name}: {da.sizes['time']} months in {s}..{e}, expected {len(t)}")
    return da.assign_coords(time=t)


def _to_hpa(da):
    for c in ('plev', 'level', 'pressure_level', 'lev'):
        if c in da.dims:
            p = da[c]
            v = p.values.astype(float)
            if p.attrs.get('units', '').lower() == 'pa' or v.max() > 2000:
                v = v / 100.
            da = da.rename({c: 'plev'}).assign_coords(plev=v)
            da['plev'].attrs['units'] = 'hPa'
            return tidy_plev(da)
    raise KeyError(f'no pressure dim in {da.dims}')


def tidy_plev(obj, decimals=3):
    """Round plev (float noise between files), merge duplicates, sort surface -> top."""
    obj = obj.assign_coords(plev=np.round(obj.plev.values.astype(float), decimals))
    if obj.indexes['plev'].has_duplicates:
        obj = obj.groupby('plev').mean(skipna=True, keep_attrs=True)
    return obj.sortby('plev', ascending=False)


def _prep(da, period):
    da = _monthly_index(da, period)
    da = _to_hpa(standardize(da))
    drop = [c for c in da.coords if c not in ('time', 'plev', 'lat', 'lon')]
    return da.drop_vars(drop).astype('float32')


def _pick_var(ds, v):
    if v in ds.data_vars:
        return ds[v]
    cands = [k for k in ds.data_vars if ds[k].ndim == 4]
    if len(cands) != 1:
        raise KeyError(f'{v} not found; 4-D vars: {cands}')
    return ds[cands[0]]


def _open(files, chunks={'time': 1}):
    """Explicit time chunks so loading one year reads only that year from disk."""
    if not files:
        raise FileNotFoundError('empty file list')
    if len(files) == 1:
        return xr.open_dataset(files[0], chunks=chunks)
    return xr.open_mfdataset(files, chunks=chunks, combine='by_coords', parallel=False,
                             data_vars='minimal', coords='minimal', compat='override')


# ----------------------------------------------------------------------
# file finders -> {out_name: (files, in_file_var)}
# ----------------------------------------------------------------------
def cmip7_files(inv, source, member, variables=VARS, branding_pref='p19'):
    out = {}
    for v in variables:
        rows = inv[(inv.source == source) & (inv.member == member) & (inv.variable == v)]
        if len(rows) > 1:
            pref = rows[rows.branding.str.contains(branding_pref)]
            rows = pref if len(pref) else rows
        if rows.empty:
            raise FileNotFoundError(f'{source} {member} {v}')
        out[v] = (sorted(glob.glob(f"{rows.iloc[0]['path']}/*.nc")), v)
    return out


# def era5_files(year, root=ERA5_ROOT):
#     return {o: (sorted(glob.glob(f'{root}/{i}/{year}/{i}_era5_moda_pl_*.nc')), i)
#             for o, i in ERA5_VARS.items()}



def era5_files(year, root=ERA5_ROOT):
    if year in ERA51_YEARS and glob.glob(f'{ERA51_ROOT}/q/{year}/*.nc'):
        root = ERA51_ROOT
    return {o: (sorted(glob.glob(f'{root}/{i}/{year}/*.nc')), i) for o, i in ERA5_VARS.items()}



def createip_files(period, root=MERRA2_ROOT, name='MERRA2', variables=VARS):
    vdir = sorted(glob.glob(f'{root}/v*'))[-1]
    y0, y1 = int(period[0][:4]), int(period[1][:4])
    out = {}
    for v in variables:
        fs = [f for f in sorted(glob.glob(f'{vdir}/{v}_Amon_reanalysis_{name}_*.nc'))
              if (m := _YR.search(f)) and int(m.group(2)) >= y0 and int(m.group(1)) <= y1]
        out[v] = (fs, v)
    return out


# ----------------------------------------------------------------------
# physics + reductions
# ----------------------------------------------------------------------
def rh_water(ta, hus, plev_hpa):
    """RH (%) wrt liquid water from T (K), q (kg/kg), p (hPa). Bolton (1980) es. float32."""
    p  = (plev_hpa * 100.).astype('float32')
    e  = hus * p / (0.622 + 0.378 * hus)
    tc = ta - 273.15
    es = 611.2 * np.exp(17.67 * tc / (tc + 243.5))
    return (100. * e / es).astype('float32')


def reduce_fields(ds, regions=REGIONS):
    """(time, plev, lat, lon) -> (region, time, plev) cos-lat area means (NaNs skipped)."""
    if 'hur_w' not in ds:
        ds = ds.assign(hur_w=rh_water(ds.ta, ds.hus, ds.plev))
    out = [area_mean(ds.sel(lat=slice(s, n))).expand_dims(region=[name])
           for name, (s, n) in regions.items()]
    return xr.concat(out, 'region').astype('float64')


def to_common_grid(ds, grid=GRID):
    """Block-average fine grids to ~1°, then bilinear to the common 2.5° grid (periodic lon)."""
    dlat = float(np.abs(np.diff(ds.lat.values)).mean())
    n = int(round(1.0 / dlat))
    if n > 1:
        ds = ds.coarsen(lat=n, lon=n, boundary='trim').mean()
    ds = xr.concat([ds.isel(lon=[-1]).assign_coords(lon=ds.lon.values[-1:] - 360), ds,
                    ds.isel(lon=[0]).assign_coords(lon=ds.lon.values[:1] + 360)], 'lon')
    return ds.interp(lat=grid['lat'], lon=grid['lon'])


def _log(msg):
    """Print from inside a dask worker to the notebook."""
    try:
        from distributed import print as dprint
        dprint(msg, flush=True)
    except Exception:
        print(msg, flush=True)



def reduce_unit(files_by_var, period, step='auto', tag=''):
    """Worker-side unit: returns dict(prof, zm, ann).
    step='auto' -> one month at a time on large grids (ERA5, HH), one year otherwise."""
    import dask
    with dask.config.set(scheduler='synchronous'):
        das = [_prep(_pick_var(_open(f), vin), period).rename(out)
               for out, (f, vin) in files_by_var.items()]
        ds = xr.merge(das, join='override', compat='override')
        if step == 'auto':
            step = 'month' if ds.sizes['lat'] * ds.sizes['lon'] > 1e5 else 'year'
        prof, zm, ann = [], [], []
        for y in np.unique(ds.time.dt.year.values):
            dy = ds.sel(time=str(y))
            parts = ([dy.isel(time=[i]) for i in range(dy.sizes['time'])]
                     if step == 'month' else [dy])
            grd = []
            for c in parts:
                c = c.load()
                c = c.assign(hur_w=rh_water(c.ta, c.hus, c.plev))
                prof.append(reduce_fields(c))
                zm.append(c.mean('lon').astype('float32'))
                grd.append(to_common_grid(c).astype('float32'))
                del c
            ann.append(xr.concat(grd, 'time').mean('time')
                       .expand_dims(year=[int(y)]).astype('float32'))
            del grd, dy
            gc.collect()
            if tag:
                _log(f'{tag}: {y} done')
    return dict(prof=xr.concat(prof, 'time'), zm=xr.concat(zm, 'time'),
                ann=xr.concat(ann, 'year'))


def profile_from_files(files_by_var, period):
    """Back-compatible: regional profiles only (used in 00_checks timing cell)."""
    return reduce_unit(files_by_var, period)['prof']


def finalize(prof, period=PERIOD, **attrs):
    """Fix RH given as a fraction, attach units/metadata (works for any product)."""
    if float(prof.hur.max()) < 2:
        prof['hur'] = prof.hur * 100.
    prof.hus.attrs['units'] = 'kg kg-1'
    prof.hur.attrs.update(units='%', note='native RH')
    prof.hur_w.attrs.update(units='%', note='RH wrt water recomputed from ta, hus (Bolton 1980)')
    prof.ta.attrs['units'] = 'K'
    prof.attrs.update(period=f'{period[0]}-{period[1]}', **attrs)
    return prof


# ----------------------------------------------------------------------
# saving + parallel drivers
# ----------------------------------------------------------------------
def _out_paths(stem):
    return dict(prof=PROFILES / f'{stem}.nc', zm=ZONAL / f'{stem}.nc', ann=ANNUAL / f'{stem}.nc')



def _save(res, stem, period, **attrs):
    paths = _out_paths(stem)
    notes = dict(prof=f'regional cos-lat means {REGIONS}', zm='monthly zonal means, native lat',
                 ann='annual means on common 2.5 deg grid (coarsen to ~1 deg + bilinear)')
    for k, ds in res.items():
        ds = finalize(ds, period, product=notes[k], **attrs)
        enc = {} if k == 'prof' else {v: _ENC for v in ds.data_vars}
        tmp = paths[k].with_suffix('.nc.tmp')
        ds.to_netcdf(tmp, encoding=enc)
        tmp.replace(paths[k])          # atomic: a file either exists complete or not at all




def _done(stem):
    return all(p.exists() for p in _out_paths(stem).values())


def run_cmip7(client, inv, request, period=PERIOD, expt='amip'):
    from dask.distributed import as_completed
    from tqdm.auto import tqdm
    jobs, failed = {}, []
    for model, members in request.items():
        for mem in members:
            stem = f'{model}_{expt}_{mem}_{period[0]}-{period[1]}'
            if _done(stem):
                continue
            fut = client.submit(reduce_unit, cmip7_files(inv, model, mem), period, 'auto', stem, pure=False)
            jobs[fut] = (stem, dict(source=model, member=mem, experiment=expt))
    for fut in tqdm(as_completed(jobs), total=len(jobs), desc='members'):
        stem, attrs = jobs[fut]
        try:
            _save(fut.result(), stem, period, **attrs)
            tqdm.write(f'saved  {stem}')
        except Exception as e:
            failed.append(stem)
            tqdm.write(f'FAILED {stem}: {type(e).__name__}: {e}')
    if failed:
        print(f'\n{len(failed)} failed (re-run the cell to retry only these):', failed)
    return failed


def _run_years(client, files_fn, period, stem, step='auto', **attrs):
    from dask.distributed import as_completed
    from tqdm.auto import tqdm
    if _done(stem):
        return []
    tmp = ZONAL.parent / '_tmp' / stem
    tmp.mkdir(parents=True, exist_ok=True)
    years = list(range(int(period[0][:4]), int(period[1][:4]) + 1))
    have = lambda y: all((tmp / f'{y}_{k}.nc').exists() for k in ('prof', 'zm', 'ann'))
    futs = {client.submit(reduce_unit, files_fn(y), (str(y), str(y)), step, pure=False): y
            for y in years if not have(y)}
    failed = []
    for fut in tqdm(as_completed(futs), total=len(futs), desc=stem):
        y = futs[fut]
        try:
            for k, ds in fut.result().items():
                ds.to_netcdf(tmp / f'{y}_{k}.nc')
        except Exception as e:
            failed.append(y)
            tqdm.write(f'FAILED {stem} {y}: {type(e).__name__}')
    if failed:
        print(f'{len(failed)} years failed {failed} -- re-run to retry only these')
        return failed
    dim = dict(prof='time', zm='time', ann='year')
    res = {k: xr.concat([xr.load_dataset(tmp / f'{y}_{k}.nc') for y in years], d).sortby(d)
           for k, d in dim.items()}
    res = {k: tidy_plev(v) for k, v in res.items()}
    _save(res, stem, period, **attrs)
    shutil.rmtree(tmp)
    print('saved', stem)
    return []


def run_era5(client, period=PERIOD):
    return _run_years(client, era5_files, period, f'ERA5_{period[0]}-{period[1]}',
                      source='ERA5')


def run_merra2(client, period):
    return _run_years(client, lambda y: createip_files((str(y), str(y))), period,
                      f'MERRA2_{period[0]}-{period[1]}', source='MERRA2 (CREATE-IP)')


# ----------------------------------------------------------------------
# trends
# ----------------------------------------------------------------------
def trend_profile(prof, period=None):
    """Theil-Sen trend per decade of deseasonalised monthly anomalies.
    Adds hus_gkg (g/kg/dec) and hus_pct (% of period-mean q per dec)."""
    prof = tidy_plev(prof)
    if period is not None:
        prof = prof.sel(time=slice(*period))
    prof = prof[['hus', 'hur', 'hur_w', 'ta']].load()
    anom = calc_anom(prof, prof)
    tr = xr.Dataset({v: calc_trend3d(anom[v], 'time', scale=120) for v in prof.data_vars})
    tr['hus_gkg'] = tr.hus * 1000.
    tr['hus_pct'] = 100. * tr.hus / prof.hus.mean('time')
    tr.attrs = prof.attrs
    return tr


def load_model_trends(out_dir, model, period=None, expt='amip'):
    """Stack per-member trend profiles along 'member'."""
    files = sorted(glob.glob(f'{out_dir}/{model}_{expt}_r*.nc'),
                   key=lambda f: int(re.search(r'_r(\d+)i', f).group(1)))
    trs = []
    for f in files:
        mem = re.search(r'_(r\d+i\d+p\d+f\d+)_', f).group(1)
        with xr.open_dataset(f) as ds:
            trs.append(trend_profile(ds, period).expand_dims(member=[mem]))
    return xr.concat(trs, 'member')



def patch_era5_years(client, years, period=PERIOD):
    """Re-process given years (e.g. ERA5.1 2001-2006) and splice into existing ERA5 outputs."""
    from dask.distributed import as_completed
    years = list(years)
    stem  = f'ERA5_{period[0]}-{period[1]}'
    futs  = {client.submit(reduce_unit, era5_files(y), (str(y), str(y)), pure=False): y for y in years}
    parts = [f.result() for f in as_completed(futs)]
    res = {}
    for k, dim in (('prof', 'time'), ('zm', 'time'), ('ann', 'year')):
        old = tidy_plev(xr.load_dataset(_out_paths(stem)[k]))
        lab = old[dim].dt.year if dim == 'time' else old[dim]
        old = old.isel({dim: ~lab.isin(years).values})
        new = tidy_plev(xr.concat([p[k] for p in parts], dim))
        res[k] = xr.concat([old, new], dim).sortby(dim)
    _save(res, stem, period, source='ERA5 (ERA5.1 for 2000-2006)')
    print('patched', stem, years)