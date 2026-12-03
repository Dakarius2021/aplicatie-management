import unicodedata
import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go

# ---------------------------------------------------------
# CONFIGURARE PAGINĂ
# ---------------------------------------------------------
st.set_page_config(
    page_title="LP Management Medical & AI (Cap. 6)",
    page_icon="🏥",
    layout="wide"
)

st.markdown("""
<style>
    .block-container {padding-top: 1.5rem; padding-bottom: 2rem;}
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------
# ÎNCĂRCARE OPȚIONALĂ EXCEL (COMPATIBIL CU MODELUL TĂU)
# ---------------------------------------------------------
def normalize_col(name: str) -> str:
    nfkd = unicodedata.normalize("NFKD", str(name).strip().lower())
    clean = "".join(c for c in nfkd if not unicodedata.combining(c))
    return clean.replace(" ", "_").replace("-", "_")

def load_excel(uploaded_file) -> pd.DataFrame:
    df = pd.read_excel(uploaded_file)
    col_map = {normalize_col(c): c for c in df.columns}
    c_sec = next((orig for norm, orig in col_map.items() if "secti" in norm), None)
    c_pat = next((orig for norm, orig in col_map.items() if "contract" in norm), None)
    c_ocu = next((orig for norm, orig in col_map.items() if "ocupat" in norm), None)
    c_ext = next((orig for norm, orig in col_map.items() if "externar" in norm), None)

    if not all([c_sec, c_pat, c_ocu, c_ext]):
        raise ValueError("Excel-ul trebuie să aibă coloanele: Sectia, Paturi_contractate, Paturi_ocupate, Externari_azi.")

    return pd.DataFrame({
        "Secția": df[c_sec].astype(str).str.strip(),
        "Paturi": pd.to_numeric(df[c_pat], errors="coerce").fillna(50).astype(int).clip(lower=10),
        "Ocupate": pd.to_numeric(df[c_ocu], errors="coerce").fillna(45).astype(int).clip(lower=1),
        "Externări": pd.to_numeric(df[c_ext], errors="coerce").fillna(10).astype(int).clip(lower=2),
    })

# ---------------------------------------------------------
# SIDEBAR MINIMALIST
# ---------------------------------------------------------
st.sidebar.title("🏥 Setări LP")
uploaded_file = st.sidebar.file_uploader(
    "Încarcă Excel-ul tău (opțional):",
    type=["xlsx", "xls"]
)

if uploaded_file is not None:
    try:
        df_sec = load_excel(uploaded_file)
        sectie_aleasa = st.sidebar.selectbox("Alege secția pentru demonstrație:", df_sec["Secția"].tolist())
        row_sel = df_sec[df_sec["Secția"] == sectie_aleasa].iloc[0]
        paturi_sec = int(row_sel["Paturi"])
        ocupate_sec = int(row_sel["Ocupate"])
        externari_zi = int(row_sel["Externări"])
        st.sidebar.success(f"Activ: {sectie_aleasa} ({paturi_sec} paturi)")
    except Exception as e:
        st.sidebar.error(f"Eroare fișier: {e}")
        sectie_aleasa, paturi_sec, ocupate_sec, externari_zi = "Medicină Internă (Demo)", 50, 46, 10
else:
    sectie_aleasa, paturi_sec, ocupate_sec, externari_zi = "Medicină Internă (Demo)", 50, 46, 10
    st.sidebar.caption("Rulează pe secția demonstrativă (50 paturi). Poți încărca oricând Excel-ul tău.")

st.sidebar.divider()
st.sidebar.info(
    "**Ideea centrală a LP-ului:**\n"
    "Algoritmul anticipează și semnalează; decizia de organizare și cea clinică rămân la echipă."
)

# ---------------------------------------------------------
# HEADER & 3 LECȚII
# ---------------------------------------------------------
st.title("Management Medical & AI — Simulator Didactic")
st.caption(f"Secția analizată: **{sectie_aleasa}** | Capacitate: **{paturi_sec} paturi**")

tab1, tab2, tab3 = st.tabs([
    "Lecția 1: Sincronizarea paturilor",
    "Lecția 2: Model simplu vs. AI scump",
    "Lecția 3: Oboseala alertelor"
])

# =========================================================
# LECȚIA 1: DE CE AVEM BLOCAJ DACĂ SPITALUL NU E PLIN?
# =========================================================
with tab1:
    st.subheader("De ce avem pacienți care așteaptă pat, deși secția nu e plină tot anul?")
    st.write(
        f"Pe parcursul unui an, secția **{sectie_aleasa}** are o ocupare medie de ~70%. "
        f"Însă într-o zi de luni dimineață, **{ocupate_sec} din {paturi_sec} paturi** sunt ocupate, "
        f"iar pacienții noi vin dimineața, în timp ce externările pleacă după-amiaza."
    )

    ext_dimineata = st.slider(
        "Câte dintre externările zilei reușim să le pregătim înainte de ora 12 (%)?",
        min_value=15, max_value=70, value=15, step=5
    )

    # Distribuție simplă pe ore (08:00 - 18:00)
    ore = ["08:00", "09:00", "10:00", "11:00", "12:00", "13:00", "14:00", "15:00", "16:00", "17:00", "18:00"]
    sosiri_ponderi = np.array([0.05, 0.20, 0.25, 0.22, 0.13, 0.05, 0.04, 0.03, 0.02, 0.01, 0.00])
    total_sosiri = max(externari_zi, int(round(externari_zi * 1.1)))
    sosiri_ora = np.round(total_sosiri * sosiri_ponderi, 1)

    # Externările se mută spre dimineață pe măsură ce crește sliderul
    p_dim = ext_dimineata / 100.0
    p_dupa = 1.0 - p_dim
    ext_ponderi = np.array([
        0.00,
        p_dim * 0.20, p_dim * 0.35, p_dim * 0.45,  # 09:00 - 11:00
        p_dupa * 0.05, p_dupa * 0.10, p_dupa * 0.25, p_dupa * 0.30, p_dupa * 0.20, p_dupa * 0.08, p_dupa * 0.02
    ])
    externari_ora = np.round(externari_zi * ext_ponderi, 1)

    # Calcul blocaj la prânz (diferența dintre sosiri cumulate și paturi libere + externări cumulate)
    paturi_libere_start = max(0, paturi_sec - ocupate_sec)
    cum_sosiri = np.cumsum(sosiri_ora)
    cum_eliberari = paturi_libere_start + np.cumsum(externari_ora)
    deficit_ora = np.maximum(0, cum_sosiri - cum_eliberari)
    pacienti_blocati_varf = int(np.ceil(np.max(deficit_ora)))

    # Indicator de siguranță (pereche): reinternări la 30 zile
    reinternari = 8.9 if ext_dimineata <= 45 else round(8.9 + (ext_dimineata - 45) * 0.18, 1)

    c1, c2, c3 = st.columns(3)
    c1.metric("Externări înainte de ora 12", f"{ext_dimineata}%")
    c2.metric(
        "Pacienți blocați fără pat (vârf la prânz)",
        f"{pacienti_blocati_varf} pacienți",
        delta="Fără blocaj!" if pacienti_blocati_varf == 0 else "Așteaptă eliberarea patului",
        delta_color="normal" if pacienti_blocati_varf == 0 else "inverse"
    )
    c3.metric(
        "Reinternări la 30 de zile (Siguranță)",
        f"{reinternari}%",
        delta="Stabil" if reinternari <= 9.2 else "Creștere periculoasă!",
        delta_color="off" if reinternari <= 9.2 else "inverse"
    )

    fig1 = go.Figure()
    fig1.add_trace(go.Bar(x=ore, y=sosiri_ora, name="Pacienți noi care vin (cerere)", marker_color="#d62728", opacity=0.85))
    fig1.add_trace(go.Bar(x=ore, y=externari_ora, name="Paturi eliberate prin externări", marker_color="#1f77b4", opacity=0.85))
    fig1.update_layout(
        barmode="group",
        title="Când vin pacienții vs. Când se eliberează paturile",
        xaxis_title="Ora zilei",
        yaxis_title="Număr pacienți / oră",
        height=340,
        legend=dict(orientation="h", y=1.12)
    )
    st.plotly_chart(fig1, use_container_width=True)

    if reinternari > 9.2:
        st.error(
            "⚠️ **Atenție — Indicatorii se citesc în perechi!** Ai forțat externările peste 45%, iar rata de reinternare la 30 de zile a început să crească. "
            "Soluția nu este să grăbim decizia medicală, ci să pregătim actele din seara anterioară pentru pacienții deja stabili."
        )
    elif pacienti_blocati_varf == 0:
        st.success(
            "✅ **Lecția 1 demonstrată:** Blocajul a dispărut complet **fără să cumpărăm niciun pat nou**, doar prin sincronizarea orei de externare."
        )
    else:
        st.info("👉 Mișcă sliderul spre dreapta (30%–45%) și urmărește cum se mută barele albastre spre dimineață și dispare blocajul.")

# =========================================================
# LECȚIA 2: MERITĂ UN AI SCUMP DE PROGNOZĂ?
# =========================================================
with tab2:
    st.subheader("Merită să cumpărăm un model AI complex pentru prognoza internărilor?")
    st.write(
        "Un furnizor îți propune un software AI scump care estimează câți pacienți se vor interna zilnic. "
        "Compară-l pe ultimele 8 săptămâni cu un **model simplu** (media pe ziua săptămânii, calculată în Excel)."
    )

    model_ales = st.radio(
        "Alege modelul pe care vrei să îl testezi pe datele secției:",
        ["Model Simplu (media pe ziua săptămânii)", "Model AI Complex (de la furnizor)"],
        horizontal=True
    )

    @st.cache_data
    def get_forecast_demo(base_daily: int):
        np.random.seed(42)
        zile = pd.date_range(end="2026-11-30", periods=56, freq="D")
        dow = zile.dayofweek
        efect_zi = np.array([1.25, 1.15, 1.05, 1.0, 0.9, 0.65, 0.60])
        real = np.maximum(2, np.round(base_daily * efect_zi[dow] + np.random.normal(0, max(1.0, base_daily * 0.12), 56))).astype(int)
        # Mic val sezonier în ultimele 2 săptămâni
        real[-14:] += max(1, int(round(base_daily * 0.18)))

        pred_simplu = np.round(base_daily * efect_zi[dow], 1)
        pred_complex = np.maximum(1, np.round(pred_simplu + np.random.normal(-base_daily * 0.10, max(1.5, base_daily * 0.26), 56), 1))
        return pd.DataFrame({"Data": zile, "Real": real, "Simplu": pred_simplu, "Complex": pred_complex})

    df_prog = get_forecast_demo(max(6, externari_zi))
    col_pred = "Simplu" if "Simplu" in model_ales else "Complex"
    eroare_medie = np.mean(np.abs(df_prog["Real"] - df_prog[col_pred]))

    if col_pred == "Simplu":
        st.success(f"### 📏 Rezultat: Acest model greșește, în medie, cu **{eroare_medie:.1f} pacienți pe zi**.")
    else:
        st.error(f"### 📏 Rezultat: Acest model greșește, în medie, cu **{eroare_medie:.1f} pacienți pe zi**.")

    fig2 = go.Figure()
    fig2.add_trace(go.Scatter(x=df_prog["Data"], y=df_prog["Real"], mode="lines+markers", name="Internări reale", line=dict(color="black", width=2.5)))
    fig2.add_trace(go.Scatter(
        x=df_prog["Data"],
        y=df_prog[col_pred],
        mode="lines",
        name=model_ales,
        line=dict(color="#1f77b4" if col_pred == "Simplu" else "#d62728", width=2.5, dash="dash")
    ))
    fig2.update_layout(
        title="Predicția vs. Realitatea (ultimele 8 săptămâni, incluzând un val sezonier)",
        xaxis_title="Data",
        yaxis_title="Internări / zi",
        height=350,
        legend=dict(orientation="h", y=1.12)
    )
    st.plotly_chart(fig2, use_container_width=True)

    st.info(
        "💡 **Ce întrebi furnizorul înainte să semnezi contractul:** "
        "*«Demonstrați-mi pe datele spitalului nostru că algoritmul dumneavoastră bate o simplă medie pe ziua săptămânii.»*"
    )

# =========================================================
# LECȚIA 3: UNDE PUNEM PRAGUL DE ALERTĂ?
# =========================================================
with tab3:
    st.subheader("Unde setăm pragul de alertă ca să protejăm pacienții fără să obosim medicii?")
    st.write(
        "Imaginează-ți un sistem AI instalat pe secție care trimite alerte atunci când un pacient internat riscă să se agraveze grav (ex. sepsis). "
        "Decide cât de sensibil să fie sistemul:"
    )

    sensibilitate = st.slider(
        "Setarea sistemului (1 = Foarte strict / puține alerte  ↔  10 = Foarte prudent / alertează aproape orice)",
        min_value=1, max_value=10, value=5
    )

    # Valori didactice intuitive (per lună pe o secție)
    # La sensibilitate mare (8-10): aproape 0 cazuri ratate, dar foarte multe alerte false pe zi
    alerte_false_zi = int(round(1.5 * np.exp(0.32 * sensibilitate)))
    cazuri_ratate_luna = max(0, int(round(12 - 1.35 * sensibilitate)))

    st.divider()
    col_a, col_b = st.columns(2)
    with col_a:
        st.metric(
            "🔔 Alerte FALSE pe zi (zgomot pentru echipă)",
            f"{alerte_false_zi} alerte / zi",
            delta="Prea multe — medicii le vor ignora!" if alerte_false_zi >= 18 else "Gestionabil",
            delta_color="inverse" if alerte_false_zi >= 18 else "normal"
        )
    with col_b:
        st.metric(
            "🚨 Cazuri grave RATATE pe lună",
            f"{cazuri_ratate_luna} pacienți / lună",
            delta="Risc mare pentru pacienți!" if cazuri_ratate_luna >= 5 else "Risc redus",
            delta_color="inverse" if cazuri_ratate_luna >= 5 else "normal"
        )

    st.divider()
    if alerte_false_zi >= 18:
        st.error(
            "🔴 **OBOSEALA ALERTELOR (Alert Fatigue):** Sistemul sună de zeci de ori pe zi fără motiv real. "
            "În practică, medicii și asistentele vor ajunge să închidă toate alertele fără să le citească — inclusiv pe cele adevărate."
        )
    elif cazuri_ratate_luna >= 5:
        st.warning(
            "🟡 **PRAG PREA STRICT:** Echipa are liniște, dar sistemul ratează prea mulți pacienți care se agravează. "
            "Nu își îndeplinește rolul de plasă de siguranță."
        )
    else:
        st.success(
            "🟢 **ZONĂ DE ECHILIBRU:** Sistemul prinde majoritatea cazurilor grave fără să sufoce tura cu alerte false. "
            "Atenție însă la celălalt risc: dacă medicii aprobă 100% din recomandări fără verificare, apare **automatismul (automation bias)**."
        )

    st.caption(
        "Întrebare pentru discuția de grup: *În spitalul dumneavoastră, cine ar trebui să decidă unde se pune acest prag — furnizorul, IT-ul sau Comitetul Medical?*"
    )
