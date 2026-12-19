"""15분봉 반복 지지·저항 구간(Zone) — 실시간 판정용 순수 계산 (2026-12-11 성정님 #89767 연구 이식).

출처 = `work/sr_zone_study/REPORT.md` · `zones.py` · `feat.py` 의 **z15(주 기준)** 정의를 그대로 옮긴 것.
  · 피벗   : 좌우 k=2봉 대비 극값(고가 피벗 → 저항 후보 / 저가 피벗 → 지지 후보)
              피벗 p 는 **p+k 봉이 확정된 시점(i=p+k)** 에만 사용할 수 있다(미래참조 0).
  · 구간   : 중심 c 에서 ±tol% 안에 2회 이상 피벗이 모인 가격대. 저항·지지는 따로 관리.
  · 만료   : 마지막 반응 이후 max_age 봉이 지나면 제거(최근 300봉 ≈ 10거래일).
  · 돌파   : 종가가 저항 밴드 상단 위로 마감(broken) / 지지는 밴드 하단 아래 마감.

z15 규격: **15분봉(08:00~15:30) · ±0.5% · 2회 이상 · 300봉 · k=2**

미래참조 차단(연구 §1-3 과 같은 규약)
  · 3분봉 판정 시점의 15분봉은 **종료시각(t+15) ≤ 3분봉 종료시각** 인 것까지만 반영한다(최대 15분 지연·보수적).

모의 트랙 2종이 쓰는 판정(연구 §4 적용 권고 그대로 · 둘 다 순수 함수)
  · `brk_ok`   : 교차봉이 **반복 저항 밴드를 실제로 통과**했는가 (`rz_cross`)
                 = 교차봉 시가 기준 위쪽 최근접 저항존이 있고, 봉 저가 ≤ 밴드 상단 · 현재가 ≥ 밴드 하단
                 (연구 REPORT §2-3: 통과 1,685건 +0.085%·PF 1.09 vs 일반 교차 991건 −0.160%·PF 0.87)
  · `nulim_ok` : 진입가 위 0~1.0% 에 반복 저항존이 있으면 **매수 금지**(존 안 포함) +
                 진입가가 **지지 밴드 안**이면 **매수 금지**
                 (연구 REPORT §2-1: 차단분 −0.518% vs 유지 −0.338% · 선정 3슬롯 +2.9%→+15.8% /
                  §2-2: 지지 밴드 안 −0.603%·PF 0.44 vs 그 밖 −0.311%)

이 모듈은 **조회·주문·파일 쓰기를 하지 않는다**(계산만). 호출자가 이미 받아 둔 15분봉을 넘긴다.
"""
from __future__ import annotations

# ── z15 기본값 ─────────────────────────────────────────────────────────────
TOL_PCT = 0.5          # 밴드 반폭(%)
MIN_TOUCH = 2          # 최소 반응 횟수
MAX_AGE = 300          # 만료(봉) — 최근 300봉 ≈ 10거래일
K = 2                  # 피벗 좌우 봉 수
DAY_START_HM = 8 * 60          # 15분봉 사용 구간 시작(08:00)
DAY_END_HM = 15 * 60 + 30      # 15분봉 사용 구간 끝(15:30)
MIN_BARS = 30          # 이보다 15분봉이 적으면 존을 만들지 않는다(추정 금지)
MAX_BARS = 1200        # 계산 상한(≈40거래일) — 넘으면 최근 것만 쓴다


def _num(v, default=0.0):
    """키움 응답 숫자(문자열 · '+1,234' · '-') → float(절댓값은 호출부에서). 실패는 default."""
    try:
        if v is None:
            return default
        s = str(v).strip().replace(",", "")
        if not s or s in ("-", "+"):
            return default
        return float(s)
    except Exception:
        return default


def _px(v):
    """가격 필드 → 양수(키움은 전일대비 부호를 붙여 준다). 실패는 0.0."""
    return abs(_num(v, 0.0))


def bar_tm(b) -> str:
    """봉 dict → 'YYYYMMDDHHMMSS' (최소 12자리). 없으면 ''."""
    t = str((b or {}).get("cntr_tm") or "").strip()
    return t if len(t) >= 12 else ""


def bars_asc(rows):
    """키움 ka10080 응답(**최신→과거**) → 오름차순 배열 dict.

    반환 {'day','t','o','h','l','c','v','use'} — **전체 봉**을 시간순으로 담는다(장외·애프터 포함).
    · `use` = 08:00~15:30 봉(연구 `feat.py` 의 REG_END 필터와 같은 범위) → **추적기는 이 봉에서만 step** 한다.
    · 가격은 전부 양수(절댓값). 연구 코드와 **피벗 이웃 계산이 같도록** 전체 배열을 그대로 쓴다
      (feat.py 도 필터된 봉에서만 step 하고, 좌우 k봉 이웃은 전체 배열에서 본다).
    """
    out = {"day": [], "t": [], "o": [], "h": [], "l": [], "c": [], "v": [], "use": []}
    for b in reversed(list(rows or [])):
        tm = bar_tm(b)
        if not tm:
            continue
        day = tm[:8]
        try:
            hm = int(tm[8:10]) * 60 + int(tm[10:12])
        except Exception:
            continue
        h = _px(b.get("high_pric"))
        l = _px(b.get("low_pric"))
        c = _px(b.get("cur_prc"))
        if h <= 0 or l <= 0 or c <= 0:
            continue
        o = _px(b.get("open_pric")) or c
        out["day"].append(day)
        out["t"].append(hm)
        out["o"].append(o)
        out["h"].append(h)
        out["l"].append(l)
        out["c"].append(c)
        out["v"].append(_num(b.get("trde_qty"), 0.0))
        out["use"].append(1 if (DAY_START_HM <= hm <= DAY_END_HM) else 0)
    if len(out["day"]) > MAX_BARS:
        for k in out:
            out[k] = out[k][-MAX_BARS:]
    return out


class Tracker:
    """한 계열(저항/지지)의 반복 구간 추적기 — 연구 `zones.py` 와 같은 규칙."""

    __slots__ = ("kind", "tol", "min_touch", "max_age", "k", "zones", "seeds", "i")

    def __init__(self, kind, tol=TOL_PCT, min_touch=MIN_TOUCH, max_age=MAX_AGE, k=K):
        assert kind in ("res", "sup")
        self.kind = kind
        self.tol = float(tol)
        self.min_touch = int(min_touch)
        self.max_age = int(max_age)
        self.k = int(k)
        self.zones = []
        self.seeds = []
        self.i = -1

    def _is_pivot(self, h, l, p):
        k = self.k
        if p - k < 0 or p + k >= len(h):
            return False
        if self.kind == "res":
            v = h[p]
            for j in range(p - k, p):
                if not (v > h[j]):
                    return False
            for j in range(p + 1, p + k + 1):
                if not (v >= h[j]):
                    return False
            return True
        v = l[p]
        for j in range(p - k, p):
            if not (v < l[j]):
                return False
        for j in range(p + 1, p + k + 1):
            if not (v <= l[j]):
                return False
        return True

    def _add(self, idx, price):
        tol = self.tol
        for z in self.zones:
            if abs(price - z["c"]) / z["c"] * 100.0 <= tol:
                z["s"] += price
                z["n"] += 1
                z["c"] = z["s"] / z["n"]
                z["lo"] = z["c"] * (1.0 - tol / 100.0)
                z["hi"] = z["c"] * (1.0 + tol / 100.0)
                z["last"] = idx
                return
        for s in self.seeds:
            if abs(price - s[1]) / s[1] * 100.0 <= tol:
                self.seeds.remove(s)
                c = (s[1] + price) / 2.0
                self.zones.append({"c": c, "lo": c * (1.0 - tol / 100.0), "hi": c * (1.0 + tol / 100.0),
                                   "n": 2, "s": s[1] + price, "born": idx, "last": idx,
                                   "broken": False, "bi": None})
                return
        self.seeds.append([idx, price])

    def step(self, i, h, l, c):
        """i봉 종가 확정 시점 — i봉까지의 정보만 쓴다(피벗 i-k · 돌파 판정은 c[i])."""
        self.i = i
        p = i - self.k
        if p >= 0 and self._is_pivot(h, l, p):
            self._add(i, h[p] if self.kind == "res" else l[p])
        if self.zones:
            self.zones = [z for z in self.zones if i - z["last"] <= self.max_age]
        if self.seeds:
            self.seeds = [s for s in self.seeds if i - s[0] <= self.max_age]
        for z in self.zones:
            if z["broken"]:
                continue
            if self.kind == "res":
                if c > z["hi"] * 1.0005:
                    z["broken"] = True
                    z["bi"] = i
            else:
                if c < z["lo"] * 0.9995:
                    z["broken"] = True
                    z["bi"] = i

    def active(self, min_touch=None):
        mt = self.min_touch if min_touch is None else min_touch
        return [z for z in self.zones if z["n"] >= mt]


# ── 조회 ───────────────────────────────────────────────────────────────────
def nearest_res(zs, price, min_touch=MIN_TOUCH):
    """가격 위(밴드 하단 > 가격) 가장 가까운 저항 — (거리%, zone). 없으면 (None, None)."""
    best, bz = None, None
    for z in zs:
        if z["n"] < min_touch:
            continue
        if z["lo"] > price:
            d = (z["lo"] / price - 1.0) * 100.0
            if best is None or d < best:
                best, bz = d, z
    return best, bz


def nearest_sup(zs, price, min_touch=MIN_TOUCH):
    """가격 아래(밴드 상단 < 가격) 가장 가까운 지지 — (거리%, zone). 없으면 (None, None)."""
    best, bz = None, None
    for z in zs:
        if z["n"] < min_touch:
            continue
        if z["hi"] < price:
            d = (price / z["hi"] - 1.0) * 100.0
            if best is None or d < best:
                best, bz = d, z
    return best, bz


def inside(zs, price, min_touch=MIN_TOUCH):
    """가격이 밴드 안에 있는 구간 — 없으면 None."""
    for z in zs:
        if z["n"] < min_touch:
            continue
        if z["lo"] <= price <= z["hi"]:
            return z
    return None


def _cut_ok(day, t, cut_day, cut_hm):
    """15분봉 (day, t) 가 판정 시점(3분봉 종료)까지 **끝난** 봉인가 — 종료 t+15 ≤ cut."""
    if str(day) < str(cut_day):
        return True
    if str(day) > str(cut_day):
        return False
    return (int(t) + 15) <= int(cut_hm)


def build(bars, cut_day, cut_hm, tol=TOL_PCT, min_touch=MIN_TOUCH, max_age=MAX_AGE, k=K):
    """판정 시점까지 확정된 15분봉으로 저항·지지 추적기를 만든다 — (res, sup, 사용봉수) 반환.

    bars = `bars_asc()` 결과. `use` 봉(08:00~15:30)에서만 step 하고, 컷 이후 봉은 **한 번도 쓰지 않는다**.
    """
    res = Tracker("res", tol=tol, min_touch=min_touch, max_age=max_age, k=k)
    sup = Tracker("sup", tol=tol, min_touch=min_touch, max_age=max_age, k=k)
    h, l, c = bars["h"], bars["l"], bars["c"]
    n = 0
    for i in range(len(bars["day"])):
        if str(bars["day"][i]) > str(cut_day):
            break
        if not bars["use"][i]:
            continue
        if not _cut_ok(bars["day"][i], bars["t"][i], cut_day, cut_hm):
            continue
        res.step(i, h, l, c[i])
        sup.step(i, h, l, c[i])
        n += 1
    return res, sup, n


def evaluate(rows15, cut_day, cut_hm, px, open_px=None, low_px=None,
             tol=TOL_PCT, min_touch=MIN_TOUCH, max_age=MAX_AGE, k=K):
    """판정 1건의 S/R 특징 — 연구 `feat.py` 의 z15 필드를 같은 이름으로 돌려준다.

    반환 dict:
      ok      : 계산 가능 여부(15분봉 부족·가격 미확인 = False · 추정 금지)
      why     : 사람이 읽는 사유
      bars    : 컷까지 쓴 15분봉 수
      dr      : 진입가 위쪽 최근접 저항 **밴드 하단**까지 거리% (존 안 = 0.0, 위에 저항 없음 = None)
      dr_c    : 그 저항 중심까지 거리%
      rn      : 그 저항의 반응 횟수
      r_inside: 진입가가 저항 밴드 안
      ds      : 진입가 아래쪽 최근접 지지 **밴드 상단**까지 거리% (존 안 = 0.0, 아래 지지 없음 = None)
      sn      : 그 지지의 반응 횟수
      s_inside: 진입가가 지지 밴드 안
      rlo/rhi : (교차봉 시가 기준) 위쪽 최근접 저항 밴드 하단·상단 (없으면 None)
      rz_cross: 교차봉이 저항 밴드를 실제로 통과(봉 저가 ≤ 밴드 상단 · 현재가 ≥ 밴드 하단)
      rz_above: 현재가가 저항 밴드 상단 위
    """
    out = {"ok": False, "why": "", "bars": 0, "dr": None, "dr_c": None, "rn": 0, "r_inside": 0,
           "ds": None, "sn": 0, "s_inside": 0, "rlo": None, "rhi": None,
           "rz_cross": 0, "rz_above": 0, "tol": float(tol), "min_touch": int(min_touch),
           "max_age": int(max_age), "k": int(k)}
    try:
        p = float(px or 0.0)
        if p <= 0:
            out["why"] = "가격 미확인"
            return out
        if not cut_day or cut_hm is None:
            out["why"] = "판정 시각 미확인"
            return out
        bars = bars_asc(rows15)
        res, sup, n = build(bars, str(cut_day), int(cut_hm), tol=tol, min_touch=min_touch,
                            max_age=max_age, k=k)
        out["bars"] = int(n)
        if n < MIN_BARS:
            out["why"] = "15분봉 부족(%d봉 < %d봉)" % (int(n), MIN_BARS)
            return out
        mt = int(min_touch)
        rz = res.active(mt)
        sz = sup.active(mt)
        # 진입가 기준 위 저항 / 아래 지지
        z_in = inside(rz, p, mt)
        if z_in is not None:
            out["dr"] = 0.0
            out["dr_c"] = (z_in["c"] / p - 1.0) * 100.0
            out["rn"] = int(z_in["n"])
            out["r_inside"] = 1
        else:
            d, z = nearest_res(rz, p, mt)
            out["dr"] = d
            out["dr_c"] = ((z["c"] / p - 1.0) * 100.0) if z else None
            out["rn"] = int(z["n"]) if z else 0
        z_in2 = inside(sz, p, mt)
        if z_in2 is not None:
            out["ds"] = 0.0
            out["sn"] = int(z_in2["n"])
            out["s_inside"] = 1
        else:
            d2, z2 = nearest_sup(sz, p, mt)
            out["ds"] = d2
            out["sn"] = int(z2["n"]) if z2 else 0
        # 교차봉 시가 기준 위쪽 최근접 저항 + 봉 저가/현재가로 통과 판정 (연구 `rz_cross`)
        op = float(open_px or 0.0) or p
        low = float(low_px or 0.0) or op
        z_io = inside(rz, op, mt)
        if z_io is not None:
            out["rlo"], out["rhi"] = z_io["lo"], z_io["hi"]
        else:
            _d, z_o = nearest_res(rz, op, mt)
            if z_o is not None:
                out["rlo"], out["rhi"] = z_o["lo"], z_o["hi"]
        if out["rhi"] is not None and low <= out["rhi"] and p >= out["rlo"]:
            out["rz_cross"] = 1
        if out["rhi"] is not None and p >= out["rhi"]:
            out["rz_above"] = 1
        out["ok"] = True
        out["why"] = "저항 %s · 지지 %s" % (
            ("없음" if out["dr"] is None else "%.2f%%(%d회)" % (float(out["dr"]), int(out["rn"]))),
            ("없음" if out["ds"] is None else "%.2f%%(%d회)" % (float(out["ds"]), int(out["sn"]))))
        return out
    except Exception as e:  # noqa: BLE001
        out["ok"] = False
        out["why"] = "S/R 계산 오류: %s" % str(e)[:80]
        return out


# ── 모의 트랙 판정 2종 ────────────────────────────────────────────────────
def brk_ok(f, require_above=False):
    """**돌파 트랙**: 15분 반복 저항 구간을 실제로 통과한 교차만 매수 — (통과여부, 사유)."""
    if not isinstance(f, dict) or not f.get("ok"):
        return False, "S/R 미확인 — %s" % str((f or {}).get("why") or "")
    if require_above:
        if not f.get("rz_above"):
            return False, "저항 밴드 상단 위 마감 아님(중심 %s)" % str(f.get("dr_c"))
    elif not f.get("rz_cross"):
        return False, "15분 반복 저항존 통과 아님(위 저항 %s)" % (
            "없음" if f.get("dr") is None else "%.2f%%" % float(f.get("dr")))
    return True, "15분 저항존 통과(밴드 %s~%s · %d회 · 중심 %s)" % (
        format(int(round(float(f["rlo"]))), ",") if f.get("rlo") else "-",
        format(int(round(float(f["rhi"]))), ",") if f.get("rhi") else "-",
        int(f.get("rn") or 0),
        ("%+.2f%%" % float(f["dr_c"])) if f.get("dr_c") is not None else "-")


def nulim_ok(f, avoid_pct=1.0):
    """**눌림 트랙**: 진입가 위 0~`avoid_pct`% 저항존 회피 + 지지 밴드 안 매수 금지 — (통과여부, 사유)."""
    if not isinstance(f, dict) or not f.get("ok"):
        return False, "S/R 미확인 — %s" % str((f or {}).get("why") or "")
    dr = f.get("dr")
    if dr is not None and 0.0 <= float(dr) <= float(avoid_pct):
        if f.get("r_inside"):
            return False, "진입가가 15분 저항존 안(%d회)" % int(f.get("rn") or 0)
        return False, "진입가 위 %.2f%% 에 15분 저항존(허용 %.1f%% · %d회)" % (
            float(dr), float(avoid_pct), int(f.get("rn") or 0))
    if f.get("s_inside"):
        return False, "진입가가 15분 지지밴드 안(%d회)" % int(f.get("sn") or 0)
    return True, "저항 %s · 지지 %s" % (
        ("없음(면제)" if dr is None else "%.2f%% 위" % float(dr)),
        ("없음" if f.get("ds") is None else "%.2f%% 아래" % float(f.get("ds"))))


def cfg():
    """현재 규격 요약(관제센터·상태 표시용)."""
    return {"tol_pct": float(TOL_PCT), "min_touch": int(MIN_TOUCH), "max_age": int(MAX_AGE),
            "k": int(K), "day_hms": "%02d:%02d~%02d:%02d" % (DAY_START_HM // 60, DAY_START_HM % 60,
                                                             DAY_END_HM // 60, DAY_END_HM % 60),
            "min_bars": int(MIN_BARS)}
