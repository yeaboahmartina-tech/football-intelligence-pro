(() => {
  const byId = id => document.getElementById(id);
  const status = () => byId('status');
  window.addEventListener('error', event => {
    const message = 'Dashboard JavaScript error: ' + (event.message || 'Unknown browser error');
    if (status()) status().textContent = message;
    fetch('/api/client-error', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({message, source:event.filename || '', line:event.lineno || 0})}).catch(()=>{});
  });
  window.addEventListener('unhandledrejection', event => {
    const message = 'Dashboard request error: ' + String(event.reason?.message || event.reason || 'Unknown error');
    if (status()) status().textContent = message;
    fetch('/api/client-error', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({message})}).catch(()=>{});
  });
  document.addEventListener('DOMContentLoaded', () => {
    const button = byId('generate');
    if (!button) return;
    button.addEventListener('click', async event => {
      event.preventDefault();
      event.stopImmediatePropagation();
      button.disabled = true;
      button.textContent = 'CONNECTING & ANALYSING…';
      if (status()) status().textContent = 'Button is active. Sending request to the prediction server…';
      const output = byId('all-matches');
      if (output) output.textContent = 'Request sent. Waiting for API-Football and analysis results…';
      try {
        const response = await fetch('/api/generate-today', {
          method:'POST',
          headers:{'Content-Type':'application/json','Accept':'application/json'},
          cache:'no-store',
          body:JSON.stringify({})
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || data.message || ('Server returned HTTP ' + response.status));
        const predictions = Array.isArray(data.predictions) ? data.predictions : [];
        const matches = Array.isArray(data.matches) ? data.matches : [];
        const firstDiagnostic = data.statistics_diagnostics?.[0]?.reason || data.errors?.[0]?.error || '';
        const historicalNotice = Number(data.historical_fallback_matches || 0) > 0
          ? ' Historical free-plan data was used for ' + data.historical_fallback_matches + ' match(es); it is not current form.'
          : '';
        if (status()) status().textContent = (data.message || 'Analysis completed. ' + predictions.length + ' recommended predictions found.') + historicalNotice + (firstDiagnostic ? ' Diagnostic: ' + firstDiagnostic : '');
        const summary = byId('summary');
        if (summary) {
          summary.classList.remove('hidden');
          summary.textContent = 'Fixtures: ' + (data.fixtures_found ?? '—') + ' | Upcoming: ' + (data.upcoming_fixtures ?? '—') + ' | Analysed: ' + (data.analyzed ?? matches.length) + ' | Top picks: ' + predictions.length;
        }
        const top = byId('top-picks');
        const results = byId('daily-results');
        if (top) {
          top.innerHTML = predictions.length ? predictions.map((p,i) =>
            '<article class="pick"><b>#'+(i+1)+' '+String(p.home||'')+' vs '+String(p.away||'')+'</b><p>Best correct score: <strong>'+String(p.correct_score?.score || p.correct_scores?.[0]?.score || '—')+'</strong></p><p>Kick-off: '+String(p.kickoff||'TBC')+'</p><p class="muted">'+String(p.statistics_label || 'Statistics source not specified')+'</p></article>'
          ).join('') : '<p class="muted">No reliable predictions were returned. The server response is shown below.</p>';
        }
        if (results) results.classList.remove('hidden');
        if (output) output.textContent = matches.length ? matches.length + ' matches analysed. Top picks are displayed above. ' + (data.statistics_source_notice || '') : JSON.stringify({statistics_requests:data.statistics_requests, historical_fallback_matches:data.historical_fallback_matches, empty_statistics_pairs:data.empty_statistics_pairs, missing_average_pairs:data.missing_average_pairs, statistics_diagnostics:data.statistics_diagnostics, provider_errors:data.errors}, null, 2);
      } catch (error) {
        if (status()) status().textContent = 'Prediction request failed: ' + error.message;
        if (output) output.textContent = 'Diagnostic details: ' + error.message;
      } finally {
        button.disabled = false;
        button.textContent = '⚡ GENERATE TODAY’S PREDICTIONS';
      }
    }, true);
  });
})();