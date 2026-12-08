# === functions/config.py ===============================================
from pathlib import Path

ROOT      = Path(__file__).resolve().parents[1]
DATA      = ROOT / 'data'
PROFILES  = DATA / 'profiles'
TRENDS    = DATA / 'trends'
FIGS      = ROOT / 'figures'
INVENTORY = DATA / 'cmip7_amip_inventory.csv'
GDATA  = Path('/g/data/ob22/as8561/eei_trends_cmip')   # or /g/data/if69/...
ZONAL  = GDATA / 'zonal_mon'          # (time, plev, lat) monthly zonal means, native lat
ANNUAL = GDATA / 'annual_2p5deg'      # (year, plev, lat, lon) annual means, common 2.5° grid

EXPT      = 'amip'
VARS      = ['hus', 'hur', 'ta']
PERIOD    = ('2001', '2021')
M2_PERIOD = ('2001', '2019')      # CREATE-IP MERRA-2 ends Dec 2019

REQUEST = {                        # model -> requested amip members
    'ACCESS-ESM1-6': [f'r{i}i1p1f1' for i in range(1, 11)],
    'CanESM5-1':     [f'r{i}i1p2f1' for i in range(1, 4)],
    'UKCM2-0-LL':    [f'r{i}i1p1f1' for i in range(1, 6)],
    'UKCM2a-0-HH':   ['r1i1p1f1'],
}


for _d in (PROFILES, TRENDS, FIGS, ZONAL, ANNUAL):
    _d.mkdir(parents=True, exist_ok=True)