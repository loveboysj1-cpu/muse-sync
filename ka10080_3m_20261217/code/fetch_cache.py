"""ka10080(`_AL` · NXT 포함) 3분봉 로컬 연구 캐시 적재기 (읽기 전용 · 주문/판정 0줄).

2026-12-17 성정님 #115045·#115061 — "왜 야후나 정규장봉을 쓰고 api로 안봐?"
  → 야후 1분봉(KRX 전용) 대신 **키움 API ka10080 `{code}_AL`(NXT+KRX 통합)** 3분봉을 연구 원천으로 쓴다.

설계
  · 토큰은 중계기 `/oauth2/token` 관문에서 **보관 토큰을 그대로** 받아 쓴다(새 발급 0 → 실전 토큰 무효화 없음).
  · 장중 예산 보호: 요청 간 **0.45초**(`GAP_SEC`) · 재시도 2회(2s/6s) · 종목당 4페이지(=3,600봉) · 종목 실패는 삼키고 계속.
  · 캐시: `trading/research/ka10080_3m_cache/{code}.json` — 마지막 봉이 **진행 중**이면 `provisional: true` 로 표시한다
    (백테스트 엔진은 provisional 봉을 확정봉으로 쓰지 않는다).
  · 실행:  python3 trading/research/ka10080_3m/fetch_cache.py --universe 26 --pages 4
           python3 trading/research/ka10080_3m/fetch_cache.py --codes 328130,090710 --pages 4
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
TRADING = os.path.dirname(os.path.dirname(HERE))
CACHE = os.path.join(TRADING, "research", "ka10080_3m_cache")
CRED_PATH = os.path.join(TRADING, ".kiwoom_cred.json")
KST = timezone(timedelta(hours=9))

GAP_SEC = 0.45          # 요청 간격(장중 데몬 예산 보호 — 성정님 지시 0.4~0.5초)
PAGE_SLEEP = 0.0        # 페이지 연속 조회도 같은 GAP_SEC 을 쓴다
NAMED = [("090710", "휴림로봇"), ("053800", "안랩"), ("001450", "현대해상"), ("328130", "루닛")]

_ETF_WORDS = ("KODEX", "TIGER", "ARIRANG", "KBSTAR", "HANARO", "KOSEF", "TIMEFOLIO", "ACE ",
              "RISE ", "PLUS ", "SOL ", "ETF", "ETN", "인버스", "레버리지", "스팩", "리츠")


def _cred():
    with open(CRED_PATH, encoding="utf-8") as f:
        return json.load(f)


class Relay:
    """중계기 POST 래퍼 — 요청 간격·재시도·호출 카운터."""

    def __init__(self, gap=GAP_SEC):
        self.cred = _cred()
        self.base = self.cred["relay_url"].rstrip("/")
        self.gap = float(gap)
        self.last = 0.0
        self.calls = 0
        self.errors = []
        self.token = ""

    def _wait(self):
        dt = time.monotonic() - self.last
        if dt < self.gap:
            time.sleep(self.gap - dt)
        self.last = time.monotonic()

    def post(self, path, body, api_id="", cont="N", next_key="", auth=True, tries=2):
        hdrs = {"Content-Type": "application/json;charset=UTF-8",
                "User-Agent": "pickle-sync/1.0",
                "X-Relay-Secret": self.cred["relay_secret"]}
        if auth:
            hdrs["authorization"] = "Bearer " + (self.token or "")
            hdrs["cont-yn"] = cont or "N"
            hdrs["next-key"] = next_key or ""
            if api_id:
                hdrs["api-id"] = api_id
        err = ""
        for k in range(tries + 1):
            self._wait()
            try:
                req = urllib.request.Request(self.base + path, data=json.dumps(body).encode("utf-8"),
                                             headers=hdrs, method="POST")
                with urllib.request.urlopen(req, timeout=30) as r:
                    self.calls += 1
                    d = json.loads(r.read().decode("utf-8"))
                    return d, r.headers.get("cont-yn"), r.headers.get("next-key")
            except urllib.error.HTTPError as e:
                err = "HTTP %s %s" % (e.code, e.read()[:160].decode(errors="replace"))
                self.calls += 1
            except Exception as e:  # noqa: BLE001
                err = str(e)[:160]
                self.calls += 1
            if k < tries:
                time.sleep(2.0 if k == 0 else 6.0)
        self.errors.append("%s %s" % (path, err))
        return {}, None, None

    def ensure_token(self):
        """중계기 토큰 관문 — 보관 토큰 그대로(action=keep) 받는다. 새 발급 0."""
        d, _, _ = self.post("/oauth2/token",
                            {"appkey": self.cred["appkey"], "secretkey": self.cred["secretkey"]},
                            auth=False)
        tok = (d or {}).get("token") or ""
        if tok:
            self.token = tok
        print("① 토큰: action=%s cached=%s expires=%s len=%d" % (
            (d or {}).get("action"), (d or {}).get("cached"), (d or {}).get("expires_dt"), len(self.token)))
        return bool(tok)


def _num(v, d=0.0):
    try:
        return float(str(v).replace(",", "").replace("+", ""))
    except Exception:
        return d


def norm_code(c):
    return str(c or "").replace("_AL", "").replace("_NX", "").strip().lstrip("A") if str(c or "").startswith("A") else \
        str(c or "").replace("_AL", "").replace("_NX", "").strip()


def fetch_rank(rel, top=40):
    """ka10032 거래대금 상위 — 코스피(001)+코스닥(101) 병합 (요청 2회)."""
    rows, seen = [], set()
    for mk in ("001", "101"):
        d, _, _ = rel.post("/api/dostk/rkinfo",
                           {"mrkt_tp": mk, "mang_stk_incls": "0", "stex_tp": "3"}, api_id="ka10032")
        got = (d or {}).get("trde_prica_upper") or []
        for r in got:
            if not isinstance(r, dict):
                continue
            c = norm_code(r.get("stk_cd"))
            if not c or c in seen:
                continue
            seen.add(c)
            nm = str(r.get("stk_nm") or "")
            rows.append({"code": c, "name": nm, "market": "KOSPI" if mk == "001" else "KOSDAQ",
                         "val_m": abs(_num(r.get("trde_prica"))),
                         "flu": _num(r.get("flu_rt")), "price": abs(_num(r.get("cur_prc")))})
    rows.sort(key=lambda x: -x["val_m"])
    return rows[:top]


def is_fund(name):
    nm = str(name or "")
    if any(w in nm for w in _ETF_WORDS):
        return True
    # 우선주(끝자리 '우'·'우B'·'2우B' 등)
    tail = nm.replace(" ", "")[-3:]
    return bool(tail and (tail.endswith("우") or tail.endswith("우B") or tail.endswith("우C")))


def fetch_3m(rel, code, pages=4, tic=3):
    """ka10080 3분봉 — cont-yn/next-key 로 pages 페이지 이어받기(최신→과거)."""
    body = {"stk_cd": "%s_AL" % code, "tic_scope": str(tic), "upd_stkpc_tp": "1"}
    out, cont, nk = [], "N", ""
    for i in range(max(1, int(pages))):
        d, cont, nk = rel.post("/api/dostk/chart", body, api_id="ka10080", cont=cont, next_key=nk)
        if i == 0:
            rc = (d or {}).get("return_code")
            if rc not in (0, "0", None):
                return [], "return_code=%s %s" % (rc, str((d or {}).get("return_msg"))[:80])
        got = (d or {}).get("stk_min_pole_chart_qry") or []
        out.extend(got)
        if cont != "Y" or not nk or not got:
            break
    return out, ""


def save_cache(code, name, market, bars, pages, provisional_last=True, tic=3):
    os.makedirs(CACHE, exist_ok=True)
    now = datetime.now(KST)
    rows = []
    for b in bars:
        tm = str(b.get("cntr_tm") or "")
        if len(tm) < 12:
            continue
        rows.append([tm, abs(_num(b.get("open_pric"))), abs(_num(b.get("high_pric"))),
                     abs(_num(b.get("low_pric"))), abs(_num(b.get("cur_prc"))),
                     abs(_num(b.get("trde_qty")))])
    # 최신순으로 왔으므로 오름차순 정렬
    rows.sort(key=lambda r: r[0])
    # 진행 중 봉 판정 — 라벨(시작 시각) + 3분 > 지금 이면 아직 안 끝난 봉이다.
    prov = []
    nowkey = now.strftime("%Y%m%d%H%M")
    for r in rows:
        end = _add3(r[0])
        prov.append(bool(end > nowkey))
    doc = {"code": code, "name": name, "market": market, "fetched_at": now.strftime("%Y-%m-%d %H:%M:%S"),
           "pages": int(pages), "n": len(rows),
           "first_tm": rows[0][0] if rows else "", "last_tm": rows[-1][0] if rows else "",
           "days": sorted({r[0][:8] for r in rows}),
           "cols": ["tm", "open", "high", "low", "close", "vol"],
           "provisional": prov, "rows": rows}
    p = os.path.join(CACHE, "%s.json" % code if int(tic) == 3 else "%s_%dm.json" % (code, int(tic)))
    with open(p, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False)
    return p, len(rows)


def _add3(tm):
    """'YYYYMMDDHHMM' + 3분 → 같은 형식(자정 넘김 불필요: 15:33 까지만 본다)."""
    try:
        d = datetime.strptime(str(tm)[:12], "%Y%m%d%H%M")
        return (d + timedelta(minutes=3)).strftime("%Y%m%d%H%M")
    except Exception:
        return str(tm)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--universe", type=int, default=26, help="거래대금 상위 몇 종목까지(ETF·ETN·스팩 제외)")
    ap.add_argument("--pages", type=int, default=4, help="페이지 수(1페이지=900봉)")
    ap.add_argument("--codes", default="", help="쉼표 구분 종목코드 — 주면 랭킹 조회 없이 이것만 받는다")
    ap.add_argument("--tic", type=int, default=3, help="봉 주기(분) — 3=기본(캐시 {code}.json) · 1·5·15 는 {code}_{tic}m.json")
    ap.add_argument("--gap", type=float, default=GAP_SEC)
    a = ap.parse_args(argv)

    rel = Relay(gap=a.gap)
    if not rel.ensure_token():
        print("✖ 토큰 없음 — 실전 데몬/중계기 상태 확인 필요")
        return 2

    targets = []
    if a.codes.strip():
        for c in a.codes.split(","):
            c = norm_code(c.strip())
            nm = dict(NAMED).get(c, "")
            if c:
                targets.append({"code": c, "name": nm, "market": ""})
    else:
        rank = fetch_rank(rel, top=max(a.universe + 20, 40))
        print("② ka10032 거래대금 순위 %d행 수신" % len(rank))
        for r in rank:
            if is_fund(r["name"]):
                continue
            targets.append(r)
            if len(targets) >= a.universe:
                break
        have = {t["code"] for t in targets}
        for c, nm in NAMED:
            if c not in have:
                targets.append({"code": c, "name": nm, "market": "", "note": "지시 종목"})

    print("③ 적재 대상 %d종목 · %d페이지(≈%d봉)씩 · 요청간격 %.2fs" % (
        len(targets), a.pages, a.pages * 900, a.gap))
    ok, fail = [], []
    for i, t in enumerate(targets, 1):
        bars, err = fetch_3m(rel, t["code"], pages=a.pages, tic=a.tic)
        if not bars:
            fail.append((t["code"], t.get("name", ""), err or "0봉"))
            print("   [%d/%d] %s %s ✖ %s" % (i, len(targets), t["code"], t.get("name", ""), err[:80]))
            continue
        p, n = save_cache(t["code"], t.get("name", ""), t.get("market", ""), bars, a.pages, tic=a.tic)
        ok.append({"code": t["code"], "name": t.get("name", ""), "n": n})
        print("   [%d/%d] %s %-10s ✔ %5d봉" % (i, len(targets), t["code"], t.get("name", "")[:10], n))
    meta = {"fetched_at": datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S"), "pages": a.pages,
            "gap": a.gap, "api_calls": rel.calls, "ok": ok, "fail": fail, "errors": rel.errors[:10]}
    os.makedirs(CACHE, exist_ok=True)
    with open(os.path.join(CACHE, "_meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    print("④ 완료: 성공 %d · 실패 %d · API 호출 %d회(요청간격 %.2fs)" % (len(ok), len(fail), rel.calls, a.gap))
    if rel.errors:
        print("   오류: %s" % rel.errors[:3])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
