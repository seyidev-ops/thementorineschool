/**
 * THE MENTORINE SCHOOL — Students, Partners & Thank-you emails (Google Apps Script)
 * Replaces signups-Code.gs (it still accepts the birthday-page sign-ups).
 *
 * What it does
 *   • register  — stores every student (name, email, course, plan) in the "Students" tab.
 *                 Free Starter = 7 days, ONE per email (checked here, not in the browser).
 *   • confirm   — called by /partner/thanks.html after Paystack redirects back.
 *                 Asks Paystack whether the payment is real, then records the partner,
 *                 mints an access code tied to their email, and emails it via Brevo.
 *   • erj       — ERJ Foundation Training students activate with name, email and the code
 *                 from their ERJ dashboard (ERJM-CORE-… / ERJM-FULL-…). Stored in the "ERJ" tab.
 *                 3 months, every course. The 3 months run from the FIRST activation of that
 *                 email, so activating again on a new phone doesn't restart the clock.
 *   • syncPayments (hourly trigger) — catches renewals and anyone who closed the tab
 *                 before the redirect. Same checks, same email. Never emails twice for
 *                 the same Paystack reference.
 *
 * SECRETS — never put these in the website or GitHub.
 *   Apps Script editor ▸ Project Settings (gear) ▸ Script properties ▸ Add:
 *     PAYSTACK_SECRET   sk_live_…   (Paystack ▸ Settings ▸ API Keys & Webhooks)
 *     BREVO_KEY         xkeysib-…   (Brevo ▸ SMTP & API ▸ API keys)
 *
 * SETUP
 *   1. Paste this file over Code.gs in the "Mentorine Sign-ups" project. Save.
 *   2. Add the two script properties above.
 *   3. Run  setup  once (select it in the toolbar ▸ Run) and approve permissions.
 *      It creates the tabs and the hourly payment check.
 *   4. Deploy ▸ Manage deployments ▸ ✏️ ▸ Version: New version ▸ Deploy
 *      (keeps the same /exec URL the website already uses).
 *   5. On each Paystack payment page ▸ Edit ▸ Redirect URL:
 *        https://thementorineschool.com/partner/thanks.html
 */

var SITE_SECRET = 'MS-signups-2026';          // must match SIGNUP_SECRET in assets/app.js
var CODE_SALT   = 'Mentorine-Ona-2026';       // must match CODE_SALT in assets/app.js
var ALPHABET    = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
var SENDER      = { name: 'The Mentorine School', email: 'admin@thementorineschool.com' };
var ADMIN_COPY  = 'admin@thementorineschool.com'; // gets a BCC of every thank-you email
var SITE        = 'https://thementorineschool.com';
var TRIAL_DAYS  = 7;

// Amounts are in kobo (₦1 = 100 kobo)
function tierFor(amountKobo) {
  var n = amountKobo / 100;
  if (n >= 50000) return { id: 'lifetime', label: 'Lifetime Partner', days: 999, period: 'for life, including every new course we add as the school grows' };
  if (n >= 15000) return { id: 'year',     label: 'Year Partner',     days: 365, period: 'for a full year' };
  if (n >= 5000)  return { id: 'quarter',  label: 'Partner',          days: 90,  period: 'for 3 months' };
  return null;    // below ₦5,000: thanked as a supporter, no code
}

var TABS = {
  Students: ['Timestamp', 'Name', 'Email', 'Course', 'Plan', 'Source'],
  Partners: ['Timestamp', 'Name', 'Email', 'Tier', 'Amount (₦)', 'Paystack reference', 'Access code', 'Days', 'Email sent', 'Via'],
  Birthday: ['Timestamp', 'Name', 'Email', 'Course', 'Source', 'Device time'],
  ERJ:      ['First activated', 'Name', 'Email', 'Course', 'ERJ code', 'ERJ cohort', 'Last activated', 'Activations']
};
var ERJ_DAYS = 90;

/* ============================ setup ============================ */
function setup() {
  Object.keys(TABS).forEach(tab_);
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'syncPayments') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('syncPayments').timeBased().everyHours(1).create();
  var p = PropertiesService.getScriptProperties();
  Logger.log('Tabs ready. Hourly payment check on. PAYSTACK_SECRET ' + (p.getProperty('PAYSTACK_SECRET') ? 'set' : 'MISSING') +
             ', BREVO_KEY ' + (p.getProperty('BREVO_KEY') ? 'set' : 'MISSING') + '.');
}

/* ============================ web entry ============================ */
function doGet() { return json_({ ok: true, service: 'Mentorine students & partners', version: 2 }); }

function doPost(e) {
  try {
    var b = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    if (b.secret !== SITE_SECRET) return json_({ ok: false, error: 'bad_secret' });
    var action = String(b.action || 'birthday');
    if (action === 'register') return json_(register_(b));
    if (action === 'confirm')  return json_(confirm_(String(b.reference || '')));
    if (action === 'erj')      return json_(erj_(b));
    if (action === 'birthday') { append_('Birthday', [new Date(), clip_(b.name), lower_(b.email), clip_(b.course), clip_(b.source), clip_(b.at)]); return json_({ ok: true }); }
    return json_({ ok: false, error: 'unknown_action' });
  } catch (err) {
    return json_({ ok: false, error: String(err && err.message || err) });
  }
}

/* ============================ students ============================ */
function register_(b) {
  var email = lower_(b.email), plan = clip_(b.plan);
  if (!email) return { ok: false, error: 'missing_email' };
  var isFree = /^free/i.test(plan);
  var lock = LockService.getScriptLock(); lock.waitLock(20000);
  try {
    if (isFree) {
      var used = rows_('Students').some(function (r) { return lower_(r[2]) === email && /^free/i.test(String(r[4])); });
      if (used) return { ok: true, trialUsed: true };
    }
    append_('Students', [new Date(), clip_(b.name), email, clip_(b.course), plan, clip_(b.source || 'register')]);
    return { ok: true, trialUsed: false, trialDays: isFree ? TRIAL_DAYS : 0 };
  } finally { lock.releaseLock(); }
}

/* ============================ ERJ students ============================ */
function erj_(b) {
  var email = lower_(b.email), code = clip_(b.code).toUpperCase().replace(/\s+/g, '');
  if (!email || !/^(ERJM-|ERJ-ALL|COHORT)/.test(code)) return { ok: false, error: 'bad_code' };
  var lock = LockService.getScriptLock(); lock.waitLock(20000);
  try {
    var sh = tab_('ERJ'), rows = rows_('ERJ');
    for (var i = 0; i < rows.length; i++) {
      if (lower_(rows[i][2]) === email) {
        sh.getRange(i + 2, 7, 1, 2).setValues([[new Date(), Number(rows[i][7] || 1) + 1]]);
        return { ok: true, firstActivatedAt: new Date(rows[i][0]).toISOString(), days: ERJ_DAYS, again: true };
      }
    }
    var now = new Date();
    sh.appendRow([now, clip_(b.name), email, clip_(b.course), code, clip_(b.cohort), now, 1]);
    append_('Students', [now, clip_(b.name), email, clip_(b.course), 'ERJ Partner — 3 months', 'erj']);
    return { ok: true, firstActivatedAt: now.toISOString(), days: ERJ_DAYS, again: false };
  } finally { lock.releaseLock(); }
}

/* ============================ partners ============================ */
function confirm_(reference) {
  if (!/^[A-Za-z0-9_.\-]{4,100}$/.test(reference)) return { ok: false, error: 'bad_reference' };
  var done = findPartner_(reference);
  if (done) return publicResult_(done);                      // already processed: same answer, no 2nd email
  var tx = paystack_('/transaction/verify/' + encodeURIComponent(reference));
  if (!tx || !tx.status || !tx.data || tx.data.status !== 'success') return { ok: false, error: 'not_paid' };
  return publicResult_(process_(tx.data, 'redirect'));
}

function syncPayments() {
  var props = PropertiesService.getScriptProperties();
  var since = props.getProperty('LAST_SYNC') || new Date(Date.now() - 3 * 86400000).toISOString();
  var started = new Date().toISOString(), page = 1, more = true;
  while (more && page <= 10) {
    var res = paystack_('/transaction?status=success&perPage=100&page=' + page + '&from=' + encodeURIComponent(since));
    var list = (res && res.data) || [];
    list.forEach(function (tx) { if (!findPartner_(tx.reference)) process_(tx, 'hourly check'); });
    more = list.length === 100; page++;
  }
  props.setProperty('LAST_SYNC', started);
}

function process_(tx, via) {
  var lock = LockService.getScriptLock(); lock.waitLock(20000);
  try {
    var existing = findPartner_(tx.reference); if (existing) return existing;
    var c = tx.customer || {}, email = lower_(c.email);
    var name = clip_([c.first_name, c.last_name].filter(String).join(' ')) || email.split('@')[0];
    var naira = Math.round(tx.amount / 100), tier = tierFor(tx.amount);
    var code = tier ? mintCode_(email, tier.days) : '';
    var sent = sendThanks_(name, email, tier, code, naira);
    var rec = [new Date(), name, email, tier ? tier.label : 'Supporter', naira, tx.reference, code, tier ? tier.days : '', sent ? 'yes' : 'FAILED', via];
    append_('Partners', rec);
    return rec;
  } finally { lock.releaseLock(); }
}

function publicResult_(rec) {
  // Shown on the thanks page; the code also goes by email.
  return { ok: true, name: rec[1], email: rec[2], tier: rec[3], amount: rec[4], code: rec[6], days: rec[7], emailed: rec[8] === 'yes' };
}

/* ============================ access codes ============================
   Same format as the site: MS-ALL-<days>-<rand>-<sig>. "ALL" = every course.
   The signature includes the email, so a code only works for that email. */
function signChars_(str, n) {
  var h1 = 0x811c9dc5, h2 = 0x1234567;
  for (var i = 0; i < str.length; i++) {
    var c = str.charCodeAt(i);
    h1 = (h1 ^ c) >>> 0; h1 = (h1 * 0x01000193) >>> 0;   // same (float) maths as assets/app.js
    h2 = (((h2 << 5) - h2) + c) >>> 0;
  }
  var out = '', mix = (h1 ^ h2) >>> 0;
  for (var k = 0; k < n; k++) {
    out += ALPHABET.charAt(mix % ALPHABET.length);
    mix = (Math.floor(mix / ALPHABET.length) + h1 + (k + 1) * 2654435761) >>> 0;
  }
  return out;
}
function mintCode_(email, days) {
  var rand = ''; for (var i = 0; i < 4; i++) rand += ALPHABET.charAt(Math.floor(Math.random() * ALPHABET.length));
  var base = 'MS-ALL-' + days + '-' + rand;
  return base + '-' + signChars_(base + '|' + email + '|' + CODE_SALT, 4);
}

/* ============================ email (Brevo) ============================ */
function sendThanks_(name, email, tier, code, naira) {
  var key = PropertiesService.getScriptProperties().getProperty('BREVO_KEY');
  if (!key || !email) return false;
  var first = esc_(name.split(' ')[0] || 'friend');
  var naira_ = '₦' + Number(naira).toLocaleString('en-NG');
  var subject, body;
  if (tier) {
    subject = 'Congratulations, Partner! Your Mentorine access code is inside';
    body =
      '<p>Dear ' + first + ',</p>' +
      '<p><strong>Congratulations, and thank you.</strong> Your partnership of ' + naira_ + ' is confirmed. ' +
      'You are now a <strong>' + esc_(tier.label) + '</strong> of The Mentorine School, with every course open to you ' + esc_(tier.period) + '.</p>' +
      '<p>Your partnership does more than open the courses for you. It pays for hosting, new course uploads and the day-to-day logistics ' +
      'that keep learning free for others who are just starting out. Thank you for making that possible.</p>' +
      '<div style="margin:24px 0;padding:18px 20px;border:2px solid #0D8C4F;border-radius:10px;text-align:center">' +
      '<div style="font-size:12px;letter-spacing:2px;color:#5A5A5A;text-transform:uppercase">Your access code</div>' +
      '<div style="font-family:Consolas,Menlo,monospace;font-size:22px;letter-spacing:3px;font-weight:700;color:#0D8C4F;margin-top:6px">' + code + '</div>' +
      '<div style="font-size:12px;color:#8A8378;margin-top:6px">Works only with ' + esc_(email) + '</div></div>' +
      '<p><strong>To start:</strong></p><ol>' +
      '<li>Go to <a href="' + SITE + '/register.html?plan=partner">thementorineschool.com</a> and register (or log in) with <strong>' + esc_(email) + '</strong>.</li>' +
      '<li>Open <a href="' + SITE + '/access.html">Enter access code</a> and paste the code above.</li>' +
      '<li>Every course is now open. Pick one and begin.</li></ol>' +
      '<p>Questions? Just reply to this email.</p>' +
      '<p>With gratitude,<br>The Mentorine School team<br><span style="color:#8A8378">by Ona Services Ltd</span></p>';
  } else {
    subject = 'Thank you for supporting The Mentorine School';
    body =
      '<p>Dear ' + first + ',</p><p>Thank you for your gift of ' + naira_ + '. It goes straight into hosting, new course uploads and logistics, ' +
      'so more people can learn for free.</p><p>Partnerships start at ₦5,000 and open every course for you too. ' +
      'If you meant to partner, reply to this email and we\'ll sort it out.</p><p>With gratitude,<br>The Mentorine School team</p>';
  }
  var html = '<div style="font-family:Segoe UI,Arial,sans-serif;font-size:15px;line-height:1.6;color:#0A0A0A;max-width:560px;margin:auto">' +
             '<div style="font-family:Georgia,serif;font-weight:700;font-size:18px;color:#0D8C4F;margin-bottom:18px">THE MENTORINE SCHOOL</div>' + body + '</div>';
  var payload = { sender: SENDER, to: [{ email: email, name: name }], replyTo: SENDER, subject: subject, htmlContent: html };
  if (ADMIN_COPY && ADMIN_COPY !== email) payload.bcc = [{ email: ADMIN_COPY }];
  var r = UrlFetchApp.fetch('https://api.brevo.com/v3/smtp/email', {
    method: 'post', contentType: 'application/json', headers: { 'api-key': key, accept: 'application/json' },
    payload: JSON.stringify(payload), muteHttpExceptions: true
  });
  return r.getResponseCode() >= 200 && r.getResponseCode() < 300;
}

/* ============================ helpers ============================ */
function paystack_(path) {
  var key = PropertiesService.getScriptProperties().getProperty('PAYSTACK_SECRET');
  if (!key) throw new Error('PAYSTACK_SECRET not set in Script properties');
  var r = UrlFetchApp.fetch('https://api.paystack.co' + path, { headers: { Authorization: 'Bearer ' + key }, muteHttpExceptions: true });
  try { return JSON.parse(r.getContentText()); } catch (e) { return null; }
}
function tab_(name) {
  var ss = SpreadsheetApp.getActiveSpreadsheet(), sh = ss.getSheetByName(name);
  if (!sh) {
    // first run: reuse the old single tab for the birthday sign-ups
    if (name === 'Birthday' && ss.getSheets().length && ss.getSheets()[0].getRange(1, 1).getValue() === 'Timestamp' &&
        ss.getSheets()[0].getRange(1, 5).getValue() === 'Source') { sh = ss.getSheets()[0]; sh.setName('Birthday'); }
    else { sh = ss.insertSheet(name); }
  }
  if (sh.getLastRow() === 0) { sh.appendRow(TABS[name]); sh.setFrozenRows(1); sh.getRange(1, 1, 1, TABS[name].length).setFontWeight('bold'); }
  return sh;
}
function append_(name, row) { tab_(name).appendRow(row); }
function rows_(name) { var sh = tab_(name); return sh.getLastRow() < 2 ? [] : sh.getRange(2, 1, sh.getLastRow() - 1, TABS[name].length).getValues(); }
function findPartner_(ref) { var r = rows_('Partners').filter(function (x) { return String(x[5]) === String(ref); }); return r.length ? r[0] : null; }
function clip_(v) { return String(v == null ? '' : v).slice(0, 200); }
function lower_(v) { return clip_(v).trim().toLowerCase(); }
function esc_(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
function json_(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }
