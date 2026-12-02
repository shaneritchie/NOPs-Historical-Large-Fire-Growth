"""Compare wind event definitions for NOPs large growth days.

Inputs
  data/station_day_wind.csv   one row per RAWS per LST day on fire dates (pulled from FEMS hourly
                              observations; LST day = 08Z-08Z): st, date, gust_max, gust_dir,
                              wind_max, rh_min, rh_1300, wind_1300, wdir_1300, temp_1300, hours
  data/raws_stations.csv      st, name, lat, lon, elev (FEMS climatology stationMetaData)

For each fire-day it builds several gust measures, flags an "event" when the measure is at or
above the PSA's 90th percentile across its fire-days (same rule as the current wind event),
and reports the large growth rate on event days vs other days and the AUC of the measure.
"""
import pathlib, json
import numpy as np, pandas as pd
from sklearn.metrics import roc_auc_score

ROOT = pathlib.Path(__file__).resolve().parents[1]
c = pd.read_csv(ROOT / "data" / "NOPs_Large_Fire_Growth_Days_2012_2026_SIG_Weather.csv")
sd = pd.read_csv(ROOT / "data" / "station_day_wind.csv")
stn = pd.read_csv(ROOT / "data" / "raws_stations.csv").set_index("st")
cfg = json.loads((ROOT / "dashboard_data.js").read_text().split("const CFG = ", 1)[1].split(";\n", 1)[0])
psa_of = {int(s): p for p, ss in cfg["ST"].items() for s in ss}
sd = sd[sd.st.map(psa_of).notna()].copy()
sd["psa"] = sd.st.map(psa_of)
c["date"] = pd.to_datetime(c.DateText, format="%m/%d/%Y").dt.strftime("%Y-%m-%d")

g = sd.groupby(["psa", "date"])
psa_day = pd.DataFrame({
    "g_mean": g.gust_max.mean(),
    "g_max": g.gust_max.max(),
    "g_p75": g.gust_max.quantile(0.75),
    "g_top3": g.gust_max.apply(lambda s: s.nlargest(3).mean()),
    "rh_min_mean": g.rh_min.mean(),
    "n_st": g.gust_max.count(),
}).reset_index()
c = c.merge(psa_day, left_on=["PSANationa", "date"], right_on=["psa", "date"], how="left")


def nearest(row, k=1):
    s = sd[(sd.psa == row.PSANationa) & (sd.date == row.date) & sd.gust_max.notna()]
    if s.empty or pd.isna(row.Lat):
        return np.nan, np.nan
    la, lo = stn.loc[s.st, "lat"].values, stn.loc[s.st, "lon"].values
    d = 69 * np.hypot(la - row.Lat, (lo - row.Long) * np.cos(np.radians(row.Lat)))
    o = np.argsort(d)[:k]
    return s.gust_max.values[o].mean(), d[o].mean()


near = c.apply(lambda r: nearest(r, 1), axis=1, result_type="expand")
c["g_near"], c["near_mi"] = near[0], near[1]
c["g_near3"] = c.apply(lambda r: nearest(r, 3)[0], axis=1)

y = "LargeGrowthDayFlag"
MEASURES = {"GSpd": "current: PSA-average peak gust", "g_mean": "PSA-average peak gust (re-pulled)",
            "g_p75": "75th percentile of station peak gusts", "g_top3": "average of the 3 windiest stations",
            "g_max": "windiest station", "g_near": "station nearest the fire", "g_near3": "3 stations nearest the fire"}


def evaluate(df, m, dry=False, offshore=False):
    rows = []
    for p, s in df.groupby("PSANationa"):
        s = s[s[m].notna()]
        if len(s) < 20:
            continue
        ev = s[m] >= s[m].quantile(0.9)
        if dry:
            ev &= s.rh_min_mean <= s.rh_min_mean.median()
        if offshore:
            ev &= (s.GDir >= 337.5) | (s.GDir < 135)
        auc = roc_auc_score(s[y], s[m]) if s[y].nunique() == 2 else np.nan
        rows.append(dict(psa=p, n=len(s), events=int(ev.sum()), rate_ev=s[ev][y].mean() * 100,
                         rate_oth=s[~ev][y].mean() * 100, auc=auc))
    r = pd.DataFrame(rows)
    r["lift"] = r.rate_ev - r.rate_oth
    return r


if __name__ == "__main__":
    pd.set_option("display.width", 200)
    print("coverage: fire-days with station data", c.g_mean.notna().sum(), "of", len(c),
          "| corr(GSpd, g_mean) =", round(c[["GSpd", "g_mean"]].corr().iloc[0, 1], 3),
          "| median nearest-station distance", round(c.near_mi.median(), 1), "mi")
    summary = []
    for m, lab in MEASURES.items():
        for dry in (False, True):
            r = evaluate(c, m, dry=dry)
            w = r.n  # weight PSAs by fire-days
            summary.append(dict(measure=m + (" + dry" if dry else ""), label=lab,
                                mean_auc=np.average(r.auc, weights=w), mean_lift=np.average(r.lift, weights=w),
                                psas_lift_ge10=int((r.lift >= 10).sum()), events=int(r.events.sum())))
    print(pd.DataFrame(summary).round(3).to_string(index=False))
    for m in ["GSpd", "g_p75", "g_top3", "g_max", "g_near"]:
        print("\n", m, MEASURES[m]); print(evaluate(c, m).round(1).to_string(index=False))
    c.to_pickle("/tmp/wind_test.pkl")
