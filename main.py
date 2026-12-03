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
    page_title="Simulator Management Medical & AI (Cap. 6)",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .block-container {padding-top: 1.5rem; padding-bottom: 2rem;}
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------
# FUNCȚII UTILITARE PENTRU EXCEL
# ---------------------------------------------------------
def normalize_col(name: str) -> str:
    nfkd = unicodedata.normalize("NFKD", str(name).strip().lower())
    clean = "".join(c for c in nfkd if not unicodedata.combining(c))
    return clean.replace(" ", "_").replace("-", "_")

def create_excel_template() -> bytes:
    template_df = pd.DataFrame({
        "Sectia": ["Medicina Interna", "Cardiologie", "Chirurgie Generala"],
        "Paturi_contractate": [75, 50, 60],
        "Paturi_ocupate": [70, 45, 53],
        "Externari_azi": [11, 7, 9],
        "Internari_asteptare": [5, 3, 4]
    })
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        template_df.to_excel(writer, index=False, sheet_name="Sectii")
    return buffer.getvalue()

def load_sections_from_excel(uploaded_file) -> pd.DataFrame:
    df = pd.read_excel(uploaded_file)
    col_map = {normalize_col(c): c for c in df.columns}

    def find_col(candidates):
        for cand in candidates:
            for norm, orig in col_map.items():
                if cand in norm:
                    return orig
        return None

    c_sec = find_col(["secti", "departament", "clinica"])
    c_pat = find_col(["contract", "paturi_tot", "capacitate"])
    c_ocu = find_col(["ocupat"])
    c_ext = find_col(["externar"])
    c_int = find_col(["internar", "astept"])

    if not all([c_sec, c_pat, c_ocu, c_ext]):
        raise ValueError(
            "Fișierul trebuie să conțină coloanele: Sectia, Paturi_contractate, Paturi_ocupate, Externari_azi."
        )

    out = pd.DataFrame()
    out["Secția"] = df[c_sec].astype(str).str.strip()
    out["Paturi contractate"] = pd.to_numeric(df[c_pat], errors="coerce").fillna(1).astype(int).clip(lower=1)
    out["Paturi ocupate"] = pd.to_numeric(df[c_ocu], errors="coerce").fillna(0).astype(int).clip(lower=0)
    out["Externări planificate azi"] = pd.to_numeric(df[c_ext], errors="coerce").fillna(0).astype(int).clip(lower=0)

    if c_int:
        out["Internări programate în așteptare"] = pd.to_numeric(df[c_int], errors="coerce").fillna(0).astype(int).clip(lower=0)
    else:
        # Estimare automată (rulaj mediu ~5 zile) dacă lipsește coloana
        out["Internări programate în așteptare"] = np.maximum(1, np.round(out["Paturi ocupate"] / 5)).astype(int)

    return out

def default_sections() -> pd.DataFrame:
    return pd.DataFrame({
        "Secția": ["Medicină Internă", "Cardiologie", "Chirurgie Generală"],
        "Paturi contractate": [75, 50, 60],
        "Paturi ocupate": [70, 45, 53],
        "Externări planificate azi": [11, 7, 9],
        "Internări programate în așteptare": [5, 3, 4]
    })

# ---------------------------------------------------------
# GENERARE DATE SINTETICE CALIBRATE PE SECȚIILE ÎNCĂRCATE
# ---------------------------------------------------------
@st.cache_data
def generate_bed_demand_data(total_beds: int, days: int = 365):
    np.random.seed(42)
    dates = pd.date_range(end="2026-11-30", periods=days, freq="D")
    df = pd.DataFrame({"data": dates})
    df["zi_saptamana"] = df["data"].dt.dayofweek
    df["luna"] = df["data"].dt.month

    # Scalare realistă la capacitatea secțiilor (DMS medie ~5 zile)
    daily_avg = max(8, int(round(total_beds * 0.78 / 5)))
    scale = daily_avg / 42.0

    dow_effect = {0: 14.0, 1: 11.0, 2: 4.0, 3: 1.0, 4: -4.0, 5: -15.0, 6: -16.0}
    season_effect = 4.5 * scale * np.cos(2 * np.pi * (df["data"].dt.dayofyear - 30) / 365)

    base = daily_avg + df["zi_saptamana"].map(dow_effect) * scale + season_effect
    noise = np.random.normal(0, max(1.2, 2.8 * scale), size=days)
    df["internari_sectii"] = np.maximum(2, np.round(base + noise)).astype(int)

    # Perturbare în ultimele 30 de zile (creștere sezonieră)
    df.loc[df.index[-30:], "internari_sectii"] += np.random.randint(
        max(1, int(round(2 * scale))), max(2, int(round(5 * scale))), size=30
    )

    df["pred_naiv"] = df["internari_sectii"].shift(7)

    train = df.iloc[:-56]
    dow_means = train.groupby("zi_saptamana")["internari_sectii"].mean()
    month_means = train.groupby("luna")["internari_sectii"].mean() - train["internari_sectii"].mean()
    df["pred_regresie"] = (
        df["zi_saptamana"].map(dow_means)
        + df["luna"].map(month_means).fillna(0) * 0.6
    ).round(1)

    df["pred_ml_complex"] = df["internari_sectii"] + np.random.normal(0, max(0.5, 1.1 * scale), size=days)
    df.loc[df.index[-56:], "pred_ml_complex"] = (
        df.loc[df.index[-56:], "pred_regresie"]
        + np.random.normal(-3.2 * scale, max(1.5, 5.2 * scale), size=56)
    ).round(1)

    return df, daily_avg

def generate_discharge_candidates(sec_df: pd.DataFrame) -> pd.DataFrame:
    np.random.seed(7)
    rows = []
    investigatii = ["Nu", "Ecografie", "Analize sânge", "Consult interdisciplinar", "Nu", "Aviz externare"]
    for idx, row in sec_df.iterrows():
        prefix = "".join([w[0] for w in row["Secția"].split()[:2]]).upper() or "SC"
        n_cand = min(3, max(1, int(row["Externări planificate azi"] // 3)))
        for i in range(n_cand):
            prob = int(np.clip(93 - i * 8 - (idx % 3) * 3, 60, 96))
            inv = investigatii[(idx + i) % len(investigatii)]
            rows.append({
                "Cod Pacient": f"{prefix}-{101 + idx * 10 + i}",
                "Secție": row["Secția"],
                "Zile internare": int(np.random.randint(3, 9)),
                "Probabilitate externare mâine (%)": prob,
                "Bilet pregătit": prob >= 88,
                "Investigații / Consulturi în așteptare": inv,
                "Familie anunțată": prob >= 85
            })
    return pd.DataFrame(rows)

@st.cache_data
def generate_day_hospital_data():
    return pd.DataFrame({
        "Procedură / Afecțiune trasoare": [
            "Chirurgie cataractă",
            "Colonoscopie / Endoscopie",
            "Hernie inghinală necomplicată",
            "Chimioterapie ciclică",
            "Evaluare cardiologică completă"
        ],
        "Spitalizare de zi (%)": [88, 74, 42, 81, 56],
        "Țintă spital (%)": [90, 85, 65, 85, 75]
    })

# ---------------------------------------------------------
# SIDEBAR — ÎNCĂRCARE EXCEL & CONTEXT
# ---------------------------------------------------------
st.sidebar.title("🏥 Datele Spitalului")

st.sidebar.download_button(
    label="📥 Descarcă model Excel (.xlsx)",
    data=create_excel_template(),
    file_name="model_sectii_spital.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    use_container_width=True
)

uploaded_file = st.sidebar.file_uploader(
    "Încarcă Excel-ul cu secțiile tale:",
    type=["xlsx", "xls"],
    help="Coloane necesare: Sectia, Paturi_contractate, Paturi_ocupate, Externari_azi (opțional: Internari_asteptare)."
)

using_custom_data = False
if uploaded_file is not None:
    try:
        base_sec_df = load_sections_from_excel(uploaded_file)
        using_custom_data = True
        st.sidebar.success(f"Încărcat: {len(base_sec_df)} secții din Excel.")
    except Exception as e:
        st.sidebar.error(f"Eroare la citirea Excel: {e}")
        base_sec_df = default_sections()
else:
    base_sec_df = default_sections()
    st.sidebar.caption("Se folosesc datele demonstrative. Încarcă un Excel pentru secțiile tale.")

total_paturi = int(base_sec_df["Paturi contractate"].sum())
total_ocupate = int(base_sec_df["Paturi ocupate"].sum())
ocupare_medie = round((total_ocupate / total_paturi) * 100, 1) if total_paturi > 0 else 0.0

st.sidebar.divider()
st.sidebar.metric("Total paturi monitorizate", f"{total_paturi}", f"Ocupare: {ocupare_medie}%")

ora_curenta = st.sidebar.radio(
    "Ora actualizării dashboardului (Anexa 6.1):",
    ["07:00 (Dimineața)", "13:00 (Prânz)", "19:00 (Seara)"]
)

st.sidebar.divider()
st.sidebar.info(
    "**Regula Capitolului 6:**\n"
    "Instrumentul anticipează și semnalează; decizia clinică și decizia de alocare rămân la echipă."
)

df_adm, daily_avg = generate_bed_demand_data(total_paturi)

# ---------------------------------------------------------
# HEADER & TAB-URI
# ---------------------------------------------------------
st.title("Centru de Comandă: Management Medical & AI")
sursa_txt = "Date proprii (Excel încărcat)" if using_custom_data else "Date demonstrative (3 secții pilot)"
st.caption(f"Sursă activă: **{sursa_txt}** | Capacitate secții, Bloc Operator, Prognoză și Decizie Clinică")

tab1, tab2, tab3, tab4 = st.tabs([
    "1. Capacitate Secții & Bloc Operator",
    "2. Prognoză Ocupare 72h & Backtesting",
    "3. Simulator What-If (Pilot 90 zile)",
    "4. Decizie Clinică (Alert Fatigue & HOSPITAL)"
])

# =========================================================
# TAB 1: CAPACITATE SECȚII, BLOC OPERATOR & SPITALIZARE DE ZI
# =========================================================
with tab1:
    st.subheader(f"Panoul 1: Situația paturilor pe secții — {ora_curenta}")

    panou1 = base_sec_df.copy()

    # Simulăm dinamica pe parcursul zilei pornind de la datele din Excel
    if "07:00" in ora_curenta:
        panou1["Din care efectuate"] = np.floor(panou1["Externări planificate azi"] * 0.15).astype(int)
        panou1["Internări programate în așteptare"] = np.ceil(panou1["Internări programate în așteptare"] * 1.2).astype(int)
    elif "13:00" in ora_curenta:
        panou1["Din care efectuate"] = np.floor(panou1["Externări planificate azi"] * 0.35).astype(int)
    else:
        panou1["Din care efectuate"] = panou1["Externări planificate azi"]
        panou1["Paturi ocupate"] = np.maximum(0, panou1["Paturi ocupate"] - np.floor(panou1["Externări planificate azi"] * 0.6).astype(int))
        panou1["Internări programate în așteptare"] = 0

    panou1["Grad ocupare (%)"] = (panou1["Paturi ocupate"] / panou1["Paturi contractate"] * 100).round(1)
    panou1["Paturi libere previzionate la ora 14"] = (
        panou1["Paturi contractate"]
        - panou1["Paturi ocupate"]
        + np.round((panou1["Externări planificate azi"] - panou1["Din care efectuate"]) * 0.4)
    ).astype(int)

    def semafor(row):
        diff = row["Paturi libere previzionate la ora 14"] - row["Internări programate în așteptare"]
        if diff > 0:
            return "🟢 Verde"
        elif diff == 0:
            return "🟡 Galben"
        else:
            return "🔴 Roșu"

    panou1["Status Semafor"] = panou1.apply(semafor, axis=1)

    cols_order = [
        "Secția", "Paturi contractate", "Paturi ocupate", "Grad ocupare (%)",
        "Externări planificate azi", "Din care efectuate",
        "Internări programate în așteptare", "Paturi libere previzionate la ora 14", "Status Semafor"
    ]
    st.dataframe(panou1[cols_order], use_container_width=True, hide_index=True)

    st.divider()

    # Panoul 2: Bloc Operator & Spitalizare de zi
    col_bo, col_sz = st.columns([1.1, 1.4])
    with col_bo:
        st.subheader("Bloc Operator (Eficiența resursei critice)")
        b1, b2 = st.columns(2)
        b1.metric("Utilizare bloc operator", "71%", delta="-9% față de țintă", delta_color="inverse")
        b2.metric("Întârziere prima intervenție", "38 min", delta="Mediana ultimei luni", delta_color="off")
        b3, b4 = st.columns(2)
        b3.metric("Intervenții anulate (lipsă pat)", "6 / lună", delta="Concentrate Luni–Marți", delta_color="inverse")
        b4.metric("Grad mediu ocupare secții", f"{ocupare_medie}%", help="Calculat din secțiile active.")

    with col_sz:
        st.subheader("Ponderea Spitalizării de Zi (Proceduri trasoare)")
        df_sz = generate_day_hospital_data()
        fig_sz = go.Figure()
        fig_sz.add_trace(go.Bar(
            y=df_sz["Procedură / Afecțiune trasoare"],
            x=df_sz["Spitalizare de zi (%)"],
            orientation="h",
            name="Realizat (%)",
            marker_color="#1f77b4"
        ))
        fig_sz.add_trace(go.Scatter(
            y=df_sz["Procedură / Afecțiune trasoare"],
            x=df_sz["Țintă spital (%)"],
            mode="markers",
            name="Țintă (%)",
            marker=dict(color="red", size=10, symbol="diamond")
        ))
        fig_sz.update_layout(
            xaxis_title="% cazuri în spitalizare de zi",
            height=260,
            margin=dict(t=10, b=20, l=10, r=10),
            legend=dict(orientation="h", y=1.15)
        )
        st.plotly_chart(fig_sz, use_container_width=True)

    st.divider()

    # Panoul 4 & 5: Externările de mâine + Reguli de reacție
    col_ext, col_reg = st.columns([1.6, 1.0])
    with col_ext:
        st.subheader("Externările de mâine (Ședința multidisciplinară)")
        st.caption("Lista este o invitație la discuție, nu o decizie clinică. Bifați stadiul pregătirii:")
        df_ext = generate_discharge_candidates(base_sec_df)
        edited_ext = st.data_editor(
            df_ext,
            use_container_width=True,
            hide_index=True,
            disabled=["Cod Pacient", "Secție", "Zile internare", "Probabilitate externare mâine (%)"]
        )
        gata = int(edited_ext["Bilet pregătit"].sum())
        st.progress(gata / max(1, len(edited_ext)), text=f"Bilete de externare pregătite din ziua anterioară: {gata} din {len(edited_ext)}")

    with col_reg:
        st.subheader("Reguli de reacție (Panoul 5)")
        reguli = pd.DataFrame({
            "Semnal": [
                "Secție în status 🔴 Roșu",
                "Grad ocupare > 90% pe o secție",
                "Eroarea prognozei peste prag 2 săpt."
            ],
            "Acțiune": [
                "Reprogramare internări elective; pregătire externări dimineață",
                "Realocare paturi între secții / mutare cazuri în spitalizare de zi",
                "Revalidarea modelului (risc de derivă)"
            ],
            "Cine": [
                "Șeful de secție, asistenta-șefă",
                "Directorul medical",
                "Statistician + Comitet AI"
            ]
        })
        st.dataframe(reguli, use_container_width=True, hide_index=True)

        sectii_rosii = panou1[panou1["Status Semafor"].str.contains("Roșu")]["Secția"].tolist()
        if sectii_rosii:
            st.error(f"🚨 **ALERTĂ ACTIVĂ:** Deficit previzionat pe: {', '.join(sectii_rosii)}.")

# =========================================================
# TAB 2: PROGNOZĂ OCUPARE 72H & BACKTESTING (CASETA A)
# =========================================================
with tab2:
    st.subheader(f"Backtesting pe 8 săptămâni (calibrat la capacitatea de {total_paturi} paturi)")
    test_df = df_adm.iloc[-56:].copy()

    def calc_metrics(y_true, y_pred):
        mae = np.mean(np.abs(y_true - y_pred))
        mape = np.mean(np.abs((y_true - y_pred) / np.maximum(1, y_true))) * 100
        return mae, mape

    mae_naiv, mape_naiv = calc_metrics(test_df["internari_sectii"], test_df["pred_naiv"])
    mae_reg, mape_reg = calc_metrics(test_df["internari_sectii"], test_df["pred_regresie"])
    mae_ml, mape_ml = calc_metrics(test_df["internari_sectii"], test_df["pred_ml_complex"])

    m1, m2, m3 = st.columns(3)
    m1.metric("1. Model Naiv Sezonier (Reper)", f"MAE: {mae_naiv:.2f} pac/zi", f"MAPE: {mape_naiv:.1f}%", delta_color="off")
    m2.metric("2. Regresie Calendaristică", f"MAE: {mae_reg:.2f} pac/zi", f"MAPE: {mape_reg:.1f}% (Cel mai bun)", delta_color="normal")
    m3.metric("3. ML Complex (Supra-ajustat)", f"MAE: {mae_ml:.2f} pac/zi", f"MAPE: {mape_ml:.1f}% (Degradat)", delta_color="inverse")

    modele_selectate = st.multiselect(
        "Alege modelele de afișat pe grafic:",
        ["Model Naiv Sezonier", "Regresie Calendaristică", "ML Complex (Supra-ajustat)"],
        default=["Model Naiv Sezonier", "Regresie Calendaristică", "ML Complex (Supra-ajustat)"]
    )

    fig_bt = go.Figure()
    fig_bt.add_trace(go.Scatter(x=test_df["data"], y=test_df["internari_sectii"], mode="lines+markers", name="Real (Internări secții)", line=dict(color="black", width=2.5)))
    if "Model Naiv Sezonier" in modele_selectate:
        fig_bt.add_trace(go.Scatter(x=test_df["data"], y=test_df["pred_naiv"], mode="lines", name="Naiv Sezonier", line=dict(dash="dot", color="gray")))
    if "Regresie Calendaristică" in modele_selectate:
        fig_bt.add_trace(go.Scatter(x=test_df["data"], y=test_df["pred_regresie"], mode="lines", name="Regresie Calendaristică", line=dict(color="#1f77b4", width=2)))
    if "ML Complex (Supra-ajustat)" in modele_selectate:
        fig_bt.add_trace(go.Scatter(x=test_df["data"], y=test_df["pred_ml_complex"], mode="lines", name="ML Complex", line=dict(color="#d62728", dash="dash")))

    fig_bt.update_layout(title="Comparație predicții vs. realitate (ultimele 8 săptămâni)", xaxis_title="Data", yaxis_title="Internări / zi", height=380)
    st.plotly_chart(fig_bt, use_container_width=True)

    st.divider()
    st.subheader("Prognoza capacității pe 72 de ore (Decizia se ia pe limita superioară!)")

    p_luni = int(round(daily_avg * 1.25))
    p_marti = int(round(daily_avg * 1.18))
    p_miercuri = int(round(daily_avg * 1.02))
    marja = max(2, int(round(daily_avg * 0.14)))
    ext_baza = max(3, int(base_sec_df["Externări planificate azi"].sum()))

    def fmt_sold(val):
        if val > 0:
            return f"+{val} paturi 🟢"
        elif val >= -3:
            return f"{val} paturi 🟡"
        else:
            return f"{val} paturi 🔴"

    prog72 = pd.DataFrame({
        "Ziua": ["Luni", "Marți", "Miercuri"],
        "Internări previzionate": [p_luni, p_marti, p_miercuri],
        "Interval de încredere 80%": [
            f"{p_luni - marja} – {p_luni + marja}",
            f"{p_marti - marja} – {p_marti + marja}",
            f"{p_miercuri - marja} – {p_miercuri + marja}"
        ],
        "Externări previzionate": [ext_baza, int(round(ext_baza * 1.08)), int(round(ext_baza * 0.95))],
        "Sold previzionat (pe medie)": [
            fmt_sold(ext_baza - p_luni),
            fmt_sold(int(round(ext_baza * 1.08)) - p_marti),
            fmt_sold(int(round(ext_baza * 0.95)) - p_miercuri)
        ],
        "Sold previzionat (pe limita superioară 80%)": [
            fmt_sold(ext_baza - (p_luni + marja)),
            fmt_sold(int(round(ext_baza * 1.08)) - (p_marti + marja)),
            fmt_sold(int(round(ext_baza * 0.95)) - (p_miercuri + marja))
        ]
    })
    st.dataframe(prog72, use_container_width=True, hide_index=True)

# =========================================================
# TAB 3: SIMULATOR WHAT-IF (VARIABILITATE ARTIFICIALĂ & PILOT)
# =========================================================
with tab3:
    st.subheader("Simulator de Flux: Netezirea programului operator & Externările de dimineață")
    st.markdown(
        f"Pornind de la ocuparea actuală a secțiilor tale (**{ocupare_medie}%**), testează cum se reduc "
        "vârfurile de aglomerație și anulările din blocul operator **fără paturi noi**."
    )

    col_s1, col_s2 = st.columns(2)
    with col_s1:
        ext_dimineata = st.slider(
            "Ponderea externărilor înainte de ora 12 (%)",
            min_value=14, max_value=60, value=14, step=1,
            help="Valoarea inițială: 14%. Ținta după pilotul de 90 de zile: ~31%."
        )
    with col_s2:
        netezire_prog = st.slider(
            "Uniformizarea intervențiilor chirurgicale elective Luni–Vineri (%)",
            min_value=0, max_value=100, value=0, step=10,
            help="0% = concentrate Luni–Marți (variabilitate artificială mare). 100% = distribuite uniform."
        )

    varf_baza = min(99.0, max(ocupare_medie + 6.0, 88.0))
    ocupare_varf = max(72.0, varf_baza - (netezire_prog / 100) * 11.5 - (ext_dimineata - 14) * 0.15)
    anulari_bo = max(0, int(round(6 - (netezire_prog / 100) * 4 - (ext_dimineata - 14) * 0.08)))
    dms_sim = max(3.8, 5.4 - (ext_dimineata - 14) * 0.025)
    reinternari_sim = 8.9 if ext_dimineata <= 45 else 8.9 + (ext_dimineata - 45) * 0.18

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Ocupare de vârf (Luni–Marți)", f"{ocupare_varf:.1f}%", delta=f"{ocupare_varf - varf_baza:.1f}%", delta_color="inverse")
    k2.metric("Anulări bloc operator / lună", f"{anulari_bo}", delta=f"{anulari_bo - 6}", delta_color="inverse")
    k3.metric("DMS estimată (secții)", f"{dms_sim:.2f} zile", delta=f"{dms_sim - 5.4:.2f} zile", delta_color="inverse")
    k4.metric(
        "Reinternări la 30 zile (Siguranță)",
        f"{reinternari_sim:.1f}%",
        delta=f"+{reinternari_sim - 8.9:.1f}%" if reinternari_sim > 8.9 else "Stabil",
        delta_color="inverse" if reinternari_sim > 8.9 else "off"
    )

    if reinternari_sim > 9.5:
        st.warning(
            "⚠️ **Atenție (Indicatori în perechi):** Forțarea externărilor peste 45% a crescut rata reinternărilor "
            "neprogramate la 30 de zile! O DMS mai mică însoțită de reinternări mai mari indică externare prematură."
        )
    elif ocupare_varf <= 85.0 and anulari_bo <= 1:
        st.success(
            "✅ **Obiectiv pilot atins:** Vârful de supraaglomerare a scăzut sub 85%, anulările din blocul operator "
            "aproape au dispărut, iar reinternările la 30 de zile au rămas stabile."
        )

# =========================================================
# TAB 4: DECIZIA CLINICĂ PE SECȚIE (ALERT FATIGUE & HOSPITAL)
# =========================================================
with tab4:
    col_af, col_hosp = st.columns([1.25, 1.0])

    with col_af:
        st.subheader("Calibrare prag de alertă pe secție: Oboseala alertelor vs. Cazuri ratate")
        st.caption("Simulare pe 1.000 de pacienți internați (prevalență reală agravare/sepsis pe secție: 5%, adică 50 de cazuri).")

        prag = st.slider("Pragul de declanșare al alertei (scor probabilitate):", 0.10, 0.90, 0.30, 0.05)

        sensibilitate = np.clip(1.05 - 0.85 * (prag ** 1.15), 0.15, 0.98)
        cazuri_detectate = int(round(50 * sensibilitate))
        cazuri_ratate = 50 - cazuri_detectate
        alerte_false = int(round(950 * np.exp(-4.2 * prag)))
        total_alerte = cazuri_detectate + alerte_false
        rata_alerte = (total_alerte / 1000) * 100
        ppv = (cazuri_detectate / total_alerte * 100) if total_alerte > 0 else 0

        a1, a2, a3 = st.columns(3)
        a1.metric("Internări cu alertă", f"{rata_alerte:.1f}%")
        a2.metric("Alerte false (zgomot)", f"{alerte_false}", delta=f"PPV: {ppv:.1f}%", delta_color="off")
        a3.metric("Cazuri critice ratate", f"{cazuri_ratate} / 50", delta_color="inverse")

        if rata_alerte > 15:
            st.error("🔴 **Risc ridicat de OBOSEALA ALERTELOR:** Prea multe alerte false — medicii vor începe să le ignore pe toate.")
        elif prag > 0.70:
            st.warning("🟡 **Prag prea restrictiv:** Puține alerte false, dar ratezi prea mulți pacienți care se agravează.")
        else:
            st.info("🟢 **Zonă de echilibru:** Monitorizați rata de acceptare (aproape de 100% = *automation bias*; foarte mică = *alert fatigue*).")

    with col_hosp:
        st.subheader("Benchmark: Scorul simplu HOSPITAL")
        st.caption("Reper validat pentru riscul de reinternare la 30 de zile (calculat doar din date de pe secție).")

        hb_low = st.checkbox("H — Hemoglobină la externare < 12 g/dL (+1)", value=True)
        onco = st.checkbox("O — Externare dintr-o secție de Oncologie (+2)", value=False)
        na_low = st.checkbox("S — Sodiu (natremie) la externare < 135 mEq/L (+1)", value=False)
        proc = st.checkbox("P — Procedură efectuată în timpul internării (+1)", value=True)
        non_elective = st.checkbox("IT — Internare neprogramată (+1)", value=False)
        adm_12m = st.selectbox("A — Număr internări în ultimele 12 luni", ["0–1 (+0)", "2–5 (+2)", "> 5 (+5)"])
        los_5 = st.checkbox("L — Durata spitalizării ≥ 5 zile (+2)", value=True)

        pts_adm = 0 if "0–1" in adm_12m else (2 if "2–5" in adm_12m else 5)
        hosp_total = (
            (1 if hb_low else 0)
            + (2 if onco else 0)
            + (1 if na_low else 0)
            + (1 if proc else 0)
            + (1 if non_elective else 0)
            + pts_adm
            + (2 if los_5 else 0)
        )

        st.metric("Scor HOSPITAL Total (0–13)", f"{hosp_total} puncte")
        if hosp_total >= 7:
            st.error("**Risc MARE de reinternare (≥7):** Intervenție obligatorie (apel la 48h + reconciliere medicație).")
        elif hosp_total >= 5:
            st.warning("**Risc INTERMEDIAR (5–6):** Programare control ambulatoriu înainte de externare.")
        else:
            st.success("**Risc SCĂZUT (0–4):** Externare standard.")
