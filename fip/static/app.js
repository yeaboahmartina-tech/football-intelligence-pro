const $=id=>document.getElementById(id);
const pct=x=>(Number(x)||0).toFixed(1)+'%';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmtDate=s=>{try{return new Date(s).toLocaleString('en-GH',{dateStyle:'medium',timeStyle:'short',timeZone:'Africa/Accra'})}catch(e){return s||'Kick-off TBC'}};
function renderPick(x,i){
 const score=x.correct_score||x.correct_scores?.[0]||{};
 return '<article class="pick"><div class="section-head"><b>#'+(i+1)+' '+esc(x.home)+' vs '+esc(x.away)+'</b><span class="tag">'+esc(x.league||'League')+'</span></div><div class="score-list"><div class="score"><small>Top correct score</small><b>'+esc(score.score||'—')+'</b><strong>'+pct(score.probability)+'</strong></div><div class="score"><small>Model confidence index</small><b>'+pct(x.confidence_score)+'</b></div></div><p class="muted">'+fmtDate(x.kickoff)+'</p><div class="metrics"><div class="metric"><small>Home win</small><b>'+pct(x.result.home)+'</b></div><div class="metric"><small>Draw</small><b>'+pct(x.result.draw)+'</b></div><div class="metric"><small>Away win</small><b>'+pct(x.result.away)+'</b></div><div class="metric"><small>Over 2.5 goals</small><b>'+pct(x.goals['over_2.5'])+'</b></div><div class="metric"><small>Expected goals</small><b>'+x.expected_goals.total+'</b></div><div class="metric"><small>Expected corners*</small><b>'+x.corners.total+'</b></div><div class="metric"><small>First-half corners*</small><b>'+(x.first_half.home_corners_estimate+x.first_half.away_corners_estimate).toFixed(1)+'</b></div><div class="metric"><small>Highest-scoring half*</small><b>'+esc(x.highest_scoring_half)+'</b></div></div><details><summary>More markets and model details</summary><p>Half-time/full-time leading combinations: '+x.htft_top.map(y=>esc(y.combination)+' '+pct(y.probability)).join(' · ')+'</p><p>Goal lines: '+Object.entries(x.goals).map(([k,v])=>esc(k.replaceAll('_',' '))+' '+pct(v)).join(' · ')+'</p><p class="muted">'+esc(x.model_note)+'</p></details></article>';
}
$('generate').onclick=async()=>{
 const btn=$('generate');btn.disabled=true;btn.textContent='SEARCHING FIXTURES & ANALYSING…';
 $('status').textContent='Connecting to API-Football and retrieving today's fixtures…';
 $('daily-results').classList.add('hidden');$('summary').classList.add('hidden');
 $('top-picks').innerHTML='';$('all-matches').textContent='Analysing available fixtures. Please wait…';
 try{
  const r=await fetch('/api/generate-today',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({})});
  const d=await r.json();if(!r.ok)throw Error(d.error||'Daily analysis failed');
  $('today-label').textContent='Date: '+d.date+' · Fixtures retrieved from API-Football';
  $('status').textContent=d.message||'Analysis complete.';
  $('summary').classList.remove('hidden');
  $('summary').innerHTML='<div class="metric"><small>Fixtures found</small><b>'+d.fixtures_found+'</b></div><div class="metric"><small>Upcoming</small><b>'+d.upcoming_fixtures+'</b></div><div class="metric"><small>Analysed with team stats</small><b>'+d.analyzed+'</b></div><div class="metric"><small>Daily shortlist</small><b>'+d.predictions.length+'/4</b></div>';
  if(d.predictions.length){$('daily-results').classList.remove('hidden');$('top-picks').innerHTML=d.predictions.map(renderPick).join('');}
  else $('top-picks').innerHTML='<p class="muted">No reliable picks available for this date. Try again later or check API access and competition statistics.</p>';
  $('all-count').textContent='Showing '+d.matches.length+' analysed fixtures (maximum 30 per run to control API usage).';
  $('all-matches').innerHTML=d.matches.length?d.matches.map((x,i)=>renderPick(x,i)).join(''):'No matches had sufficient team statistics for analysis.';
  $('market-note').textContent='*Corner, first-half and highest-scoring-half values are model estimates, not verified market data. HT/FT combinations are statistical approximations.';
 }catch(e){$('status').textContent=e.message;$('all-matches').textContent='Could not complete daily analysis.';}
 finally{btn.disabled=false;btn.textContent='⚡ GENERATE TODAY’S PREDICTIONS';}
};
async function init(){
 $('today-label').textContent='Today · '+new Date().toLocaleDateString('en-GH',{dateStyle:'full',timeZone:'Africa/Accra'});
 try{const d=await(await fetch('/api/health')).json();$('status').textContent=d.provider_configured?'API-Football key detected. Ready to search today’s fixtures.':'API-Football key not detected. Live daily generation is unavailable.';}
 catch(e){$('status').textContent='Could not check API connection.';}
}
init();
if('serviceWorker'in navigator)navigator.serviceWorker.register('/static/sw.js').catch(()=>{});
