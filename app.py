"""App per registrare le lavorazioni giornaliere nelle aree di sosta."""
import uuid
from datetime import datetime, timedelta

import gspread
import pandas as pd
import streamlit as st

import auth
import sheets
from config import MAX_TENTATIVI_LOGIN, SQUADRE, TZ
from geo import km_percorso

COL_KM = "Km in linea d'aria"

st.set_page_config(page_title="Aree di sosta", page_icon="🅿️", initial_sidebar_state="collapsed")

st.markdown(
    """
    <style>
    div[data-testid="stButton"] button,
    div[data-testid="stFormSubmitButton"] button { width: 100%; min-height: 3rem; }
    .block-container { padding-top: 1.5rem; padding-bottom: 3rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


# --- Accesso -----------------------------------------------------------------

def schermata_login() -> None:
    st.title("Aree di sosta")
    st.caption("Accedi con il tuo PIN a 4 cifre per registrare le lavorazioni della squadra.")
    with st.form("login"):
        utente = st.text_input("Utente")
        pin = st.text_input("PIN (4 cifre)", type="password", max_chars=4)
        invia = st.form_submit_button("Entra", type="primary")
    if not invia:
        return

    if st.session_state.get("tentativi", 0) >= MAX_TENTATIVI_LOGIN:
        st.error("Troppi tentativi falliti. Ricarica la pagina e riprova.")
        return

    if not auth.pin_valido(pin):
        st.session_state["tentativi"] = st.session_state.get("tentativi", 0) + 1
        st.error("Inserisci un PIN valido di 4 cifre.")
        return

    utenti = sheets.leggi_utenti()
    riga = utenti[utenti["Utente"].str.strip().str.lower() == utente.strip().lower()]
    if not riga.empty and auth.verifica(pin, riga.iloc[0]["Password_hash"]):
        r = riga.iloc[0]
        ruolo = str(r["Ruolo"]).strip().lower() or "operatore"
        squadra = str(r["Squadra"]).strip().upper()
        if ruolo != "admin" and squadra not in SQUADRE:
            st.error("Questo utente non ha una squadra valida. Contatta l'amministratore.")
            return
        st.session_state["utente"] = {"nome": str(r["Utente"]).strip(), "squadra": squadra, "ruolo": ruolo}
        st.session_state["tentativi"] = 0
        st.rerun()
    else:
        st.session_state["tentativi"] = st.session_state.get("tentativi", 0) + 1
        st.error("Utente o PIN non corretti.")


# --- Registrazione -----------------------------------------------------------

def pagina_registra(u: dict, squadra: str) -> None:
    aree = sheets.leggi_aree(squadra)
    lavorazioni = sheets.leggi_lavorazioni()
    oggi = datetime.now(TZ).date()

    data = st.date_input("Data", value=oggi, max_value=oggi, format="DD/MM/YYYY")
    con_meteo = st.toggle("Mostra anche le stazioni meteo", value=False)
    elenco = aree if con_meteo else aree[aree["Tipo"].str.strip().str.lower() != "stazione meteo"]
    if elenco.empty:
        st.info("Nessuna area disponibile per questa squadra.")
        return

    comune = st.selectbox("Comune", sorted(elenco["Comune"].unique()))
    aree_comune = elenco[elenco["Comune"] == comune]
    opzioni = {f"{r['Nome']} ({r['ID']})": i for i, r in aree_comune.iterrows()}
    scelta = st.selectbox("Area di sosta", list(opzioni))
    area = aree_comune.loc[opzioni[scelta]]

    registro = sheets.leggi_registro()
    gia = registro[
        (registro["Squadra"] == squadra)
        & (registro["Data"] == data.isoformat())
        & (registro["ID_Area"] == str(area["ID"]))
    ]
    if not gia.empty:
        st.warning("In questa data per quest'area risultano già: " + ", ".join(sorted(gia["Lavorazione"].unique())) + ".")

    chiave = f"{squadra}_{area['ID']}"
    with st.form("registrazione", clear_on_submit=True):
        st.markdown("**Lavorazioni svolte**")
        scelte = {}
        for i, lav in enumerate(lavorazioni):
            fatta = st.checkbox(lav["nome"], key=f"lav_{chiave}_{i}")
            quantita = 0.0
            if lav["unita"]:
                quantita = st.number_input(
                    f"Quantità – {lav['nome']} ({lav['unita']})",
                    min_value=0.0, step=1.0, key=f"q_{chiave}_{i}",
                )
            scelte[lav["nome"]] = (fatta, quantita)
        note = st.text_area("Note", height=80)
        invia = st.form_submit_button("Salva registrazione", type="primary")

    if not invia:
        return
    svolte = [(nome, q) for nome, (fatta, q) in scelte.items() if fatta]
    if not svolte:
        st.error("Seleziona almeno una lavorazione.")
        return

    adesso = datetime.now(TZ)
    id_reg = uuid.uuid4().hex[:12]
    righe = [
        [id_reg, data.isoformat(), adesso.strftime("%H:%M:%S"), squadra, u["nome"],
         str(area["ID"]), area["Comune"], area["Nome"], area["Tipo"],
         nome, q if q > 0 else "", note.strip()]
        for nome, q in svolte
    ]
    sheets.salva_registrazione(righe)
    st.success(f"Salvato: {area['Nome']} – {len(svolte)} lavorazioni.")


# --- Riepilogo di oggi -------------------------------------------------------

def pagina_oggi(squadra: str) -> None:
    oggi = datetime.now(TZ).date().isoformat()
    registro = sheets.leggi_registro()
    df = registro[(registro["Squadra"] == squadra) & (registro["Data"] == oggi)]
    if df.empty:
        st.info("Oggi non ci sono ancora registrazioni.")
        return
    riepilogo = (
        df.groupby(["ID_Registrazione", "Ora", "Comune", "Nome_Area"], as_index=False)
        .agg(Lavorazioni=("Lavorazione", ", ".join))
        .sort_values("Ora")
    )
    st.metric("Aree registrate oggi", len(riepilogo))
    st.dataframe(riepilogo[["Ora", "Comune", "Nome_Area", "Lavorazioni"]], hide_index=True)


# --- Dashboard ---------------------------------------------------------------

def tabella_km(df: pd.DataFrame, squadre: list) -> pd.DataFrame:
    """Km in linea d'aria tra le aree registrate in sequenza (per squadra e giorno)."""
    punti = {}
    for s in squadre:
        for r in sheets.leggi_aree(s).itertuples():
            if pd.notna(r.lat) and pd.notna(r.lon):
                punti[(s, str(r.ID))] = (float(r.lat), float(r.lon))

    visite = (
        df.drop_duplicates("ID_Registrazione")[["Squadra", "Data", "Ora", "ID_Area"]]
        .sort_values(["Squadra", "Data", "Ora"])
    )
    righe = []
    for (squadra, giorno), g in visite.groupby(["Squadra", "Data"]):
        coord = [punti[(squadra, str(i))] for i in g["ID_Area"] if (squadra, str(i)) in punti]
        righe.append({
            "Data": giorno,
            "Squadra": squadra,
            "Aree registrate": len(g),
            "Con coordinate": len(coord),
            COL_KM: round(km_percorso(coord), 1) if len(coord) >= 2 else 0.0,
        })
    return pd.DataFrame(righe)


def pagina_dashboard(u: dict) -> None:
    registro = sheets.leggi_registro()
    if registro.empty:
        st.info("Non ci sono ancora registrazioni.")
        return

    squadre = st.multiselect("Squadre", SQUADRE, default=SQUADRE) if u["ruolo"] == "admin" else [u["squadra"]]
    df = registro[registro["Squadra"].isin(squadre)].copy()
    df["Data_dt"] = pd.to_datetime(df["Data"], format="%Y-%m-%d", errors="coerce")
    df = df.dropna(subset=["Data_dt"])

    oggi = datetime.now(TZ).date()
    periodo = st.date_input("Periodo", value=(oggi - timedelta(days=29), oggi), format="DD/MM/YYYY")
    if not (isinstance(periodo, (tuple, list)) and len(periodo) == 2):
        st.info("Scegli anche la data finale del periodo.")
        return
    inizio, fine = periodo
    df = df[(df["Data_dt"].dt.date >= inizio) & (df["Data_dt"].dt.date <= fine)]
    lavorazioni = st.multiselect("Lavorazioni", sorted(df["Lavorazione"].unique()))
    if lavorazioni:
        df = df[df["Lavorazione"].isin(lavorazioni)]
    if df.empty:
        st.info("Nessun dato nel periodo scelto.")
        return

    c1, c2, c3 = st.columns(3)
    c1.metric("Registrazioni", df["ID_Registrazione"].nunique())
    c2.metric("Aree visitate", len(df[["Squadra", "ID_Area"]].drop_duplicates()))
    c3.metric("Lavorazioni", len(df))

    st.markdown("#### Lavorazioni eseguite")
    st.bar_chart(df.groupby("Lavorazione").size().rename("Eseguite"))
    st.markdown("#### Registrazioni per giorno")
    st.bar_chart(df.groupby("Data_dt")["ID_Registrazione"].nunique().rename("Registrazioni"))
    st.markdown("#### Registrazioni per comune")
    st.bar_chart(df.groupby("Comune")["ID_Registrazione"].nunique().rename("Registrazioni"))

    quantita = df.dropna(subset=["Quantita"]).groupby("Lavorazione")["Quantita"].sum()
    if not quantita.empty:
        st.markdown("#### Quantità totali")
        st.dataframe(quantita.rename("Totale"))

    st.markdown("#### Distanze")
    km = tabella_km(df, squadre)
    if km.empty or km["Con coordinate"].sum() < 2:
        st.info("Per stimare i km servono le coordinate delle aree nel foglio (colonne Latitudine e Longitudine).")
    else:
        totale_km = km[COL_KM].sum()
        st.metric("Km totali in linea d'aria", f"{totale_km:.1f}".replace(".", ","))
        st.dataframe(km, hide_index=True)
        st.caption(
            "Stima tra le aree registrate in ordine di orario. In montagna il percorso su strada è più lungo."
        )

    st.download_button(
        "Scarica i dati (CSV)",
        df.drop(columns=["Data_dt"]).to_csv(index=False, sep=";").encode("utf-8-sig"),
        file_name=f"registro_{inizio.isoformat()}_{fine.isoformat()}.csv",
        mime="text/csv",
    )


# --- Struttura dell'app ------------------------------------------------------

def main() -> None:
    u = st.session_state.get("utente")
    if not u:
        schermata_login()
        return

    st.title("Aree di sosta")
    ruolo_txt = "amministratore" if u["ruolo"] == "admin" else f"squadra {u['squadra']}"
    with st.expander(f"{u['nome']} ({ruolo_txt})"):
        if st.button("Aggiorna i dati"):
            st.cache_data.clear()
            st.rerun()
        if st.button("Esci"):
            st.session_state.clear()
            st.rerun()

    squadra = u["squadra"]
    if u["ruolo"] == "admin":
        indice = SQUADRE.index(squadra) if squadra in SQUADRE else 0
        squadra = st.selectbox("Squadra di lavoro", SQUADRE, index=indice)

    pagina = st.radio("Sezione", ["Registra", "Oggi", "Dashboard"], horizontal=True, label_visibility="collapsed")
    if pagina == "Registra":
        pagina_registra(u, squadra)
    elif pagina == "Oggi":
        pagina_oggi(squadra)
    else:
        pagina_dashboard(u)


try:
    main()
except ValueError as errore:
    st.error(str(errore))
except gspread.exceptions.GSpreadException:
    st.error("Non riesco a leggere o scrivere lo Sheet. Controlla i nomi dei fogli e la condivisione, poi riprova.")
