'use strict';
const $ = id => document.getElementById(id);
let discardAudio = false;
let paired = false, audioAvailable = false, voice = false, lastSpoken = '', lastArtifact = '', recording = null, recognition = null, held = false, timer = null;
let pairingCode = new URLSearchParams(location.hash.slice(1)).get('pair');
if (pairingCode) { history.replaceState(null, '', '/'); $('pairing').hidden = false; }
if (/Android/.test(navigator.userAgent)) $('app').hidden = false;
const message = text => { $('message').textContent = text; };
async function api(path, payload) {
  const response = await fetch(path, payload === undefined ? {} : {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)});
  const data = await response.json();
  if (!response.ok) { const error = new Error(data.error || 'Connection interrupted.'); error.status = response.status; throw error; }
  return data;
}
function node(tag, text, parent) { const e = document.createElement(tag); if (text !== undefined) e.textContent = String(text); parent?.append(e); return e; }
function renderArtifact(art) {
  const serialized = JSON.stringify(art);
  if (serialized === lastArtifact) return;
  lastArtifact = serialized; $('artifact').replaceChildren();
  if (!art) return;
  const card = node('article', undefined, $('artifact')); card.className = 'artifact';
  node('h2', art.title, card); if (art.subtitle) node('p', art.subtitle, card);
  for (const b of art.blocks || []) {
    if (b.type === 'text') node('p', b.text, card);
    if (b.type === 'image' && b.src.startsWith('/api/image?')) { const f = node('figure', undefined, card); const img = node('img', undefined, f); img.src = b.src; img.alt = b.caption || ''; img.loading = 'lazy'; node('figcaption', b.caption || '', f); }
    if (b.type === 'table') { const wrap = node('div', undefined, card); wrap.className = 'table-wrap'; const t = node('table', undefined, wrap); const h = node('tr', undefined, node('thead', undefined, t)); for (const c of b.columns) node('th', c, h); const body = node('tbody', undefined, t); for (const row of b.rows) { const tr = node('tr', undefined, body); for (const c of row) node('td', c, tr); } }
    if (b.type === 'sources') { const list = node('div', undefined, card); list.className = 'sources'; for (const s of b.items) { try { const u = new URL(s.url); if (!['https:', 'http:'].includes(u.protocol)) continue; const a = node('a', s.title || u.hostname, list); a.href = u.href; a.target = '_blank'; a.rel = 'noopener noreferrer'; } catch {} } }
  }
}
function event(data) {
  if (data.name) $('name').textContent = data.name;
  if (data.state) { $('orb').dataset.state = data.state; $('state').textContent = ({idle:'Ready', listening:'Listening', thinking:'Thinking', speaking:'Speaking'})[data.state] || data.state; }
  if (data.heard !== undefined) $('heard').textContent = data.heard;
  if (data.reply !== undefined) $('reply').textContent = data.reply;
  if ('artifact' in data) renderArtifact(data.artifact);
  if (data.type === 'handoff' || data.state === 'idle') handed('list');
  if (data.type === 'notice') message([data.title, data.body].filter(Boolean).join(' · '));
  const reply = $('reply').textContent;
  if (voice && data.state === 'idle' && reply && reply !== lastSpoken) { lastSpoken = reply; speechSynthesis.cancel(); speechSynthesis.speak(new SpeechSynthesisUtterance(reply)); }
}
let asking = false;
async function handed(action, text = '') {
  if (asking && action === 'list') return; asking = true;
  try {
    const d = await api('/api/command', {cmd:'handoff', action, text});
    $('items').replaceChildren(); $('jobs').replaceChildren();
    for (const x of d.items || []) {
      const row = node('div', undefined, $('items')); row.className = 'item';
      let url = null; try { url = x.link ? new URL(x.text) : null; } catch {}
      if (url && ['https:', 'http:'].includes(url.protocol)) { const a = node('a', x.text, node('span', undefined, row)); a.href = url.href; a.target = '_blank'; a.rel = 'noopener noreferrer'; }
      else { node('span', x.text, row); node('button', 'Copy', row).onclick = () => navigator.clipboard.writeText(x.text).then(() => message('Copied.')); }
      const done = node('button', 'Done', row); done.className = 'quiet'; done.onclick = () => handed('taken', x.id);
    }
    for (const j of d.tasks || []) { const row = node('div', undefined, $('jobs')); row.className = 'item'; node('span', j.title, row); node('small', j.status, row); }
    $('handed').hidden = !(d.items || []).length; $('tasks').hidden = !(d.tasks || []).length;
    return true;
  } catch(e) { if (action !== 'list') message(e.message); } finally { asking = false; }
}
async function connect() {
  try { event(await api('/api/status')); audioAvailable = (await api('/api/capabilities')).audio; paired = true; $('talk').disabled = false; $('connection').textContent = 'Connected to your PC, encrypted'; handed('list'); }
  catch (e) { paired = false; $('talk').disabled = true; $('connection').textContent = 'Not connected'; message(e.message); if (!pairingCode && e.status !== 401 && e.status !== 429) setTimeout(() => { if (!paired) connect(); }, 3000); return; }
  while (paired) {
    try {
      const response = await fetch('/api/events');
      if (response.status === 401 || response.status === 429) { paired = false; $('talk').disabled = true; throw new Error('Pairing required. Create a fresh link on your PC.'); }
      if (!response.ok) throw new Error('Connection interrupted.');
      const reader = response.body.getReader(), decoder = new TextDecoder(); let buffer = '', received = false;
      while (true) { const {value, done} = await reader.read(); if (done) break; buffer += decoder.decode(value, {stream:true}); let i; while ((i = buffer.indexOf('\n')) >= 0) { event(JSON.parse(buffer.slice(0, i))); buffer = buffer.slice(i + 1); received = true; $('connection').textContent = 'Connected to your PC, encrypted'; } }
      if (!received) throw new Error('Your PC is unavailable. Reconnecting…');
    } catch (e) { $('connection').textContent = 'Disconnected'; message(e.message); await new Promise(r => setTimeout(r, 3000)); }
  }
}
$('pair-form').onsubmit = async e => { e.preventDefault(); try { await api('/api/pair', {code:pairingCode, name:$('device').value.trim()}); pairingCode = null; $('pairing').hidden = true; message('This phone is now trusted.'); if (!paired) connect(); } catch(e) { message(e.message); } };
$('ask-form').onsubmit = async e => { e.preventDefault(); const text = $('text').value.trim(); if (!text) return; try { await api('/api/command', {cmd:'ask', text}); $('heard').textContent = text; $('text').value = ''; message(''); } catch(e) { message(e.message); } };
$('give').onclick = async () => { const text = $('text').value.trim(); if (!text) { message('Write or paste what your PC should get, then press this.'); return; } if (await handed('give', text)) { $('text').value = ''; message('Your PC has it.'); } };
$('cancel').onclick = async () => { discardAudio = true; stopTalk(); if ('speechSynthesis' in window) speechSynthesis.cancel(); try { await api('/api/command', {cmd:'cancel'}); } catch(e) { message(e.message); } };
$('speak').onclick = () => { if (!('speechSynthesis' in window)) { message('Phone speech is unavailable in this browser.'); return; } voice = !voice; $('speak').textContent = voice ? 'Voice on' : 'Voice off'; $('speak').setAttribute('aria-pressed', String(voice)); if (!voice) speechSynthesis.cancel(); else { const u = new SpeechSynthesisUtterance('Voice on'); speechSynthesis.speak(u); } };
async function startTalk() {
  if (held || !paired) return; held = true; discardAudio = false;
  $('talk').textContent = 'Release to send'; $('orb').dataset.state = 'listening';
  timer = setTimeout(stopTalk, 30000);
  try {
    if (audioAvailable && window.MediaRecorder && MediaRecorder.isTypeSupported('audio/webm;codecs=opus')) {
      const stream = await navigator.mediaDevices.getUserMedia({audio:true});
      if (!held) { stream.getTracks().forEach(t => t.stop()); return; }
      const chunks = []; recording = new MediaRecorder(stream, {mimeType:'audio/webm;codecs=opus', audioBitsPerSecond:32000});
      recording.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
      recording.onstop = async () => { stream.getTracks().forEach(t => t.stop()); if (discardAudio) return; try { message('Transcribing on your PC…'); const r = await fetch('/api/audio', {method:'POST', headers:{'Content-Type':'audio/webm'}, body:new Blob(chunks, {type:'audio/webm'})}); const d = await r.json(); if (!r.ok) throw new Error(d.error); $('heard').textContent = d.text; message(''); } catch(e) { message(e.message); } };
      recording.start();
    } else {
      const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!Speech) throw new Error('Speech recognition is unavailable here. Type your message below.');
      if (localStorage.getItem('browserSpeechConsent') !== 'yes') {
        if (!confirm('Browser speech recognition may send audio to your browser provider. Allow it for this phone? You can also type privately.')) { stopTalk(); return; }
        localStorage.setItem('browserSpeechConsent', 'yes');
      }
      if (!held) return;
      recognition = new Speech(); recognition.lang = navigator.language; recognition.interimResults = true; recognition.continuous = true; let transcript = '';
      recognition.onresult = e => { transcript = Array.from(e.results).map(r => r[0].transcript).join(' '); $('heard').textContent = transcript; };
      recognition.onerror = e => message('Microphone: ' + e.error + '. You can type below.');
      recognition.onend = async () => { recognition = null; stopTalk(); if (transcript.trim() && !discardAudio) { try { await api('/api/command', {cmd:'ask', text:transcript}); } catch(e) { message(e.message); } } };
      recognition.start();
    }
  } catch(e) { message(e.message); stopTalk(); }
}
function stopTalk() { held = false; clearTimeout(timer); $('talk').textContent = 'Hold to talk'; $('orb').dataset.state = 'idle'; if (recording?.state === 'recording') recording.stop(); recording = null; if (recognition) recognition.stop(); }
$('talk').onpointerdown = e => { e.preventDefault(); $('talk').setPointerCapture(e.pointerId); startTalk(); };
$('talk').onpointerup = stopTalk; $('talk').onpointercancel = stopTalk;
$('talk').onkeydown = e => { if ([' ', 'Enter'].includes(e.key)) { e.preventDefault(); if (!e.repeat) startTalk(); } };
$('talk').onkeyup = e => { if ([' ', 'Enter'].includes(e.key)) stopTalk(); };
document.addEventListener('visibilitychange', () => { if (document.hidden && held) stopTalk(); });
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => message('Trust the certificate of your PC to put this on the home screen.'));
if (!pairingCode) connect();
