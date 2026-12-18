# 복수 전략 자금 배분 및 종목 교체 최적화 연구 4탄 (2026-12-18 성정님 확정 #124113)

기존 `QUANT_INTEGRATION_STANDARD.md` 및 자율 연구 체계에 `Capital Allocation`, `Portfolio Rotation`, `Opportunity Cost`, `Optimal Rebalancing`, `No-Trade Region` 연구를 통합한다.

## 1. 핵심 참고자료 (원문 확인 필수, 일반 포트폴리오 연구의 국내 초단기 직적용 금지)
1. Dynamic Trading with Predictable Returns and Transaction Costs — Gârleanu & Pedersen (`nber.org/papers/w15205`)
2. Dynamic Portfolio Choice with Frictions (`doi:10.1016/j.jet.2016.06.001`)
3. Optimal Rebalancing of Portfolios with Transaction Costs (`doi:10.1080/17442508.2011.651219`)
4. Optimal Portfolio Management with Transactions Costs (`escholarship.org/uc/item/0fw6k0hm`)
5. Portfolio Rebalancing with an Investment Horizon and Transaction Costs (`doi:10.1016/j.omega.2012.03.003`)
6. Dynamic Portfolio Choice with Return Predictability and Transaction Costs (`doi:10.1016/j.ejor.2019.05.009`)
7. QuantConnect Multi-Alpha Portfolio Construction & Portfolio Construction Models

## 2. 비교 연구 대상 (A~F · 가상 계좌 및 전략별 장부로 우선 비교)
- **A**: 단일 계좌 전략별 고정 슬롯
- **B**: 단일 계좌 전체 전략 공용 슬롯
- **C**: 단일 계좌 약한 종목 매도 후 강한 신규 종목 교체
- **D**: 단일 계좌 일부 슬롯 현금 유지
- **E**: 두 개의 가상 계좌로 단타와 추세추종 분리
- **F**: 시장 상태별 전략 선택 및 동적 자금 배분

## 3. 핵심 연구 질문 & 교체 판단 공식
- 1~5개 슬롯 최적 구조 / 홀딩 vs 교체 / 최소 교체 우위 / 교체 후 휩쏘 방지 / 현금 슬롯 / 단타→스윙 승격 시 자금 배분.
- **교체 순기대 우위(초기 가설)**: `신규 종목 기대수익률 - 기존 종목 남은 기대수익률 - 추가 교체 거래비용 - 추정 오차 안전마진` *(과거 수익률이 아닌 현재 시점 이후 기대수익/위험 비교, 교체 안 함·부분 교체·현금 유지 동시 비교)*.

## 4. 검증 및 운영 원칙
- 슬롯 부족으로 놓친 종목·보유·교체 시점 이후 가격 변화를 모두 기록해 동일 시장·순서·총자금·비용·체결 조건에서 이벤트 기반으로 비교한다.
- 미래참조 금지, 순수익률·복리수익률·MDD·PF·회전율·거래비용·현금 활용률·놓친 기회 평가.
- 기존 연구 DB 통합, 불필요 시스템/크레딧 지양, 검증 전까지 1주 실측 및 실전 변경 사전 승인 필수.
