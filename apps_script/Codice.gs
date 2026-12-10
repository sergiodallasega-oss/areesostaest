// ============================================================================
// CONFIGURAZIONE
// ============================================================================
// Inserisci qui lo stesso identico token presente in .streamlit/secrets.toml
const TOKEN_SEGRETO = "areesostaest2026!";

// Nome del foglio in cui vengono salvate le registrazioni (deve coincidere con TAB_REGISTRO in config.py)
const NOME_TAB_REGISTRO = "Registro";


// ============================================================================
// FUNZIONI DI SUPPORTO
// ============================================================================

function rispostaJson(dati) {
  return ContentService
    .createTextOutput(JSON.stringify(dati))
    .setMimeType(ContentService.MimeType.JSON);
}

function tokenValido(tokenRicevuto) {
  if (!TOKEN_SEGRETO || TOKEN_SEGRETO === "areesostaest2026!") {
    return false;
  }
  return String(tokenRicevuto || "").trim() === TOKEN_SEGRETO;
}


// ============================================================================
// LETTURA DATI (GET)
// ============================================================================

function doGet(e) {
  try {
    const p = (e && e.parameter) ? e.parameter : {};

    if (!tokenValido(p.token)) {
      return rispostaJson({ ok: false, error: "Token non valido o non configurato." });
    }

    const azione = String(p.action || "").trim();

    if (azione === "read_sheet") {
      const nomeFoglio = String(p.sheet || "").trim();
      if (!nomeFoglio) {
        return rispostaJson({ ok: false, error: "Parametro 'sheet' mancante." });
      }

      const ss = SpreadsheetApp.getActiveSpreadsheet();
      const foglio = ss.getSheetByName(nomeFoglio);

      // Se il foglio non esiste ancora (es. Registro al primo avvio o Lavorazioni),
      // restituisce exists: false come atteso da sheets.py
      if (!foglio) {
        return rispostaJson({ ok: true, exists: false, values: [] });
      }

      const ultimaRiga = foglio.getLastRow();
      const ultimaColonna = foglio.getLastColumn();
      if (ultimaRiga === 0 || ultimaColonna === 0) {
        return rispostaJson({ ok: true, exists: true, values: [] });
      }

      // getDisplayValues() legge esattamente ciò che è visibile nelle celle come testo,
      // evitando problemi di fuso orario o conversioni automatiche di date/numeri
      const valori = foglio.getRange(1, 1, ultimaRiga, ultimaColonna).getDisplayValues();
      return rispostaJson({ ok: true, exists: true, values: valori });
    }

    return rispostaJson({ ok: false, error: "Azione GET non supportata: " + azione });

  } catch (err) {
    return rispostaJson({ ok: false, error: err.message });
  }
}


// ============================================================================
// SCRITTURA DATI (POST)
// ============================================================================

function doPost(e) {
  // LockService evita sovrascritture se due squadre salvano nello stesso secondo
  const lock = LockService.getScriptLock();
  try {
    lock.waitLock(15000);

    if (!e || !e.postData || !e.postData.contents) {
      return rispostaJson({ ok: false, error: "Nessun dato ricevuto." });
    }

    const body = JSON.parse(e.postData.contents);

    if (!tokenValido(body.token)) {
      return rispostaJson({ ok: false, error: "Token non valido o non configurato." });
    }

    const azione = String(body.action || "").trim();

    if (azione === "append_registro") {
      const righe = body.rows;
      if (!Array.isArray(righe) || righe.length === 0) {
        return rispostaJson({ ok: true, inserted: 0 });
      }

      const ss = SpreadsheetApp.getActiveSpreadsheet();
      let foglio = ss.getSheetByName(NOME_TAB_REGISTRO);

      // Crea automaticamente il tab Registro se non esiste ancora
      if (!foglio) {
        foglio = ss.insertSheet(NOME_TAB_REGISTRO);
      }

      // Scrive le intestazioni se il foglio è vuoto
      if (foglio.getLastRow() === 0 && Array.isArray(body.headers) && body.headers.length > 0) {
        foglio.appendRow(body.headers);
        foglio.getRange(1, 1, 1, body.headers.length).setFontWeight("bold");
        foglio.setFrozenRows(1);
      }

      const rigaInizio = foglio.getLastRow() + 1;
      const numRighe = righe.length;
      const numColonne = righe[0].length;

      const intervallo = foglio.getRange(rigaInizio, 1, numRighe, numColonne);
      // Imposta formato testo semplice sulle colonne testuali/date per evitare alterazioni automatiche
      intervallo.setNumberFormat("@");
      intervallo.setValues(righe);

      return rispostaJson({ ok: true, inserted: numRighe });
    }

    return rispostaJson({ ok: false, error: "Azione POST non supportata: " + azione });

  } catch (err) {
    return rispostaJson({ ok: false, error: err.message });
  } finally {
    lock.releaseLock();
  }
}
