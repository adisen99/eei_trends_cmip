# === functions/plot_funcs.py ===========================================
'''
General plotting helpers shared across the reconstruction notebooks:
  set_style()          rcParams (call once per notebook)
  plot_decorator(ax)   light grid, no top/right spines
  plot_background(ax)  coastlines + gridlines (+ optional AR6 regions)
  add_boxes(ax, ...)   region outlines (0-360 lon)
  plot_maps / plot_single_map   multi-panel and single cartopy maps
  product_style(name)  consistent colour/marker/family per product
'''
import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.colors import BoundaryNorm
import cartopy.crs as ccrs
import cartopy.feature as cfeature
from cartopy.mpl.gridliner import LONGITUDE_FORMATTER, LATITUDE_FORMATTER

PC = ccrs.PlateCarree()


# ======================================================================
# style
# ======================================================================
def set_style(font='Sans', size=12):
    mpl.rcParams.update({
        'font.family': font, 'font.size': size,
        'axes.linewidth': 0.8,
        'xtick.major.size': 5, 'xtick.minor.size': 3, 'xtick.major.width': 1,
        'xtick.direction': 'out',
        'ytick.major.size': 5, 'ytick.minor.size': 3, 'ytick.major.width': 1,
        'ytick.direction': 'out',
        'savefig.dpi': 300, 'savefig.bbox': 'tight',
    })


def plot_decorator(ax):
    """Light grid behind data, no top/right spines."""
    # ax.grid(color='gray', lw=0.4, alpha=0.05)
    ax.set_axisbelow(True)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    return ax


# ======================================================================
# product families: one colour family per method class
# ======================================================================
PRODUCT_FAMILY = {
    'HadCRUT4':           'non-infilled',
    'HadCRUT4 C&W':       'kriging / GP',
    'BEST':               'kriging / GP',
    'HadCRUT5':           'kriging / GP',
    'DCENT-I':            'kriging / GP',
    'LAMA':               'AI inpainting',
    'cmipAI':             'AI inpainting',
    '20crAI':             'AI inpainting',
    'Cooper25':           'data assimilation',
    'GISTEMPv4':          'interpolation / EOT',
    'NOAAGlobalTempv5.1': 'interpolation / EOT',
    'NOAAGlobalTempv6.1': 'ANN interpolation',
}

# ocean (SST) input each product is built on
PRODUCT_SST_SOURCE = {
    'HadCRUT4': 'HadSST3', 'HadCRUT4 C&W': 'HadSST3', 'LAMA': 'HadSST3',
    'cmipAI': 'HadSST3', '20crAI': 'HadSST3',
    'HadCRUT5': 'HadSST4', 'BEST': 'HadSST4', 'Cooper25': 'HadSST4',
    'DCENT-I': 'DCENT (ICOADS)',
    'GISTEMPv4': 'ERSSTv5', 'NOAAGlobalTempv5.1': 'ERSSTv5',
    'NOAAGlobalTempv6.1': 'ERSSTv6',
}

# fixed colour per product (family colour groups)
PRODUCT_COLORS = {
    'HadCRUT4':           '#4d4d4d',   # non-infilled: grey
    'HadCRUT4 C&W':       '#56b4e9',   # kriging / GP: blues
    'BEST':               '#2171b5',
    'HadCRUT5':           '#08306b',
    'DCENT-I':            '#41b6c4',
    'LAMA':               '#78c679',   # AI inpainting: greens
    'cmipAI':             '#238b45',
    '20crAI':             '#00441b',
    'Cooper25':           '#7b3294',   # data assimilation: purple
    'GISTEMPv4':          '#e69f00',   # interpolation / EOT: oranges
    'NOAAGlobalTempv5.1': '#d95f0e',
    'NOAAGlobalTempv6.1': '#b2182b',   # ANN interpolation: red
}

# fixed marker per product (shape distinguishes products within a family)
PRODUCT_MARKERS = {
    'HadCRUT4':           'o',
    'HadCRUT4 C&W':       'o',
    'BEST':               's',
    'HadCRUT5':           '^',
    'DCENT-I':            'D',
    'LAMA':               'o',
    'cmipAI':             's',
    '20crAI':             '^',
    'Cooper25':           '*',
    'GISTEMPv4':          'o',
    'NOAAGlobalTempv5.1': 's',
    'NOAAGlobalTempv6.1': 'D',
}


def product_style(name):
    """dict(color, marker, family, sst) — same product always gets the same style."""
    return dict(color=PRODUCT_COLORS.get(name, 'k'),
                marker=PRODUCT_MARKERS.get(name, 'x'),
                family=PRODUCT_FAMILY.get(name, 'other'),
                sst=PRODUCT_SST_SOURCE.get(name, '?'))

# ======================================================================
# map furniture
# ======================================================================
# (lon0, lon1, lat0, lat1), lon in 0-360 — ZTG / thermal-memory boxes
BOXES = {
    'cold_tongue': (190, 270, -5, 5),    # 170W-90W
    'warm_pool':   (150, 190, -5, 5),    # 150E-170W (Rugenstein/Seager)
    'ne_pacific':  (190, 250, 20, 40),
    'se_pacific':  (210, 270, -40, -10),
}


def add_boxes(ax, names=('cold_tongue', 'warm_pool'), color='k', lw=1.0, boxes=BOXES):
    for n in names:
        lo0, lo1, la0, la1 = boxes[n]
        ax.add_patch(mpatches.Rectangle((lo0, la0), lo1 - lo0, la1 - la0,
                                        facecolor='none', edgecolor=color, lw=lw,
                                        transform=PC, zorder=5))
    return ax


def plot_background(ax, draw_labels=False, draw_ipcc_regions=False):
    ax.add_feature(cfeature.COASTLINE, alpha=0.9, lw=1.1)
    gl = ax.gridlines(draw_labels=draw_labels, linewidth=1, color='gray',
                      alpha=0.01, linestyle='--')
    gl.top_labels = False
    gl.right_labels = False
    gl.xlines = False
    gl.xformatter = LONGITUDE_FORMATTER
    gl.yformatter = LATITUDE_FORMATTER
    gl.xlabel_style = {'size': 10, 'color': 'k'}
    gl.ylabel_style = {'size': 10, 'color': 'k'}
    if draw_ipcc_regions:
        import regionmask
        regionmask.defined_regions.ar6.land.plot_regions(
            ax=ax, line_kws=dict(color='black', lw=1.0, alpha=0.4), add_label=False)
    return ax


def add_qk_bbox(ax, qk, X=0.85, Y=0.9, w=0.2, h=0.08, zorder=3):
    """White box behind a quiverkey placed at axes-fraction (X, Y)."""
    rect = mpatches.FancyBboxPatch((X - 0.03, Y - h / 2), w, h, transform=ax.transAxes,
                                   boxstyle='square,pad=0.01', facecolor='white',
                                   edgecolor='black', zorder=zorder, clip_on=False)
    ax.add_patch(rect)
    qk.set_zorder(zorder + 1)
    qk.text.set_zorder(zorder + 2)


def _hatch_pvals(ax, x, y, pval, hatch_type='insig', alpha_level=0.05):
    """Hatch insignificant (p>alpha) or significant (p<=alpha) cells."""
    p = np.asarray(pval, float)
    mask = (p > alpha_level) if hatch_type == 'insig' else (p <= alpha_level)
    hatch = '///' if hatch_type == 'insig' else '...'
    ax.contourf(x, y, np.where(np.isfinite(p) & mask, 1.0, np.nan), levels=[0.5, 1.5],
                colors='none', hatches=[hatch], transform=PC)


def _quiver(ax, x, y, u, v, step, wind_scale, add_key):
    s = (slice(None, None, step), slice(None, None, step))
    q = ax.quiver(np.asarray(x)[s], np.asarray(y)[s], np.asarray(u)[s], np.asarray(v)[s],
                  scale_units='xy', scale=wind_scale, width=0.003, headwidth=3,
                  headlength=4, headaxislength=3, color='k', pivot='middle', transform=PC)
    if add_key:
        qk = ax.quiverkey(q, X=0.85, Y=0.9, U=1.0, label='1 m/s', labelpos='E',
                          coordinates='axes')
        add_qk_bbox(ax, qk)
    return q


_CBAR_DEFAULT = dict(orientation='vertical', label='', aspect=40, shrink=0.7, pad=0.05)


def _colorbar(fig, axes, cmap, levels, cbar_kwargs, tick_step=2):
    kw = {**_CBAR_DEFAULT, **(cbar_kwargs or {})}
    norm = BoundaryNorm(levels, plt.get_cmap(cmap).N, extend='both')
    return fig.colorbar(mpl.cm.ScalarMappable(norm=norm, cmap=cmap), ax=axes,
                        ticks=levels[::tick_step], **kw)


# ======================================================================
# maps
# ======================================================================
def plot_maps(x, y, z, titles, labels, cmap, levels, pval=None,
              draw_winds=False, u_wnd=None, v_wnd=None, wind_scale=20, wind_step=6,
              draw_contour=False, contour_data=None, contour_levels=None, contour_colors='gray',
              nrows=1, ncols=3, figsize=(12, 4), land_mask_list=(0,),
              add_patch=False, add_patch_extra=False, boxes=None,
              hatch_type='insig', proj=ccrs.Robinson(central_longitude=160),
              cbar_kwargs=None, draw_labels=False, draw_colorbar=True,
              draw_ipcc_regions=False, auto_aspect=False):
    """
    Multi-panel maps sharing one colour scale.
    z, pval, u_wnd, v_wnd, contour_data : lists (one entry per panel).
    boxes : list of BOXES keys to outline; add_patch -> cold_tongue+warm_pool,
            add_patch_extra -> ne/se Pacific.
    Returns (fig, axes). Unused panels are hidden.
    """
    fig, axarr = plt.subplots(nrows=nrows, ncols=ncols, figsize=figsize,
                              subplot_kw={'projection': proj})
    axlist = np.atleast_1d(axarr).ravel()
    box_names = list(boxes or [])
    if add_patch:
        box_names += ['cold_tongue', 'warm_pool']
    if add_patch_extra:
        box_names += ['ne_pacific', 'se_pacific']

    for i, ax in enumerate(axlist):
        if i >= len(z):
            ax.set_visible(False)
            continue
        plot_background(ax, draw_labels=draw_labels, draw_ipcc_regions=draw_ipcc_regions)
        if auto_aspect:
            ax.set_aspect('auto')
        ax.contourf(x, y, z[i], cmap=cmap, levels=levels, extend='both', transform=PC)
        if draw_winds:
            _quiver(ax, x, y, u_wnd[i], v_wnd[i], wind_step, wind_scale, add_key=(i == 0))
        if draw_contour:
            ax.contour(x, y, contour_data[i], levels=contour_levels, colors=contour_colors,
                       alpha=0.5, transform=PC)
        if land_mask_list is not None and i in land_mask_list:
            ax.add_feature(cfeature.LAND, color='k', zorder=1)
        if pval is not None and len(pval):
            _hatch_pvals(ax, x, y, pval[i], hatch_type)
        if box_names:
            add_boxes(ax, box_names)
        ax.set_title(titles[i], fontdict={'fontsize': 14})
        ax.text(0.01, 1.05, labels[i], size=16, fontweight='bold', transform=ax.transAxes)

    if draw_colorbar:
        _colorbar(fig, axlist[:len(z)].tolist(), cmap, levels, cbar_kwargs)
    return fig, axlist


def plot_single_map(x, y, z, title, label, cmap, levels, add_sign=False, pval=None,
                    draw_winds=False, u_wnd=None, v_wnd=None, wind_scale=20, wind_step=5,
                    draw_contour=False, contour_data=None, contour_levels=None,
                    contour_colors='gray', figsize=(12, 4), land_mask_list=False,
                    add_patch=False, add_patch_extra=False, boxes=None,
                    hatch_type='insig', proj=ccrs.Robinson(central_longitude=160),
                    cbar_kwargs=None, draw_labels=False, draw_colorbar=True,
                    draw_ipcc_regions=False, auto_aspect=False):
    """Single map; same options as plot_maps. Returns (fig, ax)."""
    fig = plt.figure(figsize=figsize)
    ax = plt.axes(projection=proj)
    plot_background(ax, draw_labels=draw_labels, draw_ipcc_regions=draw_ipcc_regions)
    if auto_aspect:
        ax.set_aspect('auto')
    ax.contourf(x, y, z, cmap=cmap, levels=levels, extend='both', transform=PC)
    if draw_winds:
        _quiver(ax, x, y, u_wnd, v_wnd, wind_step, wind_scale, add_key=True)
    if draw_contour:
        ax.contour(x, y, contour_data, levels=contour_levels, colors=contour_colors,
                   alpha=0.5, transform=PC)
    if land_mask_list:
        ax.add_feature(cfeature.LAND, color='k', zorder=1)
    if add_sign and pval is not None:
        _hatch_pvals(ax, x, y, pval, hatch_type)
    box_names = list(boxes or [])
    if add_patch:
        box_names += ['cold_tongue', 'warm_pool']
    if add_patch_extra:
        box_names += ['ne_pacific', 'se_pacific']
    if box_names:
        add_boxes(ax, box_names)
    ax.set_title(title, fontdict={'fontsize': 14})
    ax.text(0.01, 1.05, label, size=16, fontweight='bold', transform=ax.transAxes)
    if draw_colorbar:
        _colorbar(fig, ax, cmap, levels, cbar_kwargs)
    return fig, ax


# ======================================================================
# Coral attribution project plotting helpers
# ======================================================================

CORAL_REEF_REGIONS = {
    'WA_north': {'label': 'WA north', 'lat': (-18, -12), 'lon': (112, 122)},
    'WA_central': {'label': 'WA central', 'lat': (-24, -18), 'lon': (112, 118)},
    'WA_south': {'label': 'WA south', 'lat': (-30, -24), 'lon': (113, 118)},
    'GBR_north': {'label': 'GBR north', 'lat': (-16, -10), 'lon': (142, 148)},
    'GBR_central': {'label': 'GBR central', 'lat': (-20, -16), 'lon': (146, 151)},
    'GBR_south': {'label': 'GBR south', 'lat': (-24, -20), 'lon': (147, 153)},
}


def add_coral_region_boxes(ax, regions=None, color='tab:blue', lw=1.0):
    """Overlay reef-region polygons or bounding boxes for coral analysis.

    This provides a simple project-level wrapper around the existing map-box
    utilities, intended for exploratory regional analysis over Australian reef
    systems.
    """
    if regions is None:
        regions = CORAL_REEF_REGIONS
    for region_name, region in regions.items():
        lo0, lo1 = region['lon']
        la0, la1 = region['lat']
        ax.add_patch(mpatches.Rectangle((lo0, la0), lo1 - lo0, la1 - la0,
                                        facecolor='none', edgecolor=color, lw=lw,
                                        transform=PC, zorder=5))
    return ax


def coral_region_palette():
    """Colour palette for reef-region comparison plots."""
    return {
        'WA_north': '#1f77b4',
        'WA_central': '#ff7f0e',
        'WA_south': '#2ca02c',
        'GBR_north': '#d62728',
        'GBR_central': '#9467bd',
        'GBR_south': '#8c564b',
    }


def annotate_research_focus(ax, text='Emissions -> warming -> DHW -> coral mortality'):
    """Light annotation helper for the first-pass project plots."""
    ax.text(0.02, 0.98, text, transform=ax.transAxes, fontsize=10,
            va='top', ha='left', bbox=dict(boxstyle='round,pad=0.3', fc='white', alpha=0.7))
    return ax




def band_limits(n, band='auto'):
    """Percentile limits of the uncertainty band: full range for < 10 members, otherwise 5–95%."""
    return (0, 100) if band == 'range' or (band == 'auto' and n < 10) else (5, 95)


def band_label(n, band='auto'):
    lo, hi = band_limits(n, band)
    return f'median, {"range" if (lo, hi) == (0, 100) else "5–95%"} of {n} models'


def plume(ax, x, Y, color, label=None, band='auto', lw=2.2, alpha=0.25, ls='-', step=False, zorder=2):
    """Median across members (columns of Y) with an uncertainty band. Y: array/DataFrame of shape (len(x), n_members)."""
    Y = np.asarray(Y, float)
    lo_q, hi_q = band_limits(Y.shape[1], band)
    med = np.nanmedian(Y, 1)
    lo, hi = np.nanpercentile(Y, lo_q, 1), np.nanpercentile(Y, hi_q, 1)
    ax.fill_between(x, lo, hi, color=color, alpha=alpha, lw=0, zorder=zorder, **(dict(step='post') if step else {}))
    if step:
        ax.step(x, med, where='post', color=color, lw=lw, ls=ls, label=label, zorder=zorder + 1)
    else:
        ax.plot(x, med, color=color, lw=lw, ls=ls, label=label, zorder=zorder + 1)
    return med, lo, hi


def exceedance(values, grid):
    """Fraction of values ≥ each grid point (a common x-grid lets exceedance curves be combined across models)."""
    v = np.asarray(values, float)
    v = v[np.isfinite(v)]
    return (v[:, None] >= np.asarray(grid)[None]).mean(0)






# ======================================================================
# water vapour trend profiles (CERESMIP / EEI project)
# ======================================================================
WV_MODEL_COLORS = {
    'ACCESS-ESM1-6': '#0072B2',
    'CanESM5-1':     '#D55E00',
    'UKCM2-0-LL':    '#009E73',
    'UKCM2a-0-HH':   '#CC79A7',
}
WV_OBS_STYLE = {
    'ERA5':   dict(color='k',    ls='-',  lw=2.4),
    'MERRA2': dict(color='0.45', ls='--', lw=2.4),
}
WV_VAR_LABEL = {
    'hus_pct': 'q trend (% decade$^{-1}$)',
    'hus_gkg': 'q trend (g kg$^{-1}$ decade$^{-1}$)',
    'hur':     'RH trend (%-pts decade$^{-1}$)',
    'hur_w':   'RH$_{\\rm water}$ trend (%-pts decade$^{-1}$)',
    'ta':      'T trend (K decade$^{-1}$)',
}
WV_REGION_LABEL = {'global': 'Global mean', 'tropics': 'Tropical mean (30°S–30°N)'}


def plot_wv_trend_profiles(mod_tr, obs_tr, variables=('hus_pct', 'hur', 'hur_w'),
                           regions=('global', 'tropics'), ptop=100, obs_labels=None,
                           title=None):
    """Rows = regions, cols = variables. Models: ensemble mean + member range (shaded).
    mod_tr: {model: Dataset(member, region, plev)}; obs_tr: {name: Dataset(region, plev)}."""
    obs_labels = obs_labels or {}
    nr, nc = len(regions), len(variables)
    fig, axes = plt.subplots(nr, nc, figsize=(3.7 * nc, 4.3 * nr), sharey=True, squeeze=False)
    yt = [p for p in (1000, 850, 700, 500, 400, 300, 200, 150, 100, 70, 50, 30, 10) if p >= ptop]
    letters = 'abcdefghijklmnop'
    for i, reg in enumerate(regions):
        for j, v in enumerate(variables):
            ax = plot_decorator(axes[i, j])
            for m, tr in mod_tr.items():
                d = tr[v].sel(region=reg).sortby('plev', ascending=False).sel(plev=slice(None, ptop))
                c, n = WV_MODEL_COLORS.get(m, 'tab:gray'), d.sizes['member']
                if n > 1:
                    ax.fill_betweenx(d.plev, d.min('member'), d.max('member'),
                                     color=c, alpha=0.18, lw=0)
                ax.plot(d.mean('member'), d.plev, color=c, lw=1.8, label=f'{m} (n={n})')
            for o, tr in obs_tr.items():
                d = tr[v].sel(region=reg).sortby('plev', ascending=False).sel(plev=slice(None, ptop))
                ax.plot(d, d.plev, label=obs_labels.get(o, o), **WV_OBS_STYLE.get(o, {}))
            ax.axvline(0, color='0.6', lw=0.8, zorder=0)
            ax.set_yscale('log')
            ax.set_ylim(1000, ptop)
            ax.set_yticks(yt)
            ax.set_yticklabels([str(p) for p in yt])
            ax.minorticks_off()
            if j == 0:
                ax.set_ylabel(f'{WV_REGION_LABEL.get(reg, reg)}\nPressure (hPa)')
            if i == nr - 1:
                ax.set_xlabel(WV_VAR_LABEL.get(v, v))
            ax.text(0.02, 0.98, letters[i * nc + j], transform=ax.transAxes,
                    fontweight='bold', va='top')
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc='lower center', ncol=min(len(l), 3), frameon=False,
               bbox_to_anchor=(0.5, -0.02 - 0.03 * ((len(l) - 1) // 3)))
    if title:
        fig.suptitle(title, y=1.0)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    return fig, axes