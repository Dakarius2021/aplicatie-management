import io
import unicodedata
import streamlit as st
import pandas as pd
import plotly.graph_objects as go

# ---------------------------------------------------------
# CONFIGURARE PAGINĂ
# ---------------------------------------------------------
st.set_page_config(
    page_title="Evaluare Secție Cardiologie — Legea 95/2006 & OMS 1384",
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
    .card-title {font-weight: 700; font-size: 0.96rem; margin-bottom: 3px; color: #1E293B;}
    .card-sub {font-size: 0.85rem; color: #475569; line-height: 1.4;}
    .badge-ok {
        display: inline-block; background: #D1FAE5; color: #065F46;
        font-weight: 600; font-size: 0.76rem; padding: 2px 7px; border-radius: 10px;
    }
    .badge-miss {
        display: inline-block; background: #FEE2E2; color: #991B1B;
        font-weight: 600; font-size: 0.76rem; padding: 2px 7px; border-radius: 10px;
    }
    .badge-law {
        display: inline-block; background: #E2E8F0; color: #334155;
        font-size: 0.74rem; padding: 1px 6px; border-radius: 4px; margin-top: 3px;
    }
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
# INDICATORI CARDIOLOGIE + ȚINTE CONTRACTUALE + SURSE LEGALE
# ---------------------------------------------------------
INDICATORS_CONFIG = {
    # 1. Activitate & Flux
    "grad_ocupare_paturi_proc": {
        "label": "Grad de ocupare paturi",
        "unit": "%", "domain": "1. Activitate & Flux", "higher_is_better": True, "decimals": 1,
        "target": 80.0, "source": "OMS 1384/2010 (cascadat)"
    },
    "dms_zile": {
        "label": "Durata medie de spitalizare (DMS)",
        "unit": " zile", "domain": "1. Activitate & Flux", "higher_is_better": False, "decimals": 1,
        "target": 5.2, "source": "OMS 1384/2010 (cascadat)"
    },
    "icm_sectie": {
        "label": "Indice complexitate cazuri (ICM)",
        "unit": "", "domain": "1. Activitate & Flux", "higher_is_better": True, "decimals": 2,
        "target": 1.55, "source": "OMS 1384/2010 (cascadat)"
    },
    "spitalizare_zi_proc": {
        "label": "Ponderea spitalizării de zi (Holter, eco, evaluări)",
        "unit": "%", "domain": "1. Activitate & Flux", "higher_is_better": True, "decimals": 1,
        "target": 30.0, "source": "OMS 1384/2010 (cascadat)"
    },
    "externari_inainte_ora_12_proc": {
        "label": "Externări efectuate înainte de ora 12",
        "unit": "%", "domain": "1. Activitate & Flux", "higher_is_better": True, "decimals": 1,
        "target": 30.0, "source": "Management medical (flux)"
    },
    # 2. Calitate & Siguranță Clinică
    "door_to_balloon_stemi_min": {
        "label": "Timp Door-to-Balloon (PCI primar STEMI)",
        "unit": " min", "domain": "2. Calitate & Siguranță Clinică", "higher_is_better": False, "decimals": 0,
        "target": 60, "source": "Calitate clinică Cardiologie"
    },
    "reinternari_30z_ic_proc": {
        "label": "Reinternări neprogramate la 30 zile (Insuf. Cardiacă)",
        "unit": "%", "domain": "2. Calitate & Siguranță Clinică", "higher_is_better": False, "decimals": 1,
        "target": 11.0, "source": "Calitate clinică Cardiologie"
    },
    "mortalitate_sectie_proc": {
        "label": "Rata mortalității intraspitalicești pe secție",
        "unit": "%", "domain": "2. Calitate & Siguranță Clinică", "higher_is_better": False, "decimals": 1,
        "target": 2.5, "source": "OMS 1384/2010 (cascadat)"
    },
    "rata_iaam_sectie_proc": {
        "label": "Rata IAAM pe secție",
        "unit": "%", "domain": "2. Calitate & Siguranță Clinică", "higher_is_better": False, "decimals": 1,
        "target": 1.5, "source": "OMS 1384/2010 (cascadat)"
    },
    "terapie_optima_externare_gdmt_proc": {
        "label": "Terapie optimă prescrisă la externare (GDMT)",
        "unit": "%", "domain": "2. Calitate & Siguranță Clinică", "higher_is_better": True, "decimals": 1,
        "target": 90.0, "source": "Calitate clinică Cardiologie"
    },
    "conformitate_protocoale_proc": {
        "label": "Conformitate cu protocoalele operaționale",
        "unit": "%", "domain": "2. Calitate & Siguranță Clinică", "higher_is_better": True, "decimals": 1,
        "target": 90.0, "source": "Legea 95/2006 (art. 4 lit. g²)"
    },
    "satisfactie_pacienti_proc": {
        "label": "Satisfacția pacienților",
        "unit": "%", "domain": "2. Calitate & Siguranță Clinică", "higher_is_better": True, "decimals": 1,
        "target": 88.0, "source": "OMS 1384/2010 (cascadat)"
    },
    "reclamatii_fondate_nr": {
        "label": "Reclamații / sesizări fondate pacienți",
        "unit": "", "domain": "2. Calitate & Siguranță Clinică", "higher_is_better": False, "decimals": 0,
        "target": 1, "source": "Legea 95/2006 (drepturi pacient)"
    },
    # 3. Economico-Financiar
    "executie_buget_sectie_proc": {
        "label": "Execuția bugetului de venituri și cheltuieli al secției",
        "unit": "%", "domain": "3. Economico-Financiar", "higher_is_better": True, "decimals": 1,
        "target": 95.0, "source": "Legea 95/2006 (art. 185)"
    },
    "cost_mediu_caz_ron": {
        "label": "Cost mediu pe caz externat",
        "unit": " RON", "domain": "3. Economico-Financiar", "higher_is_better": False, "decimals": 0,
        "target": 4500, "source": "Contract administrare (Legea 95/2006)"
    },
    "cost_mediu_zi_ron": {
        "label": "Cost mediu pe zi de spitalizare",
        "unit": " RON", "domain": "3. Economico-Financiar", "higher_is_better": False, "decimals": 0,
        "target": 900, "source": "OMS 1384/2010 (cascadat)"
    },
    "cheltuieli_med_mat_sanitare_proc": {
        "label": "Cheltuieli medicamente & materiale (stenturi/catetere)",
        "unit": "%", "domain": "3. Economico-Financiar", "higher_is_better": False, "decimals": 1,
        "target": 28.0, "source": "OMS 1384/2010 (cascadat)"
    },
    # 4. Resurse Umane
    "grad_ocupare_posturi_proc": {
        "label": "Grad ocupare posturi personal (medici + asistenți)",
        "unit": "%", "domain": "4. Resurse Umane", "higher_is_better": True, "decimals": 1,
        "target": 85.0, "source": "Contract administrare (Legea 95/2006)"
    },
    "cazuri_externate_per_medic": {
        "label": "Nr. mediu pacienți externați / medic / lună",
        "unit": "", "domain": "4. Resurse Umane", "higher_is_better": True, "decimals": 0,
        "target": 40, "source": "Contract administrare (Legea 95/2006)"
    }
}

DEFAULT_ACTIVE = [
    "dms_zile",
    "door_to_balloon_stemi_min",
    "reinternari_30z_ic_proc",
    "conformitate_protocoale_proc",
    "executie_buget_sectie_proc",
    "cost_mediu_caz_ron",
]

def normalize_col(name: str) -> str:
    nfkd = unicodedata.normalize("NFKD", str(name).strip().lower())
    clean = "".join(c for c in nfkd if not unicodedata.combining(c))
    return clean.replace(" ", "_").replace("-", "_")

def get_demo_data() -> pd.DataFrame:
    return pd.DataFrame({
        "Luna": ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12"],
        "Grad_ocupare_paturi_proc": [76.0, 78.5, 77.0, 81.0, 83.5, 85.0, 86.5],
        "DMS_zile": [5.8, 5.6, 5.4, 5.1, 4.9, 4.7, 5.0],
        "ICM_sectie": [1.48, 1.50, 1.52, 1.55, 1.58, 1.61, 1.63],
        "Spitalizare_zi_proc": [22.0, 24.5, 26.0, 28.5, 31.0, 33.0, 35.5],
        "Externari_inainte_ora_12_proc": [16.0, 20.0, 24.0, 28.0, 32.0, 35.0, 38.0],
        "Door_to_balloon_STEMI_min": [78, 74, 69, 65, 61, 58, 55],
        "Reinternari_30z_IC_proc": [11.2, 11.5, 12.0, 12.6, 13.1, 13.8, 10.4],
        "Mortalitate_sectie_proc": [3.1, 2.9, 2.8, 2.6, 2.5, 2.3, 2.1],
        "Rata_IAAM_sectie_proc": [1.6, 1.5, 1.4, 1.2, 1.1, 1.0, 0.9],
        "Terapie_optima_externare_GDMT_proc": [81.0, 83.0, 85.0, 87.5, 89.0, 91.0, 93.0],
        "Conformitate_protocoale_proc": [79.0, 81.5, 84.0, 87.0, 89.5, 91.0, 93.5],
        "Satisfactie_pacienti_proc": [82.0, 83.5, 85.0, 86.5, 88.0, 89.5, 91.5],
        "Reclamatii_fondate_nr": [4, 3, 3, 2, 2, 1, 1],
        "Executie_buget_sectie_proc": [88.0, 90.0, 91.5, 93.0, 94.5, 95.5, 96.5],
        "Cost_mediu_caz_RON": [4250, 4320, 4410, 4520, 4610, 4690, 4390],
        "Cost_mediu_zi_RON": [730, 770, 815, 885, 940, 995, 878],
        "Cheltuieli_med_mat_sanitare_proc": [26.5, 27.0, 27.8, 28.4, 29.1, 29.8, 27.2],
        "Grad_ocupare_posturi_proc": [88.0, 87.0, 85.5, 84.0, 82.5, 81.0, 86.0],
        "Cazuri_externate_per_medic": [34, 36, 37, 39, 41, 43, 42],
    })

def create_template_bytes() -> bytes:
    buffer = io.BytesIO()
    tinte_rows = []
    for k, cfg in INDICATORS_CONFIG.items():
        tinte_rows.append({
            "Indicator_Coloana": k,
            "Denumire": cfg["label"],
            "Tinta": cfg["target"],
            "Regula": ">=" if cfg["higher_is_better"] else "<=",
            "Sursa_Legala": cfg["source"]
        })
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        get_demo_data().to_excel(writer, index=False, sheet_name="Date_Lunare")
        pd.DataFrame(tinte_rows).to_excel(writer, index=False, sheet_name="Tinte_Contractuale")
    return buffer.getvalue()

def load_excel(uploaded_file):
    xls = pd.ExcelFile(uploaded_file)
    sheet_data = "Date_Lunare" if "Date_Lunare" in xls.sheet_names else xls.sheet_names[0]
    df_data = pd.read_excel(xls, sheet_name=sheet_data).dropna(how="all")

    custom_targets = {}
    if "Tinte_Contractuale" in xls.sheet_names:
        df_t = pd.read_excel(xls, sheet_name="Tinte_Contractuale").dropna(how="all")
        t_cols = {normalize_col(c): c for c in df_t.columns}
        c_ind = next((orig for n, orig in t_cols.items() if "indicator" in n or "coloana" in n), None)
        c_val = next((orig for n, orig in t_cols.items() if "tinta" in n), None)
        if c_ind and c_val:
            for _, row in df_t.iterrows():
                k = normalize_col(row[c_ind])
                v = pd.to_numeric(row[c_val], errors="coerce")
                if pd.notna(v):
                    custom_targets[k] = float(v)
    return df_data, custom_targets

# ---------------------------------------------------------
# SIDEBAR
# ---------------------------------------------------------
st.sidebar.title("❤️ Secția Cardiologie")
st.sidebar.caption("Corelat cu Legea nr. 95/2006 (art. 185 & art. 4) și OMS nr. 1384/2010")

st.sidebar.download_button(
    label="📥 Descarcă model Excel (.xlsx)",
    data=create_template_bytes(),
    file_name="evaluare_sectie_cardiologie_v2.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    use_container_width=True
)

uploaded = st.sidebar.file_uploader("Încarcă Excel-ul secției:", type=["xlsx", "xls"])

custom_targets = {}
if uploaded is not None:
    try:
        raw_df, custom_targets = load_excel(uploaded)
        sursa = "Excel încărcat"
        st.sidebar.success(f"Încărcat ({len(raw_df)} luni).")
    except Exception as e:
        st.sidebar.error(f"Eroare la citire: {e}")
        raw_df = get_demo_data()
        sursa = "Date demonstrative"
else:
    raw_df = get_demo_data()
    sursa = "Date demonstrative (7 luni)"

norm_map = {normalize_col(c): c for c in raw_df.columns}
luna_col = next((orig for norm, orig in norm_map.items() if "lun" in norm or "dat" in norm), raw_df.columns[0])
luna_norm = normalize_col(luna_col)

available_config = {}
for norm, orig in norm_map.items():
    if norm == luna_norm:
        continue
    if norm in INDICATORS_CONFIG:
        cfg = dict(INDICATORS_CONFIG[norm])
        if norm in custom_targets:
            cfg["target"] = custom_targets[norm]
        available_config[norm] = cfg
    elif pd.to_numeric(raw_df[orig], errors="coerce").notna().sum() >= 2:
        available_config[norm] = {
            "label": str(orig).replace("_", " ").strip(),
            "unit": "", "domain": "5. Indicatori personalizați", "higher_is_better": True,
            "decimals": 1, "target": custom_targets.get(norm, None), "source": "Indicator propriu"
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
# CALCUL COMPARAȚIE + VERIFICARE ȚINTĂ CONTRACTUALĂ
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

    target = cfg.get("target")
    if target is not None:
        target_met = (v_end >= target) if cfg["higher_is_better"] else (v_end <= target)
    else:
        target_met = None

    results.append({
        "key": key, "orig_col": orig_col, "Indicator": cfg["label"],
        "Domeniu": cfg["domain"], "Unitate": cfg["unit"], "Decimals": cfg["decimals"],
        "Source": cfg["source"], "HigherBetter": cfg["higher_is_better"],
        "Target": target, "TargetMet": target_met,
        "Start": v_start, "End": v_end, "Diff": diff, "PctChange": pct_change,
        "ScorePct": score_pct, "Status": status
    })

res_df = pd.DataFrame(results)

def fmt_val(val, dec, unit):
    return f"{val:,.0f}{unit}" if dec == 0 else f"{val:.{dec}f}{unit}"

def target_badge_html(r):
    if r["Target"] is None:
        return ""
    sign = "≥" if r["HigherBetter"] else "≤"
    t_str = fmt_val(r["Target"], r["Decimals"], r["Unitate"])
    if r["TargetMet"]:
        return f'<span class="badge-ok">🎯 Țintă atinsă ({sign} {t_str})</span>'
    return f'<span class="badge-miss">⚠️ Sub țintă ({sign} {t_str})</span>'

# ---------------------------------------------------------
# HEADER & DASHBOARD PRINCIPAL
# ---------------------------------------------------------
st.title("Evaluare Secție Cardiologie — Contract de Administrare")
st.caption(
    f"Sursă: **{sursa}** | Comparație: **{luna_start}** → **{luna_end}** | "
    f"Indicatori activi: **{len(st.session_state.active_indicators)} / {len(available_keys)}**"
)

if res_df.empty:
    st.info("👇 Apasă **➕** în lista de indicatori de mai jos pentru a-i adăuga în dashboard.")
else:
    with_targets = res_df[res_df["TargetMet"].notna()]
    t_ok = int(with_targets["TargetMet"].sum())
    t_tot = len(with_targets)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("✅ Îmbunătățiți", int((res_df["Status"] == "Îmbunătățit").sum()))
    k2.metric("🔻 Înrăutățiți", int((res_df["Status"] == "Înrăutățit").sum()))
    k3.metric("➖ Stabili", int((res_df["Status"] == "Stabil").sum()))
    k4.metric("🎯 Ținte contractuale atinse", f"{t_ok} / {t_tot}", help="Conform art. 185 Legea 95/2006 (contractul de administrare).")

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
                            <div class="card-title">{r['Indicator']}</div>
                            <div class="card-sub">
                                {s_str} → <b>{e_str}</b>  |  <b>{sign}{d_str}</b> ({r['PctChange']:+.1f}%)<br>
                                {target_badge_html(r)}  <span class="badge-law">{r['Source']}</span>
                            </div>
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
                            <div class="card-title">{r['Indicator']}</div>
                            <div class="card-sub">
                                {s_str} → <b>{e_str}</b>  |  <b>{sign}{d_str}</b> ({r['PctChange']:+.1f}%)<br>
                                {target_badge_html(r)}  <span class="badge-law">{r['Source']}</span>
                            </div>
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
        st.subheader("Evoluția lună de lună (cu ținta contractuală)")
        ind_ales = st.selectbox("Alege indicatorul:", res_df["Indicator"].tolist())
        sel_row = res_df[res_df["Indicator"] == ind_ales].iloc[0]
        col_data = sel_row["orig_col"]
        line_color = "#10B981" if sel_row["Status"] == "Îmbunătățit" else ("#EF4444" if sel_row["Status"] == "Înrăutățit" else "#475569")

        fig_trend = go.Figure()
        fig_trend.add_trace(go.Scatter(
            x=df["_luna_str"], y=pd.to_numeric(df[col_data], errors="coerce"),
            mode="lines+markers+text", name="Realizat",
            text=pd.to_numeric(df[col_data], errors="coerce").round(sel_row["Decimals"]).astype(str),
            textposition="top center", line=dict(color=line_color, width=3), marker=dict(size=8)
        ))
        if sel_row["Target"] is not None:
            fig_trend.add_hline(
                y=sel_row["Target"], line_dash="dash", line_color="#1E3A5F",
                annotation_text=f"Țintă contractuală: {fmt_val(sel_row['Target'], sel_row['Decimals'], sel_row['Unitate'])}",
                annotation_position="bottom right"
            )
        fig_trend.update_layout(
            xaxis_title="Luna", yaxis_title=sel_row["Unitate"].strip() or "Valoare",
            height=300, margin=dict(t=25, b=30), showlegend=False
        )
        st.plotly_chart(fig_trend, use_container_width=True)

# ---------------------------------------------------------
# CATALOGUL COMPLET — GRUPAT PE DOMENII (+ / -)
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
                        <div class="card-sub">
                            {badge}  •  <span style="font-size:0.78rem; color:#64748B;">{sens_txt}</span><br>
                            <span class="badge-law">{cfg['source']}</span>
                        </div>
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
