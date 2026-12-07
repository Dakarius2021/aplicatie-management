import io
import unicodedata
import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go

# ---------------------------------------------------------
# CONFIGURARE PAGINĂ
# ---------------------------------------------------------
st.set_page_config(
    page_title="Evaluare Lunară Secție — Dashboard Manager",
    page_icon="📊",
    layout="wide"
)

st.markdown("""
<style>
    .block-container {padding-top: 1.5rem; padding-bottom: 2rem;}
    .card-good {
        background-color: #ECFDF5;
        border-left: 5px solid #10B981;
        padding: 10px 14px;
        border-radius: 6px;
        margin-bottom: 8px;
    }
    .card-bad {
        background-color: #FEF2F2;
        border-left: 5px solid #EF4444;
        padding: 10px 14px;
        border-radius: 6px;
        margin-bottom: 8px;
    }
    .card-title {font-weight: 700; font-size: 0.98rem; margin-bottom: 2px; color: #1E293B;}
    .card-sub {font-size: 0.88rem; color: #475569;}
    .catalog-item {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 6px;
        padding: 8px 12px;
        margin-bottom: 6px;
    }
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------
# DEFINIȚIA INDICATORILOR STANDARD
# ---------------------------------------------------------
INDICATORS_CONFIG = {
    "grad_ocupare_proc": {
        "label": "Grad de ocupare paturi",
        "unit": "%",
        "domain": "Activitate",
        "higher_is_better": True,
        "decimals": 1
    },
    "dms_zile": {
        "label": "Durata medie de spitalizare (DMS)",
        "unit": " zile",
        "domain": "Activitate",
        "higher_is_better": False,
        "decimals": 1
    },
    "spitalizare_zi_proc": {
        "label": "Ponderea spitalizării de zi",
        "unit": "%",
        "domain": "Activitate",
        "higher_is_better": True,
        "decimals": 1
    },
    "icm": {
        "label": "Indice complexitate cazuri (ICM)",
        "unit": "",
        "domain": "Activitate",
        "higher_is_better": True,
        "decimals": 2
    },
    "reinternari_30z_proc": {
        "label": "Reinternări neprogramate (30 zile)",
        "unit": "%",
        "domain": "Calitate & Siguranță",
        "higher_is_better": False,
        "decimals": 1
    },
    "rata_iaam_proc": {
        "label": "Rata IAAM (infecții nosocomiale)",
        "unit": "%",
        "domain": "Calitate & Siguranță",
        "higher_is_better": False,
        "decimals": 1
    },
    "cost_mediu_caz_ron": {
        "label": "Cost mediu pe caz externat",
        "unit": " RON",
        "domain": "Financiar",
        "higher_is_better": False,
        "decimals": 0
    },
    "satisfactie_pacienti_proc": {
        "label": "Satisfacția pacienților",
        "unit": "%",
        "domain": "Calitate & Siguranță",
        "higher_is_better": True,
        "decimals": 1
    },
    "personal_ocupat_proc": {
        "label": "Grad ocupare posturi personal",
        "unit": "%",
        "domain": "Resurse Umane",
        "higher_is_better": True,
        "decimals": 1
    }
}

DEFAULT_ACTIVE = [
    "grad_ocupare_proc",
    "dms_zile",
    "reinternari_30z_proc",
    "rata_iaam_proc",
    "cost_mediu_caz_ron"
]

def normalize_col(name: str) -> str:
    nfkd = unicodedata.normalize("NFKD", str(name).strip().lower())
    clean = "".join(c for c in nfkd if not unicodedata.combining(c))
    return clean.replace(" ", "_").replace("-", "_")

def get_demo_data() -> pd.DataFrame:
    return pd.DataFrame({
        "Luna": ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"],
        "Grad_ocupare_proc": [69.0, 71.5, 70.0, 74.5, 77.0, 79.0],
        "DMS_zile": [5.9, 5.7, 5.5, 5.2, 5.0, 4.8],
        "Spitalizare_zi_proc": [24.0, 26.5, 28.0, 30.5, 32.0, 34.0],
        "ICM": [1.32, 1.35, 1.36, 1.39, 1.42, 1.44],
        "Reinternari_30z_proc": [7.4, 7.6, 8.0, 8.5, 9.1, 9.6],
        "Rata_IAAM_proc": [1.9, 1.8, 1.6, 1.4, 1.2, 1.1],
        "Cost_mediu_caz_RON": [3450, 3510, 3620, 3710, 3820, 3890],
        "Satisfactie_pacienti_proc": [81.0, 83.0, 84.5, 86.0, 87.5, 89.0],
        "Personal_ocupat_proc": [88.0, 87.0, 85.0, 83.0, 81.5, 80.0],
    })

def create_template_bytes() -> bytes:
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        get_demo_data().to_excel(writer, index=False, sheet_name="Date_Lunare")
    return buffer.getvalue()

def load_excel(uploaded_file) -> pd.DataFrame:
    xls = pd.ExcelFile(uploaded_file)
    sheet = "Date_Lunare" if "Date_Lunare" in xls.sheet_names else xls.sheet_names[0]
    df = pd.read_excel(xls, sheet_name=sheet)
    return df.dropna(how="all")

# ---------------------------------------------------------
# SIDEBAR — ÎNCĂRCARE EXCEL & INTERVAL
# ---------------------------------------------------------
st.sidebar.title("📊 Evaluare Secție")

st.sidebar.download_button(
    label="📥 Descarcă model Excel (.xlsx)",
    data=create_template_bytes(),
    file_name="evaluare_sectie_lunar.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    use_container_width=True
)

uploaded = st.sidebar.file_uploader(
    "Încarcă Excel-ul lunar al secției:",
    type=["xlsx", "xls"]
)

if uploaded is not None:
    try:
        raw_df = load_excel(uploaded)
        sursa = "Excel încărcat de utilizator"
        st.sidebar.success(f"Încărcat cu succes ({len(raw_df)} luni).")
    except Exception as e:
        st.sidebar.error(f"Eroare la citirea fișierului: {e}")
        raw_df = get_demo_data()
        sursa = "Date demonstrative"
else:
    raw_df = get_demo_data()
    sursa = "Date demonstrative (6 luni)"
    st.sidebar.caption("Rulează pe datele demo. Încarcă Excel-ul tău pentru a vedea evoluția propriei secții.")

# Normalizare coloane și detectare automată a tuturor indicatorilor din fișier
norm_map = {normalize_col(c): c for c in raw_df.columns}
luna_col = next((orig for norm, orig in norm_map.items() if "lun" in norm or "dat" in norm or "perioad" in norm), raw_df.columns[0])
luna_norm = normalize_col(luna_col)

available_config = {}
for norm, orig in norm_map.items():
    if norm == luna_norm:
        continue
    if norm in INDICATORS_CONFIG:
        available_config[norm] = INDICATORS_CONFIG[norm]
    else:
        # Coloană suplimentară adăugată în Excel
        if pd.to_numeric(raw_df[orig], errors="coerce").notna().sum() >= 2:
            available_config[norm] = {
                "label": str(orig).replace("_", " ").strip(),
                "unit": "",
                "domain": "Personalizat",
                "higher_is_better": True,
                "decimals": 1
            }

available_keys = list(available_config.keys())

# Inițializare stare indicatori activi în dashboard
if "active_indicators" not in st.session_state:
    st.session_state.active_indicators = [k for k in DEFAULT_ACTIVE if k in available_keys] or available_keys[:5]

# Curățăm cheile care nu mai există dacă s-a schimbat Excel-ul
st.session_state.active_indicators = [k for k in st.session_state.active_indicators if k in available_keys]

df = raw_df.copy()
df["_luna_str"] = df[luna_col].astype(str).str.strip()

if len(df) < 2:
    st.error("Fișierul trebuie să conțină cel puțin 2 luni pentru a putea compara evoluția.")
    st.stop()

luni_disponibile = df["_luna_str"].tolist()
st.sidebar.divider()
st.sidebar.subheader("Interval de comparație")
luna_start = st.sidebar.selectbox("Luna de referință (început):", luni_disponibile, index=0)
luna_end = st.sidebar.selectbox("Luna evaluată (final):", luni_disponibile, index=len(luni_disponibile) - 1)

# ---------------------------------------------------------
# CALCUL COMPARAȚIE DOAR PENTRU INDICATORII ACTIVI
# ---------------------------------------------------------
row_start = df[df["_luna_str"] == luna_start].iloc[0]
row_end = df[df["_luna_str"] == luna_end].iloc[0]

results = []
for key in st.session_state.active_indicators:
    cfg = available_config[key]
    orig_col = norm_map[key]
    v_start = pd.to_numeric(row_start[orig_col], errors="coerce")
    v_end = pd.to_numeric(row_end[orig_col], errors="coerce")
    if pd.isna(v_start) or pd.isna(v_end):
        continue

    diff = v_end - v_start
    pct_change = (diff / v_start * 100.0) if v_start != 0 else 0.0
    score_pct = pct_change if cfg["higher_is_better"] else -pct_change

    if abs(diff) < 1e-6:
        status = "Stabil"
    elif score_pct > 0:
        status = "Îmbunătățit"
    else:
        status = "Înrăutățit"

    results.append({
        "key": key,
        "orig_col": orig_col,
        "Indicator": cfg["label"],
        "Domeniu": cfg["domain"],
        "Unitate": cfg["unit"],
        "Decimals": cfg["decimals"],
        "Start": v_start,
        "End": v_end,
        "Diff": diff,
        "PctChange": pct_change,
        "ScorePct": score_pct,
        "Status": status
    })

res_df = pd.DataFrame(results)

def fmt_val(val, dec, unit):
    if dec == 0:
        return f"{val:,.0f}{unit}"
    return f"{val:.{dec}f}{unit}"

# ---------------------------------------------------------
# HEADER & SUMAR EXECUTIV
# ---------------------------------------------------------
st.title("Evaluare Lunară Secție — Panou de Control Manager")
st.caption(
    f"Sursă: **{sursa}** | Comparație: **{luna_start}** → **{luna_end}** | "
    f"Indicatori activi în dashboard: **{len(st.session_state.active_indicators)} / {len(available_keys)}**"
)

if res_df.empty:
    st.info("👇 Nu ai niciun indicator activ în dashboard. Apasă **➕** în lista de indicatori de mai jos pentru a-i adăuga.")
else:
    n_good = int((res_df["Status"] == "Îmbunătățit").sum())
    n_bad = int((res_df["Status"] == "Înrăutățit").sum())
    n_same = int((res_df["Status"] == "Stabil").sum())

    k1, k2, k3 = st.columns(3)
    k1.metric("✅ Indicatori îmbunătățiți", f"{n_good}")
    k2.metric("🔻 Indicatori înrăutățiți", f"{n_bad}")
    k3.metric("➖ Indicatori stabili", f"{n_same}")

    # Alertă automată: Indicatori în perechi (DMS vs. Reinternări)
    if {"dms_zile", "reinternari_30z_proc"}.issubset(set(res_df["key"])):
        dms_diff = res_df.loc[res_df["key"] == "dms_zile", "Diff"].iloc[0]
        reint_diff = res_df.loc[res_df["key"] == "reinternari_30z_proc", "Diff"].iloc[0]
        if dms_diff < 0 and reint_diff > 0:
            st.warning(
                f"⚠️ **Atenție — Indicatori în perechi:** Durata medie de spitalizare (DMS) a scăzut cu **{abs(dms_diff):.1f} zile**, "
                f"dar reinternările la 30 de zile au crescut cu **+{reint_diff:.1f} puncte procentuale**. "
                "Verificați dacă nu apar externări premature!"
            )

    st.divider()

    # ---------------------------------------------------------
    # SECȚIUNEA 1: CE S-A ÎMBUNĂTĂȚIT VS. CE S-A ÎNRĂUTĂȚIT (cu buton ✕)
    # ---------------------------------------------------------
    col_left, col_right = st.columns(2)

    with col_left:
        st.subheader("✅ Ce s-a îmbunătățit")
        good_df = res_df[res_df["Status"] == "Îmbunătățit"].sort_values("ScorePct", ascending=False)
        if good_df.empty:
            st.info("Niciun indicator îmbunătățit printre cei activi.")
        else:
            for _, r in good_df.iterrows():
                s_str = fmt_val(r["Start"], r["Decimals"], r["Unitate"])
                e_str = fmt_val(r["End"], r["Decimals"], r["Unitate"])
                sign = "+" if r["Diff"] > 0 else ""
                d_str = fmt_val(r["Diff"], r["Decimals"], r["Unitate"])
                c_card, c_btn = st.columns([8, 1])
                with c_card:
                    st.markdown(
                        f"""
                        <div class="card-good">
                            <div class="card-title">{r['Indicator']} <span style="font-weight:400; font-size:0.83rem; color:#059669;">({r['Domeniu']})</span></div>
                            <div class="card-sub">{s_str} → <b>{e_str}</b>  |  Variație: <b>{sign}{d_str}</b> ({r['PctChange']:+.1f}%)</div>
                        </div>
                        """,
                        unsafe_allow_html=True
                    )
                with c_btn:
                    if st.button("✕", key=f"rm_top_{r['key']}", help="Scoate din dashboard"):
                        st.session_state.active_indicators.remove(r["key"])
                        st.rerun()

    with col_right:
        st.subheader("🔻 Ce s-a înrăutățit")
        bad_df = res_df[res_df["Status"] == "Înrăutățit"].sort_values("ScorePct", ascending=True)
        if bad_df.empty:
            st.success("Niciun indicator înrăutățit printre cei activi!")
        else:
            for _, r in bad_df.iterrows():
                s_str = fmt_val(r["Start"], r["Decimals"], r["Unitate"])
                e_str = fmt_val(r["End"], r["Decimals"], r["Unitate"])
                sign = "+" if r["Diff"] > 0 else ""
                d_str = fmt_val(r["Diff"], r["Decimals"], r["Unitate"])
                c_card, c_btn = st.columns([8, 1])
                with c_card:
                    st.markdown(
                        f"""
                        <div class="card-bad">
                            <div class="card-title">{r['Indicator']} <span style="font-weight:400; font-size:0.83rem; color:#DC2626;">({r['Domeniu']})</span></div>
                            <div class="card-sub">{s_str} → <b>{e_str}</b>  |  Variație: <b>{sign}{d_str}</b> ({r['PctChange']:+.1f}%)</div>
                        </div>
                        """,
                        unsafe_allow_html=True
                    )
                with c_btn:
                    if st.button("✕", key=f"rm_top_{r['key']}", help="Scoate din dashboard"):
                        st.session_state.active_indicators.remove(r["key"])
                        st.rerun()

    st.divider()

    # ---------------------------------------------------------
    # SECȚIUNEA 2: GRAFIC DIVERGENT & TREND LUNAR
    # ---------------------------------------------------------
    col_g1, col_g2 = st.columns([1.15, 1.0])

    with col_g1:
        st.subheader("Harta evoluției (activi)")
        chart_df = res_df.sort_values("ScorePct", ascending=True)
        colors = ["#10B981" if v > 0 else ("#EF4444" if v < 0 else "#94A3B8") for v in chart_df["ScorePct"]]

        fig_div = go.Figure(go.Bar(
            y=chart_df["Indicator"],
            x=chart_df["ScorePct"],
            orientation="h",
            marker_color=colors,
            text=[f"{v:+.1f}%" for v in chart_df["ScorePct"]],
            textposition="outside"
        ))
        fig_div.add_vline(x=0, line_width=2, line_color="#334155")
        fig_div.update_layout(
            xaxis_title="Schimbare relativă (+ = Îmbunătățire, - = Înrăutățire)",
            height=max(300, len(chart_df) * 44),
            margin=dict(t=15, b=35, l=10, r=40)
        )
        st.plotly_chart(fig_div, use_container_width=True)

    with col_g2:
        st.subheader("Evoluția lună de lună")
        ind_ales = st.selectbox("Alege indicatorul de urmărit:", res_df["Indicator"].tolist())
        sel_row = res_df[res_df["Indicator"] == ind_ales].iloc[0]
        col_data = sel_row["orig_col"]
        line_color = "#10B981" if sel_row["Status"] == "Îmbunătățit" else ("#EF4444" if sel_row["Status"] == "Înrăutățit" else "#475569")

        fig_trend = go.Figure()
        fig_trend.add_trace(go.Scatter(
            x=df["_luna_str"],
            y=pd.to_numeric(df[col_data], errors="coerce"),
            mode="lines+markers+text",
            text=pd.to_numeric(df[col_data], errors="coerce").round(sel_row["Decimals"]).astype(str),
            textposition="top center",
            line=dict(color=line_color, width=3),
            marker=dict(size=8)
        ))
        fig_trend.update_layout(
            xaxis_title="Luna",
            yaxis_title=f"Valoare ({sel_row['Unitate'].strip() or 'indice'})",
            height=300,
            margin=dict(t=25, b=30)
        )
        st.plotly_chart(fig_trend, use_container_width=True)

# ---------------------------------------------------------
# SECȚIUNEA 3: CATALOGUL COMPLET DE INDICATORI (+ / -)
# ---------------------------------------------------------
st.divider()
h_col1, h_col2, h_col3 = st.columns([5, 1.3, 1.3])
with h_col1:
    st.subheader("📚 Toți indicatorii disponibili (Adaugă / Scoate din dashboard)")
with h_col2:
    if st.button("➕ Adaugă toți", use_container_width=True):
        st.session_state.active_indicators = list(available_keys)
        st.rerun()
with h_col3:
    if st.button("🗑️ Scoate toți", use_container_width=True):
        st.session_state.active_indicators = []
        st.rerun()

st.caption("Apasă **➕** ca să adaugi un indicator în dashboard-ul de sus sau **➖** ca să îl scoți.")

cols_grid = st.columns(3)
for idx, key in enumerate(available_keys):
    cfg = available_config[key]
    is_active = key in st.session_state.active_indicators
    sens_txt = "↑ mai mare = mai bine" if cfg["higher_is_better"] else "↓ mai mic = mai bine"

    with cols_grid[idx % 3]:
        c_info, c_act = st.columns([4.2, 1.3])
        with c_info:
            badge = "🟢 Activ" if is_active else "⚪ Neafișat"
            st.markdown(
                f"""
                <div class="catalog-item">
                    <div class="card-title">{cfg['label']}</div>
                    <div class="card-sub">{cfg['domain']}  •  {badge}<br><span style="font-size:0.78rem; color:#64748B;">{sens_txt}</span></div>
                </div>
                """,
                unsafe_allow_html=True
            )
        with c_act:
            st.write("")  # aliniere verticală
            if is_active:
                if st.button("➖", key=f"cat_rm_{key}", help="Scoate din dashboard", use_container_width=True):
                    st.session_state.active_indicators.remove(key)
                    st.rerun()
            else:
                if st.button("➕", key=f"cat_add_{key}", help="Adaugă în dashboard", use_container_width=True):
                    st.session_state.active_indicators.append(key)
                    st.rerun()
