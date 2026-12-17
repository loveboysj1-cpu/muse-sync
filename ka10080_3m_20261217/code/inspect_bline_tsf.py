"""수식 검수 2 — 핑크돌파(파랑 B선) + 자주색 돌파매도(TSF) 가 `ka10080(_AL)` 봉에서 어디에 찍히는지.

성정님 #115178: "핑크돌파매수도 같은지 매도 자주색도 같은지 확인하고 나머지 AI들도 다 똑같이 맞추고 연구 시작하라고 해"

검수 대상(오늘 12-17): 루닛 328130 · 휴림로봇 090710 · 안랩 053800 · 현대해상 001450
  · 핑크돌파(파랑/보라 B선) = `당일 08:00(NXT) 첫 3분봉 시가 + 0.5 × (전일 고가 − 전일 저가)` 위로 가격이 넘어선 봉
    (실전 `pc_fast_daemon._wd_bline_*` 와 같은 정의 — 전일 고저는 **전일 3분봉**에서, 08:00 봉 없으면 당일 첫 봉 fallback)
    트리거 = 직전 확정 3분봉 종가 ≤ B < 현재가 **AND RSI(2) > 50**
  · 자주색 돌파매도(TSF) = 15분봉 `VL = 2*A1 - A2`(TSF50) · `VL1 = 2*A3 - A4`(TSF100) 하향 이탈(`tsf_exit.py` 그대로)

실행: python3 trading/research/ka10080_3m/inspect_bline_tsf.py 090710 328130 053800 001450
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TRADING = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, TRADING)
CACHE = os.path.join(TRADING, "research", "ka10080_3m_cache")

import tsf_exit as TSFE  # noqa: E402


def load(code, suffix=""):
    p = os.path.join(CACHE, "%s%s.json" % (code, suffix))
    with open(p, encoding="utf-8") as f:
        d = json.load(f)
    prov = d.get("provisional") or [False] * len(d.get("rows") or [])
    rows = [r for r, pv in zip(d["rows"], prov) if not pv]
    return d, rows


def rsi2_last(closes):
    """`pc_fast_daemon._rsi2_last` 와 같은 시드(Wilder) — 차트 RSI(2) 재현."""
    c = [float(x) for x in (closes or [])]
    n = len(c)
    if n < 2:
        return None
    gains = [max(0.0, c[i] - c[i - 1]) for i in range(1, n)]
    losses = [max(0.0, c[i - 1] - c[i]) for i in range(1, n)]
    if n > 2:
        ag = (gains[0] + gains[1]) / 2.0
        al = (losses[0] + losses[1]) / 2.0
        start = 2
    else:
        ag, al, start = gains[0], losses[0], 1
    for k in range(start, n - 1):
        ag = (ag + gains[k]) / 2.0
        al = (al + losses[k]) / 2.0
    return 100.0 if al == 0 else 100.0 - 100.0 / (1.0 + ag / al)


def bline(rows, day):
    """B선 = 08:00(NXT) 첫 3분봉 시가 + 0.5 × (전일 고가 − 전일 저가). 실전과 같은 정의."""
    days = sorted({r[0][:8] for r in rows})
    prev = [d for d in days if d < day]
    if not prev:
        return None
    pday = prev[-1]
    prow = [r for r in rows if r[0][:8] == pday]
    hi = max(r[2] for r in prow)
    lo = min(r[3] for r in prow)
    preg = [r for r in prow if "0900" <= r[0][8:12] <= "1530"]
    hi_r = max(r[2] for r in preg) if preg else hi
    lo_r = min(r[3] for r in preg) if preg else lo
    trow = [r for r in rows if r[0][:8] == day]
    if not trow:
        return None
    pick = next((r for r in trow if r[0][8:12] == "0800"), trow[0])
    src = "08:00 NXT 시가" if pick[0][8:12] == "0800" else "%s 시가(fallback)" % pick[0][8:12]
    lvl = pick[1] + 0.5 * (hi - lo)
    lvl_r = pick[1] + 0.5 * (hi_r - lo_r)
    return {"level": lvl, "level_reg": lvl_r, "open": pick[1], "src": src, "prev_day": pday,
            "prev_hi": hi, "prev_lo": lo, "prev_hi_reg": hi_r, "prev_lo_reg": lo_r}


def main(argv):
    codes = [a for a in argv[1:] if a.isdigit()] or ["090710", "328130", "053800", "001450"]
    for code in codes:
        d, rows = load(code)
        day = rows[-1][0][:8]
        B = bline(rows, day)
        print("\n" + "=" * 104)
        print("■ %s %s · %s · 캐시 %s · 확정 3분봉 %d" % (code, d.get("name", ""), day, d.get("fetched_at"), len(rows)))
        if not B:
            print("  B선 계산 불가(전일 봉 없음)")
            continue
        print("  B선 = %s 시가 %s + 0.5 × (전일 %s 고가 %s − 저가 %s) = **%s**  [%s]" % (
            day, format(int(B["open"]), ","), B["prev_day"], format(int(B["prev_hi"]), ","),
            format(int(B["prev_lo"]), ","), format(int(B["level"]), ","), B["src"]))
        print("  (참고) 전일 **정규장 09:00~15:30만** 고저 %s / %s 로 계산하면 B = %s" % (
            format(int(B["prev_hi_reg"]), ","), format(int(B["prev_lo_reg"]), ","),
            format(int(B["level_reg"]), ",")))
        trows = [r for r in rows if r[0][:8] == day]
        closes_all = [r[4] for r in rows]
        print("  %-5s %8s %8s %8s %8s %9s %7s %8s  %s" % ("시각", "시가", "고가", "저가", "종가", "거래량", "RSI2", "B대비%", "표시"))
        base_idx = len(closes_all) - len(trows)
        for k, r in enumerate(trows):
            hm = r[0][8:12]
            gap = (r[4] / B["level"] - 1.0) * 100.0
            r2 = rsi2_last(closes_all[:base_idx + k + 1])
            flag = []
            prev_c = trows[k - 1][4] if k > 0 else closes_all[base_idx - 1]
            if prev_c <= B["level"] < r[4]:
                flag.append("핑크돌파(종가)")
            if prev_c <= B["level"] < r[2]:
                flag.append("장중돌파(고가)")
            if k > 0 and trows[k - 1][4] > B["level"] >= r[4]:
                flag.append("B선이탈")
            print("  %-5s %8s %8s %8s %8s %9s %7s %8.2f  %s" % (
                hm, format(int(r[1]), ","), format(int(r[2]), ","), format(int(r[3]), ","),
                format(int(r[4]), ","), format(int(r[5]), ","), ("%.1f" % r2) if r2 is not None else "-",
                gap, " ".join(flag)))
        # ── TSF (15분봉) ──
        try:
            d15, rows15 = load(code, "_15m")
        except Exception:
            print("  (15분봉 캐시 없음 — TSF 판정 생략)")
            continue
        closes = [r[4] for r in rows15]
        vl, vl1 = TSFE.tsf_lines(closes)
        print("  ── 자주색 돌파매도(TSF 15분봉) — 오늘 봉 ──")
        print("  %-6s %8s %10s %10s %s" % ("시각", "종가", "TSF50", "TSF100", "표시"))
        for k, r in enumerate(rows15):
            if r[0][:8] != day:
                continue
            i = k
            if i < 1 or vl[i] is None or vl1[i] is None or vl[i - 1] is None or vl1[i - 1] is None:
                continue
            cd50 = TSFE.crossdown(closes[i - 1], vl[i - 1], closes[i], vl[i])
            cd100 = TSFE.crossdown(closes[i - 1], vl1[i - 1], closes[i], vl1[i])
            flag = ("TSF50 하향이탈 " if cd50 else "") + ("TSF100 하향이탈" if cd100 else "")
            if not flag and closes[i] >= vl[i] and closes[i] >= vl1[i]:
                flag = "선 위"
            print("  %-6s %8s %10.0f %10.0f %s" % (
                r[0][8:12], format(int(r[4]), ","), vl[i], vl1[i], flag))


if __name__ == "__main__":
    main(sys.argv)
