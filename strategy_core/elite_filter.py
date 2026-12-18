"""B안 정예화 공통 필터 — `CS≥120 & CS상승 & VWAP 위` (2026-12-18 #122099 · 모의 전용 순수 모듈).

승인: 성정님 "유리한대로해줘" → 1주 통합검증(12/14~18) 권고 **B안**(`P_DIP_REBREAK`(눌림) + `2-1`(수급) 2전략 정예화).
  · 두 전략의 **기존 진입 신호·가격은 그대로** 두고, 그 순간 공통 필터 3개를 모두 통과한 건만
    모의 비교 트랙(`P_DIP_REBREAK_ELITE` · `P_21_ELITE`)에 **같은 가격**으로 1건 더 기록한다(paired).
  · **실주문 0건 · 실전 매매 로직 0줄** — 이 모듈은 순수 계산만 한다(네트워크·파일·주문 없음).

필터 정의 (WEEKLY_10S_SR_REVIEW_20261218 Q6 · work/weekly_sr_20261218/analyze_q6.py 와 같은 정의)
  ① CS ≥ 120       — 체결강도(현재, %) ≥ 120
  ② CS상승          — 현재 CS > **60초 전** CS (strict >). 60초 전 값 미확인 → 미통과(추정 금지)
  ③ VWAP 위         — 현재가 ≥ 당일 VWAP (같은 시각·같은 가격의 기준 신호 가격 기준)
근거(주간 모의 진입 108건 · 진입 순간 특징): CS≥120 48건 승률 41.7% +0.378% vs CS<100 33건 18.2% −0.811% ·
  CS≥120 & CS상승 & 전일비>0 25건 44.0% +0.871% (VWAP 위 72건 38.9% +0.011 vs 아래 34건 20.6% −0.693).
  ※ 표본이 작아(25~72건) 필터의 우위는 추정이며, 이 모의 트랙으로 검증한다.

CS 시계열 소스
  · 0B 체결강도 1초 이력(`_g2_cs_delta(code, mono, 60)`) 우선 — 데몬이 인자로 넘긴다.
  · 없으면 ka10046 `cntr_str_tm`(최신→과거 · `cntr_tm` HHmmss · `cntr_str` %) 시계열에서 `cs_from_k46` 로 뽑는다.
"""
from __future__ import annotations

import re

TRACK_DIP = "P_DIP_REBREAK_ELITE"
TRACK_21 = "P_21_ELITE"
VER = "ELITE_B_20261218"

CS_MIN = 120.0
CS_RISE_SEC = 60.0
CS_PREV_MIN_AGE = 45.0      # "60초 전"으로 인정하는 최소 나이(초)
CS_PREV_MAX_AGE = 240.0     # 이보다 오래된 값만 있으면 미확인 처리
VWAP_ABOVE = True


def _f(v):
    try:
        if v is None:
            return None
        s = str(v).replace(",", "").replace("+", "").strip()
        if s == "":
            return None
        return float(s)
    except Exception:
        return None


def _tm_sec(tm):
    """`HHmmss`(또는 `YYYYMMDDHHmmss`·`HH:MM:SS`) → 자정 기준 초. 실패 = None."""
    try:
        d = re.sub(r"\D", "", str(tm or ""))
        if len(d) < 6:
            return None
        d = d[-6:]
        hh, mm, ss = int(d[0:2]), int(d[2:4]), int(d[4:6])
        if not (0 <= hh <= 23 and 0 <= mm <= 59 and 0 <= ss <= 59):
            return None
        return hh * 3600 + mm * 60 + ss
    except Exception:
        return None


def cs_from_k46(rows, now_sec=None, target_sec=None):
    """ka10046 `cntr_str_tm` 행 목록 → {ok, cs, cs_prev, prev_age, why}. 값이 없으면 None(추정 금지).

    · 현재 CS  = 가장 늦은 `cntr_tm` 행의 `cntr_str`
    · 60초 전 CS = 현재시각(또는 최신 행 시각) 기준 `target_sec`(기본 60초) 이상 과거인 행 중 **가장 최근 행**
                    (나이 `CS_PREV_MIN_AGE`~`CS_PREV_MAX_AGE`초 안). 없으면 None.
    """
    out = {"ok": False, "cs": None, "cs_prev": None, "prev_age": None, "why": ""}
    try:
        pts = []
        for r in (rows or []):
            if not isinstance(r, dict):
                continue
            s = _tm_sec(r.get("cntr_tm"))
            c = _f(r.get("cntr_str"))
            if s is None or c is None:
                continue
            pts.append((s, c))
        if not pts:
            out["why"] = "ka10046 cntr_str_tm 없음"
            return out
        pts.sort(key=lambda x: x[0])
        last_s, last_c = pts[-1]
        # 기준 시각 = 현재 시각(없으면 최신 행 시각). 최신 행이 기준보다 `CS_PREV_MAX_AGE`초 넘게 묵으면 미확인.
        ref = int(now_sec) if now_sec is not None else last_s
        if ref < last_s:
            ref = last_s + 5          # 시계 오차·다른 거래소 열이 now 보다 조금 앞설 때
        if (ref - last_s) > CS_PREV_MAX_AGE:
            out["why"] = "ka10046 시계열이 묵음(최신 행 %.0f초 전)" % (ref - last_s)
            return out
        if target_sec is None:
            target_sec = CS_RISE_SEC
        target = ref - float(target_sec)
        cands = [(s, c) for s, c in pts if float(s) <= target
                 and CS_PREV_MIN_AGE <= (ref - float(s)) <= CS_PREV_MAX_AGE]
        out["cs"] = round(last_c, 2)
        if cands:
            ps, pc = max(cands, key=lambda x: x[0])
            out["cs_prev"] = round(pc, 2)
            out["prev_age"] = round(ref - float(ps), 1)
            out["ok"] = True
            out["why"] = "ka10046 시계열 · 현재 %.2f%% · %.0f초 전 %.2f%%" % (out["cs"], out["prev_age"], out["cs_prev"])
        else:
            out["why"] = "ka10046 시계열에 60초 전 값 없음(행 %d)" % len(pts)
        return out
    except Exception as e:      # noqa: BLE001
        out["why"] = "파싱 오류: %s" % str(e)[:80]
        return out


def eval_filter(cs, cs_prev, px, vwap, cs_min=None):
    """공통 필터 판정 — {ok, why, cs, cs_prev, cs_rise, px, vwap, above_vwap, fail[]}. 순수."""
    _min = float(CS_MIN if cs_min is None else cs_min)
    c = _f(cs)
    cp = _f(cs_prev)
    p = _f(px)
    v = _f(vwap)
    out = {"ok": False, "why": "", "cs": c, "cs_prev": cp, "cs_rise": None,
           "px": p, "vwap": v, "above_vwap": None, "fail": [], "ver": VER}
    fail = out["fail"]
    if c is None:
        fail.append("CS 미확인")
    elif c < _min:
        fail.append("CS %.1f%% < %.0f%%" % (c, _min))
    if cp is None:
        fail.append("CS 60초 전 미확인")
    elif c is not None:
        out["cs_rise"] = bool(c > cp)
        if not out["cs_rise"]:
            fail.append("CS상승 아님(현재 %.2f%% ≤ 60초 전 %.2f%%)" % (c, cp))
    if v is None or v <= 0:
        fail.append("VWAP 미확인")
    elif p is None or p <= 0:
        fail.append("가격 미확인")
    else:
        out["above_vwap"] = bool(p >= v)
        if not out["above_vwap"]:
            fail.append("VWAP 위 아님(%s < %s)" % (format(int(round(p)), ","), format(int(round(v)), ",")))
    out["ok"] = (len(fail) == 0)
    if out["ok"]:
        out["why"] = ("공통필터 통과 — CS %.2f%%(≥%.0f%%) · 60초 전 %.2f%% 대비 상승(%+.2f) · VWAP %s 위(%s)"
                      % (c, _min, cp, c - cp, format(int(round(v)), ","), format(int(round(p)), ",")))
    else:
        out["why"] = "공통필터 미달 — " + " · ".join(fail)
    return out
