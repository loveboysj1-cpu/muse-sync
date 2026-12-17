"""3차 — 현대해상형(추세 지속 눌림) 후보 추가 검증 + 휴림로봇형 최종안 확정 후보 비교.

성정님 #115228. 2차에서
  · 휴림로봇형 = `panic(chg-2)+%R36+강세전환+양봉+09:00~10:30` → **PF 2.03 · OOS 1.94 · 74건** (1차 후보 중 최상)
  · 현대해상형(blue-ret·pink-pull)은 전부 PF 0.26~0.63 → 기각
3차는 현대해상형을 "당일 시가 위 + 당일 강세비율" 조건으로 다시 세우고, 휴림로봇형 최종안의 주변 민감도를 본다.

실행: python3 trading/research/ka10080_3m/sweep3.py
"""
from __future__ import annotations

import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "research_scripts"))

import sweep as SW       # noqa: E402
import engine as E       # noqa: E402
import _studylib as SL   # noqa: E402

CFGS = []
# 현대해상형: 당일 시가 위에서 짧은 약세 후 재강세전환(추세 지속 눌림)
for bmax in (1, 2, 3):
    for rm in (0.50, 0.60, 0.70):
        for ex in ("bear",):
            cfg = {"entry": "blue-ret", "bear_max": bmax, "yang": True, "exit": ex,
                   "above_dayopen": True, "ratio_min": rm, "win": (8 * 60, 11 * 60)}
            cfg["name"] = "H-return(b%d,r%.2f,dayopen+)|win8-11|bear|yang|" % (bmax, rm)
            CFGS.append(cfg)
# 현대해상형: 핑크돌파 + 당일 강세지속 + 시가 위
for rm in (0.50, 0.60):
    cfg = {"entry": "pink", "yang": True, "vol": True, "exit": "bear",
           "above_dayopen": True, "ratio_min": rm, "win": (9 * 60 + 5, 10 * 60 + 30)}
    cfg["name"] = "H-pink(r%.2f,dayopen+)|win|bear|yang+vol|" % rm
    CFGS.append(cfg)
# 휴림로봇형 최종안 민감도(창·등락·양봉·손절 유무)
for win in ((9 * 60, 10 * 60 + 30), (9 * 60, 10 * 60), (9 * 60, 11 * 60), (8 * 60, 10 * 60 + 30)):
    for chg in (-1.5, -2.0, -3.0):
        for yang in (True, False):
            cfg = {"entry": "panic", "day_chg_max": chg, "wr_max": -30.0, "win": win,
                   "yang": yang, "exit": "bear"}
            cfg["name"] = "P-final(chg%.1f)|%d-%d|bear|%s|" % (
                chg, win[0] // 60, win[1] // 60, "yang" if yang else "-")
            CFGS.append(cfg)
# 휴림로봇형 + 핑크(B선) 교집합
for chg in (-2.0,):
    for mode in ("below", "above", "any"):
        cfg = {"entry": "panic", "day_chg_max": chg, "wr_max": -30.0, "yang": True, "exit": "bear",
               "win": (9 * 60, 10 * 60 + 30)}
        if mode == "below":
            cfg["below_b"] = True
        elif mode == "above":
            cfg["above_b"] = True
        cfg["name"] = "P+pink(%s)|win9-10.5|bear|yang|" % mode
        CFGS.append(cfg)


def main():
    data = E.load_all()
    days = sorted({d for v in data.values() for d in v["days"]})
    half = days[len(days) // 2]
    preps = {code: SW.prep(stk) for code, stk in data.items()}
    res = []
    for cfg in CFGS:
        tr = []
        for code, stk in data.items():
            tr.extend(SW.run_cfg(stk, preps[code], cfg))
        if not tr:
            continue
        s = SW.evaluate(tr, half)
        s["name"] = cfg["name"]
        s["cfg"] = cfg
        by = defaultdict(list)
        for t in tr:
            by[t["day"]].append(t["ret"])
        s["per_spot"] = {c: {"n": len([t for t in tr if t["code"] == c]),
                             "mean": round(sum(t["ret"] for t in tr if t["code"] == c) / max(1, len([t for t in tr if t["code"] == c])), 3),
                             "detail": ["%s %s %+.2f%%" % (t["day"][4:], t["entry_tm"][8:12], t["ret"])
                                        for t in tr if t["code"] == c][:6]}
                          for c in ("090710", "001450")}
        s["win_days"] = sum(1 for v in by.values() if sum(v) > 0)
        s["days_n"] = len(by)
        res.append(s)
    res.sort(key=lambda r: -(r["worst_pf"] or 0))
    print("■ 3차 %d개 · %s~%s · IS/OOS %s" % (len(CFGS), days[0], days[-1], half))
    print("%-46s %5s %6s %6s %6s %6s %6s %s" % ("조합", "n", "승률", "PF", "손익비", "IS_PF", "OOS_PF", "플러스날"))
    for r in res:
        if (r["n"] or 0) < 20:
            continue
        print("%-46s %5d %6s %6s %6s %6s %6s %d/%d" % (
            r["name"][:46], r["n"], r["win_rate"], r["pf"], r["rr"], r["is_pf"], r["oos_pf"],
            r["win_days"], r["days_n"]))
    with open(os.path.join(HERE, "sweep3_results.json"), "w", encoding="utf-8") as f:
        json.dump({"days": days, "half": half, "results": res}, f, ensure_ascii=False, indent=1)
    top = [r for r in res if (r["n"] or 0) >= 20][:3]
    for r in top:
        print("\n── %s" % r["name"])
        for c, v in r["per_spot"].items():
            print("   %s: %d건 평균 %+.2f%% · %s" % (c, v["n"], v["mean"], " · ".join(v["detail"])))
    return res


if __name__ == "__main__":
    main()
