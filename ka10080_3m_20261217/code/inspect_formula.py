"""수식 검수 — 캐시된 ka10080(_AL) 3분봉 위에서 성정님 원본 강세·약세 수식이 어느 봉에 찍히는지 원자료로 확인.

성정님 #115079: "완전 전부 재연구 다시하라고 전해. 수식부터 맞추고"
  → 백테스트 수치보다 먼저 **수식 100% 일치**를 눈으로 검수한다.
    ① 휴림로봇 090710 · 오늘 09:27 매수(강세 초입/동타) → 10:09 매도(약세 전환)
    ② 루닛 328130 · 오늘 09:03 / 09:06 신호

원본 수식(11-17 `[메인)윌리엄&RSI 동타 macd]` · `trading/w2_pullback.bull_series` 와 같은 정의)
  지표변수 Period=14 · SignalPeriod=9 · Williams_BuyVal=-80 · RSI_BuyVal=30 · Williams_SellVal=-20 · RSI_SellVal=70 · MACD(12,26,9)
  강세(bull) = 최근 트리거가 매수이고 약세조건 미성립
     매수트리거 = (W 매수) and (R 매수) and MACD선 >= 직전 and not 약세조건
     W 매수 = %R14 -80 상향돌파 / eavg(9) 상향교차 / 직전봉 상향돌파 / %R14 >= eavg(9)
     R 매수 = RSI 30 상향돌파 / eavg(9) 상향교차 / 직전봉 상향돌파 / RSI >= eavg(9)
     약세조건 = W 매도 and R 매도 (W 매도 = -20 하향돌파·eavg 하향교차·%R<eavg, R 매도 = 70 하향·eavg 하향·RSI<eavg)
     매도트리거 = 약세조건 or MACD선 < 직전

실행: python3 trading/research/ka10080_3m/inspect_formula.py 090710 20261217 0800 1035
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TRADING = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, TRADING)
CACHE = os.path.join(TRADING, "research", "ka10080_3m_cache")

import w2_pullback as W2  # noqa: E402


def load(code):
    with open(os.path.join(CACHE, "%s.json" % code), encoding="utf-8") as f:
        d = json.load(f)
    rows = [r for r, p in zip(d["rows"], d.get("provisional") or [False] * len(d["rows"])) if not p]
    return d, rows


def ema(vals, n):
    return W2._ema(vals, n)


def components(h, l, c):
    """eval_orig 구성요소를 봉 인덱스에 맞춰 돌려준다(마지막 봉 기준 정렬 · w2_pullback 과 같은 정의)."""
    n = len(c)
    if n < 40:
        return None
    deltas = [c[i] - c[i - 1] for i in range(1, n)]
    gains = [max(x, 0.0) for x in deltas]
    losses = [max(-x, 0.0) for x in deltas]
    ag = sum(gains[:14]) / 14.0
    al = sum(losses[:14]) / 14.0
    rsis = []
    for i in range(14, len(deltas)):
        ag = (ag * 13 + gains[i]) / 14.0
        al = (al * 13 + losses[i]) / 14.0
        rsis.append(100.0 if al == 0 else 100.0 - 100.0 / (1.0 + ag / al))
    wrs = []
    for i in range(13, n):
        hh = max(h[i - 13:i + 1])
        ll = min(l[i - 13:i + 1])
        wrs.append(-50.0 if hh == ll else -100.0 * (hh - c[i]) / (hh - ll))
    macd = [a - b for a, b in zip(ema(c, 12), ema(c, 26))]
    na = min(len(rsis), len(wrs), len(macd))
    off = n - na
    R = rsis[-na:]
    W = wrs[-na:]
    M = macd[-na:]
    WS = ema(W, 9)
    RS = ema(R, 9)
    out = {"wr": [None] * n, "rsi": [None] * n, "macd": [None] * n, "sigw": [None] * n,
           "sigr": [None] * n, "w80up": [False] * n, "buy_trig": [False] * n,
           "sell_trig": [False] * n, "bear_cond": [False] * n}
    for i in range(na):
        k = off + i
        out["wr"][k], out["rsi"][k], out["macd"][k] = W[i], R[i], M[i]
        out["sigw"][k], out["sigr"][k] = WS[i], RS[i]
        if i >= 1 and W[i - 1] < -80.0 <= W[i]:
            out["w80up"][k] = True
    for i in range(2, na):
        k = off + i

        def xup_val(a, v, j):
            return a[j - 1] <= v and a[j] > v

        def xup_arr(a, b, j):
            return a[j - 1] <= b[j - 1] and a[j] > b[j]

        w_buy = (xup_val(W, -80.0, i) or xup_arr(W, WS, i) or xup_val(W, -80.0, i - 1)
                 or xup_arr(W, WS, i - 1) or (W[i] >= WS[i]))
        r_buy = (xup_val(R, 30.0, i) or xup_arr(R, RS, i) or xup_val(R, 30.0, i - 1)
                 or xup_arr(R, RS, i - 1) or (R[i] >= RS[i]))
        w_sell = xup_val([-x for x in W], -20.0, i) or (W[i - 1] >= WS[i - 1] and W[i] < WS[i]) or (W[i] < WS[i])
        r_sell = (R[i - 1] >= 70.0 and R[i] < 70.0) or (R[i - 1] >= RS[i - 1] and R[i] < RS[i]) or (R[i] < RS[i])
        cond = w_sell and r_sell
        out["bear_cond"][k] = bool(cond)
        out["buy_trig"][k] = bool((w_buy and r_buy) and (M[i] >= M[i - 1]) and (not cond))
        out["sell_trig"][k] = bool(cond or (M[i] < M[i - 1]))
    return out


def main(argv):
    code = argv[1] if len(argv) > 1 else "090710"
    day = argv[2] if len(argv) > 2 else "20261217"
    hm_from = argv[3] if len(argv) > 3 else "0800"
    hm_to = argv[4] if len(argv) > 4 else "1035"
    d, rows = load(code)
    print("■ %s %s · 캐시 %s · 확정봉 %d (%s ~ %s) · 진행봉 제외 %d" % (
        code, d.get("name", ""), d.get("fetched_at"), len(rows),
        rows[0][0] if rows else "-", rows[-1][0] if rows else "-",
        len(d["rows"]) - len(rows)))
    h = [r[2] for r in rows]
    l = [r[3] for r in rows]
    c = [r[4] for r in rows]
    tms = [r[0] for r in rows]
    bull = W2.bull_series(h, l, c)
    wr36 = W2.wr14_series(h, l, c, n=36)
    wr36s = W2.wr_sig_series(h, l, c, n=36)
    comp = components(h, l, c)
    n = len(rows)
    print("\n%-5s %8s %8s %8s %8s %8s %7s %7s %7s %7s %7s %6s %5s  %s" % (
        "시각", "시가", "고가", "저가", "종가", "거래량", "%R14", "rsi", "macd", "W36", "W36s", "동타", "Δ", "표시"))
    idxs = [i for i in range(n) if tms[i].startswith(day) and hm_from <= tms[i][8:12] <= hm_to]
    prev = None
    for i in idxs:
        b = bull[i]
        flag = ""
        if prev is not None and b != prev:
            flag += ("강세전환 " if b else "약세전환 ")
        if comp and comp["w80up"][i]:
            flag += "W80↑ "
        if comp and comp["buy_trig"][i]:
            flag += "매수트리거 "
        if comp and comp["sell_trig"][i]:
            flag += "매도트리거 "
        if i > 0:
            sig = W2.william_buy_up(wr36, i)
            if sig:
                flag += "W36-80↑ "
        print("%-5s %8.0f %8.0f %8.0f %8.0f %8.0f %7.1f %7.1f %7.1f %7.1f %7.1f %6s %5s  %s" % (
            tms[i][8:12], rows[i][1], rows[i][2], rows[i][3], rows[i][4], rows[i][5],
            (comp["wr"][i] if comp and comp["wr"][i] is not None else 0.0),
            (comp["rsi"][i] if comp and comp["rsi"][i] is not None else 0.0),
            (comp["macd"][i] if comp and comp["macd"][i] is not None else 0.0),
            (wr36[i] if wr36[i] is not None else 0.0), (wr36s[i] if wr36s[i] is not None else 0.0),
            str(b)[:5], ("↑" if (i > 0 and b and not bull[i - 1]) else ("↓" if (i > 0 and b is False and bull[i - 1]) else "")), flag))
        prev = b


if __name__ == "__main__":
    main(sys.argv)
