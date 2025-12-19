"""
AeroValue Dashboard
"""

import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import requests
from datetime import datetime

st.set_page_config(page_title="AeroValue", page_icon="✈️", layout="wide")

API_URL = "http://localhost:8000"

# Custom CSS
st.markdown("""
<style>
.metric-card {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    padding: 20px;
    border-radius: 10px;
    color: white;
}
.stTabs [data-baseweb="tab-list"] { gap: 24px; }
</style>
""", unsafe_allow_html=True)


def main():
    st.sidebar.title("✈️ AeroValue")
    st.sidebar.markdown("*AI-Powered Valuation*")
    
    page = st.sidebar.radio("Navigate", [
        "Dashboard", "Valuation", "Market Analysis", 
        "Risk Assessment", "AI Advisory", "Portfolio"
    ])
    
    if page == "Dashboard":
        show_dashboard()
    elif page == "Valuation":
        show_valuation()
    elif page == "Market Analysis":
        show_market()
    elif page == "Risk Assessment":
        show_risk()
    elif page == "AI Advisory":
        show_advisory()
    elif page == "Portfolio":
        show_portfolio()


def show_dashboard():
    st.title("📊 Dashboard")
    
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Fleet Tracked", "1,247", "+23")
    col2.metric("Total Value", "$48.5B", "+2.3%")
    col3.metric("Avg Confidence", "87%", "+1.2%")
    col4.metric("Market Sentiment", "Bullish", "↑")
    
    # Charts
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("Value Trends")
        df = pd.DataFrame({
            'Month': pd.date_range('2024-01', periods=12, freq='M'),
            'B737-800': [32, 31.5, 31.8, 32.2, 32.5, 32.3, 32.8, 33, 33.2, 33.5, 33.8, 34],
            'A321neo': [62, 63, 63.5, 64, 64.5, 65, 65.5, 66, 66.8, 67, 67.5, 68]
        })
        fig = px.line(df, x='Month', y=['B737-800', 'A321neo'], 
                      title='Market Values ($M)')
        st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        st.subheader("Fleet by Type")
        df = pd.DataFrame({
            'Type': ['B737-800', 'A320neo', 'A321neo', 'B787-9', 'Other'],
            'Count': [312, 287, 198, 145, 305]
        })
        fig = px.pie(df, values='Count', names='Type', hole=0.4)
        st.plotly_chart(fig, use_container_width=True)


def show_valuation():
    st.title("💰 Aircraft Valuation")
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.subheader("Aircraft Details")
        
        ac_type = st.selectbox("Type", [
            "B737-800", "B737 MAX 8", "A320neo", "A321neo", 
            "B787-9", "A350-900"
        ])
        reg = st.text_input("Registration", "N12345")
        year = st.number_input("Year", 2000, 2024, 2015)
        hours = st.number_input("Total Hours", 0, 100000, 32000)
        cycles = st.number_input("Total Cycles", 0, 80000, 18000)
        hrs_to_check = st.number_input("Hours to C-Check", 0, 8000, 3500)
        
        if st.button("Calculate Valuation", type="primary"):
            with st.spinner("Running AI valuation..."):
                # Mock response
                st.session_state['valuation'] = {
                    'market_value': 32_500_000,
                    'base': 35_200_000,
                    'distressed': 24_375_000,
                    'lease_rate': 276_000,
                    'confidence': 0.87,
                    'recommendation': 'HOLD'
                }
    
    with col2:
        if 'valuation' in st.session_state:
            v = st.session_state['valuation']
            
            st.markdown(f"""
            <div class="metric-card">
                <h2>${v['market_value']:,}</h2>
                <p>Current Market Value</p>
            </div>
            """, unsafe_allow_html=True)
            
            st.markdown("---")
            
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Base Value", f"${v['base']:,}")
            c2.metric("Distressed", f"${v['distressed']:,}")
            c3.metric("Lease Rate", f"${v['lease_rate']:,}/mo")
            c4.metric("Confidence", f"{v['confidence']*100:.0f}%")
            
            st.info(f"Recommendation: **{v['recommendation']}**")


def show_market():
    st.title("📈 Market Analysis")
    
    ac_type = st.selectbox("Aircraft Type", [
        "B737-800", "B737 MAX 8", "A320neo", "A321neo", "B787-9"
    ])
    
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Global Fleet", "4,989")
    col2.metric("Storage Rate", "17.8%")
    col3.metric("On Order", "3,842")
    col4.metric("Sentiment", "Bullish")
    
    # Trend chart
    df = pd.DataFrame({
        'Month': pd.date_range('2024-01', periods=12, freq='M'),
        'Value': [32, 31.5, 31.8, 32.2, 32.5, 32.3, 32.8, 33, 33.2, 33.5, 33.8, 34]
    })
    fig = px.line(df, x='Month', y='Value', title=f'{ac_type} Value Trend ($M)')
    st.plotly_chart(fig, use_container_width=True)
    
    st.subheader("Market Commentary")
    st.write("""
    The market remains well-supported with strong airline demand. 
    Limited availability of newer aircraft is keeping values stable.
    Expect continued strength through 2025.
    """)


def show_risk():
    st.title("⚠️ Risk Assessment")
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        ac_type = st.selectbox("Type", ["B737-800", "A321neo", "B787-9"])
        age = st.slider("Age (years)", 0, 25, 8)
        hours = st.number_input("Hours", 0, 100000, 32000)
        credit = st.selectbox("Operator Rating", ["AAA", "AA", "A", "BBB", "BB", "B"])
        
        if st.button("Assess Risk", type="primary"):
            st.session_state['risk'] = {
                'overall': 42,
                'asset': 35,
                'market': 30,
                'operator': 45,
                'maintenance': 55,
                'rating': 'Medium'
            }
    
    with col2:
        if 'risk' in st.session_state:
            r = st.session_state['risk']
            
            st.metric("Overall Risk Score", f"{r['overall']}/100", 
                     delta=r['rating'], delta_color="inverse")
            
            # Risk breakdown
            df = pd.DataFrame({
                'Category': ['Asset', 'Market', 'Operator', 'Maintenance'],
                'Score': [r['asset'], r['market'], r['operator'], r['maintenance']]
            })
            fig = px.bar(df, x='Category', y='Score', color='Score',
                        color_continuous_scale=['green', 'yellow', 'red'])
            st.plotly_chart(fig, use_container_width=True)


def show_advisory():
    st.title("🤖 AI Advisory")
    
    st.info("Ask questions about aircraft investments, valuations, and market conditions.")
    
    if 'messages' not in st.session_state:
        st.session_state.messages = []
    
    for msg in st.session_state.messages:
        with st.chat_message(msg['role']):
            st.write(msg['content'])
    
    if prompt := st.chat_input("Ask a question..."):
        st.session_state.messages.append({'role': 'user', 'content': prompt})
        
        with st.chat_message('user'):
            st.write(prompt)
        
        # Mock response
        response = f"Based on current market data, I'd recommend reviewing the aircraft's maintenance status before making a decision. Values for this type have been stable with 3% YoY growth."
        
        st.session_state.messages.append({'role': 'assistant', 'content': response})
        with st.chat_message('assistant'):
            st.write(response)


def show_portfolio():
    st.title("📁 Portfolio")
    
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Assets", "24")
    col2.metric("Total Value", "$892M")
    col3.metric("Monthly Lease Income", "$7.2M")
    col4.metric("Avg Age", "6.2 yrs")
    
    df = pd.DataFrame({
        'Registration': ['N12345', 'N23456', 'N34567', 'G-ABCD', 'D-EFGH'],
        'Type': ['B737-800', 'A321neo', 'B787-9', 'A320neo', 'A350-900'],
        'Age': [8, 3, 5, 4, 2],
        'Value ($M)': [32.5, 58.2, 128.5, 48.3, 142.8],
        'Lease Expires': ['2025-06', '2028-03', '2030-12', '2027-09', '2031-06']
    })
    
    st.dataframe(df, use_container_width=True)
    
    # Chart
    fig = px.pie(df, values='Value ($M)', names='Type', title='Portfolio by Type')
    st.plotly_chart(fig, use_container_width=True)


if __name__ == "__main__":
    main()
