/* The operator desk uses local API data only. Team text is always rendered as text. */
(() => {
  'use strict';
  const $ = selector => document.querySelector(selector);
  let sessions = [], selectedId = null, selectedSession = null, selectionVersion = 0;
  let config = null, refreshBusy = false, listSignature = '', detailSignature = '';
  const date = value => {
    if (!value) return '—';
    const d = typeof value === 'number' ? new Date(value < 1e12 ? value * 1000 : value) : new Date(value);
    return Number.isNaN(d.getTime()) ? String(value) : d.toLocaleString([], {month:'short',day:'numeric',hour:'2-digit',minute:'2-digit',second:'2-digit'});
  };
  function status(text, error = false) { $('#desk-status').textContent = text; $('#desk-status').classList.toggle('error', error); }
  async function api(path, body, method = 'POST') {
    const response = await fetch(path, body === undefined ? {} : {method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    let data; try { data = await response.json(); } catch { throw new Error('The local service returned an unreadable response.'); }
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'The request could not be completed.');
    return data;
  }
  function stateLabel(s) {
    if (s.solved || s.outcome === 'success' || s.outcome === 'solved') return 'Solved';
    if (s.expired || s.outcome === 'timeout' || s.outcome === 'expired') return 'Time expired';
    if (s.ended_ms || ['ended','operator_ended','abandoned'].includes(s.outcome)) return 'Ended';
    return s.locked || !s.started ? 'Computer locked' : 'Investigating';
  }
  function isFinished(s) { return s.solved || s.expired || s.ended_ms || ['success','solved','timeout','expired','ended','operator_ended'].includes(s.outcome); }
  function element(tag, text, className) { const el = document.createElement(tag); if (text !== undefined) el.textContent = text; if (className) el.className = className; return el; }
  function renderTeams() {
    const query = $('#team-search').value.trim().toLowerCase();
    const filtered = sessions.filter(s => (String(s.team_name || '') + ' ' + s.id).toLowerCase().includes(query));
    $('#team-count').textContent = sessions.length;
    $('#archive-total').textContent = sessions.length + (sessions.length === 1 ? ' saved session' : ' saved sessions');
    const list = $('#team-list');
    const signature = JSON.stringify([query,selectedId, filtered]);
    if (signature === listSignature) return;
    listSignature = signature;
    const focusedSession = list.contains(document.activeElement) ? document.activeElement.dataset.sessionId : null;
    list.replaceChildren();
    if (!filtered.length) { list.append(element('p', query ? 'No teams match this search.' : 'No teams yet. Create the first team above.', 'list-empty')); return; }
    for (const s of filtered) {
      const button = element('button'); button.type = 'button'; button.dataset.sessionId = s.id; button.classList.toggle('selected', s.id === selectedId);
      button.setAttribute('aria-pressed', String(s.id === selectedId));
      button.append(element('strong', s.team_name || 'Unnamed team'), element('small', stateLabel(s) + ' · ' + date(s.created_ms || s.created)));
      button.addEventListener('click', () => selectSession(s.id)); list.append(button);
      if (focusedSession === s.id) button.focus({preventScroll:true});
    }
  }
  const eventNames = {session_created:'Team registered',created:'Team registered',unlock_attempt:'Computer unlock attempt',unlocked:'Computer unlocked',session_unlocked:'Computer unlocked',session_started:'Investigation started',started:'Investigation started',inspect:'Evidence inspected',record_inspected:'Evidence inspected',answer:'Answer submitted',answer_attempt:'Answer submitted',hint:'Hint requested',hint_requested:'Hint requested',chat:'Conversation',chat_user:'Player message',chat_assistant:'NEXUS reply',notes:'Notebook updated',notes_updated:'Notebook updated',card:'Recovery card entered',card_attempt:'Recovery card entered',card_recovered:'Recovery file opened',timeout:'Time expired',expired:'Time expired',session_ended:'Session ended',ended:'Session ended',error:'Technical issue',stt:'Speech transcribed',tts:'Voice output',command:'Player command'};
  Object.assign(eventNames,{scientist_assigned:'Scientist assigned to team',voice_ignored:'Speech filler ignored',player_message:'Player message',nexus_reply:'NEXUS reply',notes_saved:'Notebook saved',technical_error:'Technical issue',voice_transcribed:'Speech transcribed',speech_playback_prepared:'Voice prepared',start_blocked:'Unlock required'});
  function prettyKey(key) { return key.replace(/^client\./, '').replace(/[_.]/g, ' ').replace(/^./, c => c.toUpperCase()); }
  function stringify(value) { return typeof value === 'string' ? value : JSON.stringify(value); }
  function renderEvent(event) {
    const type = event.type || event.event || 'event', data = event.data || {};
    const item = element('li', undefined, 'event' + (/chat|conversation|message|reply/.test(type) ? ' chat' : ''));
    item.dataset.eventId = String(event.id ?? event.at + ':' + type);
    const timestamp = event.at ?? event.timestamp_ms ?? event.timestamp;
    const time = element('time', date(timestamp));
    const body = element('div'); body.append(element('h4', eventNames[type] || prettyKey(type)));
    if (typeof data === 'string') body.append(element('p', data, 'event-copy'));
    else {
      const chatText = data.content ?? data.message ?? data.text;
      if (chatText !== undefined) body.append(element('p', (data.role ? prettyKey(data.role) + ': ' : '') + stringify(chatText), 'event-copy'));
      if (data.answer !== undefined) body.append(element('p', (/chat|conversation|reply/.test(type) ? 'NEXUS: ' : 'Answer: ') + stringify(data.answer), 'event-copy'));
      const remaining = Object.entries(data).filter(([key]) => !['content','message','text','answer','role'].includes(key));
      if (remaining.length) body.append(element('p', remaining.map(([key,value]) => prettyKey(key) + ': ' + stringify(value)).join('\n'), 'event-meta'));
      if (!Object.keys(data).length) body.append(element('p', 'Event recorded.', 'event-meta'));
    }
    const raw = element('details'), summary = element('summary', 'Raw event data');
    raw.append(summary, element('pre', JSON.stringify(event, null, 2))); body.append(raw); item.append(time, body); return item;
  }
  function renderDetail(s, events) {
    selectedSession = s;
    const signature = JSON.stringify([s,events]);
    if (signature === detailSignature) return;
    detailSignature = signature;
    const currentEvents = $('#event-list');
    const expanded = new Set([...currentEvents.querySelectorAll('.event')].filter(el => el.querySelector('details')?.open).map(el => el.dataset.eventId));
    const focusedEvent = currentEvents.contains(document.activeElement) ? document.activeElement.closest('.event')?.dataset.eventId : null;
    $('#no-selection').hidden = true; $('#session-detail').hidden = false;
    $('#selected-name').textContent = s.team_name || 'Unnamed team'; $('#selected-id').textContent = 'Session ' + s.id;
    const badge = $('#session-outcome'); badge.textContent = stateLabel(s); badge.className = 'outcome' + (s.solved ? ' solved' : s.expired ? ' expired' : s.ended_ms ? ' ended' : '');
    $('#selected-created').textContent = date(s.created_ms || s.created); $('#selected-players').textContent = s.player_count || '—';
    $('#selected-records').textContent = (s.inspected || []).length + ' / 3'; $('#selected-hints').textContent = s.hint_level || 0;
    $('#selected-ended').textContent = s.ended_ms ? date(s.ended_ms) : isFinished(s) ? stateLabel(s) : 'In progress';
    $('#selected-notes').textContent = s.notes || 'No notebook entries were saved.';
    $('#export-json').href = '/api/sessions/' + encodeURIComponent(s.id) + '/export';
    $('#end-team').disabled = !!isFinished(s); $('#resume-team').textContent = isFinished(s) ? 'Review player screen' : 'Open player screen';
    const list = $('#event-list'); list.replaceChildren();
    if (!events.length) list.append(element('li', 'No activity has been recorded for this team yet.', 'list-empty'));
    for (const event of events) {
      const item = renderEvent(event);
      if (expanded.has(item.dataset.eventId)) item.querySelector('details').open = true;
      list.append(item);
      if (focusedEvent === item.dataset.eventId) item.querySelector('summary').focus({preventScroll:true});
    }
    $('#event-count').textContent = events.length + (events.length === 1 ? ' event' : ' events');
  }
  async function selectSession(id, quiet = false) {
    selectedId = id; const version = ++selectionVersion; renderTeams();
    if (!quiet) status('Opening this team’s activity record…');
    try {
      const result = await api('/api/sessions/' + encodeURIComponent(id) + '/events');
      if (version !== selectionVersion) return;
      renderDetail(result.session, result.events || []);
      if (!quiet) status('Team activity loaded from the local archive.');
    } catch (error) { if (version === selectionVersion) status(error.message, true); }
  }
  async function refresh(quiet = false) {
    if (refreshBusy) return; refreshBusy = true; $('#refresh').disabled = true;
    if (!quiet) status('Reading saved teams…');
    try {
      const result = await api('/api/sessions'); sessions = Array.isArray(result) ? result : result.sessions || [];
      sessions.sort((a,b) => (b.created_ms || b.created || 0) - (a.created_ms || a.created || 0)); renderTeams();
      if (selectedId && sessions.some(s => s.id === selectedId)) await selectSession(selectedId, true);
      if (!quiet) status('Archive ready. All records remain on this laptop.');
    } catch (error) { status('Unable to read the local archive. ' + error.message, true); }
    finally { refreshBusy = false; $('#refresh').disabled = false; }
  }
  async function loadPropReference(){try{const props=await api('/api/operator/props');$('#prop-common').textContent='Ten hidden scientist cards · '+props.card_common.clearance+' · '+props.card_common.organization;for(const person of props.scientists){const row=element('tr');for(const value of [person.name,person.specialization,person.printed_code])row.append(element('td',value));$('#prop-roster').append(row)}$('#prop-fixed').textContent='Shared humanoid: '+props.android.designation+' · Poster Baud Rate: '+props.system_failure.baud_rate+' · Merge-sort output: '+props.shutdown_answer;}catch(error){$('#prop-common').textContent=error.message}}
  loadPropReference();
  function openPlayer(id) { localStorage.setItem('nexus-active-session', id); location.href = '/'; }
  $('#new-team').addEventListener('submit', async event => {
    event.preventDefault(); const button = event.submitter; button.disabled = true;
    status('Creating a fresh team session…');
    try { const s = await api('/api/sessions', {team_name:$('#team-name').value.trim(),player_count:Number($('#player-count').value)}); openPlayer(s.id); }
    catch (error) { status(error.message, true); button.disabled = false; }
  });
  $('#resume-team').addEventListener('click', () => { if (selectedId) openPlayer(selectedId); });
  $('#end-team').addEventListener('click', async () => {
    if (!selectedId || !selectedSession || isFinished(selectedSession)) return;
    if (!confirm('End ' + (selectedSession.team_name || 'this team') + '’s session? Its complete activity record will remain saved.')) return;
    const id = selectedId; $('#end-team').disabled = true;
    try { await api('/api/sessions/' + encodeURIComponent(id) + '/end', {reason:'Ended from the operator desk'}); await refresh(); status('Session ended. The team’s records are preserved.'); }
    catch (error) { status(error.message, true); $('#end-team').disabled = false; }
  });
  $('#refresh').addEventListener('click', () => refresh()); $('#team-search').addEventListener('input', renderTeams);
  function csvCell(value) {
    let text = value == null ? '' : String(value);
    if (/^[\s]*[=+@-]/.test(text)) text = "'" + text;
    return '"' + text.replace(/"/g, '""') + '"';
  }
  $('#export-csv').addEventListener('click', () => {
    const rows = [['Session ID','Team','Players','Created','Outcome','Finished','Evidence read','Hints used'], ...sessions.map(s => [s.id,s.team_name,s.player_count,date(s.created_ms || s.created),stateLabel(s),date(s.ended_ms),(s.inspected || []).length,s.hint_level || 0])];
    const blob = new Blob(['\uFEFF' + rows.map(row => row.map(csvCell).join(',')).join('\r\n')], {type:'text/csv;charset=utf-8;'});
    const href = URL.createObjectURL(blob), link = element('a'); link.href = href; link.download = 'nexus-team-results-' + new Date().toISOString().slice(0,10) + '.csv'; link.click(); setTimeout(() => URL.revokeObjectURL(href), 1000);
    status('Results exported. Full conversations are available in each team’s JSON export.');
  });
  async function loadConfig() {
    $('#setup-status').textContent = 'Loading settings…';
    $('#room-setup').querySelectorAll('input,button').forEach(control => control.disabled = true);
    try {
      config = await api('/api/operator/config');
      $('#key-one-label').value = config.password_one_label || 'First room key'; $('#key-two-label').value = config.password_two_label || 'Second room key';
      $('#key-three-label').value = config.card_code_label || 'Time-travel access card';
      $('#key-one').value = config.password_one || ''; $('#key-two').value = config.password_two || ''; $('#card-code').value = config.card_code || '';
      $('#duration').value = Number(config.duration_seconds || 600) / 60; $('#setup-status').textContent = 'Settings loaded from this laptop.';
    } catch (error) { $('#setup-status').textContent = error.message; $('#setup-status').classList.add('error'); }
    finally { $('#room-setup').querySelectorAll('input,button').forEach(control => control.disabled = false); }
  }
  document.querySelectorAll('[data-page]').forEach(button => button.addEventListener('click', () => {
    const setup = button.dataset.page === 'setup'; $('#history-page').hidden = setup; $('#setup-page').hidden = !setup;
    document.querySelectorAll('[data-page]').forEach(b => { if (b === button) b.setAttribute('aria-current','page'); else b.removeAttribute('aria-current'); });
    $('#refresh').hidden = setup; if (setup && !config) loadConfig();
  }));
  $('#room-setup').addEventListener('submit', async event => {
    event.preventDefault(); const button = event.submitter; button.disabled = true;
    $('#setup-status').textContent = 'Saving room settings…'; $('#setup-status').classList.remove('error');
    try {
      config = await api('/api/operator/config', {password_one:$('#key-one').value.trim(),password_two:$('#key-two').value.trim(),card_code:$('#card-code').value.trim(),duration_seconds:Number($('#duration').value) * 60,password_one_label:$('#key-one-label').value.trim(),password_two_label:$('#key-two-label').value.trim(),card_code_label:$('#key-three-label').value.trim()}, 'PUT');
      $('#setup-status').textContent = 'Saved. New teams will use these settings.';
    } catch (error) { $('#setup-status').textContent = error.message; $('#setup-status').classList.add('error'); }
    finally { button.disabled = false; }
  });
  refresh();
  const poll = setInterval(() => { if (!document.hidden && !$('#history-page').hidden) refresh(true); }, 10000);
  addEventListener('pagehide', () => clearInterval(poll));
})();
