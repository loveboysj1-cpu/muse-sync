# -*- coding: utf-8 -*-
"""**모의 트랙 호가·수급 등급 태그** — ① 1~10등급(`grade_10`, 2026-12-17 #113455·#113467·#113476)
② 기존 S / A / B / FAIL / UNKNOWN(`ob_flow_grade`, 2026-12-15 #108561·#108573 — 하위 호환 유지).

■ 왜 두 개인가
  · `ob_flow_grade`(S/A/B) = **통과/탈락 문**(최소 하한). 기존 모의 트랙 필터(`dip_obflow` 의 S/A · 장초 B)가
    이 값을 그대로 쓴다 → **한 줄도 바꾸지 않는다**(실전·모의 게이트 불변).
  · `grade_10`(1~10) = **세밀한 서열**. 문을 통과했든 안 했든 **항상** 계산·기록한다.
    성정님 #113467: "체결강도 낮아도 전일동시가 받쳐주면 진입근거가 될 수 있고 호가를 밀어올리면서 큰 매수세가
    들어오면 상승으로 볼 수도 있잖아" → **한 축이라도 낮다고 하드 컷으로 10등급을 주지 않는다.**

■ 1~10등급 산정 = 다축 가중 합산(0~100점 → 10단계)
  가중(합 1.00) · 축별 0~1 점수는 **꺾은선(구간 선형)**으로 매긴다. 값이 없으면 그 축은 **결손**(0 아님)으로
  빼고, 남은 축 가중치로 **정규화**한다(추정·0 채움 금지 원칙 그대로).
    · `cs`   체결강도(0B, %)                 가중 0.20   cs 92여도 다른 축이 받치면 점수는 살아 있다
    · `d`    10초 체결강도 가속(`d_cs`)       가중 0.11
    · `pv`   전일 동시간 누적거래량 대비(%)   가중 0.15   #113467 "전일동시가 받쳐주면"
    · `br`   총매수/총매도 잔량비             가중 0.15   매도벽 소진·매수우위
    · `qi`   1~3호가 큐 불균형(-1~1)          가중 0.10   위쪽 호가를 밀어올리는 매수세
    · `sx`   순간거래대금 급증 배수(1313)     가중 0.05
    · `vol`  실시간 체결량 매수 비중(`buy_ratio_10s`)  가중 0.14   #113476 "실시간 체결량도 같이"
    · `fl`   수급(외인/기관/프로그램)         가중 0.10   08:00~09:20 미집계면 자동 정규화(결손 처리 아님)
  점수 = 100 × Σ(가중 × 축점수) ÷ Σ(가용 축 가중) × 증거폭 보정
  · 증거폭 보정 = 0.80 + 0.20 × min(1, 가용가중/0.85) — 축이 거의 없는데 1등급이 나오는 것을 막는다
    (가용 가중 0.85 이상이면 보정 없음 = 1.00).

■ 10단계(균등 6점 폭 · 1등급이 최상위)
    1등급 ≥80 · 2등급 74~80 · 3등급 68~74 · 4등급 62~68 · 5등급 56~62
    6등급 50~56 · 7등급 44~50 · 8등급 38~44 · 9등급 32~38 · 10등급 <32
  · 값이 하나도 없으면 `grade_10 = ""`(판정 불가) — UNKNOWN 과 같은 뜻이다.
  · 성정님 가설(#102515): "1등급에 가까운 건 무조건 진입 · 4등급 이상 + 재료면 1등급으로 치고 간다"
    → 그 가설을 **표본으로 검증**하려면 등급별 승률·PF 가 필요하다(`stats()` 의 `by10`).

■ 기존 통과/탈락(S/A/B) 규칙 — **불변**
    최소 통과(`FAIL` 제외): `cs >= 100` & (`qi >= -0.3` or `br >= 1.0`) & (09:20 이후면 수급 1개 이상 > 0)
    S : 최소 통과 + `br >= 1.5` + (`cs >= 120` or `d_cs >= +5.0`) + (수급 2개 이상 `+` 또는 `1313` 3배↑)
    A : 최소 통과 + (`cs >= 120` or `br >= 1.2` or 수급 1개 이상 `+`) · B : 최소 통과(하한만)
    FAIL : 하한 미달 · UNKNOWN : 값 미수신(판정 불가)

■ 저장
    `paper_trading/ob_flow_log.csv` — 진입·청산 1건당 1줄(원자료 + S/A/B + 1~10등급 + 사유).
    · **헤더 마이그레이션**: 기존 파일의 헤더가 지금 스키마와 다르면(12-17 이전 37컬럼 등) 컬럼 **이름 기준**으로
      정렬해 원자적으로 다시 쓴다(값은 그대로 · 사본 `.bak_YYYYMMDD` 1회 · 새 컬럼은 빈 값).
      이걸 안 하면 DictWriter 가 새 순서로 써서 **옛 줄의 값이 엉뚱한 컬럼에 붙는다**.
    · 같은 값이 `paper_tracker` 장부의 `entry_ind["ob_flow"]` 에도 들어가 `entry_indicators` JSON 으로 보존된다.
    · (기존 `trades_archive.csv` 스키마는 **건드리지 않는다**.)

■ 집계
    `python3 ob_flow_grade.py [YYYYMMDD]` → 1~10등급별 · S/A/B별 건수·승률·평균 순수익·PF (원장 조인)
"""
from __future__ import annotations

import csv
import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

VER = "OB_FLOW_GRADE_v2_20261217b"
SCHEMA = "ob_flow_v2_20261217b"
G10_VER = "OB_FLOW_G10_v1_20261217"
HOLD_VER = "OB_FLOW_HOLD_v2_20261217"   # #116304: d_ask_tot·수급 직전대비 유지/유입 컬럼 추가
KST = timezone(timedelta(hours=9))
BASE_DIR = Path(__file__).resolve().parent
PAPER_DIR = Path(os.environ.get("PAPER_TRADING_DIR") or (BASE_DIR / "paper_trading"))
LOG_PATH = PAPER_DIR / "ob_flow_log.csv"
# 2026-12-17 #113732 성정님 승인 — **보유 중 등급 추이**는 별도 파일. 진입·청산 원장/집계를 한 줄도 오염시키지 않는다.
HOLD_PATH = PAPER_DIR / "ob_flow_hold_log.csv"
ARCHIVE_PATH = PAPER_DIR / "trades_archive.csv"

# ===== 임계값 (성정님 #108573 고정값 — 바꾸면 등급 이력이 섞인다: 바꿀 때 SCHEMA/VER 올릴 것) =====
CS_MIN = 100.0             # 체결강도 하한(%)
QI_MIN = -0.3              # 1~3호가 큐 불균형 하한(매수1~3 − 매도1~3 정규화)
BR_MIN = 1.0               # 총매수/총매도 하한
FLOW_FROM_HM = 9 * 60 + 20  # 이 시각부터는 수급 1개 이상 + 필수(장초 미집계 허용 구간 종료)
S_BR = 1.5                 # S: 총잔량비
S_CS = 120.0               # S/A: 체결강도
S_DCS = 5.0                # S: 10초 체결강도 상승폭
A_BR = 1.2                 # A: 총잔량비
A_CS = S_CS                # A: 체결강도(성정님 #108573: A 도 120 기준)
SPIKE_X = 3.0              # '1313 급증' = 순간거래대금이 60초 중앙값의 3배 이상
SPIKE_WIN_SEC = 60.0
FLOW_POS_N = 2             # S: 수급 3개 중 2개 이상 +

RAW_KEYS = ("br", "qi", "ask_tot", "bid_tot", "ask1_3", "bid1_3", "microprice", "spread_ticks",
            "book_age_ms", "book_src", "cs", "d_cs", "spike_1313", "spike_1313_x", "vol_vs_prev",
            "frgn", "orgn", "prgm",
            # 2026-12-17 #113476 — **실시간 체결량**(데몬 `_g2_tick_window` 10초 창 · 없으면 None)
            "buy_vol_10s", "sell_vol_10s", "net_vol_10s", "buy_ratio_10s",
            # 2026-12-17 #116304 — **호가 소화 + 수급 지속성 계측**(P_COMBO_ELITE 3-way 비교)
            #   `d_ask_tot` = 직전 0D 스냅 대비 총매도잔량 변화(음수 = 소화) · `d_ask_tot_pct`(%)
            #   `d_frgn`/`d_orgn`/`d_prgm` = 직전 관측 대비 순매수 변화 · `flow_prev_pos` = 직전 양수 주체 수
            #   `flow_keep` = 양수 주체 수 유지(≥1) · `flow_inflow` = 셋 중 하나라도 직전보다 증가(순유입)
            "d_ask_tot", "d_ask_tot_pct", "d_frgn", "d_orgn", "d_prgm",
            "flow_prev_pos", "flow_keep", "flow_inflow")

HOLD_FIELDS = ["ts", "kind", "position_id", "strategy", "code", "name", "price", "hm",
               "grade_10", "grade_10_score", "grade_10_axes", "grade_10_n", "ob_flow_grade",
               "rt", "hold_min", "peak_rt", "dd_from_peak", "low_rt", "flow_pos", "why", "missing"] + \
              list(RAW_KEYS) + ["schema"]

FIELDS = ["ts", "kind", "position_id", "strategy", "code", "name", "price",
          "ob_flow_grade", "grade_10", "grade_10_score", "grade_10_axes", "grade_10_n",
          "threebeat_ok", "min_ok", "book_ok", "flow_ok", "cs_ok",
          "early", "hm", "why", "missing",
          "br", "qi", "ask_tot", "bid_tot", "ask1_3", "bid1_3", "microprice", "spread_ticks",
          "book_age_ms", "book_src", "cs", "d_cs", "spike_1313", "spike_1313_x", "vol_vs_prev",
          "frgn", "orgn", "prgm", "buy_vol_10s", "sell_vol_10s", "net_vol_10s", "buy_ratio_10s",
          # #116304 — 호가 소화 + 수급 지속성 계측
          "d_ask_tot", "d_ask_tot_pct", "d_frgn", "d_orgn", "d_prgm",
          "flow_prev_pos", "flow_keep", "flow_inflow",
          "flow_pos", "rt", "exit_reason", "schema"]

# =============================================================================================
# 2026-12-17 #113455·#113467·#113476 — **1~10등급 스코어카드**
#   · 하드 컷 없음: 어느 축이 낮아도 나머지 축 점수는 그대로 더해진다(가중 합산).
#   · 값이 없는 축은 결손(0 아님) → 남은 가중치로 정규화.
#   · 꺾은선 앵커는 12-15 실측 분포와 기존 문턱값(100/120/150 체결강도 · 1.0/1.2/1.5 잔량비)에 맞춰 고정했다.
#     바꾸면 등급 이력이 섞이므로 **G10_VER/SCHEMA 를 올리고** 과거와 비교하지 않는다.
# =============================================================================================
AXIS_W = {"cs": 0.20, "d": 0.11, "pv": 0.15, "br": 0.15, "qi": 0.10, "sx": 0.05, "vol": 0.14, "fl": 0.10}
AXIS_NAME = {"cs": "체결강도", "d": "10초가속", "pv": "전일동시거래량", "br": "총잔량비",
             "qi": "1~3호가큐", "sx": "1313급증", "vol": "실시간체결량", "fl": "수급"}

CS_PTS = ((85, 0.10), (90, 0.16), (95, 0.24), (100, 0.38), (105, 0.48), (110, 0.56),
          (120, 0.72), (130, 0.85), (150, 0.97), (180, 1.00))
DCS_PTS = ((-15, 0.02), (-5, 0.20), (0, 0.50), (2, 0.66), (5, 0.86), (10, 0.96), (20, 1.00))
PV_PTS = ((50, 0.05), (80, 0.20), (100, 0.38), (150, 0.62), (200, 0.80), (300, 0.93), (500, 1.00))
BR_PTS = ((0.60, 0.02), (0.80, 0.18), (1.00, 0.45), (1.20, 0.65), (1.50, 0.82), (2.00, 0.93), (3.00, 1.00))
QI_PTS = ((-0.60, 0.02), (-0.30, 0.25), (0.00, 0.55), (0.20, 0.70), (0.40, 0.86), (0.70, 1.00))
SX_PTS = ((0.50, 0.05), (1.00, 0.40), (2.00, 0.66), (3.00, 0.82), (5.00, 0.94), (8.00, 1.00))
VOL_PTS = ((30, 0.03), (40, 0.18), (50, 0.40), (60, 0.62), (70, 0.80), (85, 0.95), (100, 1.00))
# (하한점수, 등급) — 위에서부터 처음 만족하는 등급. 폭 6점 균등.
G10_BANDS = ((80.0, 1), (74.0, 2), (68.0, 3), (62.0, 4), (56.0, 5),
             (50.0, 6), (44.0, 7), (38.0, 8), (32.0, 9), (float("-inf"), 10))
G10_KEYS = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10)


def _n(v):
    """값 → float 또는 None(빈 값·형식오류 = None · **0 으로 채우지 않는다**)."""
    if v is None or v == "":
        return None
    try:
        return float(str(v).replace(",", "").replace("+", ""))
    except Exception:
        return None


def _pw(v, pts):
    """꺾은선 구간 선형 점수(양 끝은 클립). 값이 숫자가 아니면 None."""
    x = _n(v)
    if x is None:
        return None
    try:
        if x <= pts[0][0]:
            return float(pts[0][1])
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if x <= x1:
                if x1 == x0:
                    return float(y1)
                return float(y0) + (float(y1) - float(y0)) * ((x - float(x0)) / (float(x1) - float(x0)))
        return float(pts[-1][1])
    except Exception:
        return None


def _vol_score(snap) -> float | None:
    """실시간 체결량 축(0~1) — 10초 매수 체결 **비중**. 체결이 없으면 None(0 아님)."""
    s = snap if isinstance(snap, dict) else {}
    r = _n(s.get("buy_ratio_10s"))
    b, sl = _n(s.get("buy_vol_10s")), _n(s.get("sell_vol_10s"))
    if r is None:
        if b is None or sl is None:
            return None
        tot = float(b) + float(sl)
        if tot <= 0:
            return None                       # 10초간 체결 0 → 판정 불가(0%로 만들지 않는다)
        r = float(b) / tot * 100.0
    return _pw(r, VOL_PTS)


def _flow_score(snap) -> float | None:
    """수급 축(0~1) — 순매수 주체 비율에서 순매도 주체만큼 감점. 셋 다 없으면 None."""
    s = snap if isinstance(snap, dict) else {}
    known = [v for v in (_n(s.get("frgn")), _n(s.get("orgn")), _n(s.get("prgm"))) if v is not None]
    if not known:
        return None
    k = float(len(known))
    pos = float(sum(1 for v in known if v > 0))
    neg = float(sum(1 for v in known if v < 0))
    if pos <= 0:
        return 0.30 if neg <= 0 else 0.08     # 전부 0(중립)과 전부 마이너스(이탈)를 구분한다
    return max(0.0, min(1.0, 0.10 + 0.85 * (pos / k) - 0.10 * (neg / k)))


def axis_scores(snap) -> dict:
    """원자료 → 축별 0~1 점수(가용 축만). 값이 없으면 키 자체가 없다(결손 = 0 아님)."""
    s = snap if isinstance(snap, dict) else {}
    out = {}
    for k, pts, key in (("cs", CS_PTS, "cs"), ("d_cs", DCS_PTS, "d"), ("vol_vs_prev", PV_PTS, "pv"),
                        ("br", BR_PTS, "br"), ("qi", QI_PTS, "qi"), ("spike_1313_x", SX_PTS, "sx")):
        v = _pw(s.get(k), pts)
        if v is not None:
            out[key] = round(float(v), 4)
    v = _vol_score(s)
    if v is not None:
        out["vol"] = round(float(v), 4)
    f = _flow_score(s)
    if f is not None:
        out["fl"] = round(float(f), 4)
    return out


def grade10(snap, hm=None) -> dict:
    """스냅 1건 → 1~10등급(순수). 반환 {grade_10, score, axes, n, wsum}.

    · `hm` 은 받기만 한다(수급 미집계 구간도 **결손 정규화**로 처리하므로 시각 컷이 없다).
    · 가용 축이 하나도 없으면 grade_10 = None(판정 불가 · ""로 기록).
    """
    axes = axis_scores(snap)
    wsum = sum(AXIS_W.get(k, 0.0) for k in axes)
    if not axes or wsum <= 0:
        return {"grade_10": None, "score": None, "axes": {}, "n": 0, "wsum": 0.0, "ver": G10_VER}
    sc = sum(float(axes[k]) * float(AXIS_W.get(k, 0.0)) for k in axes) / float(wsum) * 100.0
    # 증거 폭 보정 — 축이 거의 없는데 점수가 만점이 되면 '1등급=무조건 진입' 표본이 오염된다.
    #   가용 가중치가 0.85 이상이면 보정 없음(1.00), 얇을수록 완만하게 깎는다(최저 0.85).
    cov = min(1.0, float(wsum))
    fac = 0.80 + 0.20 * min(1.0, cov / 0.85)
    sc *= fac
    g = grade_from_score(sc)
    return {"grade_10": int(g), "score": round(float(sc), 1), "axes": axes,
            "n": int(len(axes)), "wsum": round(float(wsum), 3), "cov": round(float(cov), 3), "ver": G10_VER}


def grade_from_score(sc) -> int:
    """점수(0~100) → 1~10등급(경계값 포함 · 6점 균등 폭). 테스트가 경계를 직접 검사한다."""
    try:
        x = float(sc)
    except Exception:
        return 10
    for lo, gg in G10_BANDS:
        if x >= float(lo):
            return int(gg)
    return 10


def _axes_text(axes) -> str:
    """축 점수 1줄 표기 — `cs.87 d.58 pv.73 …`(사후 분석용 · 없으면 빈 문자열)."""
    try:
        return " ".join("%s.%.2f" % (k, float(axes[k])) for k in ("cs", "d", "pv", "br", "qi", "sx", "vol", "fl")
                        if k in axes)
    except Exception:
        return ""


def grade(snap, hm=None) -> dict:
    """스냅 1건 → 등급 판정(순수). 반환 = {ob_flow_grade, grade_10, grade_10_score, grade_10_axes,
    grade_10_n, threebeat_ok, min_ok, book_ok, flow_ok, cs_ok, early, flow_pos, why, missing, <원자료 그대로>}.

    · `hm` = 분 단위 현재 시각(없으면 장초 허용 구간을 적용하지 않는다 = 엄격).
    · 값이 없으면 그 문은 **None(미확인)** — 통과로도 실패로도 만들지 않는다.
    · `grade_10` 은 **문과 무관하게 항상** 계산한다(FAIL·UNKNOWN 줄에도 1~10등급이 남는다).
    """
    s = snap if isinstance(snap, dict) else {}
    out = {"ob_flow_grade": "UNKNOWN", "grade_10": None, "grade_10_score": None,
           "grade_10_axes": "", "grade_10_n": 0,
           "threebeat_ok": None, "min_ok": None,
           "book_ok": None, "flow_ok": None, "cs_ok": None, "early": False, "flow_pos": 0,
           "why": "", "missing": "", "schema": SCHEMA, "ver": VER}
    try:
        for k in RAW_KEYS:
            out[k] = s.get(k)
        # ── 1~10등급(먼저 · 하드 컷 없음) ───────────────────────────────────────────────
        try:
            _g10 = grade10(s, hm=hm)
            out["grade_10"] = _g10.get("grade_10")
            out["grade_10_score"] = _g10.get("score")
            out["grade_10_axes"] = _axes_text(_g10.get("axes") or {})
            out["grade_10_n"] = int(_g10.get("n") or 0)
        except Exception as _eg:      # noqa: BLE001
            out["grade_10"] = None
            out["grade_10_axes"] = "오류:%s" % str(_eg)[:60]
        br, qi = _n(s.get("br")), _n(s.get("qi"))
        cs, dcs = _n(s.get("cs")), _n(s.get("d_cs"))
        frgn, orgn, prgm = _n(s.get("frgn")), _n(s.get("orgn")), _n(s.get("prgm"))
        spx = _n(s.get("spike_1313_x"))
        _hm = None
        try:
            _hm = int(hm) if hm is not None else None
        except Exception:
            _hm = None
        early = bool(_hm is not None and _hm < int(FLOW_FROM_HM))
        out["early"] = early
        # ── 문① 체결강도 ──────────────────────────────────────────────────────────────
        out["cs_ok"] = (None if cs is None else bool(cs >= float(CS_MIN)))
        # ── 문② 호가창(qi 또는 br) ────────────────────────────────────────────────────
        if br is None and qi is None:
            out["book_ok"] = None
        else:
            out["book_ok"] = bool(((qi is not None) and float(qi) >= float(QI_MIN))
                                  or ((br is not None) and float(br) >= float(BR_MIN)))
        # ── 문③ 수급 ─────────────────────────────────────────────────────────────────
        _pos = sum(1 for v in (frgn, orgn, prgm) if v is not None and float(v) > 0)
        _known = sum(1 for v in (frgn, orgn, prgm) if v is not None)
        out["flow_pos"] = int(_pos)
        out["flow_ok"] = (None if _known == 0 else bool(_pos >= 1))
        _flow_door = True if early else out["flow_ok"]
        # ── 최소 통과(threebeat) ─────────────────────────────────────────────────────
        if out["cs_ok"] is None or out["book_ok"] is None or _flow_door is None:
            out["min_ok"] = None
        else:
            out["min_ok"] = bool(out["cs_ok"] and out["book_ok"] and bool(_flow_door))
        out["threebeat_ok"] = out["min_ok"]
        # ── 등급 ────────────────────────────────────────────────────────────────────
        _miss = []
        if out["cs_ok"] is None:
            _miss.append("cs")
        if out["book_ok"] is None:
            _miss.append("호가(br/qi)")
        if (not early) and out["flow_ok"] is None:
            _miss.append("수급(frgn/orgn/prgm)")
        out["missing"] = ",".join(_miss)
        if out["min_ok"] is None:
            out["ob_flow_grade"] = "UNKNOWN"
            out["why"] = "미수신 — %s" % (",".join(_miss) or "값 없음")
            return out
        if not out["min_ok"]:
            _w = []
            if out["cs_ok"] is False:
                _w.append("cs %s < %.0f" % (_fmt(cs), float(CS_MIN)))
            if out["book_ok"] is False:
                _w.append("호가 qi %s(<%.1f) · br %s(<%.1f)" % (_fmt(qi, 3), float(QI_MIN), _fmt(br, 3), float(BR_MIN)))
            if (not early) and out["flow_ok"] is False:
                _w.append("수급 전부 ≤0(frgn %s · orgn %s · prgm %s)" % (_fmt(frgn), _fmt(orgn), _fmt(prgm)))
            out["ob_flow_grade"] = "FAIL"
            out["why"] = "하한 미달 — " + " / ".join(_w)
            return out
        # S / A / B
        _s_book = bool(br is not None and float(br) >= float(S_BR))
        _s_mom = bool((cs is not None and float(cs) >= float(S_CS)) or (dcs is not None and float(dcs) >= float(S_DCS)))
        _s_flow = bool(_pos >= int(FLOW_POS_N) or (spx is not None and float(spx) >= float(SPIKE_X)))
        if _s_book and _s_mom and _s_flow:
            out["ob_flow_grade"] = "S"
            out["why"] = ("S — br %s≥%.1f · %s · %s" % (
                _fmt(br, 2), float(S_BR),
                ("cs %s≥%.0f" % (_fmt(cs), float(S_CS))) if (cs is not None and float(cs) >= float(S_CS))
                else ("d_cs %+.1f≥+%.0f" % (float(dcs), float(S_DCS))),
                ("수급 %d개+" % _pos) if _pos >= int(FLOW_POS_N) else ("1313 급증 %.1f배" % float(spx))))
            return out
        _a = bool((cs is not None and float(cs) >= float(A_CS))
                  or (br is not None and float(br) >= float(A_BR))
                  or _pos >= 1)
        if _a:
            out["ob_flow_grade"] = "A"
            _bits = []
            if cs is not None and float(cs) >= float(A_CS):
                _bits.append("cs %s≥%.0f" % (_fmt(cs), float(A_CS)))
            if br is not None and float(br) >= float(A_BR):
                _bits.append("br %s≥%.1f" % (_fmt(br, 2), float(A_BR)))
            if _pos >= 1:
                _bits.append("수급 %d개+" % _pos)
            out["why"] = "A — " + " · ".join(_bits)
            return out
        out["ob_flow_grade"] = "B"
        out["why"] = ("B — 하한만 통과(cs %s · qi %s · br %s · 수급 %d개 · 1313 %s배)"
                      % (_fmt(cs), _fmt(qi, 3), _fmt(br, 3), _pos, _fmt(spx, 1)))
        return out
    except Exception as e:      # noqa: BLE001
        out["ob_flow_grade"] = "UNKNOWN"
        out["why"] = "등급 판정 예외: %s" % str(e)[:120]
        return out


def _fmt(v, nd=1) -> str:
    try:
        if v is None:
            return "-"
        return ("%." + str(int(nd)) + "f") % float(v)
    except Exception:
        return "-"


def grade_only(snap, hm=None) -> dict:
    """등급 + 원자료만(사유 문구 포함) — 장부 `entry_ind["ob_flow"]` 에 넣을 형태.

    2026-12-17 #113455 — `grade_10`(1~10)·`grade_10_score`·`grade_10_axes` 도 같이 들어간다(장부→아카이브 JSON).
    """
    g = grade(snap, hm=hm)
    out = {k: g.get(k) for k in RAW_KEYS}
    out.update({"ob_flow_grade": g.get("ob_flow_grade"),
                "grade_10": g.get("grade_10"), "grade_10_score": g.get("grade_10_score"),
                "grade_10_axes": str(g.get("grade_10_axes") or "")[:200],
                "grade_10_n": int(g.get("grade_10_n") or 0),
                "threebeat_ok": g.get("threebeat_ok"),
                "min_ok": g.get("min_ok"), "book_ok": g.get("book_ok"), "flow_ok": g.get("flow_ok"),
                "cs_ok": g.get("cs_ok"), "early": bool(g.get("early")), "flow_pos": int(g.get("flow_pos") or 0),
                "why": str(g.get("why") or "")[:200], "missing": str(g.get("missing") or ""),
                "schema": SCHEMA, "ver": VER, "g10_ver": G10_VER})
    return out


def log_row(kind, *, position_id="", strategy="", code="", name="", price=None, snap=None,
            ts=None, rt=None, exit_reason="", hm=None) -> dict:
    """기록 1줄(dict) — 파일 쓰기는 `append` 가 한다(시험이 이 함수만 검사할 수 있게 분리)."""
    g = grade(snap or {}, hm=hm)
    row = {"ts": (ts or datetime.now(KST)).strftime("%Y-%m-%d %H:%M:%S"),
           "kind": str(kind or ""), "position_id": str(position_id or ""), "strategy": str(strategy or ""),
           "code": str(code or ""), "name": str(name or ""),
           "price": (round(float(price), 2) if price not in (None, "") else ""),
           "ob_flow_grade": g.get("ob_flow_grade"),
           "grade_10": g.get("grade_10"),
           "grade_10_score": g.get("grade_10_score"),
           "grade_10_axes": str(g.get("grade_10_axes") or ""),
           "grade_10_n": int(g.get("grade_10_n") or 0),
           "threebeat_ok": g.get("threebeat_ok"),
           "min_ok": g.get("min_ok"), "book_ok": g.get("book_ok"), "flow_ok": g.get("flow_ok"),
           "cs_ok": g.get("cs_ok"), "early": bool(g.get("early")),
           "hm": (int(hm) if hm is not None else ""), "why": str(g.get("why") or "")[:300],
           "missing": str(g.get("missing") or ""), "flow_pos": int(g.get("flow_pos") or 0),
           "rt": (round(float(rt), 4) if rt not in (None, "") else ""),
           "exit_reason": str(exit_reason or "")[:160], "schema": SCHEMA}
    for k in RAW_KEYS:
        row[k] = g.get(k)
    return row


# =============================================================================================
# CSV 쓰기 — 헤더 마이그레이션 + 스레드 잠금
#   12-15 파일(37컬럼)이 이미 있는 집 PC에서 12-17 스키마(46컬럼)로 바뀌면, DictWriter 는 헤더를 다시 쓰지
#   않으므로 **값이 엉뚱한 컬럼에 붙는다**. 그래서 처음 append 전에 헤더를 컬럼명 기준으로 정렬해 원자적으로
#   다시 쓴다(옛 값 보존 · 새 컬럼은 빈 값 · 사본 1회). 실패하면 아무것도 바꾸지 않는다.
# =============================================================================================
_WRITE_LOCK = threading.Lock()
_MIG = {"done": False, "rows": 0, "bak": "", "err": ""}
# #116304 — 보유 중 기록(ob_flow_hold_log.csv) 헤더도 컬럼명 기준으로 마이그레이션한다
#   (기존 파일에 새 컬럼이 없으면 DictWriter 가 옛 헤더 순서로 써서 새 컬럼이 영영 안 남는다).
_HOLD_MIG = {"done": False, "rows": 0, "bak": "", "err": ""}


def _header_of(path) -> list:
    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            return next(csv.reader(f), [])
    except Exception:
        return []


def _migrate_once() -> dict:
    """헤더 1회 마이그레이션(성공/불필요/모르는 파일). 예외는 호출자(`migrate_header`)가 재시도한다."""
    if not LOG_PATH.exists():
        return {"done": True, "rows": 0, "bak": "", "err": ""}
    hdr = _header_of(LOG_PATH)
    if not hdr:
        return {"done": True, "rows": 0, "bak": "", "err": ""}       # 빈 파일 — append 가 헤더를 쓴다
    if hdr == FIELDS:
        return {"done": True, "rows": 0, "bak": "", "err": ""}
    # 모르는 파일은 건드리지 않는다(핵심 컬럼이 하나도 없으면 남의 파일로 본다)
    if not (set(hdr) & {"ts", "kind", "ob_flow_grade"}):
        return {"done": True, "rows": 0, "bak": "", "err": "unknown_header"}
    extra = [c for c in hdr if c not in FIELDS]
    fields = list(FIELDS) + extra
    tmp = LOG_PATH.with_name(LOG_PATH.name + ".migrating")
    n = 0
    with open(LOG_PATH, "r", encoding="utf-8-sig", newline="") as f, \
            open(tmp, "w", encoding="utf-8-sig", newline="") as g:
        r = csv.DictReader(f)
        w = csv.DictWriter(g, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for row in r:
            w.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in fields})
            n += 1
    bak = LOG_PATH.with_name(LOG_PATH.name + ".bak_%s" % datetime.now(KST).strftime("%Y%m%d"))
    if not bak.exists():
        try:
            bak.write_bytes(LOG_PATH.read_bytes())
        except Exception:
            bak = ""
    os.replace(str(tmp), str(LOG_PATH))
    return {"done": True, "rows": n, "bak": (str(bak) if bak else ""), "err": ""}


def migrate_header(force=False, tries=3) -> dict:
    """기존 CSV 헤더가 현재 FIELDS 와 다르면 컬럼명 기준으로 원자적 재작성. 반환 = _MIG 상태.

    · Windows 에서 다른 프로그램(관제센터·텔레그램 봇)이 그 순간 읽고 있으면 `os.replace` 가 잠깐 실패할 수 있다
      → 20ms 간격으로 `tries` 회 재시도한다.
    · 끝내 실패하면 `_MIG["err"]` 를 남기고, `append` 는 **옛 헤더 순서**로 써서 기존 줄을 깨지 않는다.
    """
    if _MIG.get("done") and not force:
        return dict(_MIG)
    last = ""
    for _i in range(max(1, int(tries))):
        try:
            _MIG.update(_migrate_once())
            return dict(_MIG)
        except Exception as e:      # noqa: BLE001
            last = str(e)[:120]
            try:
                tmp = LOG_PATH.with_name(LOG_PATH.name + ".migrating")
                if tmp.exists():
                    tmp.unlink()
            except Exception:
                pass
            time.sleep(0.02)
    _MIG.update({"done": True, "rows": 0, "err": last or "migrate_failed"})
    return dict(_MIG)


def append(rows) -> int:
    """CSV append(실패는 삼킨다 — 기록이 매매를 막으면 안 된다). 반환 = 쓴 줄 수."""
    rows = [r for r in (rows or []) if isinstance(r, dict)]
    if not rows:
        return 0
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with _WRITE_LOCK:
            migrate_header()
            new_file = not LOG_PATH.exists()
            # 마이그레이션이 끝내 실패해 헤더가 옛 것이면 — **옛 헤더 순서로** 쓴다(기존 줄을 깨지 않는다).
            #   이 경우 새 컬럼은 비지만 파일 정합성은 지켜진다(잘못된 컬럼에 값이 붙는 것이 더 나쁘다).
            _use = list(FIELDS)
            if not new_file:
                _hdr = _header_of(LOG_PATH)
                if _hdr and _hdr != list(FIELDS):
                    _use = list(_hdr)
                    _MIG["err"] = _MIG.get("err") or "append_old_order"
            with open(LOG_PATH, "a", encoding="utf-8-sig", newline="") as f:
                w = csv.DictWriter(f, fieldnames=_use, extrasaction="ignore")
                if new_file:
                    w.writeheader()
                for r in rows:
                    w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in _use})
        return len(rows)
    except Exception:
        return 0


# =============================================================================================
# 2026-12-17 #113732 성정님 승인 — **보유 중 1~10등급 추이**(HOLD)
#   목적: "고점 수익을 반납하기 전에 grade_10 이 1→4→7등급으로 먼저 떨어졌는가"를 장 마감 후 사실로 확인해
#         '등급 강등 청산' 설계 근거로 쓰기 위함이다.
#   · 파일은 `paper_trading/ob_flow_hold_log.csv` **따로** — `ob_flow_log.csv`(진입·청산)의 stats()/조인과
#     완전히 분리한다(기존 ENTRY/EXIT 집계 왜곡 위험 0).
#   · 값은 보유 스냅(queue) → 등급만 재계산한다(추가 키움 호출 0 · 주문·게이트 0줄).
#   · `dd_from_peak` = 현재 수익률 − 고점 수익률(음수 = 고점에서 반납한 %p). 없으면 빈 값(추정 금지).
# =============================================================================================
def _num_or_blank(v, nd=None):
    x = _n(v)
    if x is None:
        return ""
    return (round(float(x), int(nd)) if nd is not None else float(x))


def hold_row(*, position_id="", strategy="", code="", name="", price=None, snap=None, ts=None,
             rt=None, hold_min=None, peak_rt=None, low_rt=None, hm=None) -> dict:
    """보유 중 1줄(dict) — 등급 + 현재 수익률·보유분·고점대비. 파일 쓰기는 `append_hold` 가 한다."""
    g = grade(snap or {}, hm=hm)
    _rt, _pk, _lo = _n(rt), _n(peak_rt), _n(low_rt)
    row = {"ts": (ts or datetime.now(KST)).strftime("%Y-%m-%d %H:%M:%S"),
           "kind": "hold", "position_id": str(position_id or ""), "strategy": str(strategy or ""),
           "code": str(code or ""), "name": str(name or ""),
           "price": (round(float(price), 2) if _n(price) is not None else ""),
           "hm": (int(hm) if hm is not None else ""),
           "grade_10": g.get("grade_10"), "grade_10_score": g.get("grade_10_score"),
           "grade_10_axes": str(g.get("grade_10_axes") or ""), "grade_10_n": int(g.get("grade_10_n") or 0),
           "ob_flow_grade": g.get("ob_flow_grade"),
           "rt": _num_or_blank(_rt, 3), "hold_min": _num_or_blank(hold_min, 1),
           "peak_rt": _num_or_blank(_pk, 3),
           "dd_from_peak": (_num_or_blank(float(_rt) - float(_pk), 3)
                            if (_rt is not None and _pk is not None) else ""),
           "low_rt": _num_or_blank(_lo, 3), "flow_pos": int(g.get("flow_pos") or 0),
           "why": str(g.get("why") or "")[:300], "missing": str(g.get("missing") or ""),
           "schema": HOLD_VER}
    for k in RAW_KEYS:
        row[k] = g.get(k)
    return row


def _migrate_hold_once() -> dict:
    """보유 중 기록 헤더 1회 마이그레이션 — 컬럼명 기준으로 정렬해 원자적으로 다시 쓴다(#116304)."""
    if not HOLD_PATH.exists():
        return {"done": True, "rows": 0, "bak": "", "err": ""}
    hdr = _header_of(HOLD_PATH)
    if not hdr:
        return {"done": True, "rows": 0, "bak": "", "err": ""}
    if hdr == HOLD_FIELDS:
        return {"done": True, "rows": 0, "bak": "", "err": ""}
    if not (set(hdr) & {"ts", "kind", "ob_flow_grade"}):
        return {"done": True, "rows": 0, "bak": "", "err": "unknown_header"}
    extra = [c for c in hdr if c not in HOLD_FIELDS]
    fields = list(HOLD_FIELDS) + extra
    tmp = HOLD_PATH.with_name(HOLD_PATH.name + ".migrating")
    n = 0
    with open(HOLD_PATH, "r", encoding="utf-8-sig", newline="") as f, \
            open(tmp, "w", encoding="utf-8-sig", newline="") as g:
        r = csv.DictReader(f)
        w = csv.DictWriter(g, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for row in r:
            w.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in fields})
            n += 1
    bak = HOLD_PATH.with_name(HOLD_PATH.name + ".bak_%s" % datetime.now(KST).strftime("%Y%m%d"))
    if not bak.exists():
        try:
            bak.write_bytes(HOLD_PATH.read_bytes())
        except Exception:
            bak = ""
    os.replace(str(tmp), str(HOLD_PATH))
    return {"done": True, "rows": n, "bak": (str(bak) if bak else ""), "err": ""}


def migrate_hold_header(force=False, tries=3) -> dict:
    """보유 중 기록 헤더가 현재 HOLD_FIELDS 와 다르면 컬럼명 기준으로 원자적 재작성(실패 시 옛 순서 유지)."""
    if _HOLD_MIG.get("done") and not force:
        return dict(_HOLD_MIG)
    last = ""
    for _i in range(max(1, int(tries))):
        try:
            _HOLD_MIG.update(_migrate_hold_once())
            return dict(_HOLD_MIG)
        except Exception as e:      # noqa: BLE001
            last = str(e)[:120]
            try:
                tmp = HOLD_PATH.with_name(HOLD_PATH.name + ".migrating")
                if tmp.exists():
                    tmp.unlink()
            except Exception:
                pass
            time.sleep(0.02)
    _HOLD_MIG.update({"done": True, "rows": 0, "err": last or "migrate_failed"})
    return dict(_HOLD_MIG)


def append_hold(rows) -> int:
    """보유 중 줄 append — **별도 파일**·실패는 삼킨다. 반환 = 쓴 줄 수."""
    rows = [r for r in (rows or []) if isinstance(r, dict)]
    if not rows:
        return 0
    try:
        HOLD_PATH.parent.mkdir(parents=True, exist_ok=True)
        with _WRITE_LOCK:
            migrate_hold_header()
            new_file = not HOLD_PATH.exists()
            hdr = [] if new_file else _header_of(HOLD_PATH)
            if hdr and hdr != list(HOLD_FIELDS):
                # 스키마가 바뀐 뒤엔 옛 헤더 순서로 써서 값이 엉뚱한 컬럼에 붙지 않게 한다(사본·재작성 없음).
                use = list(hdr)
            else:
                use = list(HOLD_FIELDS)
            with open(HOLD_PATH, "a", encoding="utf-8-sig", newline="") as f:
                w = csv.DictWriter(f, fieldnames=use, extrasaction="ignore")
                if new_file:
                    w.writeheader()
                for r in rows:
                    w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in use})
        return len(rows)
    except Exception:
        return 0


def hold_rows(day=None, position_id=None):
    """보유 중 기록 읽기(읽기 전용) — `day`=YYYYMMDD 또는 YYYY-MM-DD."""
    out = []
    for r in _read_csv(HOLD_PATH):
        if str(r.get("kind") or "") not in ("hold", "HOLD"):
            continue
        if day:
            _p = ("%s-%s-%s" % (str(day)[:4], str(day)[4:6], str(day)[6:8])) if len(str(day)) == 8 else str(day)
            if not str(r.get("ts") or "").startswith(_p):
                continue
        if position_id and str(r.get("position_id") or "") != str(position_id):
            continue
        out.append(r)
    return out


def hold_summary(day=None) -> dict:
    """보유 중 등급 추이 요약(순수·읽기 전용) — 포지션별 등급 경로와 '고점 반납 전 강등' 여부.

    반환 {ok, day, n_rows, n_pos, positions: {pid: {rows, code, name, strategy, grades:[{ts,g10,rt}],
           peak_rt, end_rt, first_drop:{ts,from,to,rt,dd_from_peak}|None, dropped_before_half: bool}}}
    · `dropped_before_half` = 첫 등급 강등이 **고점 대비 반납이 절반 이하**인 순간에 났는가(사실만).
    · 표본이 없으면 0건으로 돌려준다(추정·채움 금지).
    """
    rows = hold_rows(day=day)
    out = {"ok": True, "day": str(day or ""), "n_rows": len(rows), "n_pos": 0, "positions": {}}
    try:
        for r in rows:
            pid = str(r.get("position_id") or "")
            if not pid:
                continue
            p = out["positions"].get(pid)
            if p is None:
                p = {"code": str(r.get("code") or ""), "name": str(r.get("name") or ""),
                     "strategy": str(r.get("strategy") or ""), "rows": 0, "grades": [],
                     "peak_rt": None, "end_rt": None, "first_drop": None, "dropped_before_half": None}
                out["positions"][pid] = p
            p["rows"] += 1
            g10, rt = _n(r.get("grade_10")), _n(r.get("rt"))
            pk = _n(r.get("peak_rt"))
            if pk is not None:
                p["peak_rt"] = pk if p["peak_rt"] is None else max(float(p["peak_rt"]), float(pk))
            if rt is not None:
                p["end_rt"] = rt
            if g10 is not None:
                p["grades"].append({"ts": str(r.get("ts") or ""), "g10": int(g10),
                                    "rt": (rt if rt is not None else None)})
        for pid, p in out["positions"].items():
            _gs = p["grades"]
            for i in range(1, len(_gs)):
                if _gs[i]["g10"] > _gs[i - 1]["g10"]:          # 숫자가 커지면 등급 강등
                    _pk = p.get("peak_rt")
                    _dd = (float(_gs[i]["rt"]) - float(_pk)) if (_gs[i]["rt"] is not None and _pk is not None) else None
                    p["first_drop"] = {"ts": _gs[i]["ts"], "from": _gs[i - 1]["g10"], "to": _gs[i]["g10"],
                                       "rt": _gs[i]["rt"], "dd_from_peak": _dd}
                    if _dd is not None and _pk is not None:
                        p["dropped_before_half"] = bool(float(_dd) > -0.5 * abs(float(_pk)))
                    break
        out["n_pos"] = len([p for p in out["positions"].values() if p.get("rows")])
        return out
    except Exception as e:      # noqa: BLE001
        out["ok"] = False
        out["err"] = str(e)[:120]
        return out


def _read_csv(path):
    try:
        if not Path(path).exists():
            return []
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    except Exception:
        return []


def _pf(vals):
    """PF = 이익합 ÷ |손실합| (분모 0 이면 None — 무한대를 만들지 않는다)."""
    _w = sum(v for v in vals if v > 0)
    _l = sum(v for v in vals if v <= 0)
    if _l == 0:
        return (None if _w == 0 else float("inf"))
    return round(_w / abs(_l), 2)


def _bucket(vals, holds):
    if not vals:
        return {"n": 0, "win_pct": None, "avg_net": None, "pf": None, "avg_hold": None, "sum_net": None}
    return {
        "n": len(vals),
        "win_pct": round(sum(1 for v in vals if v > 0) / float(len(vals)) * 100.0, 1),
        "avg_net": round(sum(vals) / float(len(vals)), 3),
        "pf": _pf(vals),
        "avg_hold": (round(sum(holds) / float(len(holds)), 1) if holds else None),
        "sum_net": round(sum(vals), 2),
    }


def stats(day=None, strategy=None) -> dict:
    """등급별 성과 집계 — `ob_flow_log`(진입 등급) × `trades_archive`(순수익) 조인. **읽기 전용**.

    반환 = {"ok", "day", "n_rows", "grades": {S|A|B|FAIL|UNKNOWN|전체: {...}},
            "by10": {"1".."10"|"미산출": {n, win_pct, avg_net, pf, avg_hold, sum_net}}, "open", "err"}
    · 등급은 **진입 시점** 기준이다(청산 시점 등급은 참고용으로만 파일에 남는다).
    · 12-17 이전 줄(grade_10 없음)은 `미산출` 로 따로 센다(0·10으로 몰래 채우지 않는다).
    """
    out = {"ok": False, "day": str(day or ""), "n_rows": 0, "grades": {}, "by10": {}, "open": 0, "err": ""}
    try:
        logs = _read_csv(LOG_PATH)
        if day:
            if len(str(day)) == 8:
                _p = "%s-%s-%s" % (str(day)[:4], str(day)[4:6], str(day)[6:8])
            else:
                _p = str(day)
            logs = [r for r in logs if str(r.get("ts") or "").startswith(_p)]
        entry = {}
        for r in logs:
            if str(r.get("kind")) != "entry":
                continue
            _pid = str(r.get("position_id") or "")
            if not _pid:
                continue
            if strategy and str(r.get("strategy")) != str(strategy):
                continue
            entry[_pid] = r
        arches = [r for r in _read_csv(ARCHIVE_PATH) if str(r.get("id") or "") in entry]
        buckets = {k: [] for k in ("S", "A", "B", "FAIL", "UNKNOWN", "전체")}
        holds = {k: [] for k in buckets}
        b10 = {str(k): [] for k in G10_KEYS}
        b10["미산출"] = []
        h10 = {k: [] for k in b10}
        for a in arches:
            er = entry[str(a.get("id"))]
            _g = str(er.get("ob_flow_grade") or "UNKNOWN")
            _net = _n(a.get("net_rt"))
            if _net is None:
                continue
            _h = _n(a.get("hold_min"))
            for _k in (_g if _g in buckets else "UNKNOWN", "전체"):
                buckets[_k].append(float(_net))
                if _h is not None:
                    holds[_k].append(float(_h))
            try:
                _g10 = int(float(er.get("grade_10")))
                _k10 = str(_g10) if 1 <= _g10 <= 10 else "미산출"
            except Exception:
                _k10 = "미산출"
            b10[_k10].append(float(_net))
            if _h is not None:
                h10[_k10].append(float(_h))
        out["open"] = max(0, len(entry) - len(arches))
        for k, vals in buckets.items():
            out["grades"][k] = _bucket(vals, holds[k])
        for k in list(b10.keys()):
            out["by10"][k] = _bucket(b10[k], h10[k])
        out["n_rows"] = len(arches)
        out["ok"] = True
        return out
    except Exception as e:      # noqa: BLE001
        out["err"] = str(e)[:120]
        return out


def _line(tag, g) -> str:
    if not g.get("n"):
        return "· %-6s 0건" % tag
    return ("· %-6s %d건 · 승률 %s%% · 평균 %+.3f%% · PF %s · 보유 %s분"
            % (tag, int(g["n"]), _fmt(g.get("win_pct")), float(g.get("avg_net") or 0.0),
               ("∞" if g.get("pf") == float("inf") else _fmt(g.get("pf"), 2)),
               _fmt(g.get("avg_hold"), 0)))


def stats_text(day=None, strategy=None) -> str:
    """등급별 성과 한글 요약(1~10등급 · S/A/B · 전체) — 복기·텔레그램에 그대로 쓸 수 있게."""
    s = stats(day=day, strategy=strategy)
    _d = str(day or s.get("day") or "전체")
    if not s.get("ok"):
        return "📊 호가·수급 등급 집계 실패: %s" % (s.get("err") or "원인 미상")
    _lines = ["📊 호가·수급 등급별 성과 — %s%s" % (_d, (" · %s" % strategy) if strategy else ""),
              "[1~10등급 · 1이 최상위]"]
    _b10 = s.get("by10") or {}
    _zero = []
    for k in [str(x) for x in G10_KEYS]:
        g = _b10.get(k) or {}
        if g.get("n"):
            _lines.append(_line("%s등급" % k, g))
        else:
            _zero.append(k)
    if _zero:
        _lines.append("· 0건 등급: %s" % ",".join(_zero))
    if int((_b10.get("미산출") or {}).get("n") or 0) > 0:
        _lines.append(_line("미산출", _b10.get("미산출") or {}))       # 12-17 이전 줄(등급 없음)
    if len(_zero) == len(G10_KEYS):
        _lines.append("· 1~10등급 표본 0건(오늘 진입·청산 0 또는 원장 조인 없음)")
    _lines.append("[S/A/B · 기존 통과 등급]")
    for k in ("S", "A", "B", "FAIL", "전체"):
        _lines.append(_line(k, (s.get("grades") or {}).get(k) or {}))
    if int(s.get("open") or 0) > 0:
        _lines.append("· 보유 중(미청산) %d건" % int(s.get("open") or 0))
    return "\n".join(_lines)


def main(argv=None):
    import sys
    a = list(argv if argv is not None else sys.argv[1:])
    day = a[0] if a and len(a[0]) == 8 and a[0].isdigit() else None
    strat = a[1] if len(a) > 1 else None
    print(stats_text(day=day, strategy=strat))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
