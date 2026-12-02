"""The single-page web lab served at ``/``. Plain HTML + SVG + vanilla JS, no build step, no CDN."""

HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>nanorelease lab</title>
<style>
:root{--bg:#f5f5f7;--card:#fff;--ink:#1d1d1f;--mute:#6e6e73;--line:#d2d2d7;--accent:#0071e3;--ok:#1a7f37}
@media (prefers-color-scheme:dark){:root{--bg:#000;--card:#1c1c1e;--ink:#f5f5f7;--mute:#98989d;--line:#38383a;--accent:#2997ff;--ok:#3fb950}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 -apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI",Roboto,sans-serif}
main{max-width:1000px;margin:0 auto;padding:32px 20px 64px}
h1{font-size:34px;letter-spacing:-.02em;margin:0}
.sub{color:var(--mute);margin:4px 0 22px}
.tabs{display:flex;gap:6px;margin-bottom:16px;flex-wrap:wrap}
.tabs button{border:1px solid var(--line);background:var(--card);color:var(--ink);padding:8px 16px;border-radius:980px;cursor:pointer;font:inherit}
.tabs button.on{background:var(--accent);color:#fff;border-color:var(--accent)}
.card{background:var(--card);border-radius:18px;padding:22px;margin-bottom:16px;box-shadow:0 1px 3px rgba(0,0,0,.06)}
textarea{width:100%;height:150px;font:12px ui-monospace,Menlo,monospace;background:var(--bg);color:var(--ink);border:1px solid var(--line);border-radius:10px;padding:10px}
select,button.act{font:inherit;padding:8px 14px;border-radius:10px;border:1px solid var(--line);background:var(--card);color:var(--ink)}
button.act{background:var(--accent);color:#fff;border:0;cursor:pointer}
button.mini{font:inherit;font-size:12px;border:1px solid var(--line);background:var(--bg);color:var(--ink);border-radius:8px;padding:4px 10px;cursor:pointer}
.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:10px}
svg{width:100%;height:auto;display:block}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line)}
th{color:var(--mute);font-weight:500}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px}
label{display:block;font-size:13px;color:var(--mute)}
input[type=range]{width:100%}
.big{font-size:17px;font-weight:600}
.mute{color:var(--mute)}
.ok{color:var(--ok);font-weight:600}
code{background:var(--bg);padding:2px 6px;border-radius:6px;font-size:12px}
.hidden{display:none}
</style></head>
<body><main>
<h1>nanorelease lab</h1>
<p class="sub">Drug-release kinetics, pH-triggered release design and cell-culture dose-response, with a reproducibility receipt on every result. Demo data is synthetic.</p>
<div class="tabs">
 <button class="on" data-tab="rel">Release kinetics</button>
 <button data-tab="sim">pH-trigger designer</button>
 <button data-tab="cmp">Free drug vs nanoparticle</button>
</div>

<section id="rel">
 <div class="card">
  <div class="row">
   <select id="rel-demo"><option value="release_ph55">Demo: pH 5.5 release</option><option value="release_ph74">Demo: pH 7.4 release</option></select>
   <button class="act" id="rel-run">Fit six models</button>
  </div>
  <textarea id="rel-csv" spellcheck="false" placeholder="time_h,rep1,rep2,rep3"></textarea>
 </div>
 <div class="card" id="rel-out" hidden>
  <svg id="rel-chart" viewBox="0 0 640 360"></svg>
  <p class="big" id="rel-sum"></p><p class="mute" id="rel-mech"></p>
  <div style="overflow-x:auto"><table id="rel-table"></table></div>
  <p class="mute">Receipt <code id="rel-rid"></code> <button class="mini" id="rel-verify">Verify reproducibility</button> <span id="rel-ver"></span></p>
 </div>
</section>

<section id="sim" class="hidden">
 <div class="card">
  <svg id="sim-chart" viewBox="0 0 640 360"></svg>
  <p class="big" id="sim-sum"></p>
  <div class="grid">
   <div><label>pH of half-activation: <b id="v-ph50"></b></label><input type="range" id="s-ph50" min="5" max="7.5" step="0.05" value="6.2"></div>
   <div><label>Switch sharpness: <b id="v-st"></b></label><input type="range" id="s-st" min="0.5" max="4" step="0.1" value="2"></div>
   <div><label>Max release rate (1/h): <b id="v-km"></b></label><input type="range" id="s-km" min="0.05" max="1.2" step="0.01" value="0.3"></div>
   <div><label>Burst release (%): <b id="v-b"></b></label><input type="range" id="s-b" min="0" max="30" step="1" value="5"></div>
  </div>
 </div>
 <div class="card">
  <div class="row"><span class="big">Design finder</span><span class="mute">Release at pH 5.5 of at least</span>
   <input id="d-rel" type="number" value="60" style="width:70px"><span class="mute">% while leaking at most</span>
   <input id="d-leak" type="number" value="10" style="width:70px"><span class="mute">% at pH 7.4 after 24 h</span>
   <button class="act" id="d-run">Search</button></div>
  <p class="mute" id="d-sum"></p><div id="d-list" class="row"></div>
 </div>
</section>

<section id="cmp" class="hidden">
 <div class="card">
  <div class="row"><button class="act" id="c-run">Run demo experiment (4 cell-culture arms)</button><span class="mute" id="c-wait"></span></div>
  <svg id="c-chart" viewBox="0 0 640 360" class="hidden"></svg>
  <div id="c-out"></div>
 </div>
</section>
</main>
<script>
const $=s=>document.querySelector(s);
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
async function api(path,body){
  const r=await fetch(path,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{});
  const j=await r.json(); if(!r.ok) throw new Error(j.error||'request failed'); return j;
}
const analyze=(kind,inputs)=>api('/v1/analyze',{kind,inputs});
const debounce=(f,ms)=>{let t;return(...a)=>{clearTimeout(t);t=setTimeout(()=>f(...a),ms)}};
const COLORS=['#0071e3','#e8590c','#2f9e44','#9c36b5','#c2255c','#868e96'];
const ink=()=>getComputedStyle(document.body).color, mute='#8e8e93';

function chart(svg,series,o){
  const W=640,H=360,m={l:54,r:14,t:14,b:46};
  const pts=series.flatMap(s=>s.points);
  const xmin=Math.min(...pts.map(p=>p[0])),xmax=Math.max(...pts.map(p=>p[0]));
  const ymin=o.ymin??0,ymax=o.ymax??Math.max(...pts.map(p=>p[1]+(p[2]||0)))*1.05;
  const fx=o.logx?Math.log10:(v=>v);
  const X=v=>m.l+(fx(v)-fx(xmin))/(fx(xmax)-fx(xmin))*(W-m.l-m.r);
  const Y=v=>H-m.b-(v-ymin)/(ymax-ymin)*(H-m.t-m.b);
  let g='';
  for(let i=0;i<=5;i++){const v=ymin+(ymax-ymin)*i/5;
    g+=`<line x1="${m.l}" x2="${W-m.r}" y1="${Y(v)}" y2="${Y(v)}" stroke="${mute}" stroke-opacity=".25"/><text x="${m.l-8}" y="${Y(v)+4}" text-anchor="end" font-size="11" fill="${mute}">${+v.toPrecision(3)}</text>`;}
  if(o.logx){for(let d=Math.ceil(fx(xmin));d<=Math.floor(fx(xmax));d++){const v=10**d;
    g+=`<line x1="${X(v)}" x2="${X(v)}" y1="${m.t}" y2="${H-m.b}" stroke="${mute}" stroke-opacity=".25"/><text x="${X(v)}" y="${H-m.b+16}" text-anchor="middle" font-size="11" fill="${mute}">${v}</text>`;}}
  else{for(let i=0;i<=6;i++){const v=xmin+(xmax-xmin)*i/6;
    g+=`<text x="${X(v)}" y="${H-m.b+16}" text-anchor="middle" font-size="11" fill="${mute}">${+v.toPrecision(3)}</text>`;}}
  g+=`<text x="${(W+m.l)/2}" y="${H-6}" text-anchor="middle" font-size="12" fill="${mute}">${esc(o.xlabel)}</text>`;
  g+=`<text transform="translate(13 ${H/2}) rotate(-90)" text-anchor="middle" font-size="12" fill="${mute}">${esc(o.ylabel)}</text>`;
  series.forEach((s,i)=>{
    if(s.dots){s.points.forEach(p=>{
      if(p[2]>0)g+=`<line x1="${X(p[0])}" x2="${X(p[0])}" y1="${Y(p[1]-p[2])}" y2="${Y(p[1]+p[2])}" stroke="${s.color}" stroke-width="1.2"/>`;
      g+=`<circle cx="${X(p[0])}" cy="${Y(p[1])}" r="3.6" fill="${s.color}"/>`;});}
    else g+=`<polyline fill="none" stroke="${s.color}" stroke-width="${s.width||2}" stroke-opacity="${s.opacity||1}" points="${s.points.map(p=>X(p[0])+','+Y(p[1])).join(' ')}"/>`;
  });
  series.filter(s=>s.name).forEach((s,i)=>{const y=m.t+8+i*15;
    g+=`<rect x="${W-m.r-170}" y="${y-8}" width="10" height="10" rx="2" fill="${s.color}" opacity="${s.opacity||1}"/><text x="${W-m.r-155}" y="${y+1}" font-size="11" fill="${mute}">${esc(s.name)}</text>`;});
  svg.innerHTML=g;
}

document.querySelectorAll('.tabs button').forEach(b=>b.onclick=()=>{
  document.querySelectorAll('.tabs button').forEach(x=>x.classList.toggle('on',x===b));
  ['rel','sim','cmp'].forEach(id=>$('#'+id).classList.toggle('hidden',id!==b.dataset.tab));
});

/* ---------- release kinetics ---------- */
let lastRel=null;
async function loadRelDemo(){$('#rel-csv').value=(await api('/v1/demo/'+$('#rel-demo').value)).csv;}
$('#rel-demo').onchange=loadRelDemo;
$('#rel-run').onclick=async()=>{
  try{
    const inputs={csv:$('#rel-csv').value};
    const out=await analyze('release_fit',inputs); lastRel={inputs,out}; const r=out.result;
    const series=[{name:'observed (mean ± SD)',dots:true,color:ink(),points:r.observed}];
    r.models.forEach((m,i)=>series.push({name:m.label+(i===0?' (best)':''),color:COLORS[i%6],width:i===0?3:1.3,opacity:i===0?1:.5,points:m.curve}));
    chart($('#rel-chart'),series,{xlabel:'time (h)',ylabel:'cumulative release (%)',ymin:0,ymax:105});
    $('#rel-sum').textContent=r.interpretation.summary;
    const mc=r.interpretation.mechanism;
    $('#rel-mech').textContent=`Korsmeyer-Peppas n = ${mc.korsmeyer_peppas_n}: ${mc.regime}. ${mc.caveat}`;
    $('#rel-table').innerHTML='<tr><th>#</th><th>Model</th><th>R²</th><th>AICc</th><th>Weight</th><th>Parameters</th></tr>'+
      r.models.map(m=>`<tr><td>${m.rank}</td><td>${esc(m.label)}</td><td>${m.r2}</td><td>${m.aicc??'n/a'}</td><td>${m.weight===null?'n/a':(m.weight*100).toFixed(1)+'%'}</td><td>${Object.entries(m.params).map(([k,v])=>k+'='+v).join(', ')}</td></tr>`).join('');
    $('#rel-rid').textContent=out.receipt.id; $('#rel-ver').textContent=''; $('#rel-out').hidden=false;
  }catch(e){alert(e.message)}
};
$('#rel-verify').onclick=async()=>{
  const v=await api('/v1/verify',{receipt:lastRel.out.receipt,kind:'release_fit',inputs:lastRel.inputs});
  $('#rel-ver').innerHTML=v.valid?'<span class="ok">✓ re-ran from scratch, identical result</span>':'✗ mismatch';
};

/* ---------- pH designer ---------- */
const S={ph50:'#s-ph50',st:'#s-st',km:'#s-km',b:'#s-b'};
const simRun=debounce(async()=>{
  try{
    $('#v-ph50').textContent=$(S.ph50).value;$('#v-st').textContent=$(S.st).value;$('#v-km').textContent=$(S.km).value;$('#v-b').textContent=$(S.b).value;
    const out=await analyze('simulate_release',{ph_values:[7.4,6.5,5.5],ph50:+$(S.ph50).value,steepness:+$(S.st).value,k_max:+$(S.km).value,burst_pct:+$(S.b).value,hours:48});
    chart($('#sim-chart'),out.result.curves.map((c,i)=>({name:'pH '+c.ph,color:COLORS[i],width:2.5,points:c.release_curve})),{xlabel:'time (h)',ylabel:'cumulative release (%)',ymin:0,ymax:100});
    $('#sim-sum').textContent=out.result.summary;
  }catch(e){$('#sim-sum').textContent=e.message}
},120);
Object.values(S).forEach(s=>$(s).oninput=simRun);
$('#d-run').onclick=async()=>{
  const out=await analyze('design_space',{min_release_pct:+$('#d-rel').value,max_leak_pct:+$('#d-leak').value});
  const r=out.result; $('#d-sum').textContent=r.summary; $('#d-list').innerHTML='';
  r.top_designs.forEach(d=>{const b=document.createElement('button');b.className='mini';
    b.textContent=`pH50 ${d.ph50} · sharp ${d.steepness} · kmax ${d.k_max_per_h} → ${d.selectivity.toFixed(1)}×`;
    b.onclick=()=>{$(S.ph50).value=d.ph50;$(S.st).value=d.steepness;$(S.km).value=d.k_max_per_h;simRun();};
    $('#d-list').appendChild(b);});
};

/* ---------- free vs nano ---------- */
$('#c-run').onclick=async()=>{
  try{
    $('#c-wait').textContent='fitting four dose-response curves…';
    const names=['free_target','nano_target','free_normal','nano_normal'], arms={};
    for(const n of names) arms[n]={csv:(await api('/v1/demo/dose_'+n)).csv};
    const out=await analyze('formulation_compare',{arms,n_boot:60}); const r=out.result;
    const label={free_target:'free drug · target cells',nano_target:'nanoparticle · target cells',free_normal:'free drug · normal cells',nano_normal:'nanoparticle · normal cells'};
    const col={free_target:COLORS[1],nano_target:COLORS[0],free_normal:'#c9a227',nano_normal:COLORS[2]};
    const series=[];
    names.forEach(n=>{series.push({name:label[n],color:col[n],width:2.5,points:r.arms[n].curve});series.push({name:'',dots:true,color:col[n],points:r.arms[n].points});});
    chart($('#c-chart'),series,{xlabel:'concentration (µM, log scale)',ylabel:'viability (%)',logx:true,ymin:0,ymax:110});
    $('#c-chart').classList.remove('hidden');
    $('#c-out').innerHTML='<table><tr><th>Arm</th><th>IC50 (µM)</th><th>95% CI (bootstrap)</th><th>Hill</th><th>R²</th></tr>'+
      names.map(n=>`<tr><td>${label[n]}</td><td>${r.arms[n].ic50}</td><td>${(r.arms[n].ic50_ci95_bootstrap||[]).join(' – ')}</td><td>${r.arms[n].hill}</td><td>${r.arms[n].r2}</td></tr>`).join('')+
      '</table><p>'+r.comparison.notes.map(esc).join('<br>')+'</p><p class="mute">Receipt <code>'+out.receipt.id+'</code></p>';
    $('#c-wait').textContent='';
  }catch(e){$('#c-wait').textContent=e.message}
};

loadRelDemo(); simRun();
</script></body></html>
"""
