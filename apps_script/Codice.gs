const TOKEN_ATTESO = PropertiesService.getScriptProperties().getProperty("API_TOKEN") || "";

function _jsonResponse(obj) {
  return ContentService
    .createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}

function _tokenValido(token) {
  return Boolean(TOKEN_ATTESO) && String(token || "").trim() === TOKEN_ATTESO;
}

function doGet(e) {
  const params = (e && e.parameter) || {};
  if (!_tokenValido(params.token)) {
    return _jsonResponse({ ok: false, error: "Token non valido." });
  }

  const action = String(params.action || "").trim();
  const sheetName = String(params.sheet || "").trim();
  if (action !== "read_sheet" || !sheetName) {
    return _jsonResponse({ ok: false, error: "Parametri non validi." });
  }

  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const ws = ss.getSheetByName(sheetName);
  if (!ws) {
    return _jsonResponse({ ok: true, exists: false, values: [] });
  }

  const values = ws.getDataRange().getDisplayValues();
  return _jsonResponse({ ok: true, exists: true, values: values });
}

function doPost(e) {
  let body = {};
  try {
    body = JSON.parse((e && e.postData && e.postData.contents) || "{}");
  } catch (err) {
    return _jsonResponse({ ok: false, error: "JSON non valido." });
  }

  if (!_tokenValido(body.token)) {
    return _jsonResponse({ ok: false, error: "Token non valido." });
  }

  const action = String(body.action || "").trim();
  if (action !== "append_registro") {
    return _jsonResponse({ ok: false, error: "Azione non supportata." });
  }

  const rows = Array.isArray(body.rows) ? body.rows : [];
  if (rows.length === 0) {
    return _jsonResponse({ ok: true, appended: 0 });
  }

  const headers = Array.isArray(body.headers) && body.headers.length > 0
    ? body.headers
    : [
        "ID_Registrazione", "Data", "Ora", "Squadra", "Operatore",
        "ID_Area", "Comune", "Nome_Area", "Tipo",
        "Lavorazione", "Quantita", "Note",
      ];

  const lock = LockService.getScriptLock();
  lock.waitLock(15000);
  try {
    const ss = SpreadsheetApp.getActiveSpreadsheet();
    let ws = ss.getSheetByName("Registro");
    if (!ws) {
      ws = ss.insertSheet("Registro");
    }
    if (ws.getLastRow() === 0) {
      ws.appendRow(headers);
    }
    const startRow = ws.getLastRow() + 1;
    ws.getRange(startRow, 1, rows.length, headers.length).setValues(rows);
    return _jsonResponse({ ok: true, appended: rows.length });
  } finally {
    lock.releaseLock();
  }
}
