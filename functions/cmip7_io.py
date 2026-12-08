# === functions/cmip7_io.py =============================================
'''
CMIP7 (MIP-DRS7) file discovery on Gadi.
DRS: <root>/<institution>/<source>/<experiment>/<member>/<region>/<frequency>/
     <variable>/<branding>/<grid>/<version>/*.nc
'''
import glob
import os
import re
import pandas as pd

CMIP7_ROOTS = [
    '/g/data/ib12/replicas/MIP-DRS7/CMIP7/CMIP',       # replicas (CCCma, UKNCSP, ...)
    '/g/data/im55/publications/MIP-DRS7/CMIP7/CMIP',   # ACCESS publications
]
DRS_KEYS = ['institution', 'source', 'experiment', 'member', 'region',
            'frequency', 'variable', 'branding', 'grid', 'version']
_YR = re.compile(r'_(\d{4})\d*-(\d{4})\d*\.nc$')


def list_sources(roots=CMIP7_ROOTS):
    """Every institution/source available, with its experiments."""
    rows = []
    for root in roots:
        for p in sorted(glob.glob(f'{root}/*/*')):
            if os.path.isdir(p):
                inst, src = p.split('/')[-2:]
                rows.append(dict(root=root.split('/')[3], institution=inst, source=src,
                                 experiments=', '.join(sorted(os.listdir(p)))))
    return pd.DataFrame(rows)


def _year_span(files):
    spans = [tuple(map(int, m.groups())) for f in files if (m := _YR.search(f))]
    return (min(s[0] for s in spans), max(s[1] for s in spans)) if spans else (None, None)


def _rnum(member):
    m = re.match(r'r(\d+)', member)
    return int(m.group(1)) if m else 0


def find_datasets(source, experiment, variables, roots=CMIP7_ROOTS,
                  region='glb', frequency='mon', latest_only=True):
    """One row per (member, variable, branding, grid) with path, n files, year span."""
    rows = []
    for root in roots:
        for var in variables:
            pat = f'{root}/*/{source}/{experiment}/*/{region}/{frequency}/{var}/*/*/v*'
            for vdir in glob.glob(pat):
                d = dict(zip(DRS_KEYS, vdir[len(root) + 1:].split('/')))
                files = sorted(glob.glob(f'{vdir}/*.nc'))
                d.update(path=vdir, nfiles=len(files))
                d['y0'], d['y1'] = _year_span(files)
                rows.append(d)
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    if latest_only:
        key = ['source', 'experiment', 'member', 'variable', 'branding', 'grid']
        df = df.sort_values('version').groupby(key, as_index=False).last()
    df['covers'] = (df.y0 <= 2001) & (df.y1 >= 2021)
    return df.sort_values(['variable', 'member'], key=lambda s: s.map(_rnum)
                          if s.name == 'member' else s).reset_index(drop=True)


def get_files(row):
    return sorted(glob.glob(f"{row['path']}/*.nc"))