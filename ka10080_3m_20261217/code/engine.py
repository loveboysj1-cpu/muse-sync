"""ka10080(_AL) 3분봉 × 성정님 원본 강세·약세 수식 — 백테스트 엔진 (2026-12-17).

성정님 #115045·#115061·#115079:
  "왜 야후나 정규장봉을 쓰고 api로 안봐? / 강세 약세 수식 알려줬잖아 예전에 / 완전 전부 재연구 다시하라고 전해. 수식부터 맞추고"

원칙
  · 원천 = 키움 `ka10080 {code}_AL` 3분봉(NXT 08:00~08:50 + KRX 09:00~15:30 통합 · `fetch_cache.py` 캐시).
  · 수식 = **실전 모듈 그대로** import (`w2_pullback.bull_series` · `wr14_series(n=36)` · `william_buy_up` · `gate()`).
    백테스트가 실전과 다른 수식을 쓰면 의미가 없다 — 여기서 수식을 새로 쓰지 않는다.
  · 미래참조 0: 판정은 **마감된 3분봉까지**, 체결은 **다음 봉 시가**(신호 확정 직후 첫 체결 근사).
    진행 중 봉(`provisional`)은 확정봉으로 쓰지 않는다.
  · 비용 = 왕복 0.23%(수수료+세금+슬리피지 근사).

팔(arm)
  chart      : 3분 강세 전환(동타 초입) + 상단윌리엄 %R36 -80 상향돌파(0~2봉 전) → 다음 봉 시가 진입
  chart_cd15 : 위 + **재매수 15분 쿨다운**(실전 계좌 재매수 규칙) — 종목당 연속 진입 억제
  w2         : chart + 눌림(20봉 고점 -1%) + 양봉 + 거래량 20봉×1.5배 (실전 W2_36 필터, 시간창 없음)
  w2win      : w2 + 09:05~10:30 진입 창(실전 W2_36 과 동일 창)
  gate       : **실전 `w2_pullback.gate()` 그대로**(1봉 유예·괴리·당일고가·당일등락·첫봉 제외 포함)

청산(exit)
  bear       : 3분 약세 전환(강세→약세) 확정 → 다음 봉 시가
  stop_close : 약세전환 청산 없이 -2% 하드손절·15:15 마감만 (진입 품질만 측정)
  timed30/60 : 약세전환·손절 없이 30분/60분 뒤 시가 청산 (보유시간 기준선)

실행: python3 trading/research/ka10080_3m/engine.py
"""
from __future__ import annotations

import csv
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
TRADING = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, TRADING)
sys.path.insert(0, os.path.join(TRADING, "research_scripts"))
CACHE = os.path.join(TRADING, "research", "ka10080_3m_cache")

import w2_pullback as W2      # noqa: E402  실전 판정 모듈(순수)
import _studylib as SL        # noqa: E402  승률·PF·MDD 정의(야간 연구소와 동일)

COST = 0.23
STOP_PCT = -2.0
DAY_END_HM = 15 * 60 + 12
SIG_WINDOW = 2
MIN_BARS = 40
VOL_LOOKBACK = 20
VOL_MULT = 1.5
DIP_MIN_PCT = 1.0
W2_WIN = (9 * 60 + 5, 10 * 60 + 30)
COOLDOWN_MIN = 15
GATE_BARS = 900               # 실전 데몬이 한 번에 받는 3분봉 창
ENTRY_WIN = (8 * 60, 15 * 60)  # 신규 진입 가능 시각(08:00~15:00). 15:00 이후·NXT 애프터 봉은 신규 진입 금지


def _hm(tm):
    try:
        return int(str(tm)[8:10]) * 60 + int(str(tm)[10:12])
    except Exception:
        return -1


def load_all(only=None):
    out = {}
    if not os.path.isdir(CACHE):
        return out
    for fn in sorted(os.listdir(CACHE)):
        if not fn.endswith(".json") or fn.startswith("_") or "_" in fn[:-5]:
            continue
        code = fn[:-5]
        if only and code not in only:
            continue
        try:
            with open(os.path.join(CACHE, fn), encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            continue
        prov = d.get("provisional") or [False] * len(d.get("rows") or [])
        rows = [r for r, p in zip(d.get("rows") or [], prov) if not p]
        if len(rows) < MIN_BARS + 10:
            continue
        out[code] = {"name": d.get("name", ""), "code": code, "rows": rows,
                     "fetched_at": d.get("fetched_at", ""),
                     "days": sorted({r[0][:8] for r in rows})}
    return out


def series_of(rows):
    return ([r[2] for r in rows], [r[3] for r in rows], [r[4] for r in rows],
            [r[1] for r in rows], [r[5] for r in rows], [r[0] for r in rows])


def signals(stk):
    rows = stk["rows"]
    h, l, c, o, v, tms = series_of(rows)
    n = len(c)
    bull = W2.bull_series(h, l, c)
    wr = W2.wr14_series(h, l, c, n=36)
    out = {"bull": bull, "wr36": wr, "turn_up": [False] * n, "turn_dn": [False] * n,
           "w_ok": [False] * n, "dip_ok": [False] * n, "yang": [False] * n,
           "volr": [None] * n, "sig_ago": [None] * n}
    for i in range(1, n):
        if bull[i] is True and bull[i - 1] is False:
            out["turn_up"][i] = True
        if bull[i] is False and bull[i - 1] is True:
            out["turn_dn"][i] = True
    for i in range(MIN_BARS, n):
        for k in range(max(0, i - SIG_WINDOW), i + 1):
            if W2.william_buy_up(wr, k):
                out["w_ok"][i] = True
                out["sig_ago"][i] = i - k
        hi20 = max(h[max(0, i - VOL_LOOKBACK + 1):i + 1])
        lo6 = min(l[max(0, i - 5):i + 1])
        out["dip_ok"][i] = bool(hi20 > 0 and (lo6 / hi20 - 1.0) * 100.0 <= -DIP_MIN_PCT)
        out["yang"][i] = bool(o[i] > 0 and c[i] > o[i])
        vs = v[max(0, i - VOL_LOOKBACK):i]
        vma = sum(vs) / len(vs) if vs else 0.0
        out["volr"][i] = (v[i] / vma) if vma > 0 else None
    return out


def _pack(stk, S, pos, exit_px, exit_i, reason, tms, o, c):
    ret = (exit_px / pos["entry_px"] - 1.0) * 100.0 - COST
    return {"code": stk.get("code", ""), "name": stk["name"], "day": pos["day"],
            "entry_tm": tms[pos["entry_i"]], "exit_tm": tms[exit_i],
            "entry_px": round(pos["entry_px"], 1), "exit_px": round(exit_px, 1),
            "ret": round(ret, 3), "reason": reason,
            "hold_bars": exit_i - pos["entry_i"], "hold_min": 3 * (exit_i - pos["entry_i"]),
            "sig_ago": pos.get("sig_ago"), "wr36": round(pos.get("wr") or 0.0, 1),
            "volr": round(pos.get("volr") or 0.0, 2),
            "sig_hm": _hm(tms[pos["sig_i"]]), "entry_hm": _hm(tms[pos["entry_i"]]),
            "body": round(pos.get("body") or 0.0, 1)}


def as_desc(rows_slice):
    """캐시 행([tm,o,h,l,c,v]) → `w2_pullback` 이 받는 키움 응답 dict(최신→과거)."""
    out = []
    for r in reversed(rows_slice):
        out.append({"cntr_tm": r[0], "open_pric": str(int(r[1])), "high_pric": str(int(r[2])),
                    "low_pric": str(int(r[3])), "cur_prc": str(int(r[4])), "trde_qty": str(int(r[5]))})
    return out


def run(stk, arm="chart", exit_mode="bear", stop=True, sig=None):
    rows = stk["rows"]
    h, l, c, o, v, tms = series_of(rows)
    n = len(c)
    S = sig if isinstance(sig, dict) else signals(stk)
    trades = []
    i = MIN_BARS
    pos = None
    last_exit_hm = -10 ** 6
    last_exit_day = ""
    while i < n - 1:
        if pos is None:
            ok = bool(S["turn_up"][i] and S["w_ok"][i])
            if ok and arm in ("w2", "w2win"):
                ok = bool(S["dip_ok"][i] and S["yang"][i] and (S["volr"][i] or 0.0) >= VOL_MULT)
            if ok and arm == "w2win":
                ok = W2_WIN[0] <= _hm(tms[i]) <= W2_WIN[1]
            if ok and arm == "chart_cd15":
                if last_exit_day == tms[i][:8] and _hm(tms[i]) - last_exit_hm < COOLDOWN_MIN:
                    ok = False
            if ok and not (ENTRY_WIN[0] <= _hm(tms[i]) <= ENTRY_WIN[1] and v[i] > 0):
                ok = False
            nxt = i + 1
            if ok and tms[nxt][:8] == tms[i][:8]:
                pos = {"sig_i": i, "entry_i": nxt, "entry_px": o[nxt], "day": tms[i][:8],
                       "sig_ago": S["sig_ago"][i], "wr": S["wr36"][i], "volr": S["volr"][i],
                       "body": ((c[i] - o[i]) / o[i] * 100.0) if o[i] > 0 else None,
                       "start_hm": _hm(tms[nxt])}
                i = nxt
                continue
            i += 1
            continue
        j = i + 1
        if j >= n:
            break
        exit_px, reason, exit_i = None, "", j
        wr20_dn = bool(i >= 0 and S["wr36"][j] is not None and S["wr36"][j - 1] is not None
                       and S["wr36"][j] < -20.0 <= S["wr36"][j - 1])
        if stop and l[j] <= pos["entry_px"] * (1.0 + STOP_PCT / 100.0):
            exit_px, reason = pos["entry_px"] * (1.0 + STOP_PCT / 100.0), "손절 -2%"
        elif exit_mode == "bear" and S["turn_dn"][j] and j + 1 < n and tms[j + 1][:8] == tms[j][:8]:
            exit_px, reason, exit_i = o[j + 1], "약세전환", j + 1
        elif exit_mode == "wr20" and wr20_dn and j + 1 < n and tms[j + 1][:8] == tms[j][:8]:
            exit_px, reason, exit_i = o[j + 1], "윌36 -20하향", j + 1
        elif exit_mode == "either" and j + 1 < n and tms[j + 1][:8] == tms[j][:8] and (wr20_dn or S["turn_dn"][j]):
            exit_px, reason, exit_i = o[j + 1], ("윌36 -20하향" if wr20_dn else "약세전환"), j + 1
        elif exit_mode in ("timed30", "timed60"):
            hold = 30 if exit_mode == "timed30" else 60
            if _hm(tms[j]) - pos["start_hm"] >= hold:
                exit_px, reason = o[j], "보유%d분" % hold
        if exit_px is None and (_hm(tms[j]) >= DAY_END_HM or tms[j][:8] != pos["day"]):
            exit_px, reason = c[j], "마감"
        if exit_px is None:
            i = j
            continue
        trades.append(_pack(stk, S, pos, exit_px, exit_i, reason, tms, o, c))
        last_exit_day, last_exit_hm = tms[exit_i][:8], _hm(tms[exit_i])
        pos = None
        i = exit_i + 1
    return trades


def run_gate(stk, exit_mode="bear", stop=True):
    """실전 `w2_pullback.gate()` 그대로 — 09:05~10:30 창, 1봉 유예·괴리·당일고가·등락 상한 포함."""
    rows = stk["rows"]
    h, l, c, o, v, tms = series_of(rows)
    n = len(c)
    S = signals(stk)
    by_day = defaultdict(list)
    for idx, t in enumerate(tms):
        by_day[t[:8]].append(idx)
    days = sorted(by_day)
    trades = []
    for di, day in enumerate(days):
        idxs = by_day[day]
        prev_close = c[idxs[0] - 1] if idxs[0] > 0 else None
        day_high = 0.0
        held = None
        k = 0
        for ii, i in enumerate(idxs):
            day_high = max(day_high, h[i])
            if i + 1 >= n or tms[i + 1][:8] != day:
                continue
            cut = tms[i + 1]
            chm = _hm(cut)
            if held is None and W2_WIN[0] <= chm <= W2_WIN[1]:
                prefix = rows[max(0, i + 1 - GATE_BARS):i + 1]
                bars_desc = as_desc(prefix)
                g = W2.gate(bars_desc, cut, px=0.0, require_yang=True, require_vol=True,
                            vol_mult=VOL_MULT, gap_max_pct=2.0, day_high=day_high,
                            prev_close=prev_close)
                if g.get("hit"):
                    j = i + 1
                    held = {"sig_i": i, "entry_i": j, "entry_px": o[j], "day": day,
                            "sig_ago": g.get("sig_bars_ago"), "wr": g.get("wr"),
                            "volr": g.get("vol_ratio"),
                            "body": ((c[i] - o[i]) / o[i] * 100.0) if o[i] > 0 else None,
                            "start_hm": _hm(tms[j])}
                    continue
            if held is None:
                continue
            j = i + 1
            if j >= n:
                break
            exit_px, reason, exit_i = None, "", j
            wr20_dn = bool(S["wr36"][j] is not None and S["wr36"][j - 1] is not None
                           and S["wr36"][j] < -20.0 <= S["wr36"][j - 1])
            if stop and l[j] <= held["entry_px"] * (1.0 + STOP_PCT / 100.0):
                exit_px, reason = held["entry_px"] * (1.0 + STOP_PCT / 100.0), "손절 -2%"
            elif exit_mode in ("bear", "either") and S["turn_dn"][j] and j + 1 < n and tms[j + 1][:8] == day:
                exit_px, reason, exit_i = o[j + 1], "약세전환", j + 1
            elif exit_mode in ("wr20", "either") and wr20_dn and j + 1 < n and tms[j + 1][:8] == day:
                exit_px, reason, exit_i = o[j + 1], "윌36 -20하향", j + 1
            if exit_px is None and (_hm(tms[j]) >= DAY_END_HM or tms[j][:8] != day):
                exit_px, reason = c[j], "마감"
            if exit_px is None:
                continue
            trades.append(_pack(stk, S, held, exit_px, exit_i, reason, tms, o, c))
            break
    return trades


def summarize(trades, tag=""):
    st = SL.stats([(t["entry_tm"], t["ret"]) for t in trades])
    holds = sorted(t["hold_min"] for t in trades)
    st.update({"tag": tag,
               "hold_avg": round(sum(holds) / len(holds), 1) if holds else None,
               "hold_med": holds[len(holds) // 2] if holds else None,
               "stop_n": sum(1 for t in trades if t["reason"].startswith("손절")),
               "bear_n": sum(1 for t in trades if t["reason"] == "약세전환"),
               "close_n": sum(1 for t in trades if t["reason"] in ("마감",) or t["reason"].startswith("보유")),
               "rr": (round((st.get("avg_win") or 0.0) / abs(st["avg_loss"]), 2)
                      if st.get("avg_loss") else None)})
    return st


ARMS = [("chart", "bear"), ("chart", "wr20"), ("chart", "either"), ("chart_cd15", "bear"),
        ("w2", "bear"), ("w2win", "bear"), ("chart", "stop_close"), ("w2win", "stop_close"),
        ("chart", "timed30"), ("chart", "timed60")]


def main(argv=None):
    data = load_all()
    if not data:
        print("✖ 캐시 없음 — fetch_cache.py 먼저")
        return 1
    days = sorted({d for v in data.values() for d in v["days"]})
    sigs = {code: signals(stk) for code, stk in data.items()}
    all_trades = {}
    out_rows = []
    for arm, ex in ARMS:
        tag = "%s/%s" % (arm, ex)
        tr = []
        for code, stk in data.items():
            tr.extend(run(stk, arm=arm, exit_mode=ex, sig=sigs[code]))
        all_trades[tag] = tr
        out_rows.append(summarize(tr, tag))
    # 실전 gate — 세 가지 청산
    for ex in ("bear", "wr20", "either"):
        tr = []
        for code, stk in data.items():
            tr.extend(run_gate(stk, exit_mode=ex))
        all_trades["gate/%s" % ex] = tr
        out_rows.append(summarize(tr, "gate/%s" % ex))

    print("■ 유니버스 %d종목 · 기간 %s ~ %s (%d거래일) · 원천 ka10080 _AL 3분봉(NXT 포함) · 비용 왕복 %.2f%%" % (
        len(data), days[0], days[-1], len(days), COST))
    print("%-18s %5s %7s %6s %8s %6s %6s %6s %6s %6s" % (
        "팔", "n", "승률", "PF", "기대%", "손익비", "MDD%", "손절", "약세청산", "보유중앙"))
    for s in out_rows:
        print("%-18s %5d %6s %6s %7s %5s %6s %6d %7d %6s" % (
            s["tag"], s["n"], s["win_rate"], s["pf"], s["expectancy"], s["rr"], s["mdd"],
            s["stop_n"], s["bear_n"], s["hold_med"]))
    with open(os.path.join(HERE, "trades_chart.csv"), "w", newline="", encoding="utf-8") as f:
        cols = ["code", "name", "day", "entry_tm", "exit_tm", "entry_px", "exit_px", "ret", "reason",
                "hold_bars", "hold_min", "sig_ago", "wr36", "volr", "sig_hm", "entry_hm", "body"]
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for t in sorted(all_trades["chart/bear"], key=lambda x: x["entry_tm"]):
            w.writerow({k: t.get(k) for k in cols})
    with open(os.path.join(HERE, "trades_gate.csv"), "w", newline="", encoding="utf-8") as f:
        cols = ["code", "name", "day", "entry_tm", "exit_tm", "entry_px", "exit_px", "ret", "reason",
                "hold_bars", "hold_min", "sig_ago", "wr36", "volr", "sig_hm", "entry_hm", "body"]
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for t in sorted(all_trades["gate/bear"], key=lambda x: x["entry_tm"]):
            w.writerow({k: t.get(k) for k in cols})
    # 일별·종목별 요약(주 팔)
    per_day = defaultdict(list)
    per_stock = defaultdict(list)
    for t in all_trades["chart/bear"]:
        per_day[t["day"]].append(t["ret"])
        per_stock[t["name"]].append(t["ret"])
    half = days[len(days) // 2] if days else ""
    is_ = [t["ret"] for t in all_trades["chart/bear"] if t["day"] < half]
    oos = [t["ret"] for t in all_trades["chart/bear"] if t["day"] >= half]
    doc = {"universe_n": len(data), "days": days, "cost": COST,
           "arms": out_rows,
           "chart_bear_is": SL.stats([("", v) for v in is_]),
           "chart_bear_oos": SL.stats([("", v) for v in oos]),
           "per_day": {d: {"n": len(v), "mean": round(sum(v) / len(v), 3),
                           "win": round(sum(1 for x in v if x > 0) / len(v) * 100, 1)}
                       for d, v in sorted(per_day.items())},
           "per_stock": {nm: {"n": len(v), "mean": round(sum(v) / len(v), 3),
                              "win": round(sum(1 for x in v if x > 0) / len(v) * 100, 1)}
                         for nm, v in sorted(per_stock.items(), key=lambda x: -len(x[1]))}}
    with open(os.path.join(HERE, "stats.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print("→ trades_chart.csv · trades_gate.csv · stats.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
