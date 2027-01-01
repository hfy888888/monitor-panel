#!/usr/bin/env python3
import os,json,time,base64,datetime,urllib.parse,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
TOKEN=os.environ.get("TOKEN",""); PASS=os.environ.get("PASS","")
EXPIRY={}  # 例: {"机器名":"2027-12-31"}
QUOTA_GB={}  # 例: {"机器名":2000}
RESET_DAY={}  # 例: {"机器名":1}
def period_key(name,today=None):
    today=today or datetime.date.today(); rd=RESET_DAY.get(name,1)
    y,m=today.year,today.month
    if today.day<rd:
        m-=1
        if m==0: y-=1; m=12
    return f"{y:04d}-{m:02d}-{rd:02d}"
FLAG={}
DATA={}; HIST={}; BASE={}; BASE_MONTH={}; DELETED=set(); LOCK=threading.Lock()
try: DATA=json.load(open("/opt/monitor/data.json"))
except Exception: pass
try: BASE=json.load(open("/opt/monitor/base.json"))
except Exception: pass
try: BASE_MONTH=json.load(open("/opt/monitor/base_month.json"))
except Exception: pass
try: HIST=json.load(open("/opt/monitor/hist.json"))
except Exception: pass
try: DELETED=set(json.load(open("/opt/monitor/deleted.json")))
except Exception: pass
_now=time.time()
for _n,_h in list(HIST.items()):
    _m=[]
    for _i,_e in enumerate(_h):
        if isinstance(_e,dict) and "ping" in _e: _m.append(_e)
        else: _m.append({"ts":_now-(len(_h)-_i)*60,"ping":_e})
    HIST[_n]=[e for e in _m if e["ts"]>_now-86400]
def save_all():
    json.dump(DATA,open("/opt/monitor/data.json","w"))
    json.dump(HIST,open("/opt/monitor/hist.json","w"))
    json.dump(BASE,open("/opt/monitor/base.json","w"))
    json.dump(BASE_MONTH,open("/opt/monitor/base_month.json","w"))
    json.dump(sorted(DELETED),open("/opt/monitor/deleted.json","w"))
FAVICON="<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'><defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='1'><stop offset='0' stop-color='#f472b6'/><stop offset='1' stop-color='#a855f7'/></linearGradient></defs><rect width='64' height='64' rx='14' fill='url(#g)'/><rect x='13' y='15' width='38' height='14' rx='4' fill='#fff'/><rect x='13' y='35' width='38' height='14' rx='4' fill='#fff' opacity='.85'/><circle cx='21' cy='22' r='3' fill='#ec4899'/><circle cx='21' cy='42' r='3' fill='#a855f7'/><rect x='28' y='20' width='15' height='4' rx='2' fill='#f9a8d4'/><rect x='28' y='40' width='15' height='4' rx='2' fill='#d8b4fe'/></svg>"
HTML=r"""<!doctype html><html lang=zh><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>服务器监控</title><link rel=icon type="image/svg+xml" href="/favicon.svg"><style>
*{box-sizing:border-box}body{font-family:system-ui,-apple-system;background:linear-gradient(rgba(2,6,23,.72),rgba(2,6,23,.62)),url(/bg.jpg) center/cover fixed no-repeat #020617;color:#f8fafc;margin:14px;min-height:100vh}
h1{font-size:19px;color:#f8fafc;text-shadow:0 1px 3px rgba(0,0,0,.6);background:rgba(15,23,42,.45);backdrop-filter:blur(10px) saturate(1.2);-webkit-backdrop-filter:blur(10px) saturate(1.2);border:1px solid rgba(255,255,255,.14);border-radius:16px;padding:10px 16px;display:inline-block}.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(360px,1fr));gap:16px}
@media(max-width:480px){.grid{grid-template-columns:1fr}body{margin:8px}}
.card{background:linear-gradient(150deg,rgba(15,23,42,.55),rgba(15,23,42,.38));backdrop-filter:blur(14px) saturate(1.3);-webkit-backdrop-filter:blur(14px) saturate(1.3);border:1px solid rgba(255,255,255,.14);text-shadow:0 1px 3px rgba(0,0,0,.5);border-radius:22px;padding:18px;box-shadow:0 8px 28px rgba(0,0,0,.45);cursor:pointer}
.top{display:flex;justify-content:space-between;align-items:center}
.name{font-size:20px;font-weight:800;color:#f8fafc}.dot{width:11px;height:11px;border-radius:50%;display:inline-block;margin-right:6px}
.on{background:#22c55e;box-shadow:0 0 0 4px rgba(34,197,94,.25)}.off{background:#ef4444;box-shadow:0 0 0 4px rgba(239,68,68,.25)}
.badge{color:#f9a8d4;border:1.5px solid rgba(249,168,212,.55);border-radius:999px;padding:3px 12px;font-weight:700;font-size:13px;background:rgba(15,23,42,.45)}
.sub{color:#94a3b8;font-size:13px;margin:6px 0 12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.four{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}.four .cell{padding:10px}.four .cell .lab{font-size:13px}.four .cell b{font-size:16px}.traffic{margin:14px 2px 0}.traffic .tlab{color:#cbd5e1;font-size:14px;font-weight:700}.traffic .tval{color:#e2e8f0;font-size:15px;margin-top:5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.traffic .bar{height:8px;border-radius:5px;background:rgba(255,255,255,.14);overflow:hidden;margin-top:8px}.traffic .bar i{display:block;height:100%;border-radius:5px;background:linear-gradient(90deg,#4ade80,#22c55e)}.traffic.warm .bar i{background:linear-gradient(90deg,#fcd34d,#f59e0b)}.traffic.hot .bar i{background:linear-gradient(90deg,#fca5a5,#dc2626)}
.cell{background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.10);border-radius:16px;padding:12px}
.cell .lab{color:#94a3b8;font-size:14px}.cell b{float:right;font-size:19px;color:#f8fafc}
.seg{display:flex;gap:3px;margin-top:10px;clear:both}.seg i{flex:1;height:9px;border-radius:3px;background:rgba(255,255,255,.14)}
.seg i.f1{background:#22c55e}.seg i.f2{background:#3b82f6}.seg i.f3{background:#8b5cf6}.seg i.f4{background:#ec4899}
.cell small{color:#94a3b8;display:block;margin-top:7px;font-size:12px}
.rate{display:flex;gap:18px;align-items:center;margin:14px 2px;font-weight:700;font-size:16px}
.down{color:#4ade80}.up{color:#c084fc}.rate small{color:#94a3b8;font-weight:400}
.nethead{color:#cbd5e1;font-size:13px;font-weight:700;margin:0 2px 8px}.three{background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.10);border-radius:18px;padding:12px 10px;display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.net{text-align:center}.net .ms{font-size:21px;font-weight:800;color:#f8fafc;line-height:1.1}.net .ms small{font-size:11px;color:#94a3b8}
.pill{display:inline-block;color:#fff;border-radius:999px;padding:1px 8px;font-weight:700;font-size:11px;margin:5px 2px}
.p1{background:#22c55e}.p2{background:#2563eb}.p3{background:#ef4444}
.loss{color:#94a3b8;font-size:11px}.tt{color:#94a3b8;font-size:12px;margin-top:3px}
.dots{display:flex;gap:2.5px;justify-content:center;margin:9px 0 2px;flex-wrap:wrap}
.dots i{width:6px;height:6px;border-radius:50%;background:#22c55e}.dots i.bad{background:#ef4444}.dots i.mid{background:#f59e0b}
svg{width:100%;height:30px}
.foot{display:flex;justify-content:space-between;color:#cbd5e1;font-weight:600;margin-top:13px;font-size:14px}
.overview{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin:14px 0}
.stat{background:linear-gradient(150deg,rgba(15,23,42,.55),rgba(15,23,42,.38));backdrop-filter:blur(14px) saturate(1.3);-webkit-backdrop-filter:blur(14px) saturate(1.3);border:1px solid rgba(255,255,255,.14);border-radius:18px;padding:14px 18px;text-align:center;text-shadow:0 1px 3px rgba(0,0,0,.5)}
.stat .lab{color:#94a3b8;font-size:14px;margin-bottom:6px}.stat .val{font-size:21px;font-weight:800;color:#f8fafc}
.stat .val .g{color:#4ade80}.stat .val .r{color:#f87171}.stat .val .b{color:#60a5fa}
@media(max-width:700px){.overview{grid-template-columns:1fr}}
.badges{display:flex;gap:7px;align-items:center}
.note{color:#94a3b8;font-size:12px;margin:0 2px 12px;text-shadow:0 1px 2px rgba(0,0,0,.6)}
.onb{color:#4ade80;border-color:rgba(74,222,128,.55)}.offb{color:#f87171;border-color:rgba(248,113,113,.55)}
.dots i.empty{background:rgba(255,255,255,.18)}.dots i.blue{background:#3b82f6}
.del{color:#f87171;border:1.5px solid rgba(248,113,113,.55);border-radius:999px;padding:3px 10px;font-weight:700;font-size:13px;background:rgba(15,23,42,.45);cursor:pointer}
.del:hover{background:rgba(127,29,29,.55)}
.install{margin:12px 0 0;background:rgba(15,23,42,.55);backdrop-filter:blur(10px);border:1px solid rgba(255,255,255,.14);border-radius:14px;padding:9px 14px;font-size:13px;color:#cbd5e1;text-shadow:0 1px 2px rgba(0,0,0,.5);word-break:break-all}
.install code{color:#f9a8d4;font-size:12px}
.addbtn{margin-left:10px;vertical-align:middle;border:1.5px solid rgba(249,168,212,.55);color:#f9a8d4;background:rgba(15,23,42,.55);border-radius:999px;padding:7px 16px;font-weight:800;font-size:14px;cursor:pointer;backdrop-filter:blur(3px)}
.addbtn:hover{background:rgba(131,24,67,.55)}
.install button{margin-left:8px;border:1px solid rgba(249,168,212,.55);color:#f9a8d4;background:rgba(15,23,42,.55);border-radius:999px;padding:2px 12px;font-weight:700;cursor:pointer}
.panel{background:linear-gradient(150deg,rgba(15,23,42,.55),rgba(15,23,42,.38));backdrop-filter:blur(14px) saturate(1.3);-webkit-backdrop-filter:blur(14px) saturate(1.3);border:1px solid rgba(255,255,255,.14);border-radius:18px;padding:14px 18px;margin:14px 0;text-shadow:0 1px 3px rgba(0,0,0,.5)}
.panel h2{font-size:16px;color:#f8fafc;margin:0 0 10px}
.rank{display:grid;grid-template-columns:110px 1fr 190px;gap:10px;align-items:center;padding:4px 0;font-size:14px}
.rank .bar{height:12px;border-radius:6px;background:rgba(255,255,255,.14);overflow:hidden}
.rank .bar i{display:block;height:100%;border-radius:6px;background:linear-gradient(90deg,#f9a8d4,#ec4899)}
.rank.hot .bar i{background:linear-gradient(90deg,#fca5a5,#dc2626)}
.rank.warm .bar i{background:linear-gradient(90deg,#fcd34d,#f59e0b)}
.rank .num{text-align:right;color:#cbd5e1;font-weight:600}
.rank.hot .num{color:#f87171;font-weight:800}
.trow{display:grid;grid-template-columns:150px 1fr 68px;gap:12px;align-items:center;padding:5px 8px;font-size:14px;border-radius:10px;cursor:pointer}
.trow:hover{background:rgba(255,255,255,.06)}
.trow .tname{color:#e2e8f0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.trow svg{height:36px;overflow:visible}
.trow .num{text-align:right;font-weight:700;font-family:ui-monospace,SFMono-Regular,monospace}
.taxis{display:grid;grid-template-columns:150px 1fr 68px;gap:12px;padding:0 8px 2px}
.taxis .tl{position:relative;height:16px;color:#94a3b8;font-size:11px}
.taxis .tl span{position:absolute;transform:translateX(-50%);white-space:nowrap}
.card{scroll-margin-top:16px}
.card.hl{box-shadow:0 0 0 2px #f472b6,0 0 34px rgba(244,114,182,.6);transition:box-shadow .3s}
@media(max-width:700px){.rank{grid-template-columns:84px 1fr 120px}.trow{grid-template-columns:92px 1fr 58px}.taxis{grid-template-columns:92px 1fr 58px}}
pre{white-space:pre-wrap;font-size:11px;color:#f9a8d4;background:rgba(2,6,23,.55);border-radius:12px;padding:10px}
.unlock{display:flex;gap:6px;flex-wrap:wrap;margin-top:10px}
.ub{font-size:12px;font-weight:700;border:1px solid rgba(255,255,255,.18);border-radius:999px;padding:2px 10px;background:rgba(15,23,42,.45);color:#94a3b8}
.ub.ok{color:#4ade80;border-color:rgba(74,222,128,.5)}.ub.no{color:#f87171;border-color:rgba(248,113,113,.5)}.ub.mid{color:#fbbf24;border-color:rgba(251,191,36,.5)}
body.light{background:#f1f5f9;color:#0f172a}body.light .card,body.light .panel,body.light .overview,body.light h1{background:rgba(255,255,255,.85);color:#0f172a}body.green{background:#052e16}body.purple{background:#2e1065}</style></head><body><h1>🌸 服务器监控 <small id=t style="color:#f472b6"></small></h1><button class=addbtn onclick="addSrv()">＋ 添加服务器</button><button class=addbtn onclick="cycleTheme()">🎨 换UI</button><div class=install id=installBox style="display:none">新机 root 执行这条命令，装好自动出现在面板：<br><code id=installCmd>curl -sL "https://你的域名/install.sh?token=__TOKEN__" | bash -s -- 机器名</code><button id=copyBtn onclick="navigator.clipboard.writeText(document.getElementById('installCmd').textContent).then(()=>this.textContent='已复制')">复制</button></div><div class=overview id=ov></div><div class=panel id=rank></div><div class=panel id=trend></div><div class=note>月流量自装面板起算；各台按各自周期重置（在 panel.py 顶部 RESET_DAY/QUOTA_GB/EXPIRY 里填）</div><div class=grid id=g></div>
<script>
const fmt=b=>b>1e12?(b/1e12).toFixed(2)+'TB':b>1e9?(b/1e9).toFixed(1)+'GB':(b/1e6).toFixed(0)+'MB';
const rate=b=>b>1e6?(b/1e6).toFixed(1)+' MB/s':(b/1e3).toFixed(0)+' KB/s';
const pct=(u,t)=>t?Math.min(100,Math.round(100*u/t)):0;
function seg(p,c){let n=Math.round(p/100*12),h='<div class=seg>';for(let i=0;i<12;i++)h+=`<i class="${i<n?c:''}"></i>`;return h+'</div>'}
function spark(hist,key){let v=hist.map(h=>h[key]&&h[key].ms).filter(x=>x!=null);
if(v.length<2)return '<svg></svg>';let mx=Math.max(...v),mn=Math.min(...v),rg=(mx-mn)||1;
let pts=v.map((x,i)=>`${i/(v.length-1)*100},${27-(x-mn)/rg*23}`).join(' ');
return `<svg viewBox="0 0 100 30" preserveAspectRatio=none><polyline points="${pts}" fill=none stroke="#9ca3af" stroke-width=1.6/></svg>`}
function dots(hist,key){let a=hist.slice(-24);let h='<div class=dots>';for(let i=a.length;i<24;i++)h+='<i class=empty></i>';a.forEach(x=>{let p=x[key];if(!p){h+='<i class=empty></i>';return}let c=p.ms==null||p.loss>=33?'bad':(p.loss>0||p.ms>150?'mid':(p.ms>80?'blue':''));h+=`<i class="${c}" title="${p&&p.ms!=null?p.ms+'ms 丢包'+(p.loss??0)+'%':'超时'}"></i>`});return h+'</div>'}
function net(s,key,cls){let p=s.ping[key]||{};let ms=p.ms,loss=p.loss??(ms==null?100:0);
return `<div class=net><div class=ms style="font-size:21px">${ms??'-'}<small> ms</small></div><span class="pill ${cls}">${key}</span><span class=loss>${loss.toFixed(0)}%</span>${dots(s.hist||[],key)}</div>`}
function unlock(s){let u=s.unlock;if(!u)return '';
let lab={netflix:'Netflix',disney:'Disney+',youtube:'YouTube',chatgpt:'ChatGPT',tiktok:'TikTok',claude:'Claude',gemini:'Gemini'};
let h='<div class=unlock title="解锁检测 · 每小时一次 · '+(u.ts?new Date(u.ts*1000).toLocaleTimeString():'')+'">';
for(let k in lab){let v=u[k];if(!v)continue;
let cls=v.note?'mid':v.ok===true?'ok':v.ok===false?'no':'';
let mark=v.note?'⚠':v.ok===true?'✓':v.ok===false?'✗':'?';
h+=`<span class="ub ${cls}">${lab[k]}${v.region?' '+v.region:''}${v.note?' '+v.note:''} ${mark}</span>`}
let r=u.iprisk;if(r){let sc=r.score;let cls=sc==null?'':sc<25?'ok':sc<50?'mid':'no';
let lv=sc==null?'未知':sc<25?'低':sc<50?'中':'高';
let tip='proxycheck风险分'+(sc==null?'未知':sc)+' · 出口 '+(r.ip||'?')+(r.region?' '+r.region:'')+' · proxy '+(r.proxy==null?'?':r.proxy?'是':'否')+' · 机房 '+(r.hosting==null?'?':r.hosting?'是':'否')+(r.type?' · '+r.type:'');
h+=`<span class="ub ${cls}" title="${tip}">IP风险 ${sc==null?'未知':sc+' '+lv}</span>`}
return h+'</div>'}
function addSrv(){let n=prompt('新服务器机器名（如 HK5、东京2）');if(!n)return;n=n.trim();
if(!/^[\w\u4e00-\u9fff-]+$/.test(n)){alert('机器名只能用中英文、数字、-、_，不能有空格');return}
let c=document.getElementById('installCmd');
c.textContent=c.textContent.replace(/bash -s -- .*$/,'bash -s -- '+n);
document.getElementById('installBox').style.display='block';
document.getElementById('copyBtn').textContent='复制';
navigator.clipboard&&navigator.clipboard.writeText(c.textContent).then(()=>document.getElementById('copyBtn').textContent='已复制').catch(()=>{})}
async function delSrv(ev,btn){ev.stopPropagation();let name=btn.dataset.name;
if(!confirm('删除服务器「'+name+'」？\n面板数据/历史/流量基线都会删。\n先在该机停探针：systemctl disable --now monitor-agent\n否则它重新上报还会出现。'))return;
let r=await fetch('/delete',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name})});
if(r.ok)load();else alert('删除失败 '+r.status)}
function gotoCard(i){let c=document.getElementById('card-'+i);if(!c)return;c.scrollIntoView({behavior:'smooth',block:'center'});document.querySelectorAll('.card.hl').forEach(x=>x.classList.remove('hl'));c.classList.add('hl');setTimeout(()=>c.classList.remove('hl'),2600)}
async function load(){let d=await(await fetch('/api')).json();document.getElementById('t').textContent=new Date().toLocaleTimeString();
let now=Date.now()/1000,onN=d.filter(s=>now-s.ts<240).length;
let sum=k=>d.reduce((a,s)=>a+(s[k]||0),0);
let rk=d.filter(s=>s.quota).map(s=>({...s,mp:pct(s.month_nat||0,s.quota*1e9)})).sort((a,b)=>b.mp-a.mp);
let totU=rk.reduce((a,s)=>a+(s.month_nat||0),0),totQ=rk.reduce((a,s)=>a+s.quota,0),natU=d.reduce((a,s)=>a+(s.month_nat||0),0),_nd=new Date(),natLab=(_nd.getMonth()+1)+'月自然月'+(_nd.getFullYear()==2026&&_nd.getMonth()==11?' · 首月不完整':'');
document.getElementById('ov').innerHTML=
`<div class=stat><div class=lab>服务器</div><div class=val>在线 <span class=g>${onN}</span> · 离线 <span class=r>${d.length-onN}</span></div></div>`+
`<div class=stat><div class=lab>本月总流量 · ${natLab}</div><div class=val><span class=g>已用 ${fmt(natU)}</span></div><div class=lab>各机自然月增量合计 · 每月1号重置</div></div>`+
`<div class=stat><div class=lab>实时速度</div><div class=val><span class=g>↓ ${rate(sum('rx_rate'))}</span> · <span class=b>↑ ${rate(sum('tx_rate'))}</span></div></div>`;
document.getElementById('rank').innerHTML='<h2>📊 流量用量排行 <small style="color:#94a3b8;font-weight:400">自然月已用 '+fmt(totU)+' / '+totQ+'GB</small></h2>'+
rk.map(s=>`<div class="rank ${s.mp>=90?'hot':s.mp>=75?'warm':''}"><span>${s.flag} ${s.name}</span><div class=bar><i style="width:${s.mp}%"></i></div><span class=num>${fmt(s.month_nat||0)} / ${s.quota}GB · ${s.mp}%</span></div>`).join('');
let taxis=(()=>{let h='',nd=new Date();for(let k=0;k<=6;k++){let t=new Date(nd-(24-k*4)*3600e3);h+=`<span style="left:${(k/6*100).toFixed(1)}%">${t.getHours()}时</span>`}return `<div class=taxis><span></span><div class=tl>${h}</div><span></span></div>`})();
document.getElementById('trend').innerHTML='<h2>🔥 延迟走势 <small style="color:#94a3b8;font-weight:400">近 24 小时 · 每台一条线 · 点行跳到对应卡片</small></h2>'+taxis+
d.map((s,i)=>{let tr=s.trend||[],vals=tr.filter(x=>x[1]!=null).map(x=>x[1]);
let last=vals.length?vals[vals.length-1]:null;
let col=last==null?'#64748b':last<60?'#34d399':last<90?'#a3e635':last<130?'#facc15':last<200?'#fb923c':'#f87171';
let line='<svg viewBox="0 0 100 34" preserveAspectRatio=none></svg>';
if(vals.length>1){let mx=Math.max(...vals),mn=Math.min(...vals),rg=Math.max(mx-mn,mx*0.6,10),t0=Date.now()/1000-86400;
let segs=[],cur=[];
tr.forEach(x=>{if(x[1]==null){if(cur.length>1)segs.push(cur);cur=[]}
else cur.push([((x[0]-t0)/86400*100),(26-(x[1]-mn)/rg*19)])});
if(cur.length>1)segs.push(cur);
let parts=segs.map(pg=>{let pts=pg.map(q=>q[0].toFixed(2)+','+q[1].toFixed(1)).join(' ');
let area=pts+` ${pg[pg.length-1][0].toFixed(2)},34 ${pg[0][0].toFixed(2)},34`;
return `<polygon points="${area}" fill="${col}" opacity="0.16"/><polyline points="${pts}" fill=none stroke="${col}" stroke-width=5 opacity="0.22" vector-effect=non-scaling-stroke stroke-linejoin=round/><polyline points="${pts}" fill=none stroke="${col}" stroke-width=1.8 vector-effect=non-scaling-stroke stroke-linejoin=round/>`});
let lp=segs.length?segs[segs.length-1][segs[segs.length-1].length-1]:null;
if(lp)parts.push(`<ellipse cx="${lp[0].toFixed(2)}" cy="${lp[1].toFixed(1)}" rx="1.1" ry="3.2" fill="#fff" stroke="${col}" stroke-width="1.4" vector-effect=non-scaling-stroke/>`);
line='<svg viewBox="0 0 100 34" preserveAspectRatio=none>'+parts.join('')+'</svg>'}
let tip=s.trend_avg!=null?`均 ${s.trend_avg}ms · 峰 ${s.trend_peak}ms · 点击跳到卡片`:'无数据';
return `<div class=trow onclick="gotoCard(${i})" title="${tip}"><span class=tname>${s.flag} ${s.name}</span>${line}<span class=num style="color:${col}">${last!=null?last+'ms':'—'}</span></div>`}).join('');
document.getElementById('g').innerHTML=d.map((s,i)=>{let on=now-s.ts<240;
let days=Math.ceil((new Date(s.expiry)-Date.now())/864e5);
let mp=s.quota?pct(s.month_nat||0,s.quota*1e9):0;
let cell=(icon,label,val,p,c,extra='')=>`<div class=cell><span class=lab>${icon} ${label}</span><b>${val}</b>${seg(p,c)}${extra}</div>`;
return `<div class=card id="card-${i}" onclick="let p=this.querySelector('pre');p.style.display=p.style.display=='block'?'none':'block'">
<div class=top><div class=name><span class="dot ${on?'on':'off'}"></span>${s.flag} ${s.name}</div><span class=badges><span class="badge ${on?'onb':'offb'}">${on?'在线':'离线'}</span><span class=badge>余期 ${days}天</span><button class=del data-name="${s.name}" onclick="delSrv(event,this)">删除</button></span></div>
<div class=sub>${s.host||''} · Linux ${s.kernel||''} · 到期 ${s.expiry}</div>
<div class=four>${cell('▦','CPU',s.cpu+'%',s.cpu,'f1',`<small>${s.load[0]}</small>`)}
${cell('▤','内存',pct(s.mem_used,s.mem_total)+'%',pct(s.mem_used,s.mem_total),'f2',`<small>${fmt(s.mem_used)} / ${fmt(s.mem_total)}</small>`)}
${cell('▩','硬盘',pct(s.disk_used,s.disk_total)+'%',pct(s.disk_used,s.disk_total),'f3',`<small>${fmt(s.disk_used)} / ${fmt(s.disk_total)}</small>`)}
</div><div class="traffic ${mp>=90?'hot':mp>=75?'warm':''}"><div class=tlab>🗄 本月流量</div><div class=tval>${s.quota?`已用 ${fmt(s.month)} / ${s.quota}GB · 剩 ${fmt(Math.max(0,s.quota*1e9-s.month))} · 每月${s.reset_day}日重置`:`已用 ${fmt(s.month)} · 配额未知`}</div>${s.quota?`<div class=bar><i style="width:${mp}%"></i></div>`:''}</div>
<div class=rate><span class=down>↓ ${rate(s.rx_rate)}</span><span class=up>↑ ${rate(s.tx_rate)}</span><small>负载 ${s.load.join(' ')}</small></div>
<div class=nethead>📶 三网延迟 · 武汉</div><div class=three>${net(s,'移动v4','p1')}${net(s,'电信v4','p2')}${net(s,'联通v4','p3')}${net(s,'移动v6','p1')}${net(s,'电信v6','p2')}${net(s,'联通v6','p3')}</div>${unlock(s)}
<div class=foot><span>运行 ${Math.floor(s.uptime/86400)} 天 ${Math.floor(s.uptime%86400/3600)} 时</span><span>累计 ${fmt(s.rx+s.tx)}</span></div>
<pre style="display:none">${s.trace||''}</pre></div>`}).join('')}
load();setInterval(load,30000)
function cycleTheme(){let t=["","light","green","purple"],c=document.body.className,i=(t.indexOf(c)+1)%t.length;document.body.className=t[i];localStorage.theme=t[i]}document.body.className=localStorage.theme||"";</script></body></html>"""
class H(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def auth(self):
        a=self.headers.get("Authorization","")
        try: return base64.b64decode(a.split()[1]).decode()==os.environ.get("USER","admin")+":"+PASS
        except Exception: return False
    def do_POST(self):
        if self.path=="/delete":
            if not self.auth():
                self.send_response(401);self.send_header("WWW-Authenticate",'Basic realm="monitor"');self.end_headers();return
            try: name=json.loads(self.rfile.read(int(self.headers["Content-Length"])))["name"]
            except Exception:
                self.send_response(400);self.end_headers();return
            with LOCK:
                DATA.pop(name,None); HIST.pop(name,None); BASE.pop(name,None); BASE_MONTH.pop(name,None); DELETED.add(name); save_all()
            self.send_response(200);self.send_header("Content-Type","application/json");self.end_headers();self.wfile.write(b'{"ok":true}')
        elif self.path=="/report" and self.headers.get("X-Token")==TOKEN:
            d=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if d["name"] in DELETED:
                DELETED.discard(d["name"])
                try: json.dump(sorted(DELETED),open("/opt/monitor/deleted.json","w"))
                except Exception: pass
            DATA[d["name"]]=d
            h=HIST.setdefault(d["name"],[])
            _ts=d.get("ts") or time.time()
            h.append({"ts":_ts,"ping":d.get("ping",{})})
            HIST[d["name"]]=[e for e in h if e.get("ts",0)>_ts-86400][-1600:]
            try: json.dump(HIST,open("/opt/monitor/hist.json","w"))
            except Exception: pass
            mk=period_key(d["name"])
            cur=d.get("rx",0)+d.get("tx",0)
            b=BASE.get(d["name"])
            if not b or (b.get("period") or b.get("month"))!=mk or cur<b.get("base",0):
                BASE[d["name"]]={"period":mk,"base":cur}
                json.dump(BASE,open("/opt/monitor/base.json","w"))
            nmk=datetime.date.today().strftime("%Y-%m")
            bm=BASE_MONTH.get(d["name"])
            if not bm or bm.get("period")!=nmk:
                BASE_MONTH[d["name"]]={"period":nmk,"base":cur,"carry":0,"last":cur}
            elif cur<bm.get("base",0):
                bm["carry"]=bm.get("carry",0)+max(0,bm.get("last",bm.get("base",0))-bm.get("base",0))
                bm["base"]=cur; bm["last"]=cur
            else:
                bm["last"]=cur
            json.dump(BASE_MONTH,open("/opt/monitor/base_month.json","w"))
            json.dump(DATA,open("/opt/monitor/data.json","w"))
            self.send_response(200);self.end_headers();self.wfile.write(b"ok")
        else: self.send_response(403);self.end_headers()

    def do_GET(self):
        u=urllib.parse.urlparse(self.path); q=urllib.parse.parse_qs(u.query)
        if u.path in ("/install.sh","/agent.py"):
            if q.get("token",[""])[0]!=TOKEN:
                self.send_response(403);self.end_headers();return
            if u.path=="/agent.py":
                body=open("/opt/monitor/agent.py","rb").read(); ct="text/x-python"
            else:
                script="#!/bin/bash\nset -e\nNAME=\"$1\"\n[ -z \"$NAME\" ] && { echo '用法: curl -sL \"https://你的域名/install.sh?token=TOKEN\" | bash -s -- 机器名'; exit 1; }\nmkdir -p /opt/monitor\ncurl -fsSL \"https://你的域名/agent.py?token="+TOKEN+"\" -o /opt/monitor/agent.py\ncat > /etc/systemd/system/monitor-agent.service <<EOF\n[Unit]\nDescription=Monitor Agent\nAfter=network.target\n[Service]\nEnvironment=NAME=$NAME\nEnvironment=TOKEN="+TOKEN+"\nEnvironment=PANEL=https://你的域名/report\nExecStart=/usr/bin/python3 /opt/monitor/agent.py\nRestart=always\n[Install]\nWantedBy=multi-user.target\nEOF\nsystemctl daemon-reload\nsystemctl enable --now monitor-agent\necho \"探针已安装: $NAME\"\n"
                body=script.encode(); ct="text/x-shellscript"
            self.send_response(200);self.send_header("Content-Type",ct);self.end_headers();self.wfile.write(body);return
        if u.path in ("/favicon.svg","/favicon.ico"):
            body=FAVICON.encode()
            self.send_response(200);self.send_header("Content-Type","image/svg+xml");self.send_header("Cache-Control","public,max-age=86400");self.end_headers();self.wfile.write(body);return
        if not self.auth():
            self.send_response(401);self.send_header("WWW-Authenticate",'Basic realm="monitor"');self.end_headers();return
        if self.path=="/api":
            out=[]
            for name,exp in [(n,e) for n,e in EXPIRY.items() if n not in DELETED]+[(n,"-") for n in DATA if n not in EXPIRY and n not in DELETED]:
                d=dict(DATA.get(name,{"name":name,"ts":0,"cpu":0,"mem_used":0,"mem_total":1,"disk_used":0,"disk_total":1,"rx":0,"tx":0,"rx_rate":0,"tx_rate":0,"uptime":0,"load":["-","-","-"],"ping":{},"trace":""}))
                d["expiry"]=exp; d["flag"]=FLAG.get(name,""); d["quota"]=QUOTA_GB.get(name); d["reset_day"]=RESET_DAY.get(name,1)
                b=BASE.get(name,{}); d["month"]=max(0,d.get("rx",0)+d.get("tx",0)-b.get("base",d.get("rx",0)+d.get("tx",0)))
                bm=BASE_MONTH.get(name,{}); d["month_nat"]=bm.get("carry",0)+max(0,d.get("rx",0)+d.get("tx",0)-bm.get("base",d.get("rx",0)+d.get("tx",0))) if bm.get("period")==datetime.date.today().strftime("%Y-%m") else 0
                _h=HIST.get(name,[])
                d["hist"]=[e.get("ping",{}) for e in _h[-48:]]
                _now=time.time(); _bk={}
                for e in _h:
                    _ts=e.get("ts",0)
                    if _ts<_now-86400: continue
                    _ms=[v.get("ms") for v in (e.get("ping") or {}).values() if isinstance(v,dict) and v.get("ms") is not None]
                    _bk.setdefault(int(_ts//300)*300,[]).append(min(_ms) if _ms else None)
                _tr=[]
                for _k in sorted(_bk):
                    _v=sorted(x for x in _bk[_k] if x is not None)
                    _tr.append([_k,_v[len(_v)//2] if _v else None])
                d["trend"]=_tr
                _vals=[x[1] for x in _tr if x[1] is not None]
                d["trend_avg"]=round(sum(_vals)/len(_vals)) if _vals else None
                d["trend_peak"]=max(_vals) if _vals else None
                out.append(d)
            body=json.dumps(out,ensure_ascii=False).encode(); ct="application/json"
        elif self.path=="/bg.jpg":
            body=open("/opt/monitor/bg.jpg","rb").read(); ct="image/jpeg"
        else:
            body=HTML.replace("__TOKEN__",TOKEN).encode(); ct="text/html;charset=utf-8"
        self.send_response(200);self.send_header("Content-Type",ct);self.end_headers();self.wfile.write(body)
import ssl
ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain("/opt/monitor/fullchain.pem","/opt/monitor/key.pem")
https=ThreadingHTTPServer(("0.0.0.0",443),H); https.socket=ctx.wrap_socket(https.socket,server_side=True)
threading.Thread(target=https.serve_forever,daemon=True).start()
ThreadingHTTPServer(("127.0.0.1",8899),H).serve_forever()
