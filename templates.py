DASHBOARD = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AlphaESS Bridge</title>
<style>
:root{color-scheme:dark;--bg:#090d16;--card:#121a2a;--muted:#91a0b8;--line:#243149;--blue:#62a8ff;--green:#57d6a0;--red:#ff8b8b}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at top,#172640 0,#090d16 55%);color:#f4f7fc;font:15px system-ui,sans-serif}
main{max-width:980px;margin:auto;padding:28px 18px 60px}.top{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
h1{font-size:25px;margin:0}.sub,.muted{color:var(--muted)}.pill{border:1px solid var(--line);border-radius:99px;padding:7px 11px;color:var(--green)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:22px 0}
.card{background:linear-gradient(145deg,#172238,#101827);border:1px solid var(--line);border-radius:18px;padding:17px;box-shadow:0 12px 30px #0003}
.metric{font-size:28px;font-weight:700;margin:8px 0}.label{color:var(--muted);font-size:13px}
.notice{padding:13px 15px;border-radius:12px;background:#17283b;border:1px solid #2a4967;margin:14px 0}
button{border:0;border-radius:11px;padding:12px 15px;background:#2869b7;color:white;font-weight:650;cursor:pointer}
button.secondary{background:#34445e}button:disabled{opacity:.45;cursor:not-allowed}
.controls{display:flex;gap:10px;flex-wrap:wrap;margin-top:14px}.section{margin-top:22px}.section h2{font-size:17px}
#controlMessage{white-space:pre-wrap}.warning{color:#ffd18b}
@media(max-width:520px){main{padding:20px 13px}.metric{font-size:24px}.controls button{flex:1 1 45%}}
</style></head><body><main>
<div class="top"><div><h1>AlphaESS</h1><div class="sub">Google Home Bridge · Live monitor</div></div><span class="pill" id="status">Connecting…</span></div>
<div class="grid">
<div class="card"><div class="label">Battery</div><div class="metric" id="soc">—</div><div class="label">State of charge</div></div>
<div class="card"><div class="label">Battery power</div><div class="metric" id="pbat">—</div><div class="label">Watts</div></div>
<div class="card"><div class="label">Solar PV</div><div class="metric" id="ppv">—</div><div class="label">Watts</div></div>
<div class="card"><div class="label">Grid</div><div class="metric" id="pgrid">—</div><div class="label">Watts</div></div>
<div class="card"><div class="label">Home load</div><div class="metric" id="pload">—</div><div class="label">Watts</div></div>
</div>
<div class="notice" id="message">Loading telemetry…</div>
<div class="section card"><h2>Battery controls</h2>
<p class="muted">These controls use the documented AlphaESS OpenAPI schedule endpoints. Grid charging creates a one-hour permission window; it does not guarantee the inverter will immediately draw power from the grid. AlphaESS may enforce a write limit.</p>
<div class="controls">
<button id="charge">Charge battery for 60 min</button>
<button class="secondary" id="stop">Stop grid charging</button>
<button class="secondary" id="hold">Hold battery discharge</button>
<button class="secondary" id="resume">Resume battery discharge</button>
</div>
<div class="notice" id="controlMessage" role="status">Controls ready.</div>
</div>
<div class="section muted">Refreshes every 15 seconds · <a style="color:var(--blue)" href="/setup">Setup</a></div>
</main><script>
const key = new URLSearchParams(location.search).get('key') || '';
const fields=['soc','pbat','ppv','pgrid','pload'];
const fmt=(v,suffix='')=>v===null||v===undefined?'—':`${v}${suffix}`;
async function refresh(){try{
 const r=await fetch('/api/live?key='+encodeURIComponent(key)); const d=await r.json();
 if(!r.ok) throw new Error(d.detail||'Request failed');
 document.getElementById('soc').textContent=fmt(d.soc,'%');
 for(const k of fields.slice(1)) document.getElementById(k).textContent=fmt(d[k]);
 document.getElementById('status').textContent='Connected';
 document.getElementById('message').textContent='Last updated: '+new Date().toLocaleTimeString();
 }catch(e){document.getElementById('status').textContent='Offline';document.getElementById('message').textContent=e.message;}}
async function control(action, label){
 const output=document.getElementById('controlMessage');
 const buttons=[...document.querySelectorAll('.controls button')];
 if(!confirm(label+'? This changes the battery schedule using AlphaESS OpenAPI.')) return;
 buttons.forEach(b=>b.disabled=true); output.textContent='Sending request to AlphaESS…';
 try{
  const r=await fetch('/api/control?key='+encodeURIComponent(key),{
   method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action})
  });
  const data=await r.json();
  if(!r.ok) throw new Error(data.detail||'AlphaESS request failed.');
  let extra=data.window?(' Window: '+data.window.start+'–'+data.window.end+' '+data.window.timezone+'.'):'';
  output.textContent='Success: '+(data.message||'AlphaESS accepted the setting.')+extra;
  output.className='notice';
 }catch(e){output.textContent='Error: '+e.message;output.className='notice warning';}
 finally{buttons.forEach(b=>b.disabled=false);refresh();}
}
document.getElementById('charge').addEventListener('click',()=>control('charge','Charge battery for 60 minutes'));
document.getElementById('stop').addEventListener('click',()=>control('stop_charge','Stop grid charging'));
document.getElementById('hold').addEventListener('click',()=>control('hold_discharge','Hold battery discharge'));
document.getElementById('resume').addEventListener('click',()=>control('resume_discharge','Resume battery discharge'));
refresh();setInterval(refresh,15000);
</script></body></html>"""

SETUP = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AlphaESS Setup</title><style>
body{margin:0;background:#090d16;color:#f4f7fc;font:15px system-ui;padding:24px}
main{max-width:560px;margin:30px auto;background:#121a2a;border:1px solid #28364d;border-radius:18px;padding:24px}
h1{margin-top:0}label{display:block;margin:14px 0 6px;color:#aab8cd}
input{width:100%;padding:12px;border-radius:9px;border:1px solid #34445e;background:#0a1220;color:white}
button{margin-top:20px;padding:12px 18px;border:0;border-radius:9px;background:#347ed1;color:white;font-weight:700}
small{color:#9baac0}a{color:#7bb7ff}
</style></head><body><main><h1>AlphaESS setup</h1>
<p>Enter your official OpenAPI credentials. Values are encrypted at rest in <code>config.enc</code>.</p>
<form method="post" action="/setup">
<label>OpenAPI App ID</label><input name="ALPHAESS_APP_ID" autocomplete="off">
<label>OpenAPI App Secret</label><input name="ALPHAESS_APP_SECRET" type="password" autocomplete="new-password">
<label>System / inverter serial number</label><input name="ALPHAESS_SYS_SN" autocomplete="off">
<label>Timezone</label><input name="TIMEZONE" value="Europe/Amsterdam">
<button type="submit">Encrypt and save</button>
</form><p><small>Never enter your AlphaESS mobile-app password here. Controls use only the documented AlphaESS OpenAPI.</small></p>
<p><a href="/dashboard">Dashboard</a></p></main></body></html>"""
