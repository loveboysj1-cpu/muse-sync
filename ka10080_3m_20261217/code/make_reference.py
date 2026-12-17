"""수식 기준값(reference) 생성 — 다른 AI(초코·뮤즈)가 계좌·API 키 없이 같은 수식을 맞출 수 있게 JSON·MD·CSV로 내보낸다.

성정님 #115178: "핑크돌파매수도 같은지 매도 자주색도 같은지 확인하고 나머지 AI들도 다 똑같이 맞추고 연구 시작하라고 해"

산출물 (OUT_DIR)
  · formula_reference_20261217.md / .json : 종목별 강세·약세 전환봉 · %R36 -80↑ · B선·핑크돌파 · TSF50/100 값·이탈봉
  · bars_3m_20261217.csv                  : 28종목 ka10080(_AL) 3분봉 전량(code,name,tm,open,high,low,close,vol)
  · bars_15m_sample_20261217.csv          : 검수 4종목 15분봉(TSF 재현용)
  · backtest_stats_20261217.json          : 엔진 팔(arm)별 성적
실행: python3 trading/research/ka10080_3m/make_reference.py
"""
from __future__ import annotations

import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TRADING = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, TRADING)
CACHE = os.path.join(TRADING, "research", "ka10080_3m_cache")
OUT = os.path.join(HERE, "share")
DAY = "20261217"
REF_CODES = ["090710", "328130", "053800", "001450"]

import w2_pullback as W2   # noqa: E402
import tsf_exit as TSFE    # noqa: E402


def load(code, suffix=""):
    with open(os.path.join(CACHE, "%s%s.json" % (code, suffix)), encoding="utf-8") as f:
        d = json.load(f)
    prov = d.get("provisional") or [False] * len(d.get("rows") or [])
    rows = [r for r, pv in zip(d["rows"], prov) if not pv]
    return d, rows


def rsi2(closes):
    c = [float(x) for x in closes]
    n = len(c)
    if n < 2:
        return None
    g = [max(0.0, c[i] - c[i - 1]) for i in range(1, n)]
    l = [max(0.0, c[i - 1] - c[i]) for i in range(1, n)]
    if n > 2:
        ag, al, start = (g[0] + g[1]) / 2.0, (l[0] + l[1]) / 2.0, 2
    else:
        ag, al, start = g[0], l[0], 1
    for k in range(start, n - 1):
        ag, al = (ag + g[k]) / 2.0, (al + l[k]) / 2.0
    return 100.0 if al == 0 else 100.0 - 100.0 / (1.0 + ag / al)


def bline(rows, day):
    days = sorted({r[0][:8] for r in rows})
    prev = [d for d in days if d < day]
    if not prev:
        return None
    pday = prev[-1]
    prow = [r for r in rows if r[0][:8] == pday]
    trow = [r for r in rows if r[0][:8] == day]
    if not trow or not prow:
        return None
    hi, lo = max(r[2] for r in prow), min(r[3] for r in prow)
    preg = [r for r in prow if "0900" <= r[0][8:12] <= "1530"]
    hi_r, lo_r = (max(r[2] for r in preg), min(r[3] for r in preg)) if preg else (hi, lo)
    pick = next((r for r in trow if r[0][8:12] == "0800"), trow[0])
    return {"open": pick[1], "open_src": "08:00 NXT" if pick[0][8:12] == "0800" else "%s fallback" % pick[0][8:12],
            "prev_day": pday, "prev_hi": hi, "prev_lo": lo, "prev_hi_reg": hi_r, "prev_lo_reg": lo_r,
            "level": pick[1] + 0.5 * (hi - lo), "level_reg": pick[1] + 0.5 * (hi_r - lo_r)}


def stock_ref(code):
    d, rows = load(code)
    day = DAY
    h = [r[2] for r in rows]
    l = [r[3] for r in rows]
    c = [r[4] for r in rows]
    tms = [r[0] for r in rows]
    bull = W2.bull_series(h, l, c)
    wr36 = W2.wr14_series(h, l, c, n=36)
    comp = {}
    try:
        sys.path.insert(0, HERE)
        import inspect_formula as IF
        comp = IF.components(h, l, c) or {}
    except Exception:
        comp = {}
    out = {"code": code, "name": d.get("name", ""), "day": day, "bars": len(rows),
           "first_tm": tms[0], "last_tm": tms[-1],
           "fetched_at": d.get("fetched_at"), "bline": bline(rows, day),
           "transitions": [], "william80up": [], "pink_cross": [], "tsf": []}
    trow = [r for r in rows if r[0][:8] == day]
    base = len(rows) - len(trow)
    Bv = (out["bline"] or {}).get("level") or 0.0
    above = False
    for k, r in enumerate(trow):
        i = base + k
        item = {"tm": r[0], "open": r[1], "high": r[2], "low": r[3], "close": r[4], "vol": r[5],
                "bull": bull[i], "wr36": round(wr36[i], 2) if wr36[i] is not None else None,
                "wr14": round(comp["wr"][i], 2) if comp.get("wr") and comp["wr"][i] is not None else None,
                "rsi14": round(comp["rsi"][i], 2) if comp.get("rsi") and comp["rsi"][i] is not None else None,
                "macd": round(comp["macd"][i], 2) if comp.get("macd") and comp["macd"][i] is not None else None,
                "rsi2": round(rsi2(c[:i + 1]) or 0.0, 1)}
        if i > 0 and bull[i] is not None and bull[i - 1] is not None and bull[i] != bull[i - 1]:
            item["kind"] = "강세전환" if bull[i] else "약세전환"
            out["transitions"].append(item)
        if i > 0 and W2.william_buy_up(wr36, i):
            out["william80up"].append({"tm": r[0], "wr36": round(wr36[i], 2),
                                       "prev_wr36": round(wr36[i - 1], 2), "close": r[4]})
        if Bv > 0:
            # 핑크돌파 = B선 아래(직전 봉 고가·종가 모두 아래) → 이 봉 고가가 B 상회한 **첫 봉**만 기록(연속 제외)
            if (not above) and r[2] > Bv:
                out["pink_cross"].append({"tm": r[0], "prev_close": rows[i - 1][4] if i > 0 else None,
                                          "close": r[4], "high": r[2], "b_line": round(Bv, 1),
                                          "close_above": bool(r[4] > Bv),
                                          "rsi2": round(rsi2(c[:i + 1]) or 0.0, 1)})
                above = True
            if r[4] < Bv:
                above = False
    try:
        d15, rows15 = load(code, "_15m")
        closes = [r[4] for r in rows15]
        vl, vl1 = TSFE.tsf_lines(closes)
        if closes:
            out["tsf_8080"] = None
            for k, r in enumerate(rows15):
                if r[0][:8] != day or k < 1:
                    continue
                v = {"tm": r[0], "close": r[4]}
                if vl[k] is None or vl1[k] is None or vl[k - 1] is None or vl1[k - 1] is None:
                    v.update({"vl": None, "vl1": None, "cd50": None, "cd100": None})
                else:
                    v.update({"vl": round(vl[k], 1), "vl1": round(vl1[k], 1),
                              "cd50": TSFE.crossdown(closes[k - 1], vl[k - 1], closes[k], vl[k]),
                              "cd100": TSFE.crossdown(closes[k - 1], vl1[k - 1], closes[k], vl1[k])})
                out["tsf"].append(v)
    except Exception as e:  # noqa: BLE001
        out["tsf_err"] = str(e)[:80]
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    refs = [stock_ref(c) for c in REF_CODES]
    with open(os.path.join(OUT, "formula_reference_%s.json" % DAY), "w", encoding="utf-8") as f:
        json.dump({"day": DAY, "source": "ka10080 _AL 3분봉(NXT 포함) · 15분봉(TSF)",
                   "formula": {
                       "bull_bear": "W2.bull_series (11-17 원본 [메인)윌리엄&RSI 동타 macd]) — Period14·SignalPeriod9·W매수-80/매도-20·RSI30/70·MACD(12,26,9)·eavg(9)·M>=M(1)/M<M(1)",
                       "upper_william": "wr14_series(n=36) — %R36 >= -80 and 직전 < -80 (상단 윌리엄 매수)",
                       "bline": "B = 당일 08:00(NXT) 첫 3분봉 시가 + 0.5*(전일 고가-전일 저가) · 전일 고저=전일 3분봉 · 없으면 당일 첫 봉 시가 · 트리거=직전 확정봉 종가<=B<현재가 AND RSI(2)>50",
                       "tsf": "15분봉 VL=2*A1-A2 (A1=TSF(C,50), A2=TSF(A1,50)) · VL1=2*A3-A4 (A3=TSF(C,100), A4=TSF(A3,100)) · CROSSDOWN(C,VL) or CROSSDOWN(C,VL1)"},
                   "stocks": refs}, f, ensure_ascii=False, indent=1)

    # MD 요약
    L = ["# 수식 기준값 — ka10080(_AL) 3분봉 · 2026-12-17 (피클1호 → 초코·뮤즈 공유)", "",
         "원천: 키움 `ka10080 {code}_AL` **NXT 08:00~08:50 + KRX 09:00~15:30 통합 3분봉**(야후 아님). 봉 라벨 = **봉 시작 시각**.",
         "수식은 실전 모듈 `trading/w2_pullback.py`·`trading/tsf_exit.py` 그대로 — 아래 값이 그 코드의 출력이다.", ""]
    for r in refs:
        L.append("## %s %s (%s)" % (r["code"], r["name"], r["day"]))
        B = r.get("bline") or {}
        if B:
            L.append("- **B선(파랑/보라) = %s** = 당일 시가 %s(%s) + 0.5 × (전일 %s 고가 %s − 저가 %s)  · 정규장 고저로 계산하면 %s" % (
                format(int(B["level"]), ","), format(int(B["open"]), ","), B["open_src"], B["prev_day"],
                format(int(B["prev_hi"]), ","), format(int(B["prev_lo"]), ","), format(int(B["level_reg"]), ",")))
        L.append("- 3분봉 동타 전환: " + (" · ".join("%s %s(%%R36 %s · RSI14 %s · MACD %s)" % (
            t["tm"][8:12], t["kind"], t["wr36"], t["rsi14"], t["macd"]) for t in r["transitions"]) or "없음"))
        L.append("- 상단윌리엄 %R36 −80↑: " + (" · ".join("%s (직전 %s → %s)" % (
            w["tm"][8:12], w["prev_wr36"], w["wr36"]) for w in r["william80up"]) or "없음"))
        L.append("- 핑크돌파(B선 상향 첫 봉): " + (" · ".join("%s (B %s · 고가 %s · 종가 %s%s · RSI2 %s)" % (
            p["tm"][8:12], format(int(p["b_line"]), ","), format(int(p["high"]), ","),
            format(int(p["close"]), ","), "(종가도 상회)" if p["close_above"] else "(장중만)", p["rsi2"])
            for p in r["pink_cross"]) or "없음"))
        cd = [t for t in r.get("tsf") or [] if t.get("cd50") or t.get("cd100")]
        L.append("- 자주색 TSF 하향이탈: " + (" · ".join("%s (%s%s)" % (
            t["tm"][8:12], "TSF50 " if t.get("cd50") else "", "TSF100" if t.get("cd100") else "") for t in cd) or "없음"))
        L.append("")
    L += ["## 재현", "```bash", "python3 trading/research/ka10080_3m/fetch_cache.py --codes 090710,328130 --pages 4 --tic 3",
          "python3 trading/research/ka10080_3m/inspect_formula.py 090710 20261217 0820 1035",
          "python3 trading/research/ka10080_3m/inspect_bline_tsf.py 090710 328130 053800 001450", "```", ""]
    with open(os.path.join(OUT, "formula_reference_%s.md" % DAY), "w", encoding="utf-8") as f:
        f.write("\n".join(L))

    # 3분봉 전량 CSV
    names = {}
    path = os.path.join(OUT, "bars_3m_%s.csv" % DAY)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["code", "name", "tm", "open", "high", "low", "close", "vol"])
        n = 0
        for fn in sorted(os.listdir(CACHE)):
            if not fn.endswith(".json") or fn.startswith("_") or "_" in fn[:-5]:
                continue
            code = fn[:-5]
            d, rows = load(code)
            names[code] = d.get("name", "")
            for r in rows:
                w.writerow([code, d.get("name", ""), r[0], int(r[1]), int(r[2]), int(r[3]), int(r[4]), int(r[5])])
                n += 1
    # 15분봉 샘플 CSV
    with open(os.path.join(OUT, "bars_15m_sample_%s.csv" % DAY), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["code", "name", "tm", "open", "high", "low", "close", "vol"])
        for code in REF_CODES:
            try:
                d, rows = load(code, "_15m")
            except Exception:
                continue
            for r in rows:
                w.writerow([code, d.get("name", ""), r[0], int(r[1]), int(r[2]), int(r[3]), int(r[4]), int(r[5])])
    try:
        with open(os.path.join(HERE, "stats.json"), encoding="utf-8") as f:
            stats = json.load(f)
        with open(os.path.join(OUT, "backtest_stats_%s.json" % DAY), "w", encoding="utf-8") as f:
            json.dump(stats, f, ensure_ascii=False, indent=1)
    except Exception:
        pass
    print("저장:", OUT)
    for fn in sorted(os.listdir(OUT)):
        print("  %-34s %8.1f KB" % (fn, os.path.getsize(os.path.join(OUT, fn)) / 1024.0))
    print("3분봉 CSV 행수:", n, "· 종목", len(names))


if __name__ == "__main__":
    main()
