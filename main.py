import io
import unicodedata
import streamlit as st
import pandas as pd
import plotly.graph_objects as go

# ---------------------------------------------------------
# CONFIGURARE PAGINĂ
# ---------------------------------------------------------
st.set_page_config(
    page_title="Evaluare Secție Cardiologie — Dashboard Manager",
    page_icon="❤️",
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
    .card-title {font-weight: 700; font-size: 0.96rem; margin-bottom: 2px; color: #1E293B;}
    .card-sub {font-size: 0.86rem; color: #475569;}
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
# INDICATORI SPECIFICI — SECȚIE DE CARDIOLOGIE
# ---------------------------------------------------------
INDICATORS_CONFIG = {
    # 1. Activitate & Flux
    "grad_ocupare_paturi_proc": {
        "label": "Grad de ocupare paturi",
        "unit": "%", "domain": "1. Activitate & Flux", "higher_is_better": True, "decimals": 1
    },
    "dms_zile": {
        "label": "Durata medie de spitalizare (DMS)",
        "unit": " zile", "domain": "1. Activitate & Flux", "higher_is_better": False, "decimals": 1
    },
    "icm_sectie": {
        "label": "Indice complexitate cazuri (ICM)",
        "unit": "", "domain": "1. Activitate & Flux", "higher_is_better": True, "decimals": 2
    },
    "spitalizare_zi_proc": {
        "label": "Ponderea spitalizării de zi (Holter, eco, evaluări)",
        "unit": "%", "domain": "1. Activitate & Flux", "higher_is_better": True, "decimals": 1
    },
    "externari_inainte_ora_12_proc": {
        "label": "Externări efectuate înainte de ora 12",
        "unit": "%", "domain": "1. Activitate & Flux", "higher_is_better": True, "decimals": 1
    },
    # 2. Calitate & Siguranță Clinică (Cardiologie)
    "door_to_balloon_stemi_min": {
        "label": "Timp Door-to-Balloon (PCI primar STEMI)",
        "unit": " min", "domain": "2. Calitate & Siguranță Clinică", "higher_is_better": False, "decimals": 0
    },
    "reinternari_30z_ic_proc": {
        "label": "Reinternări neprogramate la 30 zile (Insuf. Cardiacă)",
        "unit": "%", "domain": "2. Calitate & Siguranță Clinică", "higher_is_better": False, "decimals": 1
    },
    "mortalitate_sectie_proc": {
        "label": "Rata mortalității intraspitalicești pe secție",
        "unit": "%", "domain": "2. Calitate & Siguranță Clinică", "higher_is_better": False, "decimals": 1
    },
    "rata_iaam_sectie_proc": {
        "label": "Rata IAAM pe secție",
        "unit": "%", "domain": "2. Calitate & Siguranță Clinică", "higher_is_better": False, "decimals": 1
    },
    "terapie_optima_externare_gdmt_proc": {
        "label": "Terapie optimă prescrisă la externare (GDMT)",
        "unit": "%", "domain": "2. Calitate & Siguranță Clinică", "higher_is_better": True, "decimals": 1
    },
    "satisfactie_pacienti_proc": {
        "label": "Satisfacția pacienților",
        "unit": "%", "domain": "2. Calitate & Siguranță Clinică", "higher_is_better": True, "decimals": 1
    },
    # 3. Economico-Financiar (Secție)
    "cost_mediu_caz_ron": {
        "label": "Cost mediu pe caz externat",
        "unit": " RON", "domain": "3. Economico-Financiar", "higher_is_better": False, "decimals": 0
    },
    "cost_mediu_zi_ron": {
        "label": "Cost mediu pe zi de spitalizare",
        "unit": " RON", "domain": "3. Economico-Financiar", "higher_is_better": False, "decimals": 0
    },
    "cheltuieli_med_mat_sanitare_proc": {
        "label": "Cheltuieli medicamente & materiale (stenturi/catetere)",
        "unit": "%", "domain": "3. Economico-Financiar", "higher_is_better": False, "decimals": 1
    },
    # 4. Resurse Umane (Secție)
    "grad_ocupare_posturi_proc": {
        "label": "Grad ocupare posturi personal (medici + asistenți)",
        "unit": "%", "domain": "4. Resurse Umane", "higher_is_better": True, "decimals": 1
    },
    "cazuri_externate_per_medic": {
        "label": "Nr. mediu pacienți externați / medic / lună",
        "unit": "", "domain": "4. Resurse Umane", "higher_is_better": True, "decimals": 0
    }
}

DEFAULT_ACTIVE = [
    "dms_zile",
    "door_to_balloon_stemi_min",
    "reinternari_30z_ic_proc",
    "terapie_optima_externare_gdmt_proc",
    "cost_mediu_caz_ron",
    "grad_ocupare_posturi_proc",
]

def normalize_col(name: str) -> str:
    nfkd = unicodedata.normalize("NFKD", str(name).strip().lower())
    clean = "".join(c for c in nfkd if not unicodedata.combining(c))
    return clean.replace(" ", "_").replace("-", "_")

def get_demo_data() -> pd.DataFrame:
    return pd.DataFrame({
        "Luna": ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"],
        "Grad_ocupare_paturi_proc": [76.0, 78.5, 77.0, 81.0, 83.5, 85.0],
        "DMS_zile": [5.8, 5.6, 5.4, 5.1, 4.9, 4.7],
        "ICM_sectie": [1.48, 1.50, 1.52, 1.55, 1.58, 1.61],
        "Spitalizare_zi_proc": [22.0, 24.5, 26.0, 28.5, 31.0, 33.0],
        "Externari_inainte_ora_12_proc": [16.0, 20.0, 24.0, 28.0, 32.0, 35.0],
        "Door_to_balloon_STEMI_min": [78, 74, 69, 65, 61, 58],
        "Reinternari_30z_IC_proc": [11.2, 11.5, 12.0, 12.6, 13.1, 13.8],
        "Mortalitate_sectie_proc": [3.1, 2.9, 2.8, 2.6, 2.5, 2.3],
        "Rata_IAAM_sectie_proc": [1.6, 1.5, 1.4, 1.2, 1.1, 1.0],
        "Terapie_optima_externare_GDMT_proc": [81.0, 83.0, 85.0, 87.5, 89.0, 91.0],
        "Satisfactie_pacienti_proc": [82.0, 83.5, 85.0, 86.5, 88.0, 89.5],
        "Cost_mediu_caz_RON": [4250, 4320, 4410, 4520, 4610, 4690],
        "Cost_mediu_zi_RON": [730, 770, 815, 885, 940, 995],
        "Cheltuieli_med_mat_sanitare_proc": [26.5, 27.0, 27.8, 28.4, 29.1, 29.8],
        "Grad_ocupare_posturi_proc": [88.0, 87.0, 85.5, 84.0, 82.5, 81.0],
        "Cazuri_externate_per_medic": [34, 36, 37, 39, 41, 43],
    })

def create_template_bytes() -> bytes:
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        get_demo_data().to_excel(writer, index=False, sheet_name="Date_Lunare")
    return buffer.getvalue()

def load_excel(uploaded_file) -> pd.DataFrame:
    xls = pd.ExcelFile(uploaded_file)
    sheet = "Date_Lunare" if "Date_Lunare" in xls.sheet_names else xls.sheet_names[0]
    return pd.read_excel(xls, sheet_name=sheet).dropna(how="all")

# ---------------------------------------------------------
# SIDEBAR
# ---------------------------------------------------------
st.sidebar.title("❤️ Secția Cardiologie")
st.sidebar.caption("Evaluare lunară a performanței secției (Activitate, Calitate clinică, Financiar, Resurse Umane)")

st.sidebar.download_button(
    label="📥 Descarcă model Excel (.xlsx)",
    data=create_template_bytes(),
    file_name="evaluare_sectie_cardiologie.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    use_container_width=True
)

uploaded = st.sidebar.file_uploader("Încarcă Excel-ul secției:", type=["xlsx", "xls"])

if uploaded is not None:
    try:
        raw_df = load_excel(uploaded)
        sursa = "Excel încărcat"
        st.sidebar.success(f"Încărcat ({len(raw_df)} luni).")
    except Exception as e:
        st.sidebar.error(f"Eroare la citire: {e}")
        raw_df = get_demo_data()
        sursa = "Date demonstrative"
else:
    raw_df = get_demo_data()
    sursa = "Date demonstrative (6 luni)"

norm_map = {normalize_col(c): c for c in raw_df.columns}
luna_col = next((orig for norm, orig in norm_map.items() if "lun" in norm or "dat" in norm), raw_df.columns[0])
luna_norm = normalize_col(luna_col)

available_config = {}
for norm, orig in norm_map.items():
    if norm == luna_norm:
        continue
    if norm in INDICATORS_CONFIG:
        available_config[norm] = INDICATORS_CONFIG[norm]
    elif pd.to_numeric(raw_df[orig], errors="coerce").notna().sum() >= 2:
        available_config[norm] = {
            "label": str(orig).replace("_", " ").strip(),
            "unit": "", "domain": "5. Indicatori personalizați", "higher_is_better": True, "decimals": 1
        }

available_keys = list(available_config.keys())

if "active_indicators" not in st.session_state:
    st.session_state.active_indicators = [k for k in DEFAULT_ACTIVE if k in available_keys] or available_keys[:6]
st.session_state.active_indicators = [k for k in st.session_state.active_indicators if k in available_keys]

df = raw_df.copy()
df["_luna_str"] = df[luna_col].astype(str).str.strip()

if len(df) < 2:
    st.error("Fișierul trebuie să conțină cel puțin 2 luni.")
    st.stop()

luni = df["_luna_str"].tolist()
st.sidebar.divider()
luna_start = st.sidebar.selectbox("Luna de referință:", luni, index=0)
luna_end = st.sidebar.selectbox("Luna evaluată:", luni, index=len(luni) - 1)

# ---------------------------------------------------------
# CALCUL COMPARAȚIE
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
    status = "Stabil" if abs(diff) < 1e-6 else ("Îmbunătățit" if score_pct > 0 else "Înrăutățit")

    results.append({
        "key": key, "orig_col": orig_col, "Indicator": cfg["label"],
        "Domeniu": cfg["domain"], "Unitate": cfg["unit"], "Decimals": cfg["decimals"],
        "Start": v_start, "End": v_end, "Diff": diff, "PctChange": pct_change,
        "ScorePct": score_pct, "Status": status
    })

res_df = pd.DataFrame(results)

def fmt_val(val, dec, unit):
    return f"{val:,.0f}{unit}" if dec == 0 else f"{val:.{dec}f}{unit}"

# ---------------------------------------------------------
# HEADER & DASHBOARD PRINCIPAL
# ---------------------------------------------------------
st.title("Evaluare Activitate — Secția de Cardiologie")
st.caption(
    f"Sursă: **{sursa}** | Comparație: **{luna_start}** → **{luna_end}** | "
    f"Indicatori activi: **{len(st.session_state.active_indicators)} / {len(available_keys)}**"
)

if res_df.empty:
    st.info("👇 Apasă **➕** în lista de indicatori de mai jos pentru a-i adăuga în dashboard.")
else:
    k1, k2, k3 = st.columns(3)
    k1.metric("✅ Îmbunătățiți", int((res_df["Status"] == "Îmbunătățit").sum()))
    k2.metric("🔻 Înrăutățiți", int((res_df["Status"] == "Înrăutățit").sum()))
    k3.metric("➖ Stabili", int((res_df["Status"] == "Stabil").sum()))

    # Alertă automată specifică Cardiologiei: DMS ↓ + Reinternări IC ↑
    if {"dms_zile", "reinternari_30z_ic_proc"}.issubset(set(res_df["key"])):
        dms_diff = res_df.loc[res_df["key"] == "dms_zile", "Diff"].iloc[0]
        reint_diff = res_df.loc[res_df["key"] == "reinternari_30z_ic_proc", "Diff"].iloc[0]
        if dms_diff < 0 and reint_diff > 0:
            st.warning(
                f"⚠️ **Alertă clinică (Indicatori în perechi):** DMS a scăzut cu **{abs(dms_diff):.1f} zile**, "
                f"dar reinternările la 30 de zile pentru Insuficiență Cardiacă au crescut cu **+{reint_diff:.1f}%**. "
                "Verificați protocolul de externare și monitorizarea post-externare!"
            )

    st.divider()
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
                        f"""<div class="card-good">
                            <div class="card-title">{r['Indicator']} <span style="font-weight:400; font-size:0.8rem; color:#059669;">({r['Domeniu']})</span></div>
                            <div class="card-sub">{s_str} → <b>{e_str}</b>  |  <b>{sign}{d_str}</b> ({r['PctChange']:+.1f}%)</div>
                        </div>""", unsafe_allow_html=True
                    )
                with c_btn:
                    if st.button("✕", key=f"rm_{r['key']}", help="Scoate din dashboard"):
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
                        f"""<div class="card-bad">
                            <div class="card-title">{r['Indicator']} <span style="font-weight:400; font-size:0.8rem; color:#DC2626;">({r['Domeniu']})</span></div>
                            <div class="card-sub">{s_str} → <b>{e_str}</b>  |  <b>{sign}{d_str}</b> ({r['PctChange']:+.1f}%)</div>
                        </div>""", unsafe_allow_html=True
                    )
                with c_btn:
                    if st.button("✕", key=f"rm_{r['key']}", help="Scoate din dashboard"):
                        st.session_state.active_indicators.remove(r["key"])
                        st.rerun()

    st.divider()
    col_g1, col_g2 = st.columns([1.15, 1.0])

    with col_g1:
        st.subheader("Harta evoluției (indicatori activi)")
        chart_df = res_df.sort_values("ScorePct", ascending=True)
        colors = ["#10B981" if v > 0 else ("#EF4444" if v < 0 else "#94A3B8") for v in chart_df["ScorePct"]]
        fig_div = go.Figure(go.Bar(
            y=chart_df["Indicator"], x=chart_df["ScorePct"], orientation="h",
            marker_color=colors, text=[f"{v:+.1f}%" for v in chart_df["ScorePct"]], textposition="outside"
        ))
        fig_div.add_vline(x=0, line_width=2, line_color="#334155")
        fig_div.update_layout(
            xaxis_title="Schimbare relativă (+ = Îmbunătățire, - = Înrăutățire)",
            height=max(300, len(chart_df) * 44), margin=dict(t=15, b=35, l=10, r=40)
        )
        st.plotly_chart(fig_div, use_container_width=True)

    with col_g2:
        st.subheader("Evoluția lună de lună")
        ind_ales = st.selectbox("Alege indicatorul:", res_df["Indicator"].tolist())
        sel_row = res_df[res_df["Indicator"] == ind_ales].iloc[0]
        col_data = sel_row["orig_col"]
        line_color = "#10B981" if sel_row["Status"] == "Îmbunătățit" else ("#EF4444" if sel_row["Status"] == "Înrăutățit" else "#475569")

        fig_trend = go.Figure(go.Scatter(
            x=df["_luna_str"], y=pd.to_numeric(df[col_data], errors="coerce"),
            mode="lines+markers+text",
            text=pd.to_numeric(df[col_data], errors="coerce").round(sel_row["Decimals"]).astype(str),
            textposition="top center", line=dict(color=line_color, width=3), marker=dict(size=8)
        ))
        fig_trend.update_layout(
            xaxis_title="Luna", yaxis_title=sel_row["Unitate"].strip() or "Valoare",
            height=300, margin=dict(t=25, b=30)
        )
        st.plotly_chart(fig_trend, use_container_width=True)

# ---------------------------------------------------------
# CATALOGUL COMPLET — SECȚIA CARDIOLOGIE (+ / -)
# ---------------------------------------------------------
st.divider()
h1, h2, h3 = st.columns([5, 1.3, 1.3])
with h1:
    st.subheader("📚 Catalog Indicatori — Secția Cardiologie (Adaugă / Scoate)")
with h2:
    if st.button("➕ Adaugă toți", use_container_width=True):
        st.session_state.active_indicators = list(available_keys)
        st.rerun()
with h3:
    if st.button("🗑️ Scoate toți", use_container_width=True):
        st.session_state.active_indicators = []
        st.rerun()

domenii_ordine = list(dict.fromkeys([available_config[k]["domain"] for k in available_keys]))

for dom in domenii_ordine:
    st.markdown(f"#### {dom}")
    dom_keys = [k for k in available_keys if available_config[k]["domain"] == dom]
    cols_grid = st.columns(3)
    for idx, key in enumerate(dom_keys):
        cfg = available_config[key]
        is_active = key in st.session_state.active_indicators
        sens_txt = "↑ mai mare = mai bine" if cfg["higher_is_better"] else "↓ mai mic = mai bine"
        with cols_grid[idx % 3]:
            c_info, c_act = st.columns([4.2, 1.3])
            with c_info:
                badge = "🟢 Activ" if is_active else "⚪ Neafișat"
                st.markdown(
                    f"""<div class="catalog-item">
                        <div class="card-title">{cfg['label']}</div>
                        <div class="card-sub">{badge}  •  <span style="font-size:0.78rem; color:#64748B;">{sens_txt}</span></div>
                    </div>""", unsafe_allow_html=True
                )
            with c_act:
                st.write("")
                if is_active:
                    if st.button("➖", key=f"cat_rm_{key}", help="Scoate", use_container_width=True):
                        st.session_state.active_indicators.remove(key)
                        st.rerun()
                else:
                    if st.button("➕", key=f"cat_add_{key}", help="Adaugă", use_container_width=True):
                        st.session_state.active_indicators.append(key)
                        st.rerun()
