# Gestore aree di sosta

App Streamlit per registrare ogni giorno le lavorazioni svolte nelle aree di sosta, collegata al Google Sheet tramite una Web App di Google Apps Script (nessuna chiave JSON di account di servizio richiesta).
Ogni squadra vede e compila **solo** le proprie aree (tab `areesostaC1`, `areesostaC2`, `areesostaC3`).

## Struttura del repository

| File | Funzione |
|---|---|
| `app.py` | Interfaccia: accesso, registrazione con icone delle lavorazioni, riepilogo di oggi, dashboard |
| `sheets.py` | Client verso la Web App Google Apps Script |
| `auth.py` | Validazione PIN a 4 cifre e controllo hash PBKDF2 |
| `geo.py` | Lettura delle coordinate e calcolo delle distanze |
| `config.py` | Nomi dei fogli, squadre, lavorazioni predefinite |
| `assets/lavorazioni/` | Icone SVG selezionabili per le lavorazioni |
| `genera_hash.py` | Crea l'hash di un PIN a 4 cifre da incollare nel foglio Utenti |
| `apps_script/Codice.gs` | Script da incollare in Estensioni → Apps Script del Google Sheet |
| `.streamlit/config.toml` | Tema |
| `.streamlit/secrets.toml.example` | Modello dei segreti (`url` e `token` della Web App) |

## Messa in funzione

1. **Google Apps Script sul tuo Sheet**:
   - Apri il tuo Google Sheet e vai su **Estensioni → Apps Script**.
   - Incolla il contenuto di `apps_script/Codice.gs` e salva.
   - Vai su **Impostazioni progetto** (icona ingranaggio a sinistra) → **Proprietà script** → aggiungi `API_TOKEN` con una stringa segreta scelta da te.
   - Clicca su **Esegui distribuzione → Nuova distribuzione** → tipo **Applicazione web** → *Esegui come*: **Me** → *Chi ha accesso*: **Chiunque** → **Distribuisci** e copia l'URL che termina con `/exec`.
2. **Foglio `Utenti`**: crea la tab `Utenti` (`Utente | Squadra | Password_hash | Ruolo`) e genera l'hash dei PIN a 4 cifre con `python genera_hash.py`.
3. **GitHub**: carica questi file in un repository (`.streamlit/secrets.toml` non va caricato).
4. **share.streamlit.io**: *Create app* → scegli repository, ramo e `app.py` → in *Secrets* incolla `[apps_script]` con `url` e `token`.
5. Apri il link sul telefono e aggiungilo alla schermata Home.
