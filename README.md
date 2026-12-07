# Gestore aree di sosta

App Streamlit per registrare ogni giorno le lavorazioni svolte nelle aree di sosta, con un foglio Google come archivio.
Ogni squadra vede e compila **solo** le proprie aree (tab `areesostaC1`, `areesostaC2`, `areesostaC3`).

## Struttura del repository

| File | Funzione |
|---|---|
| `app.py` | Interfaccia: accesso con PIN a 4 cifre, registrazione, riepilogo di oggi, dashboard |
| `sheets.py` | Lettura e scrittura su Google Sheets |
| `auth.py` | Validazione PIN a 4 cifre e controllo hash PBKDF2 |
| `geo.py` | Lettura delle coordinate e calcolo delle distanze |
| `config.py` | Nomi dei fogli, squadre, lavorazioni predefinite |
| `genera_hash.py` | Crea l'hash di un PIN a 4 cifre da incollare nel foglio Utenti |
| `.streamlit/config.toml` | Tema |
| `.streamlit/secrets.toml.example` | Modello dei segreti (la copia vera non va su GitHub) |

## Fogli necessari nello Sheet

**Tab delle aree** (già presenti): `Comune | Nome | ID | ID_originale | Latitudine | Longitudine | Tipo | Squadra`.
Le coordinate sono facoltative; servono per la stima dei km.

**Utenti** (da creare): `Utente | Squadra | Password_hash | Ruolo`
- `Squadra`: `C1`, `C2` o `C3`.
- `Ruolo`: `operatore` (predefinito) oppure `admin` (vede tutte le squadre).
- `Password_hash`: hash generato a partire dal PIN a 4 cifre tramite `python genera_hash.py`.

**Lavorazioni** (da creare quando le definisci): `Lavorazione | Unita | Attiva`
- `Unita` facoltativa: se la compili (es. `kg`, `m`, `ore`) l'app mostra anche il campo quantità.
- `Attiva`: scrivi `no` per nascondere una voce senza cancellarla.
- Finché il foglio non esiste, l'app usa le 6 lavorazioni predefinite: `Taglio erba`, `rifiuti`, `spazzamento foglie`, `manutenzione arredi`, `manutenzione staccionate`, `altro`.

**Registro**: viene creato dall'app al primo salvataggio. Una riga per ogni lavorazione eseguita.

## Messa in funzione

1. **Account di servizio Google**: in Google Cloud Console crea un progetto, abilita *Google Sheets API*, crea un *account di servizio* e scarica la chiave JSON.
2. **Condividi lo Sheet** con l'email dell'account di servizio (ruolo Editor).
3. **Utenti**: crea il foglio `Utenti` e per ogni persona genera l'hash del PIN a 4 cifre con `python genera_hash.py`.
4. **GitHub**: carica questi file in un repository (la chiave JSON e `.streamlit/secrets.toml` non vanno caricati).
5. **share.streamlit.io**: *New app* → scegli repository, ramo e file `app.py` → in *Settings → Secrets* incolla il contenuto di `.streamlit/secrets.toml.example` compilato con i tuoi dati.
6. Apri il link sul telefono e aggiungilo alla schermata Home.

Prova in locale: `pip install -r requirements.txt`, copia i segreti in `.streamlit/secrets.toml`, poi `streamlit run app.py`.

## Limiti della prima versione

- Serve la connessione: non c'è registrazione offline.
- Se si ricarica la pagina nel browser bisogna rifare l'accesso.
- Il blocco dopo tentativi di accesso errati vale solo per la sessione aperta: usa PIN non banali e distinti per operatore.
- Le registrazioni non si modificano dall'app (correzioni direttamente nel foglio `Registro`).
- I km sono stimati in linea d'aria tra le aree registrate in ordine di orario; sono inferiori al percorso su strada.
- Le app gratuite di Streamlit Community Cloud si sospendono dopo un periodo di inattività e si riattivano alla visita.
