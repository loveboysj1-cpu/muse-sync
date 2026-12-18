# 글로벌·국내 퀀트 연구자료 및 자율 연구 마스터 지침 (2026-12-18 성정님 확정 #123827)

앞으로 자체적인 연구뿐 아니라 세계적인 퀀트 트레이더, 금융공학자, 대학 연구기관, 글로벌 퀀트 운용사의 연구자료를 적극적으로 참고하고 기존 자율 연구 시스템에 통합한다.
이미 해외에서 발견된 시장 원리를 처음부터 다시 연구하는 데 시간을 낭비하지 말고, 기존 연구의 핵심 원리를 이해하여 국내 주식시장에 적용하고 독립적으로 검증한다.

## 1. 세계적인 퀀트 연구 사이트 20곳
- **학술**: SSRN, arXiv Quantitative Finance, Google Scholar, Semantic Scholar, NBER, IDEAS/RePEc, Journal of Financial Markets, Journal of Financial Economics
- **전략·실무**: Quantpedia, QuantConnect, QuantStart, QuantInsti, Alpha Architect, Quantocracy, Robot Wealth, Quantified Strategies
- **글로벌 운용사**: AQR Research, Man Group (Man Institute), Research Affiliates, Two Sigma Insights
*(일부 유료 자료는 공개 논문·무료 연구자료 우선 활용)*

## 2. 호가창·체결·수급 핵심 논문 10편 (1순위 집중)
1. The Price Impact of Order Book Events (`https://arxiv.org/abs/1011.6402`) — OFI
2. Queue Imbalance as a One-Tick-Ahead Price Predictor
3. The Micro-Price: A High-Frequency Estimator of Future Prices
4. Multi-Level Order-Flow Imbalance in a Limit Order Book (MLOFI)
5. DeepLOB: Deep Convolutional Neural Networks for Limit Order Books
6. Deep Order Flow Imbalance
7. The Long Memory of the Efficient Market
8. The Market Impact of Large Trading Orders
9. Empirical Properties of the Dynamics of Limit Order Markets
10. The Price Impact of Trades

- **핵심 개념 12종**: OFI, MLOFI, Queue Imbalance, Microprice, Trade Imbalance, Price Impact, Order Flow Persistence, Absorption, Order Book Resiliency, Liquidity Vacuum, Cancellation Rate, Adverse Selection.
- **데이터 한계 엄수**: 현재 2초 호가·체결(`0D`), `1313` 순간거래대금, 외인·기관·프로그램 수급과 결합하되, **2초 스냅샷만으로 개별 주문의 생성·취소 순서까지 복원할 수 없는 경우 이를 추정해 실제 데이터처럼 쓰지 않는다.**

## 3. 장초 돌파·눌림목·추세추종 논문 15편
1. Market Intraday Momentum (`https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2440866`)
2. Intraday Time Series Momentum (`https://doi.org/10.1016/j.finmar.2021.100619`)
3. Assessing the Profitability of Intraday Opening Range Breakout Strategies
4. Time Series Momentum
5. A Century of Evidence on Trend-Following Investing
6. Returns to Buying Winners and Selling Losers
7. Industry Momentum
8. The 52-Week High and Momentum Investing
9. Price Momentum and Trading Volume
10. Momentum Crashes
11. Do Stocks Overreact?
12. Short-Term Reversals and the Efficiency of Liquidity Provision
13. Trading Costs of Asset Pricing Anomalies
14. All That Glitters: The Effect of Attention and News on the Buying Behavior of Individual and Institutional Investors
15. Giving Content to Investor Sentiment

## 4. 과최적화·백테스트 검증 논문 7편
1. The Probability of Backtest Overfitting (`https://ssrn.com/abstract=2326253`, PBO)
2. The Deflated Sharpe Ratio (`https://ssrn.com/abstract=2460551`, DSR)
3. A Reality Check for Data Snooping
4. A Test for Superior Predictive Ability
5. …and the Cross-Section of Expected Returns
6. The Statistics of Sharpe Ratios
7. Does Academic Research Destroy Stock Return Predictability?
- **필수 기법**: PBO, DSR, Walk-Forward, OOS, Purged CV, Embargo, Multiple Testing Correction, Look-Ahead/Survivorship 차단, Parameter Sensitivity, Monte Carlo, Bootstrap, Regime별 검증, 실제 비용(`0.23%`)·슬리피지·체결 가능성 검증.

## 5. 글로벌 퀀트 오픈소스 10종 & 필독서 10권
- **오픈소스 (우선: Qlib, RD-Agent, HftBacktest, ABIDES)**: Microsoft Qlib, RD-Agent, QuantConnect LEAN, ABIDES, HftBacktest, NautilusTrader, VectorBT, FinRL, Riskfolio-Lib, PyPortfolioOpt. *(무조건 교체 금지 — 데이터·검증·체결 해법만 선별 흡수)*
- **필독서**: Trading and Exchanges(Harris), Algorithmic and HFT(Cartea 등), Advances in Financial ML(López de Prado), Algorithmic Trading / Quantitative Trading(Chan), Market Microstructure Theory(O'Hara), Inside the Black Box(Narang), Systematic Trading(Carver), Expected Returns(Ilmanen), Evidence-Based Technical Analysis(Aronson).

## 6. 한국·해외 시장 데이터 사이트 10곳
- **한국**: KRX 정보데이터시스템, DART, KIND, 자본시장연구원(KCMI), 한국은행 ECOS, RISS, KCI
- **해외**: FRED, SEC EDGAR, Cboe
- 국내 호가단위·가격제한폭(±30%)·VI·거래시간·NXT·KRX 구조·외인/기관/프로그램 수급을 반영해 독립 재검증.

## 7. 연구 우선순위 권장 비중 (성과에 따라 유연 조정)
- 호가창·체결·시장 미시구조 30% / 주도섹터·대장주·수급 선정 20% / 돌파·눌림·추세추종 20% / 과최적화·통계적 검증 15% / 홀딩·청산·위험관리 10% / AI 자율 연구 시스템 5%

## 8. 논문별 11대 필수 정리 규격 & 운영 원칙
모든 논문·부품 연구는 아래 11항목을 기록하고 연구 지식 DB에 영구 축적한다(성공·실패·반증·데이터 부족 모두 기록, 제목/초록만 보고 단정 금지 및 원문 확인 여부 표기):
1. 논문명·저자·발표연도·출처
2. 원문 링크
3. 핵심 시장 원리
4. 매매 우위의 발생 이유
5. 수학적 정의와 구현 방법 (`.py` 순수 함수)
6. 사용 데이터·검증 기간·시장
7. 실제 거래비용(`0.23%`)과 체결 가능성
8. 한국 주식시장 적용 가능성
9. 기존 3대 전략(장초 돌파·장중 눌림목·수급 추세추종)과 결합 가능성
10. 재현 검증 결과와 실패 원인
11. 후속 연구 가치

- **공통 철학**: "차트가 매수하라고 할 때 수급을 확인하는 것이 아니라, 수급이 매수하라고 할 때 차트를 참고하는 방향"(단 우위는 실제 비교 검증으로 판단).
- **최종 목표**: 승률 60%↑ · 손익비 1:3↑ · PF 4.5↑ · 안정적 복리 · 실전/백테스트 괴리 최소화 (과최적화·미래참조·표본 선별·비용 누락 금지, 실전 매매는 단순 유지 & 사전 승인 필수).

## 9. 추가 12대 핵심 연구 분야 & 16개 전문 연구기관 (#123890)
기존 20대 분야와 연결해 매매 전 과정(시황→재료→섹터→대장주→수급→매수→홀딩→청산→자금배분→복기) 중 가장 큰 손실·기회비용 지점을 우선 개선한다:
1. **Alpha Decay** (신호 발생 후 10초/30초/1분/3분/5분 기대수익률 소멸 속도)
2. **Optimal Stopping** (최적 청산: 일시 둔화 vs 실제 이탈 구분, *Optimal Mean Reversion / When Do Stop-Loss Rules Stop Losses*)
3. **Market Regime Detection** (상승/하락/횡보/순환매/투매 구분 및 장세별 전략·현금 선택)
4. **Optimal Execution** (시장가 vs 지정가, 지연·스프레드·시장충격·분할/일괄, *Almgren-Chriss / Gârleanu-Pedersen*)
5. **Information Diffusion** (뉴스/미국 섹터→국내 대장주→후발주 확산 시차, *Hong & Stein / Barberis-Shleifer-Vishny*)
6. **Relative Strength & Capital Rotation** (시장/섹터 대비 상대강도·자금 이동, *Industry Momentum / 52-Week High*)
7. **Trade Selection & No-Trade Zone** (매매하지 말아야 할 장/과열/비용잠식 신호 선별 및 현금 기회비용)
8. **Position Sizing & Capital Allocation** (유동성·장세 기반 1~3슬롯 비중, *Kelly / Markowitz / Volatility-Managed Portfolios*)
9. **Signal Half-Life & Persistence** (10초/30~60초/120~180초 수급 지속성·반감기, 전 시간대 강세 대기 후행성 회피)
10. **Adverse Selection & Liquidity Risk** (체결강도↑인데 안 오르는 이유, 매도벽 소화·허수·호가 공백, 2초 스냅 한계 엄수)
11. **Strategy Robustness & Adaptation** (파라미터 민감도 범위·일시 부진 vs 구조 붕괴, *Adaptive Markets / PBO / DSR*)
12. **Trade Attribution & Counterfactual Analysis** (수익·손실 원인 분해 및 미진입·탈락·대안 청산 반사실 비교, 사후 정보 금지)

- **추가 연구기관 16곳**: Oxford-Man Institute, Imperial College Mathematical Finance, CFM Research, Quantitative Brokers, Nasdaq Economic Research, CME Group Research, BIS, Robeco Research, Dimensional Fund Advisors, Winton, Aspect Capital, MSCI Research, S&P Global Research, Federal Reserve Research, CFA Institute Research.
