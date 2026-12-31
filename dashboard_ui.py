DASHBOARD = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AlphaESS</title>
<style>
:root{color-scheme:dark;--bg:#080c14;--card:#111a2b;--card2:#16223a;--muted:#8fa0ba;--line:#22314b;--blue:#5ea4ff;--green:#4fd8a0;--amber:#ffb454;--red:#ff7b7b;--txt:#f2f6fc}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 50% -10%,#1a2c4d 0,var(--bg) 60%) fixed;color:var(--txt);font:15px/1.45 system-ui,-apple-system,sans-serif}
main{max-width:1000px;margin:auto;padding:22px 16px 70px}
header{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}
h1{font-size:24px;margin:0;letter-spacing:-.3px}h2{font-size:16px;margin:0 0 12px}
.muted{color:var(--muted)}.sm{font-size:13px}
.pill{border:1px solid var(--line);border-radius:99px;padding:6px 12px;font-size:13px;background:#0c1424}
.pill.ok{color:var(--green)}.pill.bad{color:var(--red)}.pill.auto{color:var(--amber);border-color:#5a4220}
.hero{display:grid;grid-template-columns:200px 1fr;gap:14px;margin:18px 0}
.card{background:linear-gradient(150deg,var(--card2),var(--card));border:1px solid var(--line);border-radius:20px;padding:18px;box-shadow:0 14px 34px #0004}
.ring{display:grid;place-items:center;text-align:center}
.ring svg{width:150px;height:150px}.ring .v{font-size:34px;font-weight:750;margin-top:-98px}.ring .l{margin-top:52px;font-size:12px;color:var(--muted)}
.flow{display:grid;grid-template-columns:repeat(2,1fr);gap:10px}
.tile{background:#0c1424;border:1px solid var(--line);border-radius:14px;padding:12px}
.tile .k{font-size:12px;color:var(--muted)}.tile .n{font-size:22px;font-weight:700;margin-top:2px}.tile .s{font-size:12px;color:var(--muted)}
.sec{margin-top:16px}
canvas{width:100%;height:210px;display:block}
.legend{display:flex;gap:14px;flex-wrap:wrap;margin-top:8px;font-size:12px;color:var(--muted)}
.legend i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:5px}
.row{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
.sw{position:relative;width:54px;height:30px;flex:none}.sw input{opacity:0;width:0;height:0}
.sw span{position:absolute;inset:0;background:#2a3a57;border-radius:99px;transition:.2s;cursor:pointer}
.sw span:before{content:"";position:absolute;width:24px;height:24px;left:3px;top:3px;background:#fff;border-radius:50%;transition:.2s}
.sw input:checked+span{background:var(--green)}.sw input:checked+span:before{transform:translateX(24px)}
.wins{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px;margin:12px 0}
.win{border-radius:14px;padding:12px;border:1px solid var(--line);background:#0c1424}
.win.c{border-color:#245c47}.win.d{border-color:#6b4a1c}.win b{font-size:17px}
form.set{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-top:10px}
label{font-size:12px;color:var(--muted);display:block}
input[type=number],input[type=time]{width:100%;margin-top:4px;padding:10px;border-radius:10px;border:1px solid var(--line);background:#0a1120;color:var(--txt);font:inherit}
button{border:0;border-radius:12px;padding:11px 15px;background:#2a6bc0;color:#fff;font-weight:650;cursor:pointer;font-size:14px}
button.sec2{background:#33435f}button.go{background:#1f8f64}button:disabled{opacity:.45}
.btns{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}
.note{padding:11px 13px;border-radius:12px;background:#12263a;border:1px solid #28496a;margin-top:12px;white-space:pre-wrap;font-size:13px}
.note.warn{color:#ffd9a0;border-color:#6b4a1c;background:#2a2012}
details summary{cursor:pointer;font-weight:650}
@media(max-width:640px){.hero{grid-template-columns:1fr}main{padding:16px 12px 60px}}
</style></head><body><main>
<header><div><h1>AlphaESS</h1><div class="muted sm">Battery bridge · dynamic tariff auto mode</div></div>
<div class="row" style="gap:8px"><span class="pill auto" id="modePill" style="display:none">Auto</span><span class="pill" id="status">Connecting…</span></div></header>

<section class="hero">
 <div class="card ring"><svg viewBox="0 0 120 120"><circle cx="60" cy="60" r="52" fill="none" stroke="#1b2a45" stroke-width="10"/>
 <circle id="arc" cx="60" cy="60" r="52" fill="none" stroke="#4fd8a0" stroke-width="10" stroke-linecap="round" stroke-dasharray="0 327" transform="rotate(-90 60 60)"/></svg>
 <div class="v" id="soc">—</div><div class="l" id="batState">Battery</div></div>
 <div class="card"><div class="flow">
  <div class="tile"><div class="k">☀️ Solar</div><div class="n" id="ppv">—</div><div class="s">W produced</div></div>
  <div class="tile"><div class="k">🏠 Home</div><div class="n" id="pload">—</div><div class="s">W consumed</div></div>
  <div class="tile"><div class="k">🔋 Battery</div><div class="n" id="pbat">—</div><div class="s" id="pbatS">W</div></div>
  <div class="tile"><div class="k">⚡ Grid</div><div class="n" id="pgrid">—</div><div class="s" id="pgridS">W</div></div>
 </div><div class="muted sm" id="message" style="margin-top:10px">Loading…</div></div>
</section>

<section class="card sec"><div class="row"><h2>Electricity price · Budget Thuis</h2><span class="muted sm" id="priceNow">—</span></div>
<canvas id="chart"></canvas>
<div class="legend"><span><i style="background:#4fd8a0"></i>Charge window</span><span><i style="background:#ffb454"></i>Battery powers home</span><span><i style="background:#5ea4ff"></i>Other hours</span><span><i style="background:#fff"></i>Now</span></div></section>

<section class="card sec"><div class="row"><div><h2 style="margin:0">Auto mode</h2><div class="muted sm">Charges from the grid when the price is low, holds the battery for expensive hours. Home power always comes first.</div></div>
<label class="sw"><input type="checkbox" id="autoOn"><span></span></label></div>
<div class="note" id="planReason">No plan yet.</div>
<div class="wins" id="wins"></div>
<div class="btns"><button class="sec2" id="preview">Preview plan</button><button class="go" id="applyNow">Apply plan now</button></div>
<div class="note" id="autoMsg" style="display:none"></div>
<details class="sec"><summary>Auto settings</summary>
<form class="set" id="setForm">
<div><label>Supplier markup (€/kWh, incl. VAT)</label><input type="number" step="0.0001" name="markup"></div>
<div><label>Battery capacity (kWh)</label><input type="number" step="0.1" name="capacity_kwh"></div>
<div><label>Max grid charge power (kW)</label><input type="number" step="0.1" name="charge_kw"></div>
<div><label>Round-trip efficiency (0-1)</label><input type="number" step="0.01" name="efficiency"></div>
<div><label>Charge up to (%)</label><input type="number" name="target_soc"></div>
<div><label>Min. profit per kWh (€)</label><input type="number" step="0.005" name="min_spread"></div>
<div><label>Peak hours to cover (h)</label><input type="number" step="0.25" name="discharge_hours"></div>
<div><label>Plan daily at</label><input type="time" name="plan_time"></div>
<div><label>Min hours between writes</label><input type="number" name="min_write_hours"></div>
<div><label><input type="checkbox" name="peak_only_discharge" style="width:auto;margin-right:6px">Hold battery outside peak hours</label>
<span class="muted sm">Off = battery powers the home at all times.</span></div>
</form><div class="btns"><button id="saveSet">Save settings</button></div></details>
</section>

<details class="card sec"><summary>Manual controls</summary>
<p class="muted sm">Uses the AlphaESS OpenAPI schedule endpoints. Grid charging opens a one-hour permission window. AlphaESS may limit how often schedules can be written.</p>
<div class="btns" id="manual"><button data-a="charge" data-l="Charge battery for 60 minutes">Charge 60 min</button><button class="sec2" data-a="stop_charge" data-l="Stop grid charging">Stop grid charging</button>
<button class="sec2" data-a="hold_discharge" data-l="Hold battery discharge">Hold discharge</button><button class="sec2" data-a="resume_discharge" data-l="Resume battery discharge">Resume discharge</button></div>
<div class="note" id="controlMessage">Controls ready.</div></details>
<div class="muted sm sec">Live data refreshes every 15 s · <a style="color:var(--blue)" href="/setup">Setup</a></div>
</main><script>
const key=new URLSearchParams(location.search).get('key')||'';
const $=id=>document.getElementById(id);
const q=p=>p+(p.includes('?')?'&':'?')+'key='+encodeURIComponent(key);
let slots=[],plan=null,cfg=null;
const num=(v,d=0)=>v==null?'—':Number(v).toFixed(d);
async function api(p,o){const r=await fetch(q(p),o);const d=await r.json().catch(()=>({}));if(!r.ok)throw new Error(d.detail||'Request failed');return d}
async function live(){try{const d=await api('/api/live');
 const s=+d.soc||0;$('soc').textContent=num(d.soc,0)+'%';$('arc').setAttribute('stroke-dasharray',(327*s/100)+' 327');
 $('arc').setAttribute('stroke',s<20?'#ff7b7b':s<50?'#ffb454':'#4fd8a0');
 $('ppv').textContent=num(d.ppv);$('pload').textContent=num(d.pload);$('pbat').textContent=num(Math.abs(d.pbat||0));$('pgrid').textContent=num(Math.abs(d.pgrid||0));
 const pb=+d.pbat||0,pg=+d.pgrid||0;
 $('pbatS').textContent=pb<-5?'W charging':pb>5?'W discharging':'W idle';$('batState').textContent=pb<-5?'Charging':pb>5?'Discharging':'Idle';
 $('pgridS').textContent=pg>5?'W importing':pg<-5?'W exporting':'W balanced';
 $('status').textContent='Connected';$('status').className='pill ok';$('message').textContent='Updated '+new Date().toLocaleTimeString();
}catch(e){$('status').textContent='Offline';$('status').className='pill bad';$('message').textContent=e.message}}
function inWin(mins,ws){return (ws||[]).some(w=>{const a=hm(w.start),b=hm(w.end);return mins>=a&&mins<b})}
function hm(t){const[a,b]=t.split(':');return +a*60+ +b}
function draw(){const c=$('chart');if(!slots.length)return;const dpr=devicePixelRatio||1;const W=c.clientWidth,H=c.clientHeight;c.width=W*dpr;c.height=H*dpr;const x=c.getContext('2d');x.scale(dpr,dpr);x.clearRect(0,0,W,H);
 const tz='Europe/Amsterdam';const f=new Intl.DateTimeFormat('en-GB',{timeZone:tz,hour:'2-digit',minute:'2-digit',hour12:false});
 const pts=slots.map(s=>{const d=new Date(s.start);const p=f.formatToParts(d);const h=+p.find(a=>a.type==='hour').value%24,m=+p.find(a=>a.type==='minute').value;return{t:d.getTime(),mins:h*60+m,p:s.price}});
 const now=Date.now();const vis=pts.filter(a=>a.t>=now-3*3600e3&&a.t<now+27*3600e3);const use=vis.length>8?vis:pts;
 const mx=Math.max(...use.map(a=>a.p)),mn=Math.min(0,...use.map(a=>a.p));const L=34,B=20,T=8;const bw=(W-L)/use.length;
 x.font='10px system-ui';x.fillStyle='#8fa0ba';x.strokeStyle='#1d2b45';
 for(let i=0;i<=4;i++){const v=mn+(mx-mn)*i/4,y=T+(H-T-B)*(1-i/4);x.beginPath();x.moveTo(L,y);x.lineTo(W,y);x.stroke();x.fillText((v*100).toFixed(0)+'c',2,y+3)}
 use.forEach((a,i)=>{const h=(a.p-mn)/(mx-mn||1)*(H-T-B);let col='#5ea4ff';
  if(plan&&inWin(a.mins,plan.charge))col='#4fd8a0';else if(plan&&plan.discharge_control&&inWin(a.mins,plan.discharge))col='#ffb454';
  x.globalAlpha=a.t<now-9e5?.4:1;x.fillStyle=col;x.fillRect(L+i*bw+.5,H-B-h,Math.max(bw-1,1),h)});x.globalAlpha=1;
 use.forEach((a,i)=>{if(a.mins%180===0){x.fillStyle='#8fa0ba';x.fillText(String(Math.floor(a.mins/60)).padStart(2,'0')+':00',L+i*bw-8,H-5)}});
 const ni=use.findIndex(a=>a.t>now)-1;if(ni>=0){x.strokeStyle='#fff';x.beginPath();x.moveTo(L+ni*bw+bw/2,T);x.lineTo(L+ni*bw+bw/2,H-B);x.stroke();
  $('priceNow').textContent='Now '+(use[ni].p*100).toFixed(1)+' ct/kWh · max '+(mx*100).toFixed(1)+' ct'}}
async function prices(){try{slots=(await api('/api/prices')).slots;draw()}catch(e){$('priceNow').textContent=e.message}}
function showPlan(){const w=$('wins');w.innerHTML='';if(!plan){return}
 $('planReason').textContent=plan.reason+(plan.note?'\n'+plan.note:'');
 (plan.charge||[]).forEach(a=>w.insertAdjacentHTML('beforeend',`<div class="win c"><div class="muted sm">Grid charge</div><b>${a.start} – ${a.end}</b><div class="sm muted">avg ${(a.avg*100).toFixed(1)} ct/kWh</div></div>`));
 if(plan.discharge_control)(plan.discharge||[]).forEach(a=>w.insertAdjacentHTML('beforeend',`<div class="win d"><div class="muted sm">Battery powers home</div><b>${a.start} – ${a.end}</b><div class="sm muted">avg ${(a.avg*100).toFixed(1)} ct/kWh</div></div>`));
 draw()}
async function loadAuto(){try{const d=await api('/api/auto');cfg=d.config;plan=d.plan;$('autoOn').checked=cfg.enabled;$('modePill').style.display=cfg.enabled?'':'none';
 for(const el of $('setForm').elements){if(!el.name)continue;if(el.type==='checkbox')el.checked=!!cfg[el.name];else el.value=cfg[el.name]}
 if(d.error){$('autoMsg').style.display='';$('autoMsg').className='note warn';$('autoMsg').textContent=d.error}showPlan()}catch(e){}}
function msg(t,warn){const m=$('autoMsg');m.style.display='';m.className='note'+(warn?' warn':'');m.textContent=t}
async function saveCfg(extra){const body={...extra};for(const el of $('setForm').elements){if(!el.name)continue;body[el.name]=el.type==='checkbox'?el.checked:el.value}
 await api('/api/auto',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})}
$('autoOn').onchange=async e=>{try{await saveCfg({enabled:e.target.checked});await loadAuto();msg(e.target.checked?'Auto mode on. The plan is written daily after tomorrow\'s prices are published.':'Auto mode off. Current inverter schedule stays as it is.')}catch(x){msg(x.message,1);e.target.checked=!e.target.checked}};
$('saveSet').onclick=async()=>{try{await saveCfg({});await loadAuto();msg('Settings saved.')}catch(x){msg(x.message,1)}};
async function runPlan(apply){const bs=[$('preview'),$('applyNow')];bs.forEach(b=>b.disabled=true);try{if(apply&&!confirm('Write this schedule to the battery now?'))return;
 plan=await api('/api/auto/plan',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({apply})});showPlan();msg(apply?(plan.note||'Applied.'):'Preview only, nothing written.')}catch(x){msg(x.message,1)}finally{bs.forEach(b=>b.disabled=false)}}
$('preview').onclick=()=>runPlan(false);$('applyNow').onclick=()=>runPlan(true);
document.querySelectorAll('#manual button').forEach(b=>b.onclick=async()=>{const o=$('controlMessage'),bs=document.querySelectorAll('#manual button');
 if(!confirm(b.dataset.l+'? This changes the battery schedule using AlphaESS OpenAPI.'))return;bs.forEach(x=>x.disabled=true);o.className='note';o.textContent='Sending…';
 try{const d=await api('/api/control',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:b.dataset.a})});
  o.textContent='Success: '+(d.message||'accepted')+(d.window?' Window '+d.window.start+'–'+d.window.end+'.':'')}catch(e){o.className='note warn';o.textContent='Error: '+e.message}finally{bs.forEach(x=>x.disabled=false);live()}});
addEventListener('resize',draw);
live();prices();loadAuto();setInterval(live,15000);setInterval(prices,600000);setInterval(draw,60000);
</script></body></html>"""
