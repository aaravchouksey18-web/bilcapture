#!/usr/bin/env python3
"""
Bilcapture Complete Simulation Suite (Optical Monte Carlo, IEC 62471 Safety,
Power/Battery Budget, and PCB vs Breadboard Analysis + Vector PDF Figure).
Uses Python 3 standard library only for full reproducibility.
"""
import json
import math
import os
import random
import statistics

SEED = 42
M_BILI = 584.7  # g/mol
EPS_B = 6.0e4   # M^-1 cm^-1 @ 460 nm
EPS_G = 2.5e3   # M^-1 cm^-1 @ 520 nm
L_EFF = 0.02    # cm effective diffuse path length
R0_B = 0.62
R0_G = 0.70
SIGMA_SCALE = 20000.0
N_POLLS = 16
READ_NOISE = 6.0
AMB_MEAN = 5000.0
AMB_STD = 0.3 * 5000.0
N_TRIALS = 1000


def c_mgdl_to_M(c_mgdl: float) -> float:
    # 1 mg/dL = 0.01 g/L -> M = (c_mgdl * 0.01) / M_BILI
    return (c_mgdl * 0.01) / M_BILI


def ideal_reflectance(c_mgdl: float):
    c_M = c_mgdl_to_M(c_mgdl)
    rb = R0_B * (10.0 ** (-EPS_B * c_M * L_EFF))
    rg = R0_G * (10.0 ** (-EPS_G * c_M * L_EFF))
    return rb, rg


def simulate_scan(rng, c_mgdl: float, standoff_std=0.05, jitter_std=0.01,
                  amb_mean=AMB_MEAN, amb_std=AMB_STD, subtract_amb=True):
    rb, rg = ideal_reflectance(c_mgdl)
    s = max(0.2, rng.gauss(1.0, standoff_std)) if standoff_std > 0 else 1.0
    jb = max(0.2, rng.gauss(1.0, jitter_std)) if jitter_std > 0 else 1.0
    jg = max(0.2, rng.gauss(1.0, jitter_std)) if jitter_std > 0 else 1.0
    amb = max(0.0, rng.gauss(amb_mean, amb_std)) if amb_std > 0 else amb_mean

    def sample_channel(r_val, j_val):
        sig = SIGMA_SCALE * s * r_val * j_val
        # Shot noise (Poisson approx) + read noise, averaged over N_POLLS
        var_per_poll = max(0.0, sig + amb) + READ_NOISE ** 2
        noise = rng.gauss(0.0, math.sqrt(var_per_poll / N_POLLS))
        return min(65535.0, max(0.0, sig + amb + noise))

    b_raw = sample_channel(rb, jb)
    g_raw = sample_channel(rg, jg)
    if subtract_amb:
        a_meas = max(0.0, amb + rng.gauss(0.0, math.sqrt(max(0.0, amb) + READ_NOISE ** 2) / math.sqrt(N_POLLS)))
        b_net = max(1.0, b_raw - a_meas)
        g_net = max(1.0, g_raw - a_meas)
    else:
        b_net = max(1.0, b_raw)
        g_net = max(1.0, g_raw)
    return b_net / g_net


def linreg(xs, ys):
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    slope = sxy / sxx
    intercept = my - slope * mx
    ss_tot = sum((y - my) ** 2 for y in ys)
    ss_res = sum((y - (slope * x + intercept)) ** 2 for x, y in zip(xs, ys))
    r2 = 1.0 - (ss_res / ss_tot)
    return slope, intercept, r2


def run_optical_suite():
    rng = random.Random(SEED)
    results = {}

    # E1: Noise-free response
    cs = [1.0, 2.0, 3.0, 4.0, 5.0]
    ln_ratios = []
    for c in cs:
        rb, rg = ideal_reflectance(c)
        ln_ratios.append(math.log(rb / rg))
    slope_ideal, int_ideal, _ = linreg(cs, ln_ratios)
    results["E1_ideal_slope_per_mgdl"] = round(slope_ideal, 5)
    results["E1_ideal_intercept"] = round(int_ideal, 5)

    # E2: 5-level phantom calibration x 5 repeats with 5% standoff variation
    cal_x, cal_y = [], []
    for c in cs:
        for _ in range(5):
            rho = simulate_scan(rng, c, standoff_std=0.05, jitter_std=0.01)
            cal_x.append(c)
            cal_y.append(math.log(rho))
    slope_cal, int_cal, r2_cal = linreg(cal_x, cal_y)
    results["E2_cal_slope"] = round(slope_cal, 5)
    results["E2_cal_intercept"] = round(int_cal, 5)
    results["E2_cal_R2"] = round(r2_cal, 5)

    # E3: Repeatability CoV at fixed position (1, 3, 5 mg/dL)
    covs = {}
    for c in [1.0, 3.0, 5.0]:
        trial_covs = []
        for _ in range(N_TRIALS):
            scans = [simulate_scan(rng, c, standoff_std=0.0, jitter_std=0.01) for _ in range(5)]
            trial_covs.append(statistics.stdev(scans) / statistics.mean(scans) * 100.0)
        covs[f"{int(c)}_mgdL"] = round(statistics.mean(trial_covs), 3)
    results["E3_repeatability_CoV_pct"] = covs

    # E4: Jitter sensitivity (0.5%, 1%, 2%, 3%)
    jitter_res = {}
    for j in [0.005, 0.01, 0.02, 0.03]:
        ln_rhos = [math.log(simulate_scan(rng, 3.0, standoff_std=0.0, jitter_std=j)) for _ in range(N_TRIALS)]
        res_mgdl = statistics.stdev(ln_rhos) / abs(slope_cal)
        jitter_res[f"{j*100:.1f}%"] = round(res_mgdl, 3)
    results["E4_resolution_vs_jitter_mgdl"] = jitter_res

    # E5: Ambient subtraction ablation at 3 mg/dL
    rb3, rg3 = ideal_reflectance(3.0)
    ideal_rho3 = rb3 / rg3
    ablation = {}
    for sub in [False, True]:
        rhos = [simulate_scan(rng, 3.0, standoff_std=0.0, jitter_std=0.01, subtract_amb=sub) for _ in range(N_TRIALS)]
        bias_pct = (statistics.mean(rhos) - ideal_rho3) / ideal_rho3 * 100.0
        cov5 = []
        for _ in range(N_TRIALS):
            s5 = [simulate_scan(rng, 3.0, standoff_std=0.0, jitter_std=0.01, subtract_amb=sub) for _ in range(5)]
            cov5.append(statistics.stdev(s5) / statistics.mean(s5) * 100.0)
        ablation["with_sub" if sub else "without_sub"] = {
            "bias_pct": round(bias_pct, 3),
            "CoV_pct": round(statistics.mean(cov5), 3)
        }
    results["E5_ambient_ablation"] = ablation

    # E6: Averaging (1, 2, 4, 8 scans)
    avg_res = {}
    for k in [1, 2, 4, 8]:
        vals = []
        for _ in range(N_TRIALS):
            m = statistics.mean([math.log(simulate_scan(rng, 3.0, standoff_std=0.0, jitter_std=0.01)) for _ in range(k)])
            vals.append(m)
        avg_res[str(k)] = round(statistics.stdev(vals) / abs(slope_cal), 3)
    results["E6_resolution_vs_averaging_mgdl"] = avg_res

    # E7: Driver Comparison (SPICE-derived: Proposed Op-Amp+MOSFET <0.5% jitter vs Naive NPN+R ~15% battery-coupled variation)
    driver_cmp = {}
    for name, j_val in [("Proposed_OpAmp_MOSFET_0.5pct", 0.005), ("Naive_NPN_Res_15pct_bat_swing", 0.15)]:
        ln_rhos = [math.log(simulate_scan(rng, 3.0, standoff_std=0.0, jitter_std=j_val)) for _ in range(N_TRIALS)]
        driver_cmp[name] = {
            "resolution_mgdl": round(statistics.stdev(ln_rhos) / abs(slope_cal), 3),
            "CoV_pct": round(statistics.stdev([math.exp(x) for x in ln_rhos]) / statistics.mean([math.exp(x) for x in ln_rhos]) * 100.0, 2)
        }
    results["E7_driver_comparison"] = driver_cmp

    # E8: IEC 62471 Photobiological Safety Budget
    # I_e = 5 mW/sr at 20 mA, distance d = 20 mm = 0.02 m, t_pulse = 15 ms
    I_e = 5e-3  # W/sr
    d = 0.02    # m
    E_irrad = I_e / (d ** 2)  # 12.5 W/m^2
    t_pulse = 0.015  # s
    H_pulse = E_irrad * t_pulse  # 0.1875 J/m^2
    # IEC 62471 Exempt Group limit for blue-light small-source irradiance E_B (t > 100s) is 1.0 W/m^2 (or 100 J/m^2 for t <= 100s)
    # Wait: IEC 62471 Table 4.2 small source (alpha < 11 mrad): E_B * t <= 100 J/m^2 for t <= 100s
    # Also radiance limit L_B * t <= 10^6 J/(m^2 sr) for t <= 10^4s; for 1mm^2 LED die: L_e = 5e-3 / 1e-6 = 5000 W/(m^2 sr), L_B*t = 75 J/(m^2 sr)
    iec_small_source_limit_Jm2 = 100.0  # J/m^2 for t <= 100s
    safety_margin = iec_small_source_limit_Jm2 / H_pulse
    results["E8_IEC62471"] = {
        "E_irradiance_Wm2": round(E_irrad, 2),
        "H_pulse_Jm2": round(H_pulse, 4),
        "IEC_exempt_exposure_limit_Jm2": iec_small_source_limit_Jm2,
        "safety_margin_factor": round(safety_margin, 1)
    }

    # E9: Power & Battery Life Budget (500 mAh LiPo @ 3.7V)
    # Per scan:
    # - ESP32-C3 active (no WiFi during scan): 45 mA for 0.6 s = 27 mAs
    # - Blue + Green LEDs: 20.6 mA for 0.015 s * 2 = 0.618 mAs
    # - TCS34725 active: 0.235 mA for 0.5 s = 0.118 mAs
    # - SSD1306 OLED readout: 15 mA for 3.0 s = 45 mAs
    # - MCP6002 quiescent: 0.2 mA for 0.5 s = 0.1 mAs
    q_scan_mAs = 27.0 + 0.618 + 0.118 + 45.0 + 0.1  # 72.84 mAs = 0.0202 mAh
    q_scan_mAh = q_scan_mAs / 3600.0
    # Usable battery capacity down to 3.50V LDO dropout (~88% of 500 mAh = 440 mAh)
    usable_mAh = 440.0
    # Assume 14 days standby in deep sleep (~50 uA * 24h * 14d = 16.8 mAh)
    sleep_14d_mAh = 0.05 * 24.0 * 14.0
    scans_possible = (usable_mAh - sleep_14d_mAh) / q_scan_mAh
    results["E9_power_budget"] = {
        "energy_per_scan_mAs": round(q_scan_mAs, 2),
        "energy_per_scan_mAh": round(q_scan_mAh, 5),
        "usable_capacity_mAh": usable_mAh,
        "sleep_14d_mAh": round(sleep_14d_mAh, 2),
        "estimated_scans_per_charge": int(scans_possible)
    }

    # E10: PCB + Eyecup vs Breadboard (standoff/geometry jitter + stray ambient)
    # Breadboard: unfixed geometry (12% standoff var) + higher stray ambient (10000 +/- 4000)
    # Custom PCB + Eyecup: fixed geometry (2% standoff var) + baffled ambient (2000 +/- 600)
    pcb_cal_x, pcb_cal_y = [], []
    bb_cal_x, bb_cal_y = [], []
    for c in cs:
        for _ in range(5):
            pcb_cal_x.append(c)
            pcb_cal_y.append(math.log(simulate_scan(rng, c, standoff_std=0.02, jitter_std=0.005, amb_mean=2000, amb_std=600)))
            bb_cal_x.append(c)
            bb_cal_y.append(math.log(simulate_scan(rng, c, standoff_std=0.12, jitter_std=0.02, amb_mean=10000, amb_std=4000)))
    _, _, r2_pcb = linreg(pcb_cal_x, pcb_cal_y)
    _, _, r2_bb = linreg(bb_cal_x, bb_cal_y)
    results["E10_pcb_vs_breadboard"] = {
        "PCB_plus_eyecup_R2": round(r2_pcb, 5),
        "Breadboard_R2": round(r2_bb, 5)
    }

    return results


def generate_spice_pdf(dc_path, tran_path, out_pdf):
    """Generate a clean 2-panel vector PDF figure (fig4.pdf) from ngspice output."""
    # Parse DC sweep
    vbat_list, iprop_list, inaive_list = [], [], []
    with open(dc_path) as f:
        for line in f:
            p = line.split()
            if p:
                vbat_list.append(float(p[0]))
                iprop_list.append(float(p[1]) * 1000.0)
                inaive_list.append(float(p[3]) * 1000.0)

    # Parse Transient (downsample slightly for compact PDF)
    t_ms, ib_tr, ig_tr = [], [], []
    with open(tran_path) as f:
        for i, line in enumerate(f):
            p = line.split()
            if p and i % 2 == 0:
                t_ms.append(float(p[0]) * 1000.0)
                ib_tr.append(float(p[5]) * 1000.0)
                ig_tr.append(float(p[7]) * 1000.0)

    # Pure PDF 1.4 vector drawing (350 x 260 pt, single-column IEEE width)
    W, H = 360, 260
    cmds = []

    def add(s):
        cmds.append(s)

    def line(x1, y1, x2, y2, w=0.8, rgb=(0, 0, 0), dash=None):
        add(f"q {w} w {rgb[0]} {rgb[1]} {rgb[2]} RG")
        if dash:
            add(f"[{dash}] 0 d")
        add(f"{x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S Q")

    def polyline(pts, w=1.4, rgb=(0, 0, 0), dash=None):
        add(f"q {w} w {rgb[0]} {rgb[1]} {rgb[2]} RG")
        if dash:
            add(f"[{dash}] 0 d")
        x0, y0 = pts[0]
        add(f"{x0:.2f} {y0:.2f} m")
        for x, y in pts[1:]:
            add(f"{x:.2f} {y:.2f} l")
        add("S Q")

    def text(x, y, s, size=8, bold=False, rgb=(0, 0, 0)):
        font = "/F2" if bold else "/F1"
        s_esc = s.replace("(", "\\(").replace(")", "\\)")
        add(f"q {rgb[0]} {rgb[1]} {rgb[2]} rg BT {font} {size} Tf {x:.2f} {y:.2f} Td ({s_esc}) Tj ET Q")

    # Panel (a) Top: Transient LED Pulses (t = 0..45 ms, I = 0..25 mA)
    ax, ay, aw, ah = 48, 155, 295, 82
    line(ax, ay, ax + aw, ay, 0.8)
    line(ax, ay, ax, ay + ah, 0.8)
    for tick_t in [0, 10, 20, 30, 40]:
        tx = ax + (tick_t / 45.0) * aw
        line(tx, ay, tx, ay - 3, 0.6)
        text(tx - 4, ay - 11, str(tick_t), 7)
    for tick_i in [0, 10, 20]:
        ty = ay + (tick_i / 25.0) * ah
        line(ax, ty, ax - 3, ty, 0.6)
        text(ax - 16, ty - 2.5, str(tick_i), 7)
    text(ax + 95, ay - 22, "Time (ms)", 8)
    text(8, ay + 25, "I_LED (mA)", 8)
    text(ax, ay + ah + 6, "(a) ngspice Transient: Sequential 15 ms Pulsed Drive", 8.5, bold=True)

    pts_b = [(ax + (t / 45.0) * aw, ay + (val / 25.0) * ah) for t, val in zip(t_ms, ib_tr)]
    pts_g = [(ax + (t / 45.0) * aw, ay + (val / 25.0) * ah) for t, val in zip(t_ms, ig_tr)]
    polyline(pts_b, 1.4, (0.10, 0.35, 0.85))
    polyline(pts_g, 1.4, (0.10, 0.65, 0.25))
    text(ax + 52, ay + 70, "Blue 460nm (20.6 mA)", 7, rgb=(0.10, 0.35, 0.85))
    text(ax + 175, ay + 70, "Green 520nm (20.6 mA)", 7, rgb=(0.10, 0.65, 0.25))

    # Panel (b) Bottom: DC Battery Sweep (3.3..4.2 V, I = 10..45 mA)
    bx, by, bw, bh = 48, 30, 295, 85
    line(bx, by, bx + bw, by, 0.8)
    line(bx, by, bx, by + bh, 0.8)
    for v_t in [3.3, 3.5, 3.7, 3.9, 4.1]:
        tx = bx + ((v_t - 3.3) / 0.9) * bw
        line(tx, by, tx, by - 3, 0.6)
        text(tx - 6, by - 11, f"{v_t:.1f}", 7)
    for i_t in [10, 20, 30, 40]:
        ty = by + ((i_t - 10.0) / 35.0) * bh
        line(bx, ty, bx - 3, ty, 0.6)
        text(bx - 16, ty - 2.5, str(i_t), 7)
    text(bx + 75, by - 22, "LiPo Battery Voltage V_BAT (V)", 8)
    text(8, by + 25, "I_LED (mA)", 8)
    text(bx, by + bh + 6, "(b) ngspice DC Sweep: Constant-Current vs. Naive NPN+R", 8.5, bold=True)

    pts_prop = [(bx + ((v - 3.3) / 0.9) * bw, by + ((val - 10.0) / 35.0) * bh) for v, val in zip(vbat_list, iprop_list)]
    pts_naive = [(bx + ((v - 3.3) / 0.9) * bw, by + ((val - 10.0) / 35.0) * bh) for v, val in zip(vbat_list, inaive_list)]
    polyline(pts_naive, 1.3, (0.80, 0.20, 0.20), dash="3 2")
    polyline(pts_prop, 1.5, (0.10, 0.35, 0.85))
    text(bx + 150, by + 65, "Naive NPN+R (11.7-40.4 mA)", 7, rgb=(0.80, 0.20, 0.20))
    text(bx + 150, by + 32, "Proposed Op-Amp+MOSFET (20.6 mA)", 7, rgb=(0.10, 0.35, 0.85))

    stream = "\n".join(cmds).encode("latin1")
    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        f"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {W} {H}] /Contents 4 0 R /Resources << /Font << /F1 5 0 R /F2 6 0 R >> >> >>\nendobj\n".encode("latin1"),
        f"4 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("latin1") + stream + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        b"6 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\nendobj\n",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = []
    for o in objs:
        offsets.append(len(pdf))
        pdf.extend(o)
    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(objs)+1}\n0000000000 65535 f \n".encode("latin1"))
    for off in offsets:
        pdf.extend(f"{off:010d} 00000 n \n".encode("latin1"))
    pdf.extend(f"trailer\n<< /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin1"))
    with open(out_pdf, "wb") as f:
        f.write(pdf)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))     # was a fixed folder on another computer
    res = run_optical_suite()
    with open(os.path.join(here, "simulation_results.json"), "w") as f:
        json.dump(res, f, indent=2)
    print(json.dumps(res, indent=2))
    generate_spice_pdf(os.path.join(here, "dc_vbat_sweep.txt"), os.path.join(here, "tran_pulses.txt"), os.path.join(here, "driver_figure.pdf"))
    print("Wrote simulation_results.json and driver_figure.pdf next to this script.")
