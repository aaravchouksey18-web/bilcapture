#!/usr/bin/env python3
"""Result figures, drawn only from analysis/main_study.json and analysis/independent_check.json."""
from pathlib import Path
import json
import numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
H = Path(__file__).resolve().parent; A = json.loads((H.parent/'analysis/main_study.json').read_text()); J = json.loads((H.parent/'analysis/independent_check.json').read_text())
B, O, K, V = '#174F75', '#A14A29', '#222222', '#3F7D4E'
plt.rcParams.update({'font.family':'serif','font.serif':['STIXGeneral'],'mathtext.fontset':'stix','font.size':8,'axes.labelsize':8,'axes.linewidth':.6,
 'xtick.labelsize':7.5,'ytick.labelsize':7.5,'axes.spines.right':False,'axes.spines.top':False,'xtick.major.size':2.5,'ytick.major.size':2.5,'pdf.fonttype':42})
def save(f, n): f.savefig(H/f'{n}.pdf', metadata={'CreationDate':None,'ModDate':None}); f.savefig(H/f'{n}.png', dpi=500); plt.close(f)
sy, m = J['extra']['sigma_y_rms_levels'], abs(J['extra']['m0']); lim = J['extra']['breakeven8_theory']
th = lambda d, k: np.sqrt((sy/m)**2*(1/k + 2/25) + (np.log1p(d)/m)**2)
f, (a, b) = plt.subplots(2, 1, figsize=(3.45, 3.6)); f.subplots_adjust(left=.135, right=.975, top=.985, bottom=.105, hspace=.38)
for k, c, ls in ((1, B, '-'), (8, O, (0, (4, 2)))):
    d, y, lo, hi = np.array(A['curve'][str(k)]).T
    a.fill_between(100*d, lo, hi, color=c, alpha=.13, lw=0); a.plot(100*d, y, color=c, ls=ls, lw=1.2, label=f'$k={k}$, simulated median')
    a.plot(100*d[::5], th(d[::5], k), ls='none', marker='o' if k == 1 else 's', ms=2.8, mfc='white', mec=c, mew=.7, label=f'$k={k}$, Eq. (7)')
a.axhline(A['rmse1'][0], color='#666', lw=.7, ls=':')
for z in lim: a.plot([100*z]*2, [0, .85], color=K, lw=.8, ls=(0, (1, 1.6)))
a.annotate(r'$\delta^*$', (100*lim[1], .03), xytext=(3, 0), textcoords='offset points', fontsize=8.5)
a.set(xlabel=r'Persistent ratio mismatch, $100\,\delta$ (%)', ylabel='RMSE (mg/dL, model)', xlim=(-5.1, 5.1), ylim=(0, 1.85), yticks=[0, .4, .8, 1.2, 1.6]); a.legend(loc='upper center', ncol=2, frameon=False, fontsize=7, columnspacing=1, handlelength=2, labelspacing=.25); a.text(.012, .04, '(a)', transform=a.transAxes)
for n, t, mk, c in (('Source noise 0.5–3%', lambda c: c.startswith('jitter'), 'o', B), ('Slope halved, doubled, earlier value', lambda c: c.startswith('slope'), 's', O), ('2 or 20 readings per level', lambda c: c.startswith('calib'), '^', V), ('Uniform, heavy-tailed', lambda c: 'uniform' in c or 'heavy' in c, 'D', '#7A5195')):
    p = [x for x in J['sweep'] if t(x['case'])]; b.plot([100*x['theory_log'] for x in p], [100*x['sim_log_half'] for x in p], ls='none', marker=mk, ms=3.9, mfc='none', mec=c, mew=.85, label=n)
b.plot([0, 4.6], [0, 4.6], color='#777', lw=.7, zorder=0)
b.set(xlabel=r'Predicted limit, $100\,\sigma_y\sqrt{1-1/k}$', ylabel=r'Simulated limit, $100\,|\ln(1+\delta)|$', xlim=(0, 4.6), ylim=(0, 4.6), xticks=range(5), yticks=range(5)); b.legend(loc='upper left', frameon=False, fontsize=7, labelspacing=.25, handletextpad=.3); b.text(.955, .04, '(b)', transform=b.transAxes, ha='right'); save(f, 'fig_breakeven')
f, ax = plt.subplots(2, 1, figsize=(3.45, 2.2), sharex=True); f.subplots_adjust(left=.15, right=.975, bottom=.175, top=.975, hspace=.16)
for x, q in zip(ax, ('rmse', 'bias')):
    for d, c, mk, dx in ((0., B, 'o', -.07), (.01, O, 's', .07)):
        y, lo, hi = np.array([A['levels'][f'{d}|{l}.0'][q] for l in range(1, 6)]).T
        x.errorbar(np.arange(1, 6) + dx, y, yerr=[y - lo, hi - y], fmt=mk, ls='none', ms=3.7, mfc='white', mec=c, ecolor=c, elinewidth=.8, capsize=2, label=r'$\delta=0$' if d == 0 else r'$\delta=+1\%$')
ax[0].set(ylim=(0, .62), yticks=[0, .2, .4, .6], ylabel='RMSE (mg/dL)'); ax[0].legend(loc='upper center', ncol=2, frameon=False, fontsize=7.4); ax[0].text(.012, .86, '(a)', transform=ax[0].transAxes)
ax[1].axhline(0, color='#777', lw=.6); ax[1].set(ylim=(-.58, .36), yticks=[-.4, -.2, 0, .2], xticks=range(1, 6), xlabel='Assigned concentration (mg/dL)', ylabel='Bias (mg/dL)'); ax[1].text(.012, .06, '(b)', transform=ax[1].transAxes); save(f, 'fig_levels')
f, a = plt.subplots(figsize=(3.45, 1.95)); f.subplots_adjust(left=.135, right=.975, bottom=.2, top=.97); P = np.array(J['extensions']['patch_curve']); d = np.linspace(-.03, .03, 121)
a.plot(100*d, th(d, 8), color=O, ls=(0, (4, 2)), lw=1.1, label='No correction'); a.plot(100*P[:, 0], P[:, 1], 's', ms=3, mfc='white', mec=O, mew=.8)
for q, c, ls in ((8, B, '-'), (32, V, (0, (5, 1.5, 1, 1.5)))): a.axhline(sy/m*np.sqrt(1/8 + 2/25 + 2/q), color=c, ls=ls, lw=1.1, label=f'Reference patch, $q={q}$')
a.plot(100*P[:, 0], P[:, 2], 'o', ms=3, mfc='white', mec=B, mew=.8)
a.set(xlabel=r'Persistent ratio mismatch, $100\,\delta$ (%)', ylabel='RMSE (mg/dL, model)', xlim=(-3.1, 3.1), ylim=(0, .95), yticks=[0, .2, .4, .6, .8]); a.legend(loc='upper center', frameon=False, fontsize=7.2, labelspacing=.25); save(f, 'fig_patch')
