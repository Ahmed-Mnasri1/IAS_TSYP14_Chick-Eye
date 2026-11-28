"""E3 - Why temperature alone is not enough: the (T, RH) decision map.

newideas.md idea 4 (CV-adjusted THI). No simulation needed: this evaluates the decision rules
themselves over every (air temperature, relative humidity) pair a house can see.

  thermostat   the farm's rule: stage from air temperature only (config/safety.yaml fallback stages)
  SPG felt     the edge agent's felt-temperature error (edge/spg/climate.py StressIndex, T and RH)
  THI          Thom/NRC broiler THI category (cv-feasibility/scripts/behavioral_psychrometrics.py)
  ESI          THI fused with the camera's panting / huddling / at-walls indices (same script)

Outputs the share of the realistic indoor envelope where the thermostat under- or over-reacts
relative to the felt temperature, and how much camera evidence moves the ESI category.

    cv-feasibility/.venv/Scripts/python experiments/e3_psychrometric_map.py
"""
from __future__ import annotations

from common import COLORS, RESULTS, load_cfg, mpl, save_json  # noqa: I001  (sets sys.path)
from behavioral_psychrometrics import BehavioralPsychrometrics
from spg.climate import StressIndex

OUT = RESULTS / "e3_psychrometrics"


def stage_from_error(e: float, on: list[float]) -> int:
    return sum(1 for x in on if e > x)


def main() -> int:
    cfg = load_cfg()
    stress = StressIndex(cfg.agent["stress_index"], cfg.age_curve.reference_rh_pct)
    on = cfg.safety["fallback"]["thermostat"]["on_above_target_c"]
    psy = BehavioralPsychrometrics()
    result = {"label": "ANALYSIS (no simulation)", "experiment": "E3 (T, RH) decision map",
              "stress_index_method": stress.method, "reference_rh_pct": stress.ref_rh, "ages": {}}
    plt = mpl()
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.2))
    fig.subplots_adjust(wspace=0.5)
    for day in (21, 35):
        tgt = cfg.age_curve.at(day)
        ts = [tgt.target_c - 4 + 0.25 * i for i in range(int(16 / 0.25) + 1)]
        rhs = [25 + 1.0 * j for j in range(71)]
        under = over = agree = 0
        grid = []
        for rh in rhs:
            row = []
            for t in ts:
                s_th = stage_from_error(t - tgt.target_c, on)
                _, e = stress.error(t, rh, tgt.target_c)
                s_felt = stage_from_error(e, on)
                d = s_felt - s_th
                under += d > 0
                over += d < 0
                agree += d == 0
                row.append(d)
            grid.append(row)
        n = under + over + agree
        result["ages"][day] = {"target_c": tgt.target_c, "t_range_c": [ts[0], ts[-1]], "rh_range_pct": [rhs[0], rhs[-1]],
                               "pct_thermostat_under_ventilates": round(100 * under / n, 1),
                               "pct_thermostat_over_ventilates": round(100 * over / n, 1),
                               "pct_agree": round(100 * agree / n, 1),
                               "example": {
                                   "t_c": round(tgt.target_c + 2.5, 1),
                                   "rh_40": round(stress.error(tgt.target_c + 2.5, 40, tgt.target_c)[1], 2),
                                   "rh_85": round(stress.error(tgt.target_c + 2.5, 85, tgt.target_c)[1], 2)}}
        if day == 35:
            ax = axes[0]
            im = ax.imshow(grid, origin="lower", aspect="auto", cmap="RdBu_r", vmin=-3, vmax=3,
                           extent=[ts[0], ts[-1], rhs[0], rhs[-1]])
            ax.axvline(tgt.target_c, color="k", lw=0.8, ls=":")
            ax.set_xlabel("air temperature (C)")
            ax.set_ylabel("relative humidity (%)")
            ax.set_title(f"stages SPG felt - thermostat (day {day}, target {tgt.target_c:.1f} C)\n"
                         "red: thermostat under-ventilates, blue: over-ventilates", fontsize=8)
            fig.colorbar(im, ax=ax, fraction=0.046)

    # THI map with categories
    ts2 = [20 + 0.25 * i for i in range(73)]
    rhs2 = [20 + j for j in range(76)]
    thi = [[psy.calculate_thi(t, rh) for t in ts2] for rh in rhs2]
    ax = axes[1]
    cs = ax.contourf(ts2, rhs2, thi, levels=[60, 70, 75, 80, 85, 95], colors=["#DCFCE7", "#FEF9C3", "#FED7AA",
                                                                             "#FCA5A5", "#B91C1C"])
    ax.contour(ts2, rhs2, thi, levels=[70, 75, 80, 85], colors="k", linewidths=0.4)
    ax.axhline(75, color=COLORS["accent"], lw=1, ls="--")
    ax.text(21, 77, "no evaporative cooling above 75 % RH (Aviagen 2016)", fontsize=7, color=COLORS["accent"])
    ax.plot([30, 30], [40, 85], "o-", color="k", ms=4)
    ax.text(30.3, 40, f"30 C, 40 %: THI {psy.calculate_thi(30, 40):.0f}", fontsize=7)
    ax.text(30.3, 85, f"30 C, 85 %: THI {psy.calculate_thi(30, 85):.0f}", fontsize=7)
    ax.set_xlabel("air temperature (C)")
    ax.set_ylabel("relative humidity (%)")
    ax.set_title("THI (Thom/NRC): comfort <70, alert 75, danger 80, emergency 85", fontsize=8)
    fig.colorbar(cs, ax=ax, fraction=0.046)

    # ESI: how camera evidence moves the category at a fixed climate
    ax = axes[2]
    climates = [(28, 50), (30, 40), (30, 85)]
    esi_rows = {}
    for (t, rh), c in zip(climates, (COLORS["ok"], COLORS["spg"], COLORS["bad"])):
        p = [i / 20 for i in range(21)]
        esi = [psy.evaluate(t, rh, panting_score=x, huddling_index=0.0, at_walls_ratio=x).esi for x in p]
        ax.plot(p, esi, color=c, label=f"{t} C, {rh} % RH (THI {psy.calculate_thi(t, rh):.0f})")
        esi_rows[f"{t}C_{rh}pct"] = {"esi_no_behaviour": esi[0], "esi_full_panting": esi[-1],
                                     "category_no_behaviour": psy.evaluate(t, rh).category,
                                     "category_full_panting": psy.evaluate(t, rh, 1.0, 0.0, 1.0).category}
    for y, lab in ((0.25, "ALERT"), (0.5, "DANGER"), (0.75, "EMERGENCY")):
        ax.axhline(y, color="#999", lw=0.6, ls=":")
        ax.text(0.01, y + 0.01, lab, fontsize=7, color="#666")
    ax.set_xlabel("camera: panting share = at-walls share")
    ax.set_ylabel("Effective Stress Index")
    ax.set_ylim(0, 1)
    ax.legend(frameon=False, fontsize=7)
    ax.set_title("ESI = sensor THI + camera behaviour", fontsize=8)
    result["esi_examples"] = esi_rows
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / "e3_psychrometric_map.png")
    plt.close(fig)
    save_json(result, OUT / "e3_results.json")
    for d, v in result["ages"].items():
        print(d, v)
    print(esi_rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
