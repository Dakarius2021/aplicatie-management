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

# Stil minimalist, curat
st.markdown("""
<style>
    .block-container {padding-top: 1.5rem; padding-bottom: 2rem;}
    .metric-card {
        background-color: #f8f9fa;
        border-left: 4px solid #1f77b4;
        padding: 12px 16px;
        border-radius: 4px;
        margin-bottom: 10px;
    }
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------
# GENERARE DATE SINTETICE (REPRODUCTIBILE)
# ---------------------------------------------------------
@st.cache_data
def generate_admissions_data(days=365):
    np.random.seed(42)
    dates = pd.date_range(end="2026-11-30", periods=days, freq="D")
    df = pd.DataFrame({"data": dates})
    df["zi_saptamana"] = df["data"].dt.dayofweek  # 0=Luni, 6=Duminica
    df["luna"] = df["data"].dt.month

    # Efect zi săptămână (vârf Luni-Marți, scădere weekend)
    dow_effect = {0: 8.5, 1: 6.0, 2: 3.0, 3: 2.0, 4: 0.5, 5: -6.5, 6: -8.0}
    # Efect sezonier (iarnă / sezon gripal)
    season_effect = 5.5 * np.cos(2 * np.pi * (df["data"].dt.dayofyear - 25) / 365)

    base = 38 + df["zi_saptamana"].map(dow_effect) + season_effect
    noise = np.random.normal(0, 3.2, size=days)
    df["internari_upu"] = np.maximum(15, np.round(base + noise)).astype(int)

    # Mică perturbare atipică în ultimele 30 de zile (ex. val gripal)
    df.loc[df.index[-30:], "internari_upu"] += np.random.randint(2, 6, size=30)

    # 1. Model Naiv Sezonier (valoarea de acum 7 zile)
    df["pred_naiv"] = df["internari_upu"].shift(7)

    # 2. Regresie calendaristică simplă (antrenată pe primele 309 zile)
    train = df.iloc[:-56]
    dow_means = train.groupby("zi_saptamana")["internari_upu"].mean()
    month_means = train.groupby("luna")["internari_upu"].mean() - train["internari_upu"].mean()
    df["pred_regresie"] = (
        df["zi_saptamana"].map(dow_means)
        + df["luna"].map(month_means).fillna(0) * 0.6
    ).round(1)

    # 3. Model ML Complex supra-ajustat (excelent pe train, degradat pe ultimele 8 săptămâni)
    df["pred_ml_complex"] = df["internari_upu"] + np.random.normal(0, 1.2, size=days)
    # Pe perioada de test (ultimele 56 zile), suferă de derivă / overfitting
    df.loc[df.index[-56:], "pred_ml_complex"] = (
        df.loc[df.index[-56:], "pred_regresie"]
        + np.random.normal(-3.5, 5.5, size=56)
    ).round(1)

    return df

@st.cache_data
def generate_upu_wait_times():
    np.random.seed(101)
    # Distribuție asimetrică la dreapta (cozi lungi!)
    normal_waits = np.random.gamma(shape=3.2, scale=1.3, size=180)
    long_tail = np.random.uniform(7.5, 14.5, size=40)
    waits = np.concatenate([normal_waits, long_tail])
    return np.round(waits, 2)

@st.cache_data
def generate_discharge_candidates():
    return pd.DataFrame({
        "Cod Pacient": ["MI-401", "MI-412", "MI-418", "CR-205", "CR-211", "MI-425", "CR-219"],
        "Secție": ["Medicină Internă", "Medicină Internă", "Medicină Internă", "Cardiologie", "Cardiologie", "Medicină Internă", "Cardiologie"],
        "Zile internare": [5, 7, 4, 6, 3, 9, 5],
        "Probabilitate externare mâine (%)": [91, 86, 82, 79, 74, 68, 63],
        "Bilet pregătit": [True, False, False, True, False, False, False],
        "Investigații în așteptare": ["Nu", "Ecografie abd.", "Analize sânge", "Nu", "Holter EKG", "Consult nefro", "Nu"],
        "Familie anunțată": [True, False, False, False, False, False, True]
    })

df_adm = generate_admissions_data()
upu_waits = generate_upu_wait_times()

# ---------------------------------------------------------
# SIDEBAR - CONTEXT SPITAL
# ---------------------------------------------------------
st.sidebar.title("🏥 Spital Județean (Pilot)")
st.sidebar.caption("650 paturi | ~220 prezentări/zi UPU")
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
st.caption("Aplicație didactică pentru LP universitar — Capacitate, Flux, Prognoză și Suport Decizional Clinic")

tab1, tab2, tab3, tab4 = st.tabs([
    "1. Dashboard Capacitate (Anexa 6.1)",
    "2. Prognoză 72h & Backtesting",
    "3. Simulator What-If (Pilot 90 zile)",
    "4. Decizie Clinică & Alert Fatigue"
])

# =========================================================
# TAB 1: DASHBOARD DE CAPACITATE (ANEXA 6.1)
# =========================================================
with tab1:
    st.subheader(f"Panoul 1: Situația pe secții — {ora_curenta}")

    # Ajustare cifre în funcție de ora selectată (ilustrează asincronia dimineață vs. după-amiază)
    if "07:00" in ora_curenta:
        ext_ef = [1, 0, 2]
        upu_astept = [6, 4, 3]
        ocupate = [72, 48, 53]
    elif "13:00" in ora_curenta:
        ext_ef = [3, 2, 5]
        upu_astept = [9, 5, 2]
        ocupate = [70, 47, 50]
    else:
        ext_ef = [11, 7, 8]
        upu_astept = [2, 1, 1]
        ocupate = [64, 43, 47]

    panou1 = pd.DataFrame({
        "Secția": ["Medicină Internă", "Cardiologie", "Chirurgie Generală"],
        "Paturi contractate": [75, 50, 60],
        "Paturi ocupate": ocupate,
        "Externări planificate azi": [11, 7, 9],
        "Din care efectuate": ext_ef,
        "Pacienți în UPU cu decizie de internare": upu_astept
    })
    panou1["Grad ocupare (%)"] = (panou1["Paturi ocupate"] / panou1["Paturi contractate"] * 100).round(1)
    panou1["Paturi libere previzionate la ora 14"] = (
        panou1["Paturi contractate"] - panou1["Paturi ocupate"] + (panou1["Externări planificate azi"] - panou1["Din care efectuate"]) * 0.4
    ).round(0).astype(int)

    def semafor(row):
        diff = row["Paturi libere previzionate la ora 14"] - row["Pacienți în UPU cu decizie de internare"]
        if diff > 0:
            return "🟢 Verde"
        elif diff == 0:
            return "🟡 Galben"
        else:
            return "🔴 Roșu"

    panou1["Status Semafor"] = panou1.apply(semafor, axis=1)
    st.dataframe(panou1, use_container_width=True, hide_index=True)

    st.divider()

    # Panoul 2: UPU (Mediana vs. Media vs. P90)
    col_upu1, col_upu2 = st.columns([1.2, 1.8])
    with col_upu1:
        st.subheader("Panoul 2: Blocajul din UPU (ultimele 24h)")
        mediana_upu = np.median(upu_waits)
        media_upu = np.mean(upu_waits)
        p90_upu = np.percentile(upu_waits, 90)
        peste_6h = int(np.sum(upu_waits > 6))

        c1, c2 = st.columns(2)
        c1.metric("Mediana așteptare pat", f"{mediana_upu:.1f} ore")
        c2.metric("Percentila 90 (P90)", f"{p90_upu:.1f} ore", delta="Cozile lungi!", delta_color="inverse")
        c3, c4 = st.columns(2)
        c3.metric("Media (înșelătoare)", f"{media_upu:.1f} ore")
        c4.metric("Pacienți > 6 ore în UPU", f"{peste_6h} pacienți", delta="Risc mortalitate ↑", delta_color="inverse")

        st.caption("Notă: Studiul EMJ (2022) arată creșterea mortalității la 30 de zile începând de la ~5 ore de așteptare în UPU.")

    with col_upu2:
        fig_upu = px.histogram(
            upu_waits, nbins=25,
            labels={"value": "Ore de la decizia de internare la sosirea în secție", "count": "Nr. pacienți"},
            title="Distribuția timpului de așteptare în UPU (Media ascunde cozile)"
        )
        fig_upu.add_vline(x=mediana_upu, line_dash="dash", line_color="blue", annotation_text=f"Mediana: {mediana_upu:.1f}h")
        fig_upu.add_vline(x=p90_upu, line_dash="solid", line_color="red", annotation_text=f"P90: {p90_upu:.1f}h")
        fig_upu.update_layout(showlegend=False, height=320, margin=dict(t=40, b=20))
        st.plotly_chart(fig_upu, use_container_width=True)

    st.divider()

    # Panoul 4 & 5: Externările de mâine + Reguli de reacție
    col_ext, col_reg = st.columns([1.6, 1.0])
    with col_ext:
        st.subheader("Panoul 4: Externările de mâine (Ședința de după-amiază)")
        st.caption("Lista este o invitație la discuție, nu o decizie clinică. Bifați stadiul pregătirii:")
        df_ext = generate_discharge_candidates()
        edited_ext = st.data_editor(
            df_ext,
            use_container_width=True,
            hide_index=True,
            disabled=["Cod Pacient", "Secție", "Zile internare", "Probabilitate externare mâine (%)"]
        )
        gata = edited_ext["Bilet pregătit"].sum()
        st.progress(gata / len(edited_ext), text=f"Bilete de externare pregătite din timp: {gata} din {len(edited_ext)}")

    with col_reg:
        st.subheader("Panoul 5: Reguli de reacție")
        reguli = pd.DataFrame({
            "Semnal": [
                "Sold previzionat negativ mâine",
                "Peste 5 pacienți în UPU > 6 ore",
                "Eroarea prognozei peste prag 2 săpt."
            ],
            "Acțiune": [
                "Revizuire internări programate; pregătire externări dimineață",
                "Alocare paturi între secții (procedura de aflux)",
                "Revalidarea modelului (risc de derivă)"
            ],
            "Cine": [
                "Șeful de secție, asistenta-șefă",
                "Director medical / medic-șef gardă",
                "Statistician + Comitet AI"
            ]
        })
        st.dataframe(reguli, use_container_width=True, hide_index=True)
        if peste_6h > 5:
            st.error(f"🚨 **ALERTĂ ACTIVĂ:** {peste_6h} pacienți așteaptă de peste 6 ore în UPU → Se activează procedura de aflux!")

# =========================================================
# TAB 2: PROGNOZĂ 72H & BACKTESTING (CASETA A)
# =========================================================
with tab2:
    st.subheader("Backtesting pe ultimele 8 săptămâni: De ce modelul simplu bate adesea modelul complex")
    test_df = df_adm.iloc[-56:].copy()

    def calc_metrics(y_true, y_pred):
        mae = np.mean(np.abs(y_true - y_pred))
        mape = np.mean(np.abs((y_true - y_pred) / y_true)) * 100
        return mae, mape

    mae_naiv, mape_naiv = calc_metrics(test_df["internari_upu"], test_df["pred_naiv"])
    mae_reg, mape_reg = calc_metrics(test_df["internari_upu"], test_df["pred_regresie"])
    mae_ml, mape_ml = calc_metrics(test_df["internari_upu"], test_df["pred_ml_complex"])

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
    fig_bt.add_trace(go.Scatter(x=test_df["data"], y=test_df["internari_upu"], mode="lines+markers", name="Real (Internări UPU)", line=dict(color="black", width=2.5)))
    if "Model Naiv Sezonier" in modele_selectate:
        fig_bt.add_trace(go.Scatter(x=test_df["data"], y=test_df["pred_naiv"], mode="lines", name="Naiv Sezonier", line=dict(dash="dot", color="gray")))
    if "Regresie Calendaristică" in modele_selectate:
        fig_bt.add_trace(go.Scatter(x=test_df["data"], y=test_df["pred_regresie"], mode="lines", name="Regresie Calendaristică", line=dict(color="#1f77b4", width=2)))
    if "ML Complex (Supra-ajustat)" in modele_selectate:
        fig_bt.add_trace(go.Scatter(x=test_df["data"], y=test_df["pred_ml_complex"], mode="lines", name="ML Complex", line=dict(color="#d62728", dash="dash")))

    fig_bt.update_layout(title="Comparație predicții vs. realitate (ultimele 8 săptămâni, incluzând val gripal)", xaxis_title="Data", yaxis_title="Internări / zi", height=380)
    st.plotly_chart(fig_bt, use_container_width=True)

    st.divider()
    st.subheader("Panoul 3: Prognoza pe 72 de ore (Decizia de capacitate se ia pe limita superioară!)")
    prog72 = pd.DataFrame({
        "Ziua": ["Azi (Joi)", "Mâine (Vineri)", "Poimâine (Sâmbătă)"],
        "Internări previzionate UPU": [45, 42, 34],
        "Interval de încredere 80%": ["38 – 52", "36 – 48", "28 – 40"],
        "Internări programate": [12, 8, 2],
        "Externări previzionate": [46, 51, 24],
        "Sold previzionat (pe medie)": ["+11 paturi", "+1 pat", "+12 paturi"],
        "Sold previzionat (pe limita superioară 80%)": ["-4 paturi 🔴", "-5 paturi 🔴", "+6 paturi 🟢"]
    })
    st.dataframe(prog72, use_container_width=True, hide_index=True)

# =========================================================
# TAB 3: SIMULATOR WHAT-IF (VARIABILITATE ARTIFICIALĂ & PILOT)
# =========================================================
with tab3:
    st.subheader("Simulator de Flux: Sincronizare vs. Paturi noi")
    st.markdown(
        "Testează cum se schimbă blocajul din UPU dacă modifici **procesul** (fără să cumperi niciun pat nou), "
        "urmărind în paralel indicatorul de siguranță (**reinternările la 30 de zile**)."
    )

    col_s1, col_s2 = st.columns(2)
    with col_s1:
        ext_dimineata = st.slider(
            "Ponderea externărilor înainte de ora 12 (%)",
            min_value=14, max_value=60, value=14, step=1,
            help="Valoarea inițială din studiul de caz: 14%. Ținta după pilotul de 90 de zile: ~31%."
        )
    with col_s2:
        netezire_prog = st.slider(
            "Uniformizarea internărilor programate Luni–Vineri (%)",
            min_value=0, max_value=100, value=0, step=10,
            help="0% = concentrate Luni–Marți (variabilitate artificială mare). 100% = distribuite uniform."
        )

    # Model simplu de impact didactic
    reducere_ext = (ext_dimineata - 14) * 0.085
    reducere_prog = (netezire_prog / 100) * 1.1
    mediana_sim = max(1.8, 5.7 - reducere_ext - reducere_prog)
    p90_sim = max(4.2, 11.4 - reducere_ext * 1.6 - reducere_prog * 1.8)

    # Indicator de siguranță: dacă forțăm externările > 45%, crește riscul de externări premature
    reinternari_sim = 8.9 if ext_dimineata <= 45 else 8.9 + (ext_dimineata - 45) * 0.18

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Mediana UPU -> Pat", f"{mediana_sim:.1f} ore", delta=f"{mediana_sim - 5.7:.1f} ore", delta_color="inverse")
    k2.metric("P90 UPU -> Pat", f"{p90_sim:.1f} ore", delta=f"{p90_sim - 11.4:.1f} ore", delta_color="inverse")
    k3.metric("Externări < ora 12", f"{ext_dimineata}%", delta=f"+{ext_dimineata - 14}%")
    k4.metric(
        "Reinternări la 30 zile (Siguranță)",
        f"{reinternari_sim:.1f}%",
        delta=f"+{reinternari_sim - 8.9:.1f}%" if reinternari_sim > 8.9 else "Stabil",
        delta_color="inverse" if reinternari_sim > 8.9 else "off"
    )

    if reinternari_sim > 9.5:
        st.warning(
            "⚠️ **Atenție (Indicatori în perechi):** Forțarea externărilor peste 45% a început să crească rata reinternărilor "
            "neprogramate la 30 de zile! Îngrijorarea șefului de secție privind externările premature este acum confirmată de date."
        )
    elif mediana_sim <= 4.0:
        st.success(
            "✅ **Obiectiv pilot atins:** Mediana de așteptare în UPU a scăzut sub 4 ore fără paturi suplimentare, "
            "iar rata reinternărilor la 30 de zile a rămas stabilă."
        )

# =========================================================
# TAB 4: DECIZIA CLINICĂ (ALERT FATIGUE & SCORUL LACE)
# =========================================================
with tab4:
    col_af, col_lace = st.columns([1.3, 1.0])

    with col_af:
        st.subheader("Calibrare prag de alertă: Oboseala alertelor vs. Cazuri ratate")
        st.caption("Simulare pe 1.000 de internări (prevalență reală sepsis/agravare: 5%, adică 50 de cazuri critice).")

        prag = st.slider("Pragul de declanșare al alertei (scor probabilitate):", 0.10, 0.90, 0.30, 0.05)

        # Curbe sintetice realiste (Sensibilitate și Alerte False în funcție de prag)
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
            st.warning("🟡 **Prag prea restrictiv:** Puține alerte false, dar ratezi prea mulți pacienți critici.")
        else:
            st.info("🟢 **Zonă de echilibru:** Necesită monitorizarea ratei de acceptare (dacă se apropie de 100%, semnalează *automation bias*).")

    with col_lace:
        st.subheader("Benchmark: Scorul simplu LACE")
        st.caption("Orice model AI de risc de reinternare propus de un furnizor trebuie să bată acest scor pe datele spitalului.")

        los = st.number_input("L — Durata spitalizării (zile)", 1, 30, 5)
        acuity = st.checkbox("A — Internare de urgență (acută)", value=True)
        charlson = st.slider("C — Indice comorbidități Charlson", 0, 6, 2)
        ed_visits = st.slider("E — Prezentări UPU în ultimele 6 luni", 0, 5, 1)

        # Calcul standard LACE
        l_pts = 1 if los == 1 else (2 if los == 2 else (3 if los == 3 else (4 if los <= 6 else (5 if los <= 13 else 7))))
        a_pts = 3 if acuity else 0
        c_pts = 5 if charlson >= 4 else charlson
        e_pts = min(ed_visits, 4)
        lace_total = l_pts + a_pts + c_pts + e_pts

        st.metric("Scor LACE Total (0–19)", f"{lace_total} puncte")
        if lace_total >= 10:
            st.error("**Risc MARE de reinternare (≥10):** Declanșează intervenția (apel la 48h + reconciliere medicație).")
        elif lace_total >= 5:
            st.warning("**Risc MODERAT (5–9):** Programare control ambulatoriu înainte de externare.")
        else:
            st.success("**Risc SCĂZUT (0–4):** Externare standard.")