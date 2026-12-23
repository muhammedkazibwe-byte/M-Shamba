"""M-Shamba: the farmer app (sign up / sign in) and the admin dashboard on one link."""
import base64
import json
import re
from pathlib import Path

import pandas as pd
import streamlit as st
from supabase import create_client

st.set_page_config(page_title="M-Shamba", page_icon="🌱", layout="wide")
URL, KEY = st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_ANON_KEY"]   # public (anon) key only

st.markdown("""<style>
[data-testid="stSidebar"]{background:linear-gradient(170deg,#065f46,#022c22)}
[data-testid="stSidebar"] p,[data-testid="stSidebar"] span,[data-testid="stSidebar"] div{color:#ecfdf5}
[data-testid="stSidebar"] [role="radiogroup"]{gap:8px}
[data-testid="stSidebar"] [role="radiogroup"] label{padding:12px 16px;border-radius:12px;background:rgba(255,255,255,.08);min-width:200px}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked){background:#047857;box-shadow:inset 4px 0 0 #fbbf24}
[data-testid="stSidebar"] button{background:transparent;border:1px solid #6ee7b7;width:100%}
.block-container{padding:3rem 1.5rem 1rem}
[data-testid="stMetric"]{border:1px solid rgba(5,150,105,.25);border-top:4px solid #047857;border-radius:16px;padding:14px 18px}
</style>""", unsafe_allow_html=True)
logo = next((f for f in (Path(__file__).resolve().parent / "favicon.svg", Path(__file__).resolve().parent.parent / "favicon.svg") if f.exists()), None)
img = f'<img alt="" width="52" src="data:image/svg+xml;base64,{base64.b64encode(logo.read_bytes()).decode()}">' if logo else ""
st.sidebar.markdown(f'<div style="display:flex;gap:12px;align-items:center;margin-bottom:12px">{img}<div style="font-size:21px;font-weight:700">M-Shamba</div></div>', unsafe_allow_html=True)
page = st.sidebar.radio("Menu", ["Farmer app", "Admin"], label_visibility="collapsed")
if page == "Farmer app":
    here = Path(__file__).resolve().parent
    src = next((f for f in (here / "index.html", here.parent / "index.html") if f.exists()), None)
    if src is None:
        st.error("index.html was not found. Upload it to the top level of your GitHub repo.")
        st.stop()
    # Give the farmer app the same Supabase project as the dashboard
    keys = json.dumps({"SUPABASE_URL": URL, "SUPABASE_ANON_KEY": KEY})
    app = re.sub(r"window\.MSHAMBA\s*=\s*\{.*?\};", lambda m: f"window.MSHAMBA={keys};",
                 src.read_text(encoding="utf-8"), count=1)
    # Let the farmer app fill the whole screen, especially on phones
    st.markdown("""<style>
    [data-testid="stMainBlockContainer"],.block-container{padding:3rem 0 0!important;max-width:100%!important}
    [data-testid="stMain"] [data-testid="stVerticalBlock"]{gap:0}
    [data-testid="stHeader"]{height:3rem;background:#064e3b}
    [data-testid="stHeader"] button,[data-testid="stHeader"] button *{color:#fff!important}
    [data-testid="stMain"] [data-testid="stElementContainer"]:has(style){display:none}
    iframe{display:block;width:100%!important;height:calc(100vh - 3rem)!important;height:calc(100dvh - 3rem)!important;border:0}
    [data-testid="stElementContainer"]:has(iframe){height:auto!important}
    </style>""", unsafe_allow_html=True)
    if hasattr(st, "iframe"):
        st.iframe(app, height=900)
    else:
        import streamlit.components.v1 as components
        components.html(app, height=900, scrolling=True)
    st.stop()


def sign_in():
    st.title("M-Shamba admin")
    with st.form("login"):
        email = st.text_input("Email")
        pw = st.text_input("Password", type="password")
        if st.form_submit_button("Sign in"):
            sb = create_client(URL, KEY)
            try:
                res = sb.auth.sign_in_with_password({"email": email, "password": pw})
                me = sb.table("profiles").select("role").eq("id", res.user.id).single().execute().data
                if me["role"] != "admin":
                    st.error("This account is not an admin.")
                    return
                st.session_state.sb = sb
                st.rerun()
            except Exception as e:
                st.error(f"Sign-in failed: {e}")


if "sb" not in st.session_state:
    sign_in()
    st.stop()
sb = st.session_state.sb


@st.cache_data(ttl=60)
def load(view: str) -> pd.DataFrame:
    return pd.DataFrame(sb.table(view).select("*").execute().data)


st.sidebar.button("Sign out", on_click=lambda: st.session_state.pop("sb"))
if st.sidebar.button("Refresh data"):
    st.cache_data.clear()
tab1, tab2, tab3, tab4, tab5 = st.tabs(["Overview", "Farmers", "Garden progress", "Prices", "Growth"])

farmers = load("farmer_summary")
farmers = farmers[farmers["role"] == "farmer"] if not farmers.empty else farmers
gardens = load("farmer_progress")

with tab1:
    a, b, c, d = st.columns(4)
    a.metric("Farmers signed up", len(farmers))
    b.metric("Gardens started", len(gardens))
    c.metric("Average progress", f"{gardens['percent_done'].astype(float).mean():.0f}%" if not gardens.empty else "–")
    if not gardens.empty:
        recent = pd.to_datetime(gardens["last_activity"], utc=True) > pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=7)
        d.metric("Active in last 7 days", int(recent.sum()))
        st.subheader("Gardens by crop")
        st.bar_chart(gardens["crop"].value_counts())
    if not farmers.empty:
        st.subheader("Farmers by district")
        st.bar_chart(farmers["district"].fillna("Unknown").value_counts())

with tab2:
    if farmers.empty:
        st.info("No farmers yet.")
    else:
        q = st.text_input("Search name, phone or district")
        df = farmers.drop(columns=["role", "id"])
        if q:
            df = df[df.astype(str).apply(lambda r: r.str.contains(q, case=False).any(), axis=1)]
        st.dataframe(df, use_container_width=True, hide_index=True,
                     column_config={"avg_percent": st.column_config.ProgressColumn("avg_percent", min_value=0, max_value=100, format="%d%%")})
        st.download_button("Download CSV", df.to_csv(index=False), "farmers.csv")

with tab3:
    if gardens.empty:
        st.info("No gardens yet.")
    else:
        crop = st.multiselect("Crop", sorted(gardens["crop"].unique()))
        df = gardens[gardens["crop"].isin(crop)] if crop else gardens
        df = df.drop(columns=["garden_id", "user_id"])
        st.dataframe(df, use_container_width=True, hide_index=True,
                     column_config={"percent_done": st.column_config.ProgressColumn("percent_done", min_value=0, max_value=100, format="%d%%")})
        st.download_button("Download CSV", df.to_csv(index=False), "garden_progress.csv")

with tab4:
    st.caption("Edit the market prices farmers see. 'n' is a number used for fertilizer costs (DAP, Urea, NPK rows only).")
    prices = pd.DataFrame(sb.table("prices").select("*").order("sort").execute().data)
    edited = st.data_editor(prices, num_rows="dynamic", use_container_width=True, hide_index=True, key="pe")
    if st.button("Save prices"):
        rows = []
        for r in edited.astype(object).where(edited.notna(), None).to_dict("records"):
            if r.get("id") and r.get("p"):
                r["n"] = int(r["n"]) if r.get("n") is not None else None
                r["sort"] = int(r["sort"]) if r.get("sort") is not None else 0
                rows.append(r)
        sb.table("prices").upsert(rows).execute()
        st.success(f"Saved {len(rows)} rows. Farmers see the change on their next page load.")

with tab5:
    try:
        daily, weekly = load("user_growth_daily"), load("active_farmers_weekly")
    except Exception:
        st.info("Run growth.sql in Supabase first, then press Refresh data.")
    else:
        if daily.empty:
            st.info("No farmers yet.")
        else:
            st.subheader("Total farmers")
            st.line_chart(daily.set_index("day")["total_farmers"])
            st.subheader("New farmers per day")
            st.bar_chart(daily.set_index("day")["new_farmers"])
        if not weekly.empty:
            st.subheader("Active farmers per week")
            st.bar_chart(weekly.set_index("week")["active_farmers"])
