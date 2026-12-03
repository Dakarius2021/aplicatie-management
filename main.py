import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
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
# GENERARE DATE SINTETICE (FĂRĂ UPU)
# ---------------------------------------------------------
@st.cache_data
def generate_bed_demand_data(days=365):
    np.random.seed(42)
    dates = pd.date_range(end="2026-11-30", periods=days, freq="D")
    df = pd.DataFrame({"data": dates})
    df["zi_saptamana"] = df["data"].dt.dayofweek  # 0=Luni, 6=Duminica
    df["luna"] = df["data"].dt.month

    # Variabilitate artificială: internările programate și chirurgicale se concentrează Luni-Marți
    dow_effect = {0: 14.0, 1: 11.0, 2: 4.0, 3: 1.0, 4: -4.0, 5: -15.0, 6: -16.0}
    season_effect = 4.5 * np.cos(2 * np.pi * (df["data"].dt.dayofyear - 30) / 365)

    base = 42 + df["zi_saptamana"].map(dow_effect) + season_effect
    noise = np.random.normal(0, 2.8, size=days)
    df["internari_sectii"] = np.maximum(10, np.round(base + noise)).astype(int)

    # Perturbare în ultimele 30 de zile (ex. creștere sezonieră a adresabilității)
    df.loc[df.index[-30:], "internari_sectii"] += np.random.randint(2, 5, size=30)

    # 1. Model Naiv Sezonier (valoarea de acum 7 zile)
    df["pred_naiv"] = df["internari_sectii"].shift(7)

    # 2. Regresie calendaristică simplă (antrenată pe primele 309 zile)
    train = df.iloc[:-56]
    dow_means = train.groupby("zi_saptamana")["internari_sectii"].mean()
    month_means = train.groupby("luna")["internari_sectii"].mean() - train["internari_sectii"].mean()
    df["pred_regresie"] = (
        df["zi_saptamana"].map(dow_means)
        + df["luna"].map(month_means).fillna(0) * 0.6
    ).round(1)

    # 3. Model ML Complex supra-ajustat (se degradează pe ultimele 8 săptămâni)
    df["pred_ml_complex"] = df["internari_sectii"] + np.random.normal(0, 1.1, size=days)
    df.loc[df.index[-56:], "pred_ml_complex"] = (
        df.loc[df.index[-56:], "pred_regresie"]
        + np.random.normal(-3.2, 5.2, size=56)
    ).round(1)

    return df

@st.cache_data
def generate_discharge_candidates():
    return pd.DataFrame({
        "Cod Pacient": ["MI-401", "MI-412", "MI-418", "CH-104", "CH-109", "CR-205", "CR-211"],
        "Secție": [
            "Medicină Internă", "Medicină Internă", "Medicină Internă",
            "Chirurgie Generală", "Chirurgie Generală", "Cardiologie", "Cardiologie"
        ],
        "Zile internare": [5, 7, 4, 3, 6, 5, 4],
        "Probabilitate externare mâine (%)": [92, 87, 81, 88, 76, 79, 68],
        "Bilet pregătit": [True, False, False, True, False, False, False],
        "Investigații / Consulturi în așteptare": [
            "Nu", "Ecografie abd.", "Analize sânge", "Nu", "Pansament / aviz", "Holter EKG", "Nu"
        ],
        "Familie anunțată": [True, False, False, True, False, False, True]
    })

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

df_adm = generate_bed_demand_data()

# ---------------------------------------------------------
# SIDEBAR - CONTEXT SPITAL
# ---------------------------------------------------------
st.sidebar.title("🏥 Spital Clinic (Pilot)")
st.sidebar.caption("450 paturi | 3 secții pilot + Bloc Operator")
st.sidebar.divider()
ora_curenta = st.sidebar.radio(
    "Ora actualizării dashboardului (Anexa 6.1):",
    ["07:00 (Dimineața)", "13:00 (Prânz)", "19:00 (Seara)"]
)
st.sidebar.divider()
st.sidebar.info(
    "**Regula Capitolului 6:**\n"
    "Instrumentul anticipează și semnalează; decizia clinică și decizia de alocare rămân la echipă."
)

# ---------------------------------------------------------
# HEADER & TAB-URI
# ---------------------------------------------------------
st.title("Centru de Comandă: Management Medical & AI")
st.caption("Aplicație didactică pentru LP universitar — Capacitate secții, Bloc Operator, Prognoză și Decizie Clinică")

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

    if "07:00" in ora_curenta:
        ext_ef = [1, 0, 2]
        prog_astept = [8, 5, 7]
        ocupate = [72, 47, 55]
    elif "13:00" in ora_curenta:
        ext_ef = [3, 2, 4]
        prog_astept = [5, 3, 4]
        ocupate = [70, 45, 53]
    else:
        ext_ef = [11, 7, 9]
        prog_astept = [0, 0, 0]
        ocupate = [62, 41, 48]

    panou1 = pd.DataFrame({
        "Secția": ["Medicină Internă", "Cardiologie", "Chirurgie Generală"],
        "Paturi contractate": [75, 50, 60],
        "Paturi ocupate": ocupate,
        "Externări planificate azi": [11, 7, 9],
        "Din care efectuate": ext_ef,
        "Internări programate în așteptare": prog_astept
    })
    panou1["Grad ocupare (%)"] = (panou1["Paturi ocupate"] / panou1["Paturi contractate"] * 100).round(1)
    panou1["Paturi libere previzionate la ora 14"] = (
        panou1["Paturi contractate"] - panou1["Paturi ocupate"]
        + (panou1["Externări planificate azi"] - panou1["Din care efectuate"]) * 0.4
    ).round(0).astype(int)

    def semafor(row):
        diff = row["Paturi libere previzionate la ora 14"] - row["Internări programate în așteptare"]
        if diff > 0:
            return "🟢 Verde"
        elif diff == 0:
            return "🟡 Galben"
        else:
            return "🔴 Roșu"

    panou1["Status Semafor"] = panou1.apply(semafor, axis=1)
    st.dataframe(panou1, use_container_width=True, hide_index=True)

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
        b4.metric("DMS Chirurgie (global)", "4.8 zile", help="Atenție: DMS se interpretează pe grupe DRG și în pereche cu reinternările.")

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
        df_ext = generate_discharge_candidates()
        edited_ext = st.data_editor(
            df_ext,
            use_container_width=True,
            hide_index=True,
            disabled=["Cod Pacient", "Secție", "Zile internare", "Probabilitate externare mâine (%)"]
        )
        gata = edited_ext["Bilet pregătit"].sum()
        st.progress(gata / len(edited_ext), text=f"Bilete de externare pregătite din ziua anterioară: {gata} din {len(edited_ext)}")

    with col_reg:
        st.subheader("Reguli de reacție (Panoul 5)")
        reguli = pd.DataFrame({
            "Semnal": [
                "Sold previzionat negativ mâine",
                "Grad ocupare > 90% pe Chirurgie",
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

# =========================================================
# TAB 2: PROGNOZĂ OCUPARE 72H & BACKTESTING (CASETA A)
# =========================================================
with tab2:
    st.subheader("Backtesting pe ultimele 8 săptămâni: Model simplu vs. Model ML complex")
    test_df = df_adm.iloc[-56:].copy()

    def calc_metrics(y_true, y_pred):
        mae = np.mean(np.abs(y_true - y_pred))
        mape = np.mean(np.abs((y_true - y_pred) / y_true)) * 100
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
    prog72 = pd.DataFrame({
        "Ziua": ["Luni", "Marți", "Miercuri"],
        "Internări previzionate (total)": [54, 51, 44],
        "Interval de încredere 80%": ["48 – 60", "45 – 57", "39 – 49"],
        "Externări previzionate": [48, 52, 46],
        "Sold previzionat (pe medie)": ["-6 paturi 🟡", "+1 pat 🟢", "+2 paturi 🟢"],
        "Sold previzionat (pe limita superioară 80%)": ["-12 paturi 🔴", "-5 paturi 🔴", "-3 paturi 🟡"]
    })
    st.dataframe(prog72, use_container_width=True, hide_index=True)

# =========================================================
# TAB 3: SIMULATOR WHAT-IF (VARIABILITATE ARTIFICIALĂ & PILOT)
# =========================================================
with tab3:
    st.subheader("Simulator de Flux: Netezirea programului operator & Externările de dimineață")
    st.markdown(
        "Testează cum se reduc blocajele de paturi și anulările din blocul operator **fără paturi noi**, "
        "urmărind în paralel indicatorul de siguranță (**reinternările neprogramate la 30 de zile**)."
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

    # Impact didactic pe indicatorii secției și blocului operator
    ocupare_varf = max(76.0, 96.0 - (netezire_prog / 100) * 11.5 - (ext_dimineata - 14) * 0.15)
    anulari_bo = max(0, int(round(6 - (netezire_prog / 100) * 4 - (ext_dimineata - 14) * 0.08)))
    dms_sim = max(3.8, 5.4 - (ext_dimineata - 14) * 0.025)

    # Indicator de siguranță: forțarea externărilor > 45% crește reinternările
    reinternari_sim = 8.9 if ext_dimineata <= 45 else 8.9 + (ext_dimineata - 45) * 0.18

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Ocupare de vârf (Luni–Marți)", f"{ocupare_varf:.1f}%", delta=f"{ocupare_varf - 96.0:.1f}%", delta_color="inverse")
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
            "neprogramate la 30 de zile! O DMS mai mică însoțită de reinternări mai mari nu este un succes, ci externare prematură."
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
        a1.metric("Internări cu alertă", f"{rata_alerte:.1f}%", help="Modelul de sepsis din Cap. 3 genera alerte la 18% din internări.")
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
