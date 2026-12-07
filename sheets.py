"""Lettura e scrittura su Google Sheets tramite gspread e st.secrets."""
import gspread
import pandas as pd
import streamlit as st

from config import (
    CACHE_TTL_S,
    COLONNE_AREE,
    COLONNE_REGISTRO,
    COLONNE_UTENTI,
    LAVORAZIONI_DEFAULT,
    PREFISSO_TAB_AREE,
    SQUADRE,
    TAB_LAVORAZIONI,
    TAB_REGISTRO,
    TAB_UTENTI,
)
from geo import valuta_coordinate


def _apri_spreadsheet():
    if "sheets" not in st.secrets or "spreadsheet_id" not in st.secrets["sheets"]:
        raise ValueError("Configurazione mancante in secrets.toml: [sheets].spreadsheet_id.")
    if "gcp_service_account" not in st.secrets:
        raise ValueError("Configurazione mancante in secrets.toml: [gcp_service_account].")

    credenziali = dict(st.secrets["gcp_service_account"])
    client = gspread.service_account_from_dict(credenziali)
    return client.open_by_key(st.secrets["sheets"]["spreadsheet_id"].strip())


def _records_to_df(ws, colonne_obbligatorie: list[str] | None = None) -> pd.DataFrame:
    valori = ws.get_all_values()
    if not valori:
        return pd.DataFrame(columns=colonne_obbligatorie or [])
    intestazioni = [str(c).strip() for c in valori[0]]
    righe = valori[1:]
    if not righe:
        return pd.DataFrame(columns=intestazioni)

    normalizzate = []
    for r in righe:
        if not any(str(c).strip() for c in r):
            continue
        riga_dict = {}
        for idx, col in enumerate(intestazioni):
            if col:
                riga_dict[col] = r[idx].strip() if idx < len(r) else ""
        normalizzate.append(riga_dict)

    df = pd.DataFrame(normalizzate, columns=[c for c in intestazioni if c])
    if colonne_obbligatorie:
        mancanti = [c for c in colonne_obbligatorie if c not in df.columns]
        if mancanti:
            raise ValueError(f"Nel foglio '{ws.title}' mancano le colonne: {', '.join(mancanti)}.")
    return df


@st.cache_data(ttl=CACHE_TTL_S)
def leggi_utenti() -> pd.DataFrame:
    sh = _apri_spreadsheet()
    ws = sh.worksheet(TAB_UTENTI)
    df = _records_to_df(ws, COLONNE_UTENTI)
    if "Ruolo" not in df.columns:
        df["Ruolo"] = "operatore"
    else:
        df["Ruolo"] = df["Ruolo"].replace("", "operatore")
    return df


@st.cache_data(ttl=CACHE_TTL_S)
def leggi_aree(squadra: str) -> pd.DataFrame:
    sq = str(squadra).strip().upper()
    if sq not in SQUADRE:
        raise ValueError(f"Squadra non riconosciuta: {squadra}.")
    sh = _apri_spreadsheet()
    nome_tab = f"{PREFISSO_TAB_AREE}{sq}"
    ws = sh.worksheet(nome_tab)
    df = _records_to_df(ws, COLONNE_AREE)

    if df.empty:
        df["lat"] = pd.Series(dtype="float64")
        df["lon"] = pd.Series(dtype="float64")
        df["stato_coord"] = pd.Series(dtype="str")
        return df

    df["ID"] = df["ID"].astype(str).str.strip()
    df["Comune"] = df["Comune"].astype(str).str.strip()
    df["Nome"] = df["Nome"].astype(str).str.strip()
    df["Tipo"] = df["Tipo"].astype(str).str.strip()

    col_lat = df["Latitudine"] if "Latitudine" in df.columns else pd.Series([""] * len(df))
    col_lon = df["Longitudine"] if "Longitudine" in df.columns else pd.Series([""] * len(df))

    lats, lons, stati = [], [], []
    for lat_raw, lon_raw in zip(col_lat, col_lon):
        lat, lon, stato = valuta_coordinate(lat_raw, lon_raw)
        lats.append(lat)
        lons.append(lon)
        stati.append(stato)

    df["lat"] = lats
    df["lon"] = lons
    df["stato_coord"] = stati
    return df


@st.cache_data(ttl=CACHE_TTL_S)
def leggi_lavorazioni() -> list[dict]:
    sh = _apri_spreadsheet()
    try:
        ws = sh.worksheet(TAB_LAVORAZIONI)
    except gspread.WorksheetNotFound:
        return [{"nome": nome, "unita": ""} for nome in LAVORAZIONI_DEFAULT]

    df = _records_to_df(ws, ["Lavorazione"])
    if df.empty:
        return [{"nome": nome, "unita": ""} for nome in LAVORAZIONI_DEFAULT]

    risultato = []
    for _, r in df.iterrows():
        nome = str(r.get("Lavorazione", "")).strip()
        if not nome:
            continue
        attiva_val = str(r.get("Attiva", "si")).strip().lower()
        if attiva_val in ("no", "n", "false", "0", "off", "inattiva"):
            continue
        unita = str(r.get("Unita", "")).strip()
        risultato.append({"nome": nome, "unita": unita})

    return risultato or [{"nome": nome, "unita": ""} for nome in LAVORAZIONI_DEFAULT]


@st.cache_data(ttl=CACHE_TTL_S)
def leggi_registro() -> pd.DataFrame:
    sh = _apri_spreadsheet()
    try:
        ws = sh.worksheet(TAB_REGISTRO)
    except gspread.WorksheetNotFound:
        return pd.DataFrame(columns=COLONNE_REGISTRO)

    df = _records_to_df(ws)
    if df.empty:
        return pd.DataFrame(columns=COLONNE_REGISTRO)

    for col in COLONNE_REGISTRO:
        if col not in df.columns:
            df[col] = ""

    df["ID_Registrazione"] = df["ID_Registrazione"].astype(str).str.strip()
    df["Data"] = df["Data"].astype(str).str.strip()
    df["Ora"] = df["Ora"].astype(str).str.strip()
    df["Squadra"] = df["Squadra"].astype(str).str.strip().str.upper()
    df["Operatore"] = df["Operatore"].astype(str).str.strip()
    df["ID_Area"] = df["ID_Area"].astype(str).str.strip()
    df["Comune"] = df["Comune"].astype(str).str.strip()
    df["Nome_Area"] = df["Nome_Area"].astype(str).str.strip()
    df["Tipo"] = df["Tipo"].astype(str).str.strip()
    df["Lavorazione"] = df["Lavorazione"].astype(str).str.strip()
    df["Note"] = df["Note"].astype(str).str.strip()

    quantita_num = pd.to_numeric(
        df["Quantita"].astype(str).str.replace(",", ".", regex=False).str.strip(),
        errors="coerce",
    )
    df["Quantita"] = quantita_num
    return df[COLONNE_REGISTRO]


def salva_registrazione(righe: list[list]) -> None:
    if not righe:
        return
    sh = _apri_spreadsheet()
    try:
        ws = sh.worksheet(TAB_REGISTRO)
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(title=TAB_REGISTRO, rows=1000, cols=len(COLONNE_REGISTRO))
        ws.append_row(COLONNE_REGISTRO, value_input_option="USER_ENTERED")

    intestazioni = [str(c).strip() for c in ws.row_values(1)]
    if not intestazioni:
        ws.append_row(COLONNE_REGISTRO, value_input_option="USER_ENTERED")

    ws.append_rows(righe, value_input_option="USER_ENTERED")
    leggi_registro.clear()
