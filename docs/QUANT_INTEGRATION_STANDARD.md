# 글로벌 퀀트 연구 통합 및 전략 최적화 지침 3탄 (2026-12-18 성정님 확정 #123998)

기존 `QUANT_PAPER_STANDARD.md`의 해외 논문 32편 및 12대 심화 연구 분야에 추가한다. 개별 연구의 매매 우위를 하나의 시스템으로 통합하되, 조건을 무작정 추가하지 말고 중복·충돌·진입 지연·비용을 검증한다.

## 1. 연구 통합 12대 핵심 분야
1. **Alpha Combination**: 동타·재차거시·OFI·체결강도·프로그램·순간거래대금 중 독립 정보만 남김.
2. **Signal Integration**: 선정·추세·진입·홀딩·청산·위험회피·관망 역할 분리 (단일 조건 몰아넣기 금지).
3. **Ensemble Learning**: Voting·Stacking·MoE 등. 4개 AI 합의는 독립 검증이 아님. 단순 규칙 우위 시 단순 채택.
4. **Feature Selection**: MI·Permutation·mRMR·LASSO·SHAP·Ablation으로 지표 중복 검증.
5. **Meta-Labeling**: 동타→수급/시황 평가 vs 수급→차트 평가 비교, 비용 차감 후 기대값·관망 가치 평가.
6. **Regime Switching**: HMM·Change Point Detection 등(당시 이용 가능 정보만 사용).
7. **Dynamic Weighting**: 최근 성과만으로 가중치 변경 금지.
8. **Hierarchical Decision Making**: 시장→섹터→대장주→추세→수급→실행→청산→위험/자금 배분 계층(전 단계 필수 통과 고정 금지).
9. **Multi-Objective Optimization**: Pareto·NSGA-II 등으로 승률·손익비·PF·MDD·비용·OOS·규모 종합 평가.
10. **Portfolio Construction**: 전략 간 상관·중복·슬롯 경쟁·현금·시장충격을 통합 계좌 기준 검증.
11. **Ablation Study & Attribution**: 조건 하나씩 제거해 기여도·상호작용 확인(불필요 조건 제거도 성과).
12. **Champion–Challenger**: 동일 조건 비교, 독립 OOS + 실시간 모의 이후에만 후보 등록.

## 2. 핵심 해외 논문 30편 (저자·연도·DOI·원문 확인 필수, 장기 팩터의 국내 단타 직적용 금지)
- **신호 결합/팩터**: Bates & Granger(1969), Timmermann(2006), Gârleanu & Pedersen(2013), Implementing Momentum, Gu·Kelly·Xiu(2020), Taming the Factor Zoo, Harvey·Liu·Zhu, Dissecting Anomalies.
- **변수 선별/통합**: CV & Bootstrap, Wolpert(Stacked Generalization), Breiman(Bagging / Random Forests), Jacobs(Adaptive MoE), Jordan & Jacobs(Hierarchical MoE), Peng(mRMR), Zou & Hastie(Elastic Net), Lundberg & Lee(SHAP).
- **시장 적응**: Hamilton(1989), Andrew Lo(AMH), Adams & MacKay(Bayesian Online Changepoint), Reshef(MIC).
- **자금 배분**: Markowitz, Thorp(Kelly), López de Prado(HRP), Moreira & Muir(Volatility-Managed), DeMiguel(1/N).
- **검증/최적화**: PBO, DSR, White's Reality Check, Deb(NSGA-II).
- **추가**: AQR *Don't Just Mix, Integrate*, WorldQuant 알파 통합 연구.

## 3. 참고 오픈소스·사이트 25곳 & 도서 10권
- **오픈소스/도구**: Qlib, RD-Agent, LEAN, scikit-learn, XGBoost, LightGBM, SHAP, River, ruptures, hmmlearn, Optuna, pymoo, Riskfolio-Lib, PyPortfolioOpt, CVXPY, VectorBT, HftBacktest, NautilusTrader + JMLR, Papers with Code, OpenReview, NeurIPS, ICML, arXiv cs.LG, Stanford Statistical Learning *(기존 시스템 우선, 무분별 설치 금지)*.
- **도서**: López de Prado(AFML, ML for Asset Managers), ESL, ISLR, Hyndman(fpp3), Grinold & Kahn, Chincarini & Kim, Carver, Paleologo, Jansen + Finding Alphas, Inside the Black Box.

## 4. 기존 전략 정보 역할 & 3대 전략 통합 비교군 (A~H)
- **철학**: 엠음축(1파동)·엠양증(2·3파동)·엄아이동타·재차거시·강세약세·상단윌리엄·보라선(원래 수식 기준, 절대 정답화 금지).
- **통합 비교군**: A(기존 단독) · B(호가/수급 단독) · C(기존+수급) · D(시황/섹터+기존) · E(시황/섹터+수급) · F(전체 통합) · G(핵심 단순 통합) · H(시장 상태별 적응형).
- **12단계 통합 절차**: 원문확인 → DB중복/실패확인 → 가설정의 → 독립우위 → 결합 → 충돌/지연확인 → 제거실험(Ablation) → 미사용/신규 데이터 OOS(반복 OOS 조회 금지) → 통합계좌 검증 → 모의+1주 실측 → 후보등록(사전승인) → 성과감시/롤백.

## 5. 12대 필수 원칙
1. 연구는 깊게, 실전은 단순하게 2. 기여도 검증 우선 3. 전 정보 동시 강세 강제 금지 4. 수급/차트 선행성 독립 검증 5. 동일 정보 중복 평가 방지 6. 2초 호가·수급 갱신/이용 시점 엄격 구분 7. 스냅샷 복원 불가 순서 추정 사용 금지 8. 다중검정·반복 OOS 통제 9. 전체 계좌 기대수익·MDD 평가 10. 입증 시 개선 후보 등록 11. 유사 성과 시 단순 모델 우선 12. 자율 연구와 실전 변경 권한 분리.

> **좋은 연구를 많이 하는 것보다 좋은 연구를 올바르게 결합하는 것이 중요하다. 연구는 깊고 다양하게, 통합은 체계적으로, 실전은 단순하게, 검증은 냉정하게.**
