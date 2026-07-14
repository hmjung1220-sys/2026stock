import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timedelta

# 페이지 기본 설정
st.set_page_config(
    page_title="인터랙티브 주식 분석 대시보드",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 제목 및 설명
st.title("📈 인터랙티브 주식 데이터 분석 대시보드")
st.markdown("""
야후 파이낸스(Yahoo Finance)의 실시간 데이터와 Plotly를 활용한 주식 분석 도구입니다.  
왼쪽 사이드바에서 **티커(Ticker)**와 **조회 기간**, **보조지표**를 설정해 보세요.
""")

# --- 사이드바 설정 영역 ---
st.sidebar.header("⚙️ 설정 및 옵션")

# 1. 주식 티커 입력 (기본값: 애플)
ticker = st.sidebar.text_input("주식 티커 입력 (예: AAPL, TSLA, MSFT, 005930.KS)", value="AAPL").upper()

# 2. 날짜 선택
col1, col2 = st.sidebar.columns(2)
with col1:
    start_date = st.date_input("시작일", datetime.today() - timedelta(days=365))
with col2:
    end_date = st.date_input("종료일", datetime.today())

# 3. 이동평균선(SMA) 설정
st.sidebar.subheader("🏃‍♂️ 이동평균선(SMA) 설정")
show_sma = st.sidebar.checkbox("이동평균선 표시", value=True)
sma_fast = st.sidebar.slider("단기 SMA 기간", min_value=5, max_value=50, value=20)
sma_slow = st.sidebar.slider("장기 SMA 기간", min_value=20, max_value=200, value=50)

# 4. 기술적 지표 추가 설정
st.sidebar.subheader("📊 보조 지표")
show_rsi = st.sidebar.checkbox("RSI (상대강도지수) 표시", value=True)
rsi_period = st.sidebar.slider("RSI 기간", min_value=5, max_value=30, value=14)

# --- 데이터 로드 및 가공 ---
@st.cache_data(ttl=3600)  # 1시간 동안 캐싱하여 속도 최적화
def load_data(symbol, start, end):
    data = yf.download(symbol, start=start, end=end)
    return data

try:
    with st.spinner("야후 파이낸스에서 데이터를 불러오는 중입니다..."):
        df = load_data(ticker, start_date, end_date)
    
    if df.empty:
        st.error("데이터를 찾을 수 없습니다. 티커명이나 날짜 범위를 다시 확인해 주세요.")
    else:
        # 단일 인덱스 변환 (yfinance 다중 인덱싱 이슈 방지)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.droplevel(1)
            
        # 보조지표 계산
        df[f'SMA_{sma_fast}'] = df['Close'].rolling(window=sma_fast).mean()
        df[f'SMA_{sma_slow}'] = df['Close'].rolling(window=sma_slow).mean()
        
        # RSI 계산
        delta = df['Close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=rsi_period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=rsi_period).mean()
        rs = gain / loss
        df['RSI'] = 100 - (100 / (1 + rs))

        # --- 주요 지표(Metrics) 표시 ---
        latest_price = df['Close'].iloc[-1]
        prev_price = df['Close'].iloc[-2] if len(df) > 1 else latest_price
        price_diff = latest_price - prev_price
        price_diff_pct = (price_diff / prev_price) * 100

        m_col1, m_col2, m_col3, m_col4 = st.columns(4)
        m_col1.metric("현재가 (종가 기준)", f"${latest_price:.2f}", f"{price_diff:+.2f} ({price_diff_pct:+.2f}%)")
        m_col2.metric("기간 내 최고가", f"${df['High'].max():.2f}")
        m_col3.metric("기간 내 최저가", f"${df['Low'].min():.2f}")
        m_col4.metric("평균 거래량", f"{int(df['Volume'].mean()):,}")

        # --- Plotly 인터랙티브 차트 생성 ---
        # RSI 표시 여부에 따라 서브플롯 행 수 결정
        if show_rsi:
            fig = make_subplots(rows=2, cols=1, shared_xaxes=True, 
                                vertical_spacing=0.05, row_heights=[0.7, 0.3])
        else:
            fig = make_subplots(rows=1, cols=1)

        # 1. 캔들스틱 차트 추가
        fig.add_trace(go.Candlestick(
            x=df.index,
            open=df['Open'],
            high=df['High'],
            low=df['Low'],
            close=df['Close'],
            name="주가 (Candlestick)"
        ), row=1, col=1)

        # 2. 이동평균선(SMA) 추가
        if show_sma:
            fig.add_trace(go.Scatter(x=df.index, y=df[f'SMA_{sma_fast}'], name=f'{sma_fast} SMA', line=dict(color='orange', width=1.5)), row=1, col=1)
            fig.add_trace(go.Scatter(x=df.index, y=df[f'SMA_{sma_slow}'], name=f'{sma_slow} SMA', line=dict(color='blue', width=1.5)), row=1, col=1)

        # 3. RSI 보조지표 추가
        if show_rsi:
            fig.add_trace(go.Scatter(x=df.index, y=df['RSI'], name="RSI", line=dict(color='purple', width=1.5)), row=2, col=1)
            # RSI 과매수/과매도 가이드라인
            fig.add_hline(y=70, line_dash="dash", line_color="red", annotation_text="과매수 (70)", row=2, col=1)
            fig.add_hline(y=30, line_dash="dash", line_color="green", annotation_text="과매도 (30)", row=2, col=1)
            fig.update_yaxes(range=[10, 90], row=2, col=1)

        # 레이아웃 스타일 설정
        fig.update_layout(
            title=f"{ticker} 주가 분석 차트",
            yaxis_title="가격 (USD)",
            xaxis_rangeslider_visible=False, # 하단 기본 슬라이더는 깔끔함을 위해 제거
            height=650,
            template="plotly_dark", # 다크모드로 멋지게 연출
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        if show_rsi:
            fig.update_yaxes(title_text="RSI 수치", row=2, col=1)

        # 스트림릿에 차트 렌더링
        st.plotly_chart(fig, use_container_width=True)

        # --- 데이터 테이블 표시 ---
        st.subheader("📋 최근 주가 데이터")
        st.dataframe(df.tail(10).style.format("{:.2f}"), use_container_width=True)

except Exception as e:
    st.error(f"오류가 발생했습니다: {e}")
    st.info("올바른 티커명을 입력했는지 확인해 주세요. (예: Apple은 AAPL, 테슬라는 TSLA, 삼성전자는 005930.KS)")
