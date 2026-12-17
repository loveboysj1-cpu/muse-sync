"""2차 탐색 — 휴림로봇형(장초 급락 반등) · 현대해상형(B선 위 눌림 재전환) 신규 후보 설계·검증.

성정님 #115228: "싹다 다시 돌리고 우위값 전략있는지 다시보고 / 휴림로봇,현대해상 전략 다시 만들어와"

1차 탐색(sweep.py, 550조합) 결론
  · 유일하게 강한 우위 = **핑크돌파(B선) 계열**(PF 1.9 · OOS 1.84 · 133건)
  · 원본 강세전환+%R36 단독 = PF 1.0 안팎(창·필터 없으면 0.6)
  · 휴림로봇형 가설1(깊은 과매도 탈출 deep-turn) PF 0.52~0.63 · 현대해상형 가설1(재전환 re-turn) PF 0.29~0.39 → **둘 다 기각**

2차: 위 기각 사유를 반영해 두 형태를 다시 설계한다.
  휴림로봇형 = 장초 급락(전일 종가 대비 -2%↓) + 상단윌리엄 매수 + 강세전환 + 과매도(%R36 ≤ -40) + 장초 창
  현대해상형 = **B선 위** + 짧은 약세(1~3봉) 후 재강세전환(추세 지속 눌림) / 핑크돌파 뒤 첫 눌림 재전환
  ※ 휴림로봇·현대해상 1종목 표본은 통계가 아니다 — 전 유니버스(28종목·23거래일)로 검증하고, 두 종목은 사례로만 보여준다.

실행: python3 trading/research/ka10080_3m/sweep2.py
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "research_scripts"))

import sweep as SW      # noqa: E402
import engine as E      # noqa: E402
import _studylib as SL  # noqa: E402

CFGS = []
# ── 휴림로봇형: 장초 급락 반등
for chg in (-1.0, -2.0, -3.0):
    for wr in (-30.0, -40.0, -50.0):
        for win in (None, (8 * 60, 9 * 60 + 45), (9 * 60, 10 * 60 + 30)):
            cfg = {"entry": "panic", "day_chg_max": chg, "wr_max": wr, "win": win, "yang": True,
                   "exit": "bear"}
            cfg["name"] = "panic(chg%.0f,wr%.0f)|%s|bear|yang|" % (
                chg, wr, "win%s" % (win[0] // 60,) if win else "-")
            CFGS.append(cfg)
for ex in ("wr20", "either"):
    cfg = {"entry": "panic", "day_chg_max": -2.0, "wr_max": -40.0, "win": None, "yang": True, "exit": ex}
    cfg["name"] = "panic(chg-2,wr-40)|-|%s|yang|" % ex
    CFGS.append(cfg)
# ── 현대해상형: B선 위 눌림 재전환
for bmax in (1, 2, 3):
    for wrb in (None, -10.0, -20.0):
        for ex in ("bear", "either"):
            cfg = {"entry": "blue-ret", "bear_max": bmax, "wr_below": wrb, "yang": True, "exit": ex}
            cfg["name"] = "blue-ret(b%d,wr%s)|-|%s|yang|" % (bmax, wrb, ex)
            CFGS.append(cfg)
for look in (10, 20, 40):
    for ex in ("bear", "either"):
        cfg = {"entry": "pink-pull", "look": look, "yang": True, "exit": ex}
        cfg["name"] = "pink-pull(look%d)|-|%s|yang|" % (look, ex)
        CFGS.append(cfg)
        cfg2 = {"entry": "pink-pull", "look": look, "exit": ex}
        cfg2["name"] = "pink-pull(look%d)|-|%s|-|" % (look, ex)
        CFGS.append(cfg2)
# ── 대조군: 핑크돌파 원형(1차 우위) + 당일 눌림 반등 없음
for win in ((9 * 60 + 5, 10 * 60 + 30), None):
    cfg = {"entry": "pink", "win": win, "yang": True, "vol": True, "exit": "bear"}
    cfg["name"] = "pink|%s|bear|yang+vol|" % ("win" if win else "-")
    CFGS.append(cfg)


def spot(res_by_name, preps, data, half, names=("090710", "001450")):
    """두 종목 사례 — 설정별 거래 내역."""
    out = {}
    for nm in names:
        stk = data[nm]
        out[nm] = {}
        for cfg in CFGS:
            tr = SW.run_cfg(stk, preps[nm], cfg)
            if tr:
                out[nm][cfg["name"]] = tr
    return out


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
        s["per_stock"] = {}
        by = {}
        for t in tr:
            by.setdefault(t["code"], []).append(t["ret"])
        s["per_stock"] = {c: {"n": len(v), "mean": round(sum(v) / len(v), 3),
                              "win": round(sum(1 for x in v if x > 0) / len(v) * 100, 1)}
                          for c, v in by.items()}
        res.append(s)
    res.sort(key=lambda r: -(r["worst_pf"] or 0))
    print("■ 2차 설계 %d개 · 기간 %s~%s (IS/OOS %s)" % (len(CFGS), days[0], days[-1], half))
    print("%-40s %5s %6s %6s %6s %6s %6s %6s" % ("조합", "n", "승률", "PF", "손익비", "기대%", "IS_PF", "OOS_PF"))
    for r in res:
        if (r["n"] or 0) < 20:
            continue
        print("%-40s %5d %6s %6s %6s %6s %6s %6s" % (
            r["name"][:40], r["n"], r["win_rate"], r["pf"], r["rr"], r["expectancy"], r["is_pf"], r["oos_pf"]))
    with open(os.path.join(HERE, "sweep2_results.json"), "w", encoding="utf-8") as f:
        json.dump({"days": days, "half": half, "results": res}, f, ensure_ascii=False, indent=1)
    # 두 종목 사례
    sp = spot(res, preps, data, half)
    with open(os.path.join(HERE, "sweep2_spotlights.json"), "w", encoding="utf-8") as f:
        json.dump(sp, f, ensure_ascii=False, indent=1)
    for nm, cfgmap in sp.items():
        print("\n── %s 사례(설정별 거래)" % nm)
        for name, tr in list(cfgmap.items())[:6]:
            tot = sum(t["ret"] for t in tr)
            print("  %-40s %2d건 합계 %+6.2f%% · %s" % (
                name[:40], len(tr), tot, " · ".join("%s %+.2f%%" % (t["entry_tm"][8:12], t["ret"]) for t in tr[:4])))
    return res


if __name__ == "__main__":
    main()
