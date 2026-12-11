/**
 * Brushtoolie "To fix" reports -> Google Sheet.
 *
 * Setup (once):
 *  1. Open the Google Sheet, then Extensions > Apps Script. Paste this whole file in place of the empty code. Save.
 *  2. Deploy > New deployment > type "Web app". Execute as: Me. Who has access: Anyone. Deploy, allow access.
 *  3. Copy the web app URL (ends in /exec) into REPORT_URL at the top of app.js.
 *
 * Each report adds one row per marked item to the "Reports" tab (made on first use).
 */
const TAB = "Reports";
const HEAD = ["Time", "Reporter", "Item", "Sheet", "Tile names", "What's broken", "Status"];

// A cell that starts with = + - or @ would run as a formula; keep it as plain text.
function plain(v, max) {
  const s = String(v == null ? "" : v).slice(0, max);
  return /^[=+\-@]/.test(s) ? "'" + s : s;
}

function doPost(e) {
  const lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    const data = JSON.parse((e && e.postData && e.postData.contents) || "{}");
    const items = Array.isArray(data.items) ? data.items.slice(0, 200) : [];
    const ss = SpreadsheetApp.getActiveSpreadsheet();
    const sh = ss.getSheetByName(TAB) || ss.insertSheet(TAB);
    if (sh.getLastRow() === 0) { sh.appendRow(HEAD); sh.setFrozenRows(1); }
    const now = new Date();
    const rows = items.map((it) => [
      now,
      plain(data.who, 80),
      plain(it.label, 200),
      plain(it.sheet, 120),
      plain((Array.isArray(it.names) ? it.names.slice(0, 400) : []).join(" "), 20000),
      plain(it.note, 2000),
      "new",
    ]);
    if (rows.length) sh.getRange(sh.getLastRow() + 1, 1, rows.length, HEAD.length).setValues(rows);
    return out({ ok: true, rows: rows.length });
  } catch (err) {
    return out({ ok: false, error: String(err) });
  } finally {
    lock.releaseLock();
  }
}

function doGet() { return out({ ok: true, service: "brushtoolie-reports" }); }

function out(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}
