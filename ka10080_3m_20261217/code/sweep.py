"""전수 탐색 — ka10080(_AL) 3분봉에서 성정님 수식 조합(강세약세·상단윌리엄36·핑크B선·눌림) 중
우위값(PF·승률·손익비·OOS)이 남는 조합이 있는지 싹 훑는다.

성정님 #115228: "싹다 다시 돌리고 우위값 전략있는지 다시보고 / 휴림로봇,현대해상 전략 다시 만들어와"

원칙
  · 수식은 `w2_pullback`·`pc_fast_daemon.B선` 정의 그대로(수식 재작성 금지).
  · 미래참조 0: 판정 = 마감 3분봉까지 · 체결 = 다음 봉 시가 · 진행 중 봉 제외.
  · 비용 왕복 0.23% · -2% 하드손절 · 15:15 마감 · 같은 날 종목당 1포지션.
  · IS = 앞 절반 날짜 · OOS = 뒤 절반 날짜. 표본 n<25 는 순위에서 뺀다(과최적화 방지).

실행: python3 trading/research/ka10080_3m/sweep.py
"""
from __future__ import annotations

import itertools
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "research_scripts"))

import engine as E       # noqa: E402  (load_all·series_of·signals 재사용)
import _studylib as SL   # noqa: E402

W2 = E.W2
COST = E.COST
STOP_PCT = E.STOP_PCT
DAY_END_HM = E.DAY_END_HM


def bline_levels(stk):
    """일자별 B선(실전 정의) — {day: level}."""
    rows = stk["rows"]
    by = defaultdict(list)
    for r in rows:
        by[r[0][:8]].append(r)
    days = sorted(by)
    out = {}
    for k, d in enumerate(days):
        if k == 0:
            continue
        prow = by[days[k - 1]]
        hi = max(r[2] for r in prow)
        lo = min(r[3] for r in prow)
        trow = by[d]
        pick = next((r for r in trow if r[0][8:12] == "0800"), trow[0])
        out[d] = pick[1] + 0.5 * (hi - lo)
    return out


def prep(stk):
    rows = stk["rows"]
    h, l, c, o, v, tms = E.series_of(rows)
    S = E.signals(stk)
    n = len(c)
    B = bline_levels(stk)
    # 일자별: 당일 시가, 누적 강세 비율, 전일 종가
    day_first = {}
    day_last_close = {}
    for i in range(n):
        d = tms[i][:8]
        if d not in day_first:
            day_first[d] = o[i]
        day_last_close[d] = c[i]
    bull_ratio = {}
    for d in day_first:
        idxs = [i for i in range(n) if tms[i][:8] == d]
        vals = [S["bull"][i] for i in idxs if S["bull"][i] is not None]
        bull_ratio[d] = (sum(1 for x in vals if x is True) / len(vals)) if vals else 0.0
    # 3분봉 누적 거래량(전일 동시간 대비용) — 간단히 봉별 거래량 배수만 쓴다
    S.update({"B": B, "day_first": day_first, "bull_ratio": bull_ratio,
              "day_last_close": day_last_close, "n": n, "h": h, "l": l, "c": c, "o": o, "v": v, "tms": tms})
    return S


def _dip20(S, i, pct):
    h, l = S["h"], S["l"]
    hi = max(h[max(0, i - 19):i + 1])
    lo = min(l[max(0, i - 5):i + 1])
    return hi > 0 and (lo / hi - 1.0) * 100.0 <= -pct


def _wr_min(S, i, k=6):
    vals = [S["wr36"][j] for j in range(max(0, i - k + 1), i + 1) if S["wr36"][j] is not None]
    return min(vals) if vals else 0.0


def _prev_close(S, i):
    """전일 마지막 종가(당일 등락률 계산용)."""
    d = S["tms"][i][:8]
    days = sorted(S["day_last_close"])
    prev = [x for x in days if x < d]
    return S["day_last_close"].get(prev[-1]) if prev else None


def _bear_run(S, i):
    """직전 약세 지속 봉 수(강세전환 봉 i 기준)."""
    k = i - 1
    n = 0
    while k >= 0 and S["bull"][k] is False:
        n += 1
        k -= 1
    return n


def entry_ok(S, i, cfg):
    """진입 조건 판정(그 봉 확정 시점). cfg = dict."""
    tms = S["tms"]
    hm = E._hm(tms[i])
    win = cfg.get("win")
    if win and not (win[0] <= hm <= win[1]):
        return False
    if S["v"][i] <= 0:
        return False
    kind = cfg["entry"]
    turn = S["turn_up"][i]
    wok = S["w_ok"][i]
    d = tms[i][:8]
    B = S["B"].get(d)
    c, o, h = S["c"][i], S["o"][i], S["h"][i]
    above_b = bool(B and c > B)
    if kind == "turn+w36":
        if not (turn and wok):
            return False
    elif kind == "turn":
        if not turn:
            return False
    elif kind == "w36":
        if not wok:
            return False
    elif kind == "pink":
        if not (B and i > 0 and S["c"][i - 1] <= B < c):
            return False
    elif kind == "pink+turn":
        if not (B and i > 0 and S["c"][i - 1] <= B < c and S["bull"][i] is True):
            return False
    elif kind == "pink+w36":
        if not (B and i > 0 and S["c"][i - 1] <= B < c and wok):
            return False
    elif kind == "turn_aboveB":
        if not (turn and wok and above_b):
            return False
    elif kind == "re-turn":       # 짧은 약세(1~3봉) 뒤 재강세전환 — 현대해상형
        if not (turn and 1 <= _bear_run(S, i) <= int(cfg.get("bear_max", 3))):
            return False
        if S["bull_ratio"].get(d, 0.0) < float(cfg.get("ratio_min", 0.55)):
            return False
    elif kind == "deep-turn":     # 깊은 과매도 탈출 + 강세전환 — 휴림로봇형
        if not (turn and wok):
            return False
        if _wr_min(S, i, int(cfg.get("wr_k", 6))) > float(cfg.get("wr_deep", -90.0)):
            return False
    elif kind == "panic":         # 장초 급락 뒤 첫 강세전환 — 휴림로봇 12-17 형(재설계)
        if not (turn and wok):
            return False
        pc = _prev_close(S, i)
        if not pc:
            return False
        if (S["c"][i] / pc - 1.0) * 100.0 > float(cfg.get("day_chg_max", -2.0)):
            return False
        if S["wr36"][i] is None or float(S["wr36"][i]) > float(cfg.get("wr_max", -40.0)):
            return False
    elif kind == "blue-ret":      # B선 위 유지 + 짧은 약세(1~3봉) 후 재강세전환 — 현대해상 12-17 형(재설계)
        if not (turn and 1 <= _bear_run(S, i) <= int(cfg.get("bear_max", 3))):
            return False
        if not above_b:
            return False
        if cfg.get("wr_below") is not None:
            if S["wr36"][i] is None or float(S["wr36"][i]) > float(cfg["wr_below"]):
                return False
    elif kind == "pink-pull":     # 핑크돌파 뒤 첫 눌림 재강세전환(가격 > B선)
        if not (turn and above_b):
            return False
        k0 = max(0, i - int(cfg.get("look", 20)))
        seen = any(B and j > 0 and S["c"][j - 1] <= B < S["c"][j] for j in range(k0, i + 1))
        if not seen:
            return False
    else:
        return False
    if cfg.get("yang") and not S["yang"][i]:
        return False
    if cfg.get("vol") and (S["volr"][i] or 0.0) < float(cfg.get("vol_mult", 1.5)):
        return False
    if cfg.get("dip") and not _dip20(S, i, float(cfg.get("dip_pct", 1.0))):
        return False
    if cfg.get("above_b") and not above_b:
        return False
    if cfg.get("above_dayopen"):
        df = S["day_first"].get(d, 0.0)
        if not (df and c > df):
            return False
    if cfg.get("below_dayopen"):
        df = S["day_first"].get(d, 0.0)
        if not (df and c < df):
            return False
    if cfg.get("dip_from_open") is not None:
        df = S["day_first"].get(d, 0.0)
        if not (df and (c / df - 1.0) * 100.0 <= -float(cfg["dip_from_open"])):
            return False
    if cfg.get("ratio_min") is not None:
        if S["bull_ratio"].get(d, 0.0) < float(cfg["ratio_min"]):
            return False
    if cfg.get("below_b") and above_b:
        return False
    return True


def run_cfg(stk, S, cfg):
    tms, o, c, l, h = S["tms"], S["o"], S["c"], S["l"], S["h"]
    n = S["n"]
    trades = []
    i = 40
    pos = None
    while i < n - 1:
        if pos is None:
            if entry_ok(S, i, cfg) and tms[i + 1][:8] == tms[i][:8]:
                pos = {"i": i, "entry_i": i + 1, "px": o[i + 1], "day": tms[i][:8],
                       "start_hm": E._hm(tms[i + 1])}
                i = i + 1
                continue
            i += 1
            continue
        j = i + 1
        if j >= n:
            break
        exit_px, reason, exit_i = None, "", j
        wr = S["wr36"]
        wr20 = bool(wr[j] is not None and wr[j - 1] is not None and wr[j] < -20.0 <= wr[j - 1])
        if l[j] <= pos["px"] * (1.0 + STOP_PCT / 100.0):
            exit_px, reason = pos["px"] * (1.0 + STOP_PCT / 100.0), "손절"
        elif cfg.get("target") and h[j] >= pos["px"] * (1.0 + float(cfg["target"]) / 100.0):
            exit_px, reason = pos["px"] * (1.0 + float(cfg["target"]) / 100.0), "목표"
        else:
            ex = cfg.get("exit", "bear")
            hit = ((ex in ("bear", "either") and S["turn_dn"][j])
                   or (ex in ("wr20", "either") and wr20))
            if hit and j + 1 < n and tms[j + 1][:8] == tms[j][:8]:
                exit_px, reason, exit_i = o[j + 1], ("약세" if S["turn_dn"][j] else "윌20"), j + 1
            elif cfg.get("max_hold") and E._hm(tms[j]) - pos["start_hm"] >= int(cfg["max_hold"]):
                exit_px, reason = o[j], "시간"
        if exit_px is None and (E._hm(tms[j]) >= DAY_END_HM or tms[j][:8] != pos["day"]):
            exit_px, reason = c[j], "마감"
        if exit_px is None:
            i = j
            continue
        ret = (exit_px / pos["px"] - 1.0) * 100.0 - COST
        trades.append({"code": stk["code"], "name": stk["name"], "day": pos["day"],
                       "entry_tm": tms[pos["entry_i"]], "ret": round(ret, 3), "reason": reason,
                       "hold_min": 3 * (exit_i - pos["entry_i"]),
                       "entry_hm": E._hm(tms[pos["entry_i"]])})
        pos = None
        i = exit_i + 1
    return trades


def evaluate(tr, half):
    is_ = [t["ret"] for t in tr if t["day"] < half]
    oos = [t["ret"] for t in tr if t["day"] >= half]
    a = SL.stats([("", v) for v in is_])
    b = SL.stats([("", v) for v in oos])
    s = SL.stats([(t["entry_tm"], t["ret"]) for t in tr])
    holds = sorted(t["hold_min"] for t in tr)
    s.update({"hold_med": holds[len(holds) // 2] if holds else None,
              "is_n": a["n"], "is_pf": a["pf"], "oos_n": b["n"], "oos_pf": b["pf"],
              "is_wr": a["win_rate"], "oos_wr": b["win_rate"],
              "rr": round((s["avg_win"] or 0) / abs(s["avg_loss"]), 2) if s.get("avg_loss") else None,
              "worst_pf": min(a["pf"] or 0, b["pf"] or 0)})
    return s


GRID = []
# ── 진입 × 필터 × 청산 조합
for entry, win in itertools.product(
        ["turn+w36", "turn", "w36", "pink", "pink+turn", "pink+w36", "turn_aboveB"],
        [None, (9 * 60 + 5, 10 * 60 + 30), (8 * 60, 10 * 60), (13 * 60, 15 * 60)]):
    for flt in ({}, {"yang": True}, {"yang": True, "vol": True}, {"dip": True},
                {"dip": True, "yang": True}, {"dip": True, "yang": True, "vol": True}):
        for ex in ("bear", "wr20", "either"):
            cfg = {"entry": entry, "win": win, "exit": ex}
            cfg.update(flt)
            cfg["name"] = "%s|%s|%s|%s|%s" % (
                entry, "win" if win else "-", ex,
                "+".join(k for k in ("dip", "yang", "vol") if cfg.get(k)) or "-", "")
            GRID.append(cfg)
# ── 휴림로봇형(깊은 과매도 탈출) · 현대해상형(짧은 약세 후 재전환)
for wrd in (-85.0, -90.0, -95.0):
    for flt in ({}, {"yang": True}, {"dip": True, "yang": True}):
        for ex in ("bear", "either"):
            cfg = {"entry": "deep-turn", "wr_deep": wrd, "wr_k": 6, "exit": ex}
            cfg.update(flt)
            cfg["name"] = "deep-turn(%.0f)|-|%s|%s|" % (wrd, ex, "+".join(k for k in ("dip", "yang") if cfg.get(k)) or "-")
            GRID.append(cfg)
for bmax in (1, 2, 3):
    for rmin in (0.50, 0.60):
        for ex in ("bear", "either"):
            cfg = {"entry": "re-turn", "bear_max": bmax, "ratio_min": rmin, "exit": ex}
            cfg["name"] = "re-turn(b%d,r%.2f)|-|%s|-|" % (bmax, rmin, ex)
            GRID.append(cfg)
# ── 목표가·시간 청산 변형(주력 진입 2종)
for entry in ("turn+w36", "turn_aboveB"):
    for tgt in (1.0, 1.5, 2.0):
        for ex in ("bear", "either"):
            cfg = {"entry": entry, "exit": ex, "target": tgt, "yang": True}
            cfg["name"] = "%s|-|%s|yang|목표%.1f" % (entry, ex, tgt)
            GRID.append(cfg)
    for mh in (30, 60):
        cfg = {"entry": entry, "exit": "bear", "max_hold": mh, "yang": True}
        cfg["name"] = "%s|-|bear|yang|시간%d" % (entry, mh)
        GRID.append(cfg)


def main():
    data = E.load_all()
    if not data:
        print("✖ 캐시 없음")
        return 1
    days = sorted({d for v in data.values() for d in v["days"]})
    half = days[len(days) // 2]
    preps = {code: prep(stk) for code, stk in data.items()}
    res = []
    for cfg in GRID:
        tr = []
        for code, stk in data.items():
            tr.extend(run_cfg(stk, preps[code], cfg))
        if not tr:
            continue
        s = evaluate(tr, half)
        s["name"] = cfg["name"]
        s["cfg"] = {k: v for k, v in cfg.items() if k != "name"}
        res.append(s)
    with open(os.path.join(HERE, "sweep_results.json"), "w", encoding="utf-8") as f:
        json.dump({"days": days, "half": half, "universe": len(data), "grid_n": len(GRID),
                   "results": res}, f, ensure_ascii=False, indent=1)
    ok = [r for r in res if (r["n"] or 0) >= 25]
    ok.sort(key=lambda r: -(r["worst_pf"] or 0))
    print("■ 조합 %d개 · 표본 n>=25 통과 %d개 · 기간 %s~%s (IS/OOS 분할 %s)" % (
        len(GRID), len(ok), days[0], days[-1], half))
    print("%-46s %5s %6s %6s %6s %6s %6s %6s %6s" % (
        "조합", "n", "승률", "PF", "손익비", "기대%", "IS_PF", "OOS_PF", "보유중앙"))
    for r in ok[:25]:
        print("%-46s %5d %6s %6s %6s %6s %6s %6s %6s" % (
            r["name"][:46], r["n"], r["win_rate"], r["pf"], r["rr"], r["expectancy"],
            r["is_pf"], r["oos_pf"], r["hold_med"]))
    print("\n※ 전 조합은 sweep_results.json · 종목별(090710/001450)은 print_spotlights() 참조")
    return res, preps, data, half


if __name__ == "__main__":
    main()
