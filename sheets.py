"""Client verso il Google Apps Script collegato al Google Sheet."""
import pandas as pd
import requests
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


class SheetApiError(RuntimeError):
    """Errore di comunicazione o risposta dal Web App Google Apps Script."""


def _config_api() -> tuple[str, str]:
    if "apps_script" not in st.secrets:
        raise ValueError("Configurazione mancante in secrets.toml: [apps_script].")
    url = str(st.secrets["apps_script"].get("url", "")).strip()
    token = str(st.secrets["apps_script"].get("token", "")).strip()
    if not url or not token:
        raise ValueError("Configurazione incompleta in secrets.toml: servono [apps_script].url e token.")
    return url, token


def _chiama_get(azione: str, foglio: str | None = None) -> dict:
    url, token = _config_api()
    params = {"action": azione, "token": token}
    if foglio:
        params["sheet"] = foglio
    try:
        resp = requests.get(url, params=params, timeout=30)
        resp.raise_for_status()
        payload = resp.json()
    except Exception as exc:
        raise SheetApiError(f"Errore di collegamento ad Apps Script: {exc}") from exc

    if not isinstance(payload, dict) or not payload.get("ok"):
        msg = payload.get("error") if isinstance(payload, dict) else "Risposta non valida."
        raise SheetApiError(f"Apps Script ha restituito errore: {msg}")
    return payload


def _chiama_post(payload: dict) -> dict:
    url, token = _config_api()
    body = dict(payload)
    body["token"] = token
    try:
        resp = requests.post(url, json=body, timeout=30)
        resp.raise_for_status()
        data = resp.json()
    except Exception as exc:
        raise SheetApiError(f"Errore di scrittura verso Apps Script: {exc}") from exc

    if not isinstance(data, dict) or not data.get("ok"):
        msg = data.get("error") if isinstance(data, dict) else "Risposta non valida."
        raise SheetApiError(f"Apps Script ha restituito errore: {msg}")
    return data


def _valori_to_df(valori: list[list], colonne_obbligatorie: list[str] | None = None) -> pd.DataFrame:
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
                riga_dict[col] = str(r[idx]).strip() if idx < len(r) else ""
        normalizzate.append(riga_dict)

    df = pd.DataFrame(normalizzate, columns=[c for c in intestazioni if c])
    if colonne_obbligatorie:
        mancanti = [c for c in colonne_obbligatorie if c not in df.columns]
        if mancanti:
            raise ValueError(f"Mancano le colonne: {', '.join(mancanti)}.")
    return df


@st.cache_data(ttl=CACHE_TTL_S)
def leggi_utenti() -> pd.DataFrame:
    dati = _chiama_get("read_sheet", TAB_UTENTI)
    df = _valori_to_df(dati.get("values", []), COLONNE_UTENTI)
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
    nome_tab = f"{PREFISSO_TAB_AREE}{sq}"
    dati = _chiama_get("read_sheet", nome_tab)
    df = _valori_to_df(dati.get("values", []), COLONNE_AREE)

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
    dati = _chiama_get("read_sheet", TAB_LAVORAZIONI)
    if not dati.get("exists", True):
        return [{"nome": nome, "unita": ""} for nome in LAVORAZIONI_DEFAULT]

    df = _valori_to_df(dati.get("values", []), ["Lavorazione"])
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
    dati = _chiama_get("read_sheet", TAB_REGISTRO)
    if not dati.get("exists", True):
        return pd.DataFrame(columns=COLONNE_REGISTRO)

    df = _valori_to_df(dati.get("values", []))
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
    _chiama_post({
        "action": "append_registro",
        "headers": COLONNE_REGISTRO,
        "rows": righe,
    })
    leggi_registro.clear()
