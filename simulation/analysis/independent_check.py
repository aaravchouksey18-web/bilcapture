#!/usr/bin/env python3
"""Independent check of the Bilcapture optical model, and test of the break-even rule.

Written from the equations and Table I of the paper, not from sim/run_all_simulations.py:
vectorised NumPy, PCG64 generator, separate seeds. Synthetic data only.

Model   S = 20000 s R(C) j ; channel = N(S+a, (S+a+36)/16) ; ambient estimate = N(a, (a+36)/16)
Theory  MSE_k(d) = sc^2 (1/k + 2/n) + (ln(1+d)/m)^2 ,  sc = sy/|m|
        break-even against one reading at d = 0:  |ln(1+d*)| = sy sqrt(1 - 1/k)
Run     uv run --no-project --with numpy python independent_check.py
"""
import json, math, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np

OUT = Path(__file__).resolve().parent
M, L, R0B, R0G, EB, EG = 584.7, 0.02, 0.62, 0.70, 53869., 340.   # absorptivities: OMLC / PhotochemCAD, chloroform
SCALE, AMB, AMB_SD, RN, POLLS = 2e4, 5e3, 1.5e3, 6.0, 16
LEV = np.arange(1., 6.)
KS = (1, 2, 4, 8, 16, 32)
Q = (.025, .5, .975)

OLD = (6.0e4, 2.5e3)      # unsourced values used in earlier drafts

def eps(slope): return OLD if slope == 'old' else (slope * EB, slope * EG)

def refl(C, slope=1.):
    c = .01 * C / M; eb, eg = eps(slope)
    return R0B * 10 ** (-eb * c * L), R0G * 10 ** (-eg * c * L)

def m0(slope=1.):
    eb, eg = eps(slope); return -(eb - eg) * L * .01 / M * math.log(10)

def logratio(g, C, jitter=.01, common=.05, slope=1., dist='normal', dB=0., dG=0., ns=1.):
    """dB, dG: ambient change (counts) between the ambient read and each exposure."""
    rb, rg = refl(C, slope); sh = C.shape
    def unit():
        if dist == 'normal': return g.standard_normal(sh)
        if dist == 'uniform': return g.uniform(-math.sqrt(3), math.sqrt(3), sh)
        return g.standard_t(5, sh) / math.sqrt(5 / 3)          # unit variance, heavy tails
    s = np.maximum(.2, 1 + common * g.standard_normal(sh))
    jb, jg = (np.maximum(.2, 1 + jitter * unit()) for _ in 'bg')
    a = np.maximum(0, AMB + AMB_SD * g.standard_normal(sh))
    def read(r, j, d):
        mu = SCALE * s * r * j + np.maximum(0, a + d)
        return np.clip(mu + ns * np.sqrt((mu + RN ** 2) / POLLS) * g.standard_normal(sh), 0, 65535)
    b, gr = read(rb, jb, dB), read(rg, jg, dG)
    est = np.maximum(0, a + ns * np.sqrt((a + RN ** 2) / POLLS) * g.standard_normal(sh))
    return np.log(np.maximum(1, b - est) / np.maximum(1, gr - est))

def sigma_y(jitter=.01, slope=1., C=LEV):
    """First-order log-ratio SD, Eq. (4) plus source jitter; RMS over levels."""
    rb, rg = refl(C, slope); X, Y = SCALE * rb, SCALE * rg
    v = (X + AMB + 36) / 16 / X**2 + (Y + AMB + 36) / 16 / Y**2 + (AMB + 36) / 16 * (1/X - 1/Y)**2
    return float(np.sqrt(np.mean(v + 2 * jitter ** 2)))

def study(seed, fits, groups=100, per=5, kmax=32, session_sd=0., icc=0., chunk=50, **kw):
    """Per-fit bias and MSE for each k. session_sd: random log mismatch, one draw per group."""
    g = np.random.Generator(np.random.PCG64(seed)); ks = [k for k in KS if k <= kmax]
    out = {k: [[], []] for k in ks}; slopes, r2s, icpt = [], [], []
    for lo in range(0, fits, chunk):
        n = min(chunk, fits - lo)
        x = np.broadcast_to(np.repeat(LEV, per), (n, 5 * per))
        y = logratio(g, x, **kw)
        dx, dy = x - 3., y - y.mean(1, keepdims=True)
        m = (dx * dy).sum(1) / (dx ** 2).sum(1); b = y.mean(1) - 3. * m
        r2s.append(1 - ((dy - m[:, None] * dx) ** 2).sum(1) / (dy ** 2).sum(1)); slopes.append(m); icpt.append(b)
        C = np.broadcast_to(LEV[None, :, None, None], (n, 5, groups, kmax))
        yy = logratio(g, C, **kw)
        if session_sd: yy = yy + session_sd * g.standard_normal((n, 5, groups, 1))
        for k in ks:
            e = (yy[..., :k].mean(-1) - b[:, None, None]) / m[:, None, None] - C[..., 0]
            out[k][0].append(e.mean((1, 2))); out[k][1].append((e ** 2).mean((1, 2)))
    cat = np.concatenate
    return dict(m=cat(slopes), b=cat(icpt), r2=cat(r2s), bias={k: cat(v[0]) for k, v in out.items()}, mse={k: cat(v[1]) for k, v in out.items()})

def breakeven(r, k, how):
    """Largest |d| each side at which k readings with mismatch still match one reading without it."""
    f = (lambda v: math.sqrt(v.mean())) if how == 'pooled' else (lambda v: float(np.median(np.sqrt(v))))
    ref = f(r['mse'][1]); res = []
    for sgn in (-1, 1):
        lo, hi = 0., .5
        for _ in range(40):
            mid = (lo + hi) / 2; h = math.log1p(sgn * mid) / r['m']
            lo, hi = (mid, hi) if f(r['mse'][k] + 2 * h * r['bias'][k] + h * h) < ref else (lo, mid)
        res.append(sgn * lo)
    return res

def boot(r, k, how, seed=1, n=60):
    g = np.random.default_rng(seed); N = len(r['m']); v = []
    for _ in range(n):
        i = g.integers(0, N, N)
        v.append(breakeven(dict(m=r['m'][i], bias={k: r['bias'][k][i]}, mse={1: r['mse'][1][i], k: r['mse'][k][i]}), k, how))
    return np.std(v, 0).tolist()

CASES = {f'jitter {100*j:g}%': dict(jitter=j) for j in (.005, .01, .02, .03)}
CASES |= {'slope x0.5': dict(slope=.5), 'slope x2': dict(slope=2.), 'calibration 2 per level': dict(per=2), 'calibration 20 per level': dict(per=20),
          'uniform jitter': dict(dist='uniform'), 'heavy-tailed jitter (t5)': dict(dist='t'), 'slope from earlier assumed absorptivity': dict(slope='old')}

def extensions(_):
    """Three predictions fixed before simulating: single calibrations, correlated readings, reference patch."""
    s, a, o = sigma_y(), abs(m0()), {}; L = s * math.sqrt(7 / 8)
    o['single_calibration'] = []
    for per in (2, 5, 20, 80):                       # crossings -B +- sqrt(B^2 + L^2), B = m*bias ~ N(0, sy^2/n)
        n = 5 * per; r = study(5000 + per, 2000 if per < 80 else 1000, kmax=8, per=per); B = r['m'] * r['bias'][8]
        D = np.sqrt(B * B + r['m'] ** 2 * (r['mse'][1] - r['mse'][8])); up = 100 * np.expm1(-B + D); z = 1.959964 * s / math.sqrt(n)
        o['single_calibration'].append(dict(n=n, sim=[float(v) for v in np.quantile(up, (.025, .975))], theory=[100 * math.expm1(c * z + math.sqrt(z * z + L * L)) for c in (-1, 1)], sd_B=float(B.std()), sd_B_theory=s / math.sqrt(n)))
    g = np.random.Generator(np.random.PCG64(77)); o['correlated'] = []
    for frac in (0., .25, .5, .75):                  # part of the source variance shared by all readings of a group
        rr = frac * 2e-4 / s ** 2; tot = {}
        for k in (1, 2, 8, 32): tot[k] = []
        for _ in range(40):
            C = np.broadcast_to(LEV[:, None, None], (5, 1500, 32)); y = logratio(g, C, jitter=.01 * math.sqrt(1 - frac))
            sh = .01 * math.sqrt(frac); y = y + np.log1p(sh * g.standard_normal((5, 1500, 1))) - np.log1p(sh * g.standard_normal((5, 1500, 1)))
            y0 = np.log(refl(LEV)[0] / refl(LEV)[1])[:, None]
            for k in tot: tot[k].append(((y[..., :k].mean(-1) - y0) ** 2).mean())
        v = {k: float(np.mean(t)) for k, t in tot.items()}
        for k in (2, 8, 32): o['correlated'].append(dict(shared=frac, r=rr, k=k, sim=100 * math.sqrt(v[1] - v[k]), theory=100 * s * math.sqrt((1 - rr) * (1 - 1 / k))))
    o['patch'] = []; o['patch_curve'] = []
    N, n = 1500, 25; g = np.random.Generator(np.random.PCG64(79))
    for q in (2, 4, 8, 16, 32):                      # q patch readings at calibration and q in every later session
        x = np.broadcast_to(np.repeat(LEV, 5), (N, 25)); yc = logratio(g, x); C = np.broadcast_to(LEV[None, :, None, None], (N, 5, 40, 8)); y = logratio(g, C).mean(-1)
        pc = logratio(g, np.full((N, q), 3.)).mean(1); ps = logratio(g, np.full((N, 5, 40, q), 3.)).mean(-1)
        dx = x - 3.; m = (dx * yc).sum(1) / 50.; b = yc.mean(1) - 3 * m; M, bb = m[:, None, None], b[:, None, None]
        e0 = (y - bb) / M - C[..., 0]; e1 = (y - ps - bb + pc[:, None, None]) / M - C[..., 0]        # any mismatch cancels in e1
        target = (e1 ** 2).mean(); lim = []
        for sgn in (-1, 1):
            lo, hi = 0., .5
            for _ in range(40):
                mid = (lo + hi) / 2; lo, hi = (mid, hi) if ((e0 + math.log1p(sgn * mid) / M) ** 2).mean() < target else (lo, mid)
            lim.append(abs(math.log1p(sgn * lo)))
        o['patch'].append(dict(q=q, sim=50 * sum(lim), theory=100 * s * math.sqrt(2 / q), rmse=math.sqrt(target), rmse_theory=s / a * math.sqrt(1 / 8 + 2 / n + 2 / q)))
        if q == 8:
            for d in np.linspace(-.03, .03, 13): o['patch_curve'].append([float(d), math.sqrt(((e0 + math.log1p(d) / M) ** 2).mean()), math.sqrt(target)])
    return o

def job(a):
    name, i, kw = a; r = study(7000 + i, 400, **kw)
    s = sigma_y(kw.get('jitter', .01), kw.get('slope', 1.)); n = 5 * kw.get('per', 5); rows = []
    for k in KS[1:]:
        lo, hi = breakeven(r, k, 'pooled'); t = s * math.sqrt(1 - 1 / k)
        rows.append(dict(case=name, k=k, sim_lo=lo, sim_hi=hi, sim_log_half=(math.log1p(hi) - math.log1p(lo)) / 2, theory_log=t,
            rmse=math.sqrt(r['mse'][k].mean()), rmse_theory=s / abs(m0(kw.get('slope', 1.))) * math.sqrt(1 / k + 2 / n)))
    return rows

def base(_):
    r = study(424242, 2000, kmax=8); q = lambda v: [float(x) for x in np.quantile(v, Q)]
    o = dict(fits=2000, slope=q(r['m']), intercept=q(r['b']), r2=q(r['r2']), rmse1=q(np.sqrt(r['mse'][1])), rmse8=q(np.sqrt(r['mse'][8])))
    o['transfer_rmse8'] = {str(d): q(np.sqrt(r['mse'][8] + 2 * (h := math.log1p(d) / r['m']) * r['bias'][8] + h * h)) for d in (-.05, -.01, .01, .05)}
    for h in ('median', 'pooled'): o[f'breakeven8_{h}'] = breakeven(r, 8, h); o[f'breakeven8_{h}_se'] = boot(r, 8, h)
    o['count_noise_C3'] = math.sqrt(max(0., sigma_y(C=np.array([3.]))**2 - 2e-4)); o['net_counts_C3'] = [SCALE * float(v) for v in refl(3.)]
    o['pooled_rmse1'], o['pooled_rmse8'] = (math.sqrt(r['mse'][k].mean()) for k in (1, 8))
    return o

def extra(_):
    s = sigma_y(); t = s * math.sqrt(7 / 8); o = {}
    r0 = study(91, 800, kmax=8); r = study(92, 800, kmax=8, session_sd=t)
    o['session'] = dict(sd_log=t, rmse1_no_mismatch=math.sqrt(r0['mse'][1].mean()), rmse8_with_session=math.sqrt(r['mse'][8].mean()))
    g = np.random.Generator(np.random.PCG64(93)); C = np.full(400000, 3.); rb, rg = refl(3.); X, Y = SCALE * rb, SCALE * rg
    ref = logratio(g, C).mean(); o['ambient_drift'] = []
    for name, dB, dG in (('blue only', 100., 0.), ('steady drift', 100., 200.)):
        o['ambient_drift'].append(dict(case=name, dB=dB, dG=dG, sim=float(logratio(g, C, dB=dB, dG=dG).mean() - ref), theory=dB / X - dG / Y))
    y = logratio(g, C); o['sigma_y_C3'] = dict(sim=float(y.std()), theory=sigma_y(C=np.array([3.])))
    o['sigma_y_rms_levels'] = s; o['m0'] = m0(); o['m0_old'] = m0('old'); o['breakeven8_theory'] = [math.expm1(-t), math.expm1(t)]
    return o

if __name__ == '__main__':
    t0 = time.time()
    with ThreadPoolExecutor(5) as ex:
        fb, fe, fx = ex.submit(base, 0), ex.submit(extra, 0), ex.submit(extensions, 0)
        sweep = [x for rows in ex.map(job, [(n, i, kw) for i, (n, kw) in enumerate(CASES.items())]) for x in rows]
        res = dict(baseline=fb.result(), extra=fe.result(), extensions=fx.result(), sweep=sweep, numpy=np.__version__, python=sys.version.split()[0])
    rel = [x['sim_log_half'] / x['theory_log'] - 1 for x in sweep]; rr = [x['rmse'] / x['rmse_theory'] - 1 for x in sweep]
    res['sweep_error'] = dict(n=len(rel), breakeven_max_abs=max(map(abs, rel)), breakeven_rms=float(np.sqrt(np.mean(np.square(rel)))), rmse_max_abs=max(map(abs, rr)))
    (OUT / 'independent_check.json').write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: res[k] for k in ('baseline', 'extra', 'extensions', 'sweep_error')}, indent=1))
    for x in sweep: print(f"{x['case']:26s} k={x['k']:2d} sim[{100*x['sim_lo']:+.2f},{100*x['sim_hi']:+.2f}]% half={100*x['sim_log_half']:.3f} theory={100*x['theory_log']:.3f} rmse={x['rmse']:.3f}/{x['rmse_theory']:.3f}")
    print('seconds', round(time.time() - t0, 1))
