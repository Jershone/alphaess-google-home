DASHBOARD = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AlphaESS</title>
<style>
:root{color-scheme:dark;--bg:#070b12;--card:#0f1726;--card2:#141f33;--line:#223049;--muted:#93a3bd;--txt:#f3f6fb;--cheap:#3ddc97;--mid:#5b9bff;--exp:#ffb347;--bad:#ff6b6b}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:radial-gradient(ellipse at 50% -10%,#18284a 0,var(--bg) 55%) fixed;color:var(--txt);font:16px/1.5 system-ui,-apple-system,sans-serif}
main{max-width:760px;margin:auto;padding:18px 14px 80px}
h1{font-size:22px;margin:0}h2{font-size:18px;margin:0}h3{font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);margin:0 0 8px;font-weight:650}
.muted{color:var(--muted)}.sm{font-size:14px}.xs{font-size:12px}
.top{display:flex;justify-content:space-between;align-items:center;gap:8px}
.pill{border:1px solid var(--line);border-radius:99px;padding:5px 11px;font-size:13px;background:#0b1220}
.ok{color:var(--cheap)}.bad{color:var(--bad)}.amber{color:var(--exp);border-color:#5a4220}
.card{background:linear-gradient(155deg,var(--card2),var(--card));border:1px solid var(--line);border-radius:22px;padding:18px;margin-top:14px;box-shadow:0 14px 34px #0004}
.now{display:grid;grid-template-columns:104px 1fr;gap:16px;align-items:center}
.ring{position:relative;width:104px;height:104px}.ring svg{width:104px;height:104px}
.ring b{position:absolute;inset:0;display:grid;place-items:center;font-size:25px}
.big{font-size:21px;font-weight:700;line-height:1.3}
.tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:14px}
.tile{background:#0a1120;border:1px solid var(--line);border-radius:14px;padding:9px 6px;text-align:center}
.tile i{font-style:normal;font-size:19px;display:block}.tile b{font-size:17px;display:block}.tile span{font-size:11px;color:var(--muted)}
canvas{width:100%;height:230px;display:block;touch-action:manipulation}
.chips{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0}
.chip{border-radius:12px;padding:7px 11px;background:#0a1120;border:1px solid var(--line);font-size:14px}
.chip b{display:block;font-size:16px}
.legend{display:flex;gap:12px;flex-wrap:wrap;font-size:12px;color:var(--muted);margin-top:6px}
.legend i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:5px;vertical-align:-1px}
#tip{min-height:22px;font-size:14px;margin-top:8px}
.row{display:flex;justify-content:space-between;align-items:center;gap:12px}
.sw{position:relative;width:60px;height:34px;flex:none}.sw input{opacity:0;width:0;height:0}
.sw span{position:absolute;inset:0;background:#2a3a57;border-radius:99px;transition:.2s;cursor:pointer}
.sw span:before{content:"";position:absolute;width:28px;height:28px;left:3px;top:3px;background:#fff;border-radius:50%;transition:.2s}
.sw input:checked+span{background:var(--cheap)}.sw input:checked+span:before{transform:translateX(26px)}
.win{display:flex;align-items:center;gap:12px;border-radius:16px;padding:12px 14px;margin-top:10px;background:#0a1120;border:1px solid var(--line)}
.win .ic{font-size:24px}.win b{font-size:20px;display:block}.win.c{border-color:#1f6a4c}.win.d{border-color:#76521a}
.why{margin:6px 0 0;padding:0;list-style:none}.why li{padding:7px 0 7px 22px;position:relative;border-top:1px solid #1a2639;font-size:15px}
.why li:before{content:"\2022";position:absolute;left:6px;color:var(--mid)}
.ai{border-radius:16px;padding:14px;background:#0c1a2c;border:1px solid #234a73}
.ai .v{font-weight:700;font-size:17px;margin-bottom:6px}.ai .w{color:var(--exp);font-size:14px;margin-top:8px}
.ai ul{margin:0;padding-left:20px}.ai li{margin:3px 0}
.spin{display:inline-block;width:14px;height:14px;border:2px solid #36527a;border-top-color:var(--mid);border-radius:50%;animation:s 1s linear infinite;vertical-align:-2px;margin-right:8px}
@keyframes s{to{transform:rotate(360deg)}}
button{border:0;border-radius:14px;padding:13px 16px;background:#2a6bc0;color:#fff;font-weight:650;font-size:15px;cursor:pointer;min-height:46px}
button.sec{background:#33435f}button.go{background:#1c8f63}button:disabled{opacity:.45}
.btns{display:flex;gap:8px;flex-wrap:wrap;margin-top:14px}.btns button{flex:1 1 140px}
.note{padding:11px 13px;border-radius:12px;background:#12263a;border:1px solid #28496a;margin-top:12px;font-size:14px;white-space:pre-wrap}
.note.warn{color:#ffd9a0;border-color:#6b4a1c;background:#2a2012}
details{margin-top:14px}summary{cursor:pointer;font-weight:650;padding:6px 0}
.grp{font-size:12px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin:16px 0 4px}
.fld{display:grid;grid-template-columns:1fr 120px;gap:10px;align-items:center;padding:8px 0;border-top:1px solid #1a2639}
.fld small{display:block;color:var(--muted);font-size:12px;line-height:1.3}
input[type=number],input[type=time]{width:100%;padding:10px;border-radius:10px;border:1px solid var(--line);background:#0a1120;color:var(--txt);font:inherit;font-size:16px}
@media(max-width:420px){.now{grid-template-columns:88px 1fr}.ring,.ring svg{width:88px;height:88px}.big{font-size:19px}}
</style></head><body><main>
<div class="top"><div><h1>AlphaESS</h1><div class="muted xs">Smart battery · Budget Thuis dynamic prices</div></div>
<div class="row" style="gap:6px"><span class="pill amber" id="modePill" style="display:none">Auto on</span><span class="pill" id="status">Connecting…</span></div></div>

<section class="card">
 <div class="now"><div class="ring"><svg viewBox="0 0 120 120"><circle cx="60" cy="60" r="52" fill="none" stroke="#1b2a45" stroke-width="11"/><circle id="arc" cx="60" cy="60" r="52" fill="none" stroke="#3ddc97" stroke-width="11" stroke-linecap="round" stroke-dasharray="0 327" transform="rotate(-90 60 60)"/></svg><b id="soc">–</b></div>
 <div><div class="muted xs" id="batState">Battery</div><div class="big" id="nowText">Loading…</div><div class="muted sm" id="nowSub"></div></div></div>
 <div class="tiles">
  <div class="tile"><i>☀️</i><b id="ppv">–</b><span>Solar W</span></div>
  <div class="tile"><i>🏠</i><b id="pload">–</b><span>Home W</span></div>
  <div class="tile"><i>🔋</i><b id="pbat">–</b><span id="pbatS">Battery W</span></div>
  <div class="tile"><i>⚡</i><b id="pgrid">–</b><span id="pgridS">Grid W</span></div>
 </div><div class="muted xs" id="message" style="margin-top:10px"></div>
</section>

<section class="card"><h3>Electricity price per hour</h3>
 <div class="chips" id="chips"></div>
 <canvas id="chart"></canvas><div id="tip" class="muted">Tap a bar to see its price.</div>
 <div class="legend"><span><i style="background:var(--cheap)"></i>Cheap</span><span><i style="background:var(--mid)"></i>Normal</span><span><i style="background:var(--exp)"></i>Expensive</span><span>▬ bottom strip: green = grid charge, orange = battery powers home</span></div>
</section>

<section class="card">
 <div class="row"><div><h2>Auto mode</h2><div class="muted sm">Charges when power is cheap, saves the battery for expensive hours.</div></div><label class="sw"><input type="checkbox" id="autoOn"><span></span></label></div>
 <div style="margin-top:16px"><h3>The plan</h3><div class="big" id="headline">Loading plan…</div></div>
 <div id="wins"></div>
 <div style="margin-top:16px"><h3>Why this plan</h3><ul class="why" id="why"></ul></div>
 <div style="margin-top:16px"><h3>AI explanation</h3><div class="ai" id="ai"><span class="muted sm">Waiting for a plan…</span></div></div>
 <div class="btns"><button class="sec" id="preview">Refresh plan</button><button class="go" id="applyNow">Apply plan now</button></div>
 <div class="note" id="autoMsg" style="display:none"></div>
 <details><summary>Settings</summary>
  <form id="setForm">
  <div class="grp">Your battery</div>
  <div class="fld"><div>Battery size<small>Usable kWh</small></div><input type="number" step="0.1" name="capacity_kwh"></div>
  <div class="fld"><div>Max grid charge power<small>kW the inverter can pull</small></div><input type="number" step="0.1" name="charge_kw"></div>
  <div class="fld"><div>Charge up to<small>Percent</small></div><input type="number" name="target_soc"></div>
  <div class="fld"><div>Round-trip efficiency<small>0.85 = 15% lost</small></div><input type="number" step="0.01" name="efficiency"></div>
  <div class="grp">Prices</div>
  <div class="fld"><div>Supplier markup<small>€/kWh incl. VAT</small></div><input type="number" step="0.0001" name="markup"></div>
  <div class="fld"><div>Minimum profit<small>€ per kWh after losses</small></div><input type="number" step="0.005" name="min_spread"></div>
  <div class="grp">Solar and home</div>
  <div class="fld"><div>Solar panel size<small>kWp</small></div><input type="number" step="0.1" name="pv_kwp"></div>
  <div class="fld"><div>Home use per day<small>kWh, rough</small></div><input type="number" step="0.5" name="daily_home_kwh"></div>
  <div class="fld"><div>Latitude</div><input type="number" step="0.01" name="lat"></div>
  <div class="fld"><div>Longitude</div><input type="number" step="0.01" name="lon"></div>
  <div class="grp">Behaviour</div>
  <div class="fld"><div>Expensive hours to cover<small>Hours per day</small></div><input type="number" step="0.25" name="discharge_hours"></div>
  <div class="fld"><div>Plan every day at</div><input type="time" name="plan_time"></div>
  <div class="fld"><div>Min hours between writes<small>AlphaESS limits writes</small></div><input type="number" name="min_write_hours"></div>
  <div class="fld"><div>Rest battery in cheap hours<small>Off = battery powers home all day</small></div><label class="sw"><input type="checkbox" name="peak_only_discharge"><span></span></label></div>
  </form><div class="btns"><button id="saveSet">Save settings</button></div>
 </details>
</section>

<details class="card"><summary>Manual controls</summary>
 <p class="muted sm">Direct schedule changes through the AlphaESS OpenAPI. Grid charging opens a one-hour window.</p>
 <div class="btns" id="manual"><button data-a="charge" data-l="Charge battery for 60 minutes">Charge 60 min</button><button class="sec" data-a="stop_charge" data-l="Stop grid charging">Stop grid charging</button><button class="sec" data-a="hold_discharge" data-l="Hold battery discharge">Hold discharge</button><button class="sec" data-a="resume_discharge" data-l="Resume battery discharge">Resume discharge</button></div>
 <div class="note" id="controlMessage">Ready.</div></details>
<div class="muted xs" style="margin-top:14px">Live data every 15 s · <a style="color:var(--mid)" href="/setup">Setup</a></div>
</main><script>
const key=new URLSearchParams(location.search).get('key')||'';
const $=id=>document.getElementById(id);
const TZ='Europe/Amsterdam';
const q=p=>p+(p.includes('?')?'&':'?')+'key='+encodeURIComponent(key);
let slots=[],plan=null,cfg=null,hours=[],aiFor='';
const num=(v,d=0)=>v==null?'–':Number(v).toFixed(d);
const ct=v=>(v*100).toFixed(1)+' ct';
async function api(p,o){const r=await fetch(q(p),o);const d=await r.json().catch(()=>({}));if(!r.ok)throw new Error(d.detail||'Request failed');return d}
const fmt=new Intl.DateTimeFormat('en-GB',{timeZone:TZ,year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false});
function lp(ms){const o={};fmt.formatToParts(new Date(ms)).forEach(p=>o[p.type]=p.value);return{date:o.year+'-'+o.month+'-'+o.day,h:+o.hour%24,mins:(+o.hour%24)*60+ +o.minute}}
const hm=t=>{const[a,b]=t.split(':');return +a*60+ +b};
const pad=n=>String(n).padStart(2,'0');
function dayName(date){const t=lp(Date.now()).date;if(date===t)return'Today';const tm=lp(Date.now()+864e5).date;return date===tm?'Tomorrow':date}
async function live(){try{const d=await api('/api/live');const s=+d.soc||0;
 $('soc').textContent=num(d.soc,0)+'%';$('arc').setAttribute('stroke-dasharray',(327*s/100)+' 327');$('arc').setAttribute('stroke',s<20?'#ff6b6b':s<50?'#ffb347':'#3ddc97');
 $('ppv').textContent=num(d.ppv);$('pload').textContent=num(d.pload);$('pbat').textContent=num(Math.abs(d.pbat||0));$('pgrid').textContent=num(Math.abs(d.pgrid||0));
 const pb=+d.pbat||0,pg=+d.pgrid||0;
 $('batState').textContent=pb<-5?'Battery charging':pb>5?'Battery discharging':'Battery idle';
 $('pbatS').textContent=pb<-5?'Charging W':pb>5?'Discharging W':'Battery W';$('pgridS').textContent=pg>5?'Import W':pg<-5?'Export W':'Grid W';
 $('status').textContent='Online';$('status').className='pill ok';$('message').textContent='Updated '+new Date().toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'});
 }catch(e){$('status').textContent='Offline';$('status').className='pill bad';$('message').textContent=e.message}}
function buildHours(){const m=new Map();slots.forEach(s=>{const t=Date.parse(s.start),l=lp(t),k=l.date+' '+l.h;if(!m.has(k))m.set(k,{t,date:l.date,h:l.h,sum:0,n:0});const o=m.get(k);o.sum+=s.price;o.n++});
 const now=Date.now();hours=[...m.values()].map(o=>({t:o.t,date:o.date,h:o.h,p:o.sum/o.n})).sort((a,b)=>a.t-b.t).filter(o=>o.t+36e5>now).slice(0,30)}
function role(o){const mid=o.t+18e5,l=lp(mid);const w=(ws)=>(ws||[]).some(x=>x.date===l.date&&l.mins>=hm(x.start)&&l.mins<hm(x.end));
 if(plan&&w(plan.charge))return'c';if(plan&&plan.discharge_control&&w(plan.discharge))return'd';return''}
let bars=[];
function draw(){const c=$('chart');if(!hours.length)return;const dpr=devicePixelRatio||1,W=c.clientWidth,H=c.clientHeight;c.width=W*dpr;c.height=H*dpr;const x=c.getContext('2d');x.scale(dpr,dpr);
 const ps=hours.map(o=>o.p),mx=Math.max(...ps),mn=Math.min(...ps),srt=[...ps].sort((a,b)=>a-b),q1=srt[Math.floor(srt.length*.25)],q3=srt[Math.floor(srt.length*.75)];
 const L=8,R=8,T=26,B=40,bw=(W-L-R)/hours.length,top=Math.max(mx,0.0001),base=Math.min(0,mn),span=(top-base)||1;
 const yv=v=>T+(H-T-B)*(1-(v-base)/span);bars=[];
 x.font='11px system-ui';x.textAlign='center';
 hours.forEach((o,i)=>{const bx=L+i*bw,y=yv(o.p),y0=yv(0),col=o.p<=q1?'#3ddc97':o.p>=q3?'#ffb347':'#5b9bff';
  x.fillStyle=col;x.globalAlpha=i===0?1:.88;const r=Math.min(4,bw/3);x.beginPath();x.roundRect(bx+1,Math.min(y,y0),Math.max(bw-2,2),Math.abs(y0-y)||1,r);x.fill();x.globalAlpha=1;
  const rl=role(o);x.fillStyle=rl==='c'?'#3ddc97':rl==='d'?'#ffb347':'#16233a';x.fillRect(bx+1,H-B+22,Math.max(bw-2,2),7);
  if(o.h%3===0){x.fillStyle='#93a3bd';x.fillText(pad(o.h),bx+bw/2,H-B+16)}
  if(o.h===0&&i>0){x.strokeStyle='#3a4d70';x.setLineDash([3,4]);x.beginPath();x.moveTo(bx,T-6);x.lineTo(bx,H-B+30);x.stroke();x.setLineDash([]);x.fillStyle='#93a3bd';x.textAlign='left';x.fillText('Tomorrow',bx+4,T-12);x.textAlign='center'}
  bars.push({x0:bx,x1:bx+bw,o})});
 const imx=ps.indexOf(mx),imn=ps.indexOf(mn);x.fillStyle='#fff';x.font='bold 11px system-ui';
 [[imx,mx],[imn,mn]].forEach(([i,v])=>{x.fillText((v*100).toFixed(0),L+i*bw+bw/2,yv(v)-5)});
 x.fillStyle='#fff';x.textAlign='left';x.fillText('Now',L+2,T-12)}
function chips(){if(!hours.length)return;const mn=hours.reduce((a,b)=>b.p<a.p?b:a),mx=hours.reduce((a,b)=>b.p>a.p?b:a),n=hours[0];
 const t=o=>pad(o.h)+':00'+(o.date!==hours[0].date?' (tmrw)':'');
 $('chips').innerHTML=`<div class="chip">Now<b>${ct(n.p)}</b></div><div class="chip" style="border-color:#1f6a4c">Cheapest · ${t(mn)}<b>${ct(mn.p)}</b></div><div class="chip" style="border-color:#76521a">Priciest · ${t(mx)}<b>${ct(mx.p)}</b></div>`}
$('chart').addEventListener('click',e=>{const r=e.target.getBoundingClientRect(),px=e.clientX-r.left;const b=bars.find(b=>px>=b.x0&&px<b.x1);if(!b)return;const o=b.o,rl=role(o);
 $('tip').textContent=`${dayName(o.date)} ${pad(o.h)}:00-${pad((o.h+1)%24)}:00 · ${ct(o.p)} per kWh`+(rl==='c'?' · battery charges from the grid':rl==='d'?' · battery powers your home':'')});
async function prices(){try{slots=(await api('/api/prices')).slots;buildHours();chips();draw();nowText()}catch(e){$('tip').textContent='Prices unavailable: '+e.message}}
function nowText(){const t=$('nowText'),s=$('nowSub');
 if(!cfg||!plan){t.textContent=cfg&&!cfg.enabled?'Manual mode':'Loading…';return}
 const now=Date.now(),mk=(w,type)=>({type,w,a:new Date(w.date+'T'+w.start+':00').getTime(),b:new Date(w.date+'T'+(w.end==='23:59'?'23:59:59':w.end+':00')).getTime()});
 const all=[...(plan.charge||[]).map(w=>mk(w,'c')),...(plan.discharge_control?(plan.discharge||[]).map(w=>mk(w,'d')):[])].sort((a,b)=>a.a-b.a);
 const cur=all.find(w=>now>=w.a&&now<w.b),nxt=all.find(w=>w.a>now);
 const on=cfg.enabled;
 if(cur){t.textContent=cur.type==='c'?'Charging from the grid until '+cur.w.end:'Battery powers your home until '+cur.w.end;s.textContent=on?'Part of today\'s auto plan':'This is only a preview. Auto mode is off.'}
 else if(nxt){t.textContent=(nxt.type==='c'?'Next: grid charge at ':'Next: battery powers home at ')+nxt.w.start;s.textContent=nxt.w.day+(on?'':' · preview, Auto mode is off')}
 else{t.textContent=plan.verdict==='skip'?'Nothing to schedule':'Battery runs as normal';s.textContent=plan.verdict==='skip'?'Price gap too small to be worth it.':''}}
function showPlan(){if(!plan)return;$('headline').textContent=plan.headline||'No plan yet.';
 const w=$('wins');w.innerHTML='';
 (plan.charge||[]).forEach(a=>w.insertAdjacentHTML('beforeend',`<div class="win c"><span class="ic">🔌</span><div><span class="muted xs">Charge from grid · ${a.day}</span><b>${a.start} – ${a.end}</b><span class="sm muted">${ct(a.avg)} per kWh</span></div></div>`));
 if(plan.discharge_control)(plan.discharge||[]).forEach(a=>w.insertAdjacentHTML('beforeend',`<div class="win d"><span class="ic">🏠</span><div><span class="muted xs">Battery powers home · ${a.day}</span><b>${a.start} – ${a.end}</b><span class="sm muted">${ct(a.avg)} per kWh</span></div></div>`));
 const ul=$('why');ul.innerHTML='';(plan.why||[]).forEach(t=>{const li=document.createElement('li');li.textContent=t;ul.appendChild(li)});
 if(plan.note)msg(plan.note);draw();nowText();explain()}
function renderAI(text){const box=$('ai');box.innerHTML='';const lines=text.split('\n').map(l=>l.trim()).filter(Boolean);let ul=null;
 lines.forEach(l=>{if(/^verdict:/i.test(l)){const d=document.createElement('div');d.className='v';d.textContent=l.replace(/^verdict:\s*/i,'');box.appendChild(d)}
  else if(/^watch:/i.test(l)){const d=document.createElement('div');d.className='w';d.textContent='⚠️ '+l.replace(/^watch:\s*/i,'');box.appendChild(d)}
  else{if(!ul){ul=document.createElement('ul');box.appendChild(ul)}const li=document.createElement('li');li.textContent=l.replace(/^[-•*]\s*/,'');ul.appendChild(li)}})}
async function explain(force){if(!plan||plan.verdict==='no_data')return;const k=plan.created+plan.headline;if(!force&&aiFor===k)return;aiFor=k;
 $('ai').innerHTML='<span class="spin"></span><span class="muted sm">AI is thinking…</span>';
 try{const d=await api('/api/auto/explain',{method:'POST'});renderAI(d.text)}
 catch(e){aiFor='';$('ai').innerHTML='';const s=document.createElement('div');s.className='muted sm';s.textContent='AI explanation unavailable: '+e.message;const b=document.createElement('button');b.className='sec';b.style.marginTop='10px';b.textContent='Try again';b.onclick=()=>explain(true);$('ai').append(s,b)}}
async function loadAuto(){try{const d=await api('/api/auto');cfg=d.config;plan=d.plan;$('autoOn').checked=cfg.enabled;$('modePill').style.display=cfg.enabled?'':'none';
 for(const el of $('setForm').elements){if(!el.name)continue;if(el.type==='checkbox')el.checked=!!cfg[el.name];else el.value=cfg[el.name]}
 if(d.error)msg(d.error,1);if(plan)showPlan();else await runPlan(false,true)}catch(e){msg(e.message,1)}}
function msg(t,warn){const m=$('autoMsg');m.style.display='';m.className='note'+(warn?' warn':'');m.textContent=t}
async function saveCfg(extra){const body={...extra};for(const el of $('setForm').elements){if(!el.name)continue;body[el.name]=el.type==='checkbox'?el.checked:el.value}
 await api('/api/auto',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})}
$('autoOn').onchange=async e=>{try{await saveCfg({enabled:e.target.checked});const d=await api('/api/auto');cfg=d.config;$('modePill').style.display=cfg.enabled?'':'none';nowText();
 msg(e.target.checked?'Auto mode is on. A plan is written every day after tomorrow\'s prices come out.':'Auto mode is off. The schedule already on the inverter stays as it is.')}catch(x){msg(x.message,1);e.target.checked=!e.target.checked}};
$('saveSet').onclick=async()=>{try{await saveCfg({});await runPlan(false,true);msg('Settings saved and plan refreshed.')}catch(x){msg(x.message,1)}};
async function runPlan(apply,quiet){const bs=[$('preview'),$('applyNow')];bs.forEach(b=>b.disabled=true);
 try{if(apply&&!confirm((plan&&plan.headline||'Write this schedule')+'\n\nWrite it to the battery now?'))return;
  if(!quiet)$('headline').textContent='Calculating…';
  plan=await api('/api/auto/plan',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({apply})});aiFor='';showPlan();if(!quiet)msg(apply?(plan.note||'Applied.'):'Plan refreshed. Nothing written to the battery.')}
 catch(x){msg(x.message,1)}finally{bs.forEach(b=>b.disabled=false)}}
$('preview').onclick=()=>runPlan(false);$('applyNow').onclick=()=>runPlan(true);
document.querySelectorAll('#manual button').forEach(b=>b.onclick=async()=>{const o=$('controlMessage'),bs=document.querySelectorAll('#manual button');
 if(!confirm(b.dataset.l+'? This changes the battery schedule.'))return;bs.forEach(x=>x.disabled=true);o.className='note';o.textContent='Sending…';
 try{const d=await api('/api/control',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:b.dataset.a})});
  o.textContent='Done: '+(d.message||'accepted')+(d.window?' Window '+d.window.start+'–'+d.window.end+'.':'')}catch(e){o.className='note warn';o.textContent='Error: '+e.message}finally{bs.forEach(x=>x.disabled=false);live()}});
addEventListener('resize',draw);
live();prices();loadAuto();setInterval(live,15000);setInterval(prices,600000);setInterval(()=>{buildHours();chips();draw();nowText()},60000);
</script></body></html>"""
