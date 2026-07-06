"""
============================================================
 Smart Asset Tracking Dashboard — Streamlit + Plotly
============================================================
 Connects to the SAME Google Apps Script endpoint used by your
 ESP32 (the /exec URL). No need to publish your Sheet as CSV --
 this reads the JSON your Apps Script already serves.

 RUN LOCALLY:
   pip install -r requirements.txt
   streamlit run streamlit_dashboard.py

 DEPLOY FOR FREE (shareable public link):
   1. Push this file + requirements.txt to a GitHub repo.
   2. Go to https://share.streamlit.io -> "New app".
   3. Point it at your repo/branch/this file.
   4. Deploy. You get a public URL like
      https://your-app-name.streamlit.app
============================================================
"""

import time
from datetime import datetime

import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import requests
import streamlit as st

# ==========================================
# PAGE CONFIG
# ==========================================
st.set_page_config(
    page_title="Asset Tracking Console",
    page_icon="🛰️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ==========================================
# THEME / STYLING
# Dark "security console" theme -- matches the HTML dashboard
# you already have, so the whole project feels like one product.
# ==========================================
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;600;700&family=IBM+Plex+Sans:wght@400;500;600&display=swap');

html, body, [class*="css"]  {
    font-family: 'IBM Plex Sans', sans-serif;
}

.stApp {
    background: radial-gradient(ellipse at top left, rgba(46,204,113,0.05), transparent 45%),
                radial-gradient(ellipse at bottom right, rgba(255,65,54,0.05), transparent 45%),
                #0B0F0E;
    color: #DCE3E1;
}

section[data-testid="stSidebar"] {
    background-color: #12181A;
    border-right: 1px solid #22302E;
}

h1, h2, h3 {
    font-family: 'IBM Plex Mono', monospace !important;
    letter-spacing: 0.02em;
}

.eyebrow {
    font-family: 'IBM Plex Mono', monospace;
    font-size: 11px;
    letter-spacing: 0.18em;
    color: #6B7876;
    text-transform: uppercase;
    margin-bottom: 4px;
}

/* KPI cards */
.kpi-card {
    background: #12181A;
    border: 1px solid #22302E;
    border-left: 3px solid #6B7876;
    border-radius: 6px;
    padding: 16px 18px;
    margin-bottom: 6px;
}
.kpi-card.safe { border-left-color: #2ECC71; }
.kpi-card.alert { border-left-color: #FF4136; }
.kpi-card.info { border-left-color: #E8A33D; }

.kpi-label {
    font-family: 'IBM Plex Mono', monospace;
    font-size: 10px;
    letter-spacing: 0.14em;
    color: #6B7876;
    text-transform: uppercase;
    margin-bottom: 6px;
}
.kpi-value {
    font-family: 'IBM Plex Mono', monospace;
    font-size: 24px;
    font-weight: 700;
    color: #DCE3E1;
}
.kpi-value.safe { color: #2ECC71; }
.kpi-value.alert { color: #FF4136; }

.alert-banner {
    padding: 14px 20px;
    border-radius: 8px;
    font-family: 'IBM Plex Mono', monospace;
    font-weight: 600;
    margin-bottom: 18px;
    border: 1px solid;
}
.alert-banner.alert {
    background: rgba(255,65,54,0.12);
    border-color: #FF4136;
    color: #FF4136;
}
.alert-banner.safe {
    background: rgba(46,204,113,0.1);
    border-color: #2ECC71;
    color: #2ECC71;
}

/* Dataframe */
[data-testid="stDataFrame"] {
    border: 1px solid #22302E;
    border-radius: 6px;
}
</style>
""", unsafe_allow_html=True)

# ==========================================
# SIDEBAR — CONNECTION CONFIG
# ==========================================
st.sidebar.markdown("### 🛰️ ASSET TRACKER")
st.sidebar.markdown("---")

default_url = st.session_state.get("script_url", "")
script_url = st.sidebar.text_input(
    "Apps Script URL (ends in /exec)",
    value=default_url,
    placeholder="https://script.google.com/macros/s/.../exec",
)
st.session_state["script_url"] = script_url

row_limit = st.sidebar.slider("Rows to load", min_value=20, max_value=1000, value=200, step=20)

st.sidebar.markdown("---")
auto_refresh = st.sidebar.checkbox("Auto-refresh", value=False)
refresh_seconds = st.sidebar.slider("Refresh every (seconds)", 5, 60, 10, disabled=not auto_refresh)

if st.sidebar.button("🔄 Refresh now", use_container_width=True):
    st.cache_data.clear()
    st.rerun()

st.sidebar.markdown("---")
st.sidebar.caption(f"Last checked: {datetime.now().strftime('%H:%M:%S')}")

# ==========================================
# DATA LOADING
# ==========================================
@st.cache_data(ttl=5, show_spinner=False)
def load_data(url: str, limit: int) -> pd.DataFrame:
    resp = requests.get(f"{url}?limit={limit}", timeout=10)
    resp.raise_for_status()
    payload = resp.json()
    df = pd.DataFrame(payload.get("rows", []))
    if not df.empty:
        df["time"] = pd.to_datetime(df["time"], errors="coerce")
        for col in ["distance", "ax", "ay", "az"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        df = df.sort_values("time").reset_index(drop=True)
    return df


def classify(status: str) -> str:
    s = str(status).upper()
    if "THEFT" in s or "DENIED" in s or "ALARM" in s:
        return "alert"
    if "GRANTED" in s or "RETURNED" in s or "SAFE" in s:
        return "safe"
    return "info"


# ==========================================
# HEADER
# ==========================================
st.markdown('<div class="eyebrow">ESP32 · RFID · ADXL345 · HC-SR04 · GOOGLE SHEETS</div>', unsafe_allow_html=True)
st.title("ASSET TRACKING CONSOLE")

if not script_url:
    st.warning("👈 Paste your Google Apps Script `/exec` URL in the sidebar to connect.")
    st.stop()

try:
    with st.spinner("Fetching latest data..."):
        df = load_data(script_url, row_limit)
except Exception as e:
    st.error(f"Could not reach your script. Check the URL and that it's deployed with 'Anyone' access.\n\nDetails: {e}")
    st.stop()

if df.empty:
    st.info("No log rows yet. Trigger your sensors, or send a test row, then click Refresh.")
    st.stop()

latest = df.iloc[-1]
cls = classify(latest["status"])

# ==========================================
# ALERT BANNER
# ==========================================
if cls == "alert":
    st.markdown(
        f'<div class="alert-banner alert">🚨 {latest["status"]} — {latest["time"]}</div>',
        unsafe_allow_html=True,
    )
elif cls == "safe":
    st.markdown(
        f'<div class="alert-banner safe">✅ {latest["status"]} — {latest["time"]}</div>',
        unsafe_allow_html=True,
    )

# ==========================================
# KPI CARDS
# ==========================================
c1, c2, c3, c4 = st.columns(4)

with c1:
    st.markdown(f"""
    <div class="kpi-card {cls}">
        <div class="kpi-label">Latest Status</div>
        <div class="kpi-value {cls}">{latest['status']}</div>
    </div>
    """, unsafe_allow_html=True)

with c2:
    st.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-label">Last RFID UID</div>
        <div class="kpi-value">{latest.get('uid', '—')}</div>
    </div>
    """, unsafe_allow_html=True)

with c3:
    dist_val = f"{latest['distance']:.1f} cm" if pd.notna(latest.get('distance')) else "—"
    st.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-label">Distance</div>
        <div class="kpi-value">{dist_val}</div>
    </div>
    """, unsafe_allow_html=True)

with c4:
    st.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-label">Total Events Logged</div>
        <div class="kpi-value">{len(df)}</div>
    </div>
    """, unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ==========================================
# GAUGE + DISTANCE CHART
# ==========================================
col_gauge, col_dist = st.columns([1, 2])

with col_gauge:
    st.markdown("##### Distance Gauge")
    gauge_val = float(latest["distance"]) if pd.notna(latest.get("distance")) else 0
    fig_gauge = go.Figure(go.Indicator(
        mode="gauge+number",
        value=gauge_val,
        number={"suffix": " cm", "font": {"color": "#DCE3E1", "family": "IBM Plex Mono"}},
        gauge={
            "axis": {"range": [0, 150], "tickcolor": "#6B7876"},
            "bar": {"color": "#FF4136" if cls == "alert" else "#2ECC71"},
            "bgcolor": "#12181A",
            "borderwidth": 1,
            "bordercolor": "#22302E",
            "steps": [
                {"range": [0, 20], "color": "rgba(46,204,113,0.15)"},
                {"range": [20, 150], "color": "rgba(232,163,61,0.08)"},
            ],
        },
    ))
    fig_gauge.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font_color="#DCE3E1",
        height=280,
        margin=dict(l=20, r=20, t=30, b=10),
    )
    st.plotly_chart(fig_gauge, use_container_width=True)

with col_dist:
    st.markdown("##### Distance Over Time (cm)")
    fig_dist = px.area(df, x="time", y="distance")
    fig_dist.update_traces(line_color="#E8A33D", fillcolor="rgba(232,163,61,0.1)")
    fig_dist.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font_color="#DCE3E1",
        height=280,
        margin=dict(l=20, r=20, t=10, b=10),
        xaxis=dict(gridcolor="#22302E"),
        yaxis=dict(gridcolor="#22302E", title="cm"),
    )
    st.plotly_chart(fig_dist, use_container_width=True)

# ==========================================
# ACCELEROMETER CHART
# ==========================================
st.markdown("##### Accelerometer (m/s²)")
fig_accel = go.Figure()
for axis, color in [("ax", "#2ECC71"), ("ay", "#5DADE2"), ("az", "#FF4136")]:
    if axis in df.columns:
        fig_accel.add_trace(go.Scatter(
            x=df["time"], y=df[axis], mode="lines", name=axis.upper(),
            line=dict(color=color, width=1.5),
        ))
fig_accel.update_layout(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font_color="#DCE3E1",
    height=280,
    margin=dict(l=20, r=20, t=10, b=10),
    xaxis=dict(gridcolor="#22302E"),
    yaxis=dict(gridcolor="#22302E"),
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
)
st.plotly_chart(fig_accel, use_container_width=True)

# ==========================================
# EVENT LOG TABLE
# ==========================================
st.markdown("##### Event Log")

status_filter = st.multiselect(
    "Filter by status",
    options=sorted(df["status"].dropna().unique().tolist()),
    default=[],
    placeholder="All statuses",
)

table_df = df.sort_values("time", ascending=False).reset_index(drop=True)
if status_filter:
    table_df = table_df[table_df["status"].isin(status_filter)]

st.dataframe(
    table_df,
    use_container_width=True,
    height=360,
    column_config={
        "time": st.column_config.DatetimeColumn("Time", format="YYYY-MM-DD HH:mm:ss"),
        "uid": "RFID UID",
        "status": "Status",
        "distance": st.column_config.NumberColumn("Distance (cm)", format="%.2f"),
        "ax": st.column_config.NumberColumn("AX", format="%.2f"),
        "ay": st.column_config.NumberColumn("AY", format="%.2f"),
        "az": st.column_config.NumberColumn("AZ", format="%.2f"),
    },
)

csv = table_df.to_csv(index=False).encode("utf-8")
st.download_button("⬇ Download as CSV", csv, "asset_tracker_log.csv", "text/csv")

st.caption("Data refreshes from your Google Sheet via the Apps Script endpoint · built with Streamlit + Plotly")

# ==========================================
# AUTO-REFRESH
# ==========================================
if auto_refresh:
    time.sleep(refresh_seconds)
    st.rerun()
