"""Configurazione centrale dell'app: nomi dei fogli, squadre, colonne."""
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Rome")

# Squadre: la squadra "C1" lavora sulla tab "areesostaC1", e così via.
SQUADRE = ["C1", "C2", "C3"]
PREFISSO_TAB_AREE = "areesosta"

# Altri fogli dello stesso Google Sheet
TAB_UTENTI = "Utenti"            # Utente | Squadra | Password_hash | Ruolo
TAB_LAVORAZIONI = "Lavorazioni"  # Lavorazione | Unita | Attiva
TAB_REGISTRO = "Registro"        # creato automaticamente dall'app

# Lavorazioni predefinite finché non vengono gestite nel foglio "Lavorazioni".
LAVORAZIONI_DEFAULT = [
    "Taglio erba",
    "rifiuti",
    "spazzamento foglie",
    "manutenzione arredi",
    "manutenzione staccionate",
    "altro",
]

# Icone mostrate nella schermata di registrazione.
ICONE_LAVORAZIONI = {
    "taglio": "taglio.svg",
    "rifiuti": "rifiuti.svg",
    "spazzamento": "spazzamento.svg",
    "arredi": "arredi.svg",
    "staccionat": "staccionata.svg",
}

COLONNE_AREE = ["Comune", "Nome", "ID", "Tipo"]  # obbligatorie; le coordinate sono facoltative
COLONNE_UTENTI = ["Utente", "Squadra", "Password_hash", "Ruolo"]

COLONNE_REGISTRO = [
    "ID_Registrazione", "Data", "Ora", "Squadra", "Operatore",
    "ID_Area", "Comune", "Nome_Area", "Tipo",
    "Lavorazione", "Quantita", "Note",
]

# Riquadro di controllo delle coordinate (Trentino orientale, con margine):
# latitudine min, max, longitudine min, max.
BBOX = (45.8, 46.8, 10.8, 12.2)

MAX_TENTATIVI_LOGIN = 5
CACHE_TTL_S = 120
