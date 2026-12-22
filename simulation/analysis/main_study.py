#!/usr/bin/env python3
"""Main study: the project's own scan model (code/run_all_simulations.py) with published bilirubin absorptivities.

Same seeds, readings and error measures as the archived 200-calibration study; only EPS_B and EPS_G change.
Run: python3 main_study.py      (standard library only, about 15 s)"""
import csv, json, math, random, runpy, statistics as st
from pathlib import Path
H = Path(__file__).resolve().parent
g = runpy.run_path(str(H.parent/'code/run_all_simulations.py'), run_name='model'); scan, fit = g['simulate_scan'], g['linreg']
G = scan.__globals__; G['EPS_B'], G['EPS_G'] = 53869., 340.        # OMLC / PhotochemCAD, bilirubin in chloroform, 460 and 520 nm
LEV = (1., 2., 3., 4., 5.); DEL = [round(-.05 + .001*i, 3) for i in range(101)]
def q(v, p): v = sorted(v); i = (len(v)-1)*p; l = int(i); return v[l] + (v[min(l+1, len(v)-1)] - v[l])*(i-l)
Q = lambda v: [q(v, p) for p in (.5, .025, .975)]
seeds, level, curve = [], [], {(k, d): [] for k in (1, 8) for d in DEL}
for s in range(200):
    r = random.Random(s); x = [c for c in LEV for _ in range(5)]
    m, b, r2 = fit(x, [math.log(scan(r, c, standoff_std=.05, jitter_std=.01)) for c in x]); r = random.Random(100000 + s); E = {1: [], 8: []}
    for c in LEV:
        gr = [[math.log(scan(r, c, standoff_std=.05, jitter_std=.01)) for _ in range(8)] for _ in range(100)]
        for k in E: E[k].append([(st.fmean(y[:k]) - b)/m - c for y in gr])
        for d in (0., .01): e = [v + math.log1p(d)/m for v in E[8][-1]]; level.append(dict(seed=s, delta=d, C=c, bias=st.fmean(e), rmse=math.sqrt(st.fmean(v*v for v in e))))
    row = dict(seed=s, slope=m, intercept=b, r2=r2)
    for k in E:
        e = [v for l in E[k] for v in l]; B, M = st.fmean(e), st.fmean(v*v for v in e); row[f'bias{k}'], row[f'mse{k}'] = B, M
        for d in DEL: h = math.log1p(d)/m; curve[k, d].append(math.sqrt(M + 2*h*B + h*h))
    seeds.append(row)
for n, rows in (('main_seeds.csv', seeds), ('main_levels.csv', level)):
    with open(H/n, 'w', newline='') as f: w = csv.DictWriter(f, list(rows[0])); w.writeheader(); w.writerows(rows)
ref = q(curve[1, 0.], .5); win = [d for d in DEL if q(curve[8, d], .5) < ref]; lo, hi = [], []
for r in seeds:
    B = r['slope']*r['bias8']; D = math.sqrt(B*B + r['slope']**2*(r['mse1'] - r['mse8'])); lo.append(100*math.expm1(-B - D)); hi.append(100*math.expm1(-B + D))
rng = random.Random(42); rb, rg = g['ideal_reflectance'](3.); amb = {}
for sub in (False, True): amb[str(sub)] = 100*(st.fmean(scan(rng, 3., standoff_std=0., jitter_std=.01, subtract_amb=sub) for _ in range(20000))/(rb/rg) - 1)
out = dict(slope=Q([r['slope'] for r in seeds]), intercept=Q([r['intercept'] for r in seeds]), r2=Q([r['r2'] for r in seeds]), rmse1=Q(curve[1, 0.]), rmse8=Q(curve[8, 0.]),
  pooled_ratio=math.sqrt(st.fmean(r['mse8'] for r in seeds)/st.fmean(r['mse1'] for r in seeds)), transfer8={str(d): Q(curve[8, d]) for d in (-.05, -.01, 0., .01, .05)}, transfer1_5pct=Q(curve[1, .05]),
  window_median=[min(win), max(win)], single_calibration=dict(lower=Q(lo), upper=Q(hi)), ambient_bias_pct=amb,
  levels={f'{d}|{c}': dict(rmse=Q([l['rmse'] for l in level if l['C'] == c and l['delta'] == d]), bias=Q([l['bias'] for l in level if l['C'] == c and l['delta'] == d])) for d in (0., .01) for c in LEV},
  curve={str(k): [[d, *Q(curve[k, d])] for d in DEL] for k in (1, 8)})
(H/'main_study.json').write_text(json.dumps(out, indent=1) + '\n'); print(json.dumps({k: v for k, v in out.items() if k != 'curve'}, indent=1))
