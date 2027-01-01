#!/usr/bin/env python3
import os,time,json,socket,urllib.request,urllib.error,urllib.parse,subprocess,shutil,struct,select,re,zlib
from concurrent.futures import ThreadPoolExecutor
NAME=os.environ.get("NAME","?"); TOKEN=os.environ.get("TOKEN","")
PANEL=os.environ.get("PANEL","https://你的域名/report")
# TCP 443 targets: 湖北移动/电信/联通 (hb-*-v4/v6.ip.zstaticcdn.com) 双栈取最快
TARGETS={"移动v4":["111.48.110.17"],"移动v6":["2409:8c4c:e00:210:8000:0:b00:87"],"电信v4":["171.43.197.25"],"电信v6":["240e:95d:1904:ff:8000:0:b00:90"],"联通v4":["220.202.13.144"],"联通v6":["2408:874f:a000:1:8000:0:b00:90"]}
TRACE_TGT="221.130.33.52"
def cpu():
    with open("/proc/stat") as f: return [int(x) for x in f.readline().split()[1:]]
def net():
    rx=tx=0
    for line in open("/proc/net/dev"):
        if ":" not in line: continue
        name,rest=line.split(":",1)
        if name.strip()=="lo": continue
        v=rest.split(); rx+=int(v[0]); tx+=int(v[8])
    return rx,tx
def tcp_probe(ips):
    vals=[]; fail=0; total=0
    for ip in ips:
        fam=socket.AF_INET6 if ":" in ip else socket.AF_INET
        for _ in range(3):
            total+=1
            s=socket.socket(fam); s.settimeout(2); t=time.time()
            try:
                s.connect((ip,443)); ms=(time.time()-t)*1000
                if ms<=1000: vals.append(ms)
            except Exception: fail+=1
            s.close(); time.sleep(0.3)
    return {"ms":round(min(vals)) if vals else None,"loss":round(fail*100/total)}

def _cksum(data):
    if len(data)%2: data+=b'\0'
    s=sum(struct.unpack('!%dH'%(len(data)//2),data)); s=(s>>16)+(s&0xffff); s+=(s>>16)
    return ~s & 0xffff
def pytrace(target=TRACE_TGT,max_hops=20):
    lines=["traceroute to "+target+" (python icmp)"]
    ident=os.getpid()&0xffff
    for ttl in range(1,max_hops+1):
        recv=socket.socket(socket.AF_INET,socket.SOCK_RAW,socket.IPPROTO_ICMP)
        recv.settimeout(2); recv.bind(("",0))
        send=socket.socket(socket.AF_INET,socket.SOCK_RAW,socket.IPPROTO_ICMP)
        send.setsockopt(socket.IPPROTO_IP,socket.IP_TTL,ttl)
        pkt=struct.pack("!BBHHH",8,0,0,ident,ttl)+b"monitor-trace"
        pkt=struct.pack("!BBHHH",8,0,_cksum(pkt),ident,ttl)+b"monitor-trace"
        t=time.time(); send.sendto(pkt,(target,0)); send.close()
        addr=None; rtt=None; done=False
        while time.time()-t<2:
            r,_,_=select.select([recv],[],[],max(0,2-(time.time()-t)))
            if not r: break
            data,addr0=recv.recvfrom(1024); rtt=(time.time()-t)*1000
            ihl=(data[0]&0xf)*4; typ=data[ihl]
            if typ==0 and addr0[0]==target: addr=addr0[0]; done=True; break
            if typ==11: addr=addr0[0]; break
        recv.close()
        lines.append("%2d  %s  %.1f ms"%(ttl,addr,rtt) if addr else "%2d  *"%ttl)
        if done: break
    return "\n".join(lines)
def trace():
    for cmd in (["traceroute","-n","-w","2","-q","1","-m","20",TRACE_TGT],
                ["tracepath","-n",TRACE_TGT],["mtr","-n","-r","-c","1",TRACE_TGT]):
        if shutil.which(cmd[0]):
            try:
                out=subprocess.run(cmd,capture_output=True,text=True,timeout=90)
                if out.stdout.strip(): return out.stdout.strip()[-3000:]
            except Exception: pass
    try: return pytrace()
    except Exception as e: return "路由探测失败: "+str(e)
# 解锁检测（每小时一次，轻量：gzip 小读/API，单次总流量 <300KB）
UA={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36","Accept-Language":"en-US,en;q=0.9","Accept-Encoding":"gzip"}
def _get(url,cap=65536,headers=None,data=None,stop=None):
    h=dict(UA); h.update(headers or {})
    req=urllib.request.Request(url,data=data,headers=h)
    try:
        r=urllib.request.urlopen(req,timeout=8); status,final=r.status,r.geturl()
    except urllib.error.HTTPError as e:
        r=e; status,final=e.code,e.geturl()
    except Exception:
        return None,url,""
    try:
        gz=(r.headers.get("Content-Encoding") or "")=="gzip"
        d=zlib.decompressobj(16+zlib.MAX_WBITS) if gz else None
        buf=b""
        while len(buf)<cap:
            chunk=r.read(8192)
            if not chunk: break
            buf+=d.decompress(chunk) if d else chunk
            if stop and re.search(stop,buf): break
        return status,final,buf[:cap].decode("utf-8","ignore")
    except Exception:
        return status,final,""
    finally:
        try: r.close()
        except Exception: pass
def _netflix():
    st,final,txt=_get("https://www.netflix.com/title/80018499",32768,stop=rb'lang="')
    if st is None: return {"ok":None,"region":None}
    m=re.search(r'netflix\.com/([a-z]{2})-',final) or re.search(r'lang="[a-z]{2}-([A-Z]{2})"',txt)
    region=(m.group(1).upper() if m else "US")
    if st==200: return {"ok":True,"region":region}
    if st==404: return {"ok":False,"region":region,"note":"仅自制"}
    return {"ok":False,"region":region}
def _disney():
    auth={"Authorization":"Bearer ZGlzbmV5JmJyb3dzZXImMS4wLjA.Cu56AgSfBTDag5NiRA81oLHkDZfu5L3CKadnefEAY84"}
    st,_,txt=_get("https://disney.api.edge.bamgrid.com/devices",16384,
        dict(auth,**{"Content-Type":"application/json"}),
        json.dumps({"deviceFamily":"browser","applicationRuntime":"chrome","deviceProfile":"windows","attributes":{}}).encode())
    try: assertion=json.loads(txt)["assertion"]
    except Exception: return {"ok":None,"region":None}
    data=urllib.parse.urlencode({"grant_type":"urn:ietf:params:oauth:grant-type:token-exchange","latitude":0,"longitude":0,"platform":"browser","subject_token":assertion,"subject_token_type":"urn:bamtech:params:oauth:token-type:device"}).encode()
    st,_,txt=_get("https://disney.api.edge.bamgrid.com/token",16384,
        dict(auth,**{"Content-Type":"application/x-www-form-urlencoded"}),data)
    if st==200: return {"ok":True,"region":None}
    if st is not None and "forbidden" in txt: return {"ok":False,"region":None}
    return {"ok":None,"region":None}
def _youtube():
    st,_,txt=_get("https://www.youtube.com/",200000,stop=rb'"GL"\s*:\s*"[A-Z]{2}"')
    m=re.search(r'"GL"\s*:\s*"([A-Z]{2})"',txt)
    if st==200 and m: return {"ok":True,"region":m.group(1)}
    if st is None: return {"ok":None,"region":None}
    return {"ok":False,"region":m.group(1) if m else None}
def _chatgpt():
    st,_,txt=_get("https://api.openai.com/v1/models",4096)
    _,_,trace=_get("https://chatgpt.com/cdn-cgi/trace",4096)
    m=re.search(r'loc=([A-Z]{2})',trace); region=m.group(1) if m else None
    if st==401: return {"ok":True,"region":region}
    if st==403 or "unsupported_country" in txt: return {"ok":False,"region":region}
    return {"ok":None,"region":region}

def _tiktok():
    st,final,txt=_get("https://www.tiktok.com/@tiktok",220000,stop=rb'"region":"[A-Z]{2}"')
    m=re.search(r'tiktok\.com/([a-z]{2})/notfound',final)
    if m: return {"ok":False,"region":m.group(1).upper()}
    m=re.search(r'"region":"([A-Z]{2})"',txt)
    if st==200 and m: return {"ok":True,"region":m.group(1)}
    return {"ok":None,"region":m.group(1) if m else None}
def _claude():
    st,_,txt=_get("https://api.anthropic.com/v1/models",4096)
    if st is None: st,_,txt=_get("https://api.anthropic.com/v1/models",4096)
    _,_,trace=_get("https://claude.ai/cdn-cgi/trace",4096)
    m=re.search(r'loc=([A-Z]{2})',trace)
    if not m:
        _,_,trace=_get("https://www.anthropic.com/cdn-cgi/trace",4096)
        m=re.search(r'loc=([A-Z]{2})',trace)
    region=m.group(1) if m else None
    if st==401: return {"ok":True,"region":region}
    if st==403: return {"ok":False,"region":region}
    return {"ok":None,"region":region}
def _gemini():
    st,_,txt=_get("https://gemini.google.com/",900000,stop=rb',2,1,200,"[A-Z]{3}"')
    m=re.search(r',2,1,200,"([A-Z]{3})"',txt)
    mp={"USA":"US","HKG":"HK","JPN":"JP","SGP":"SG","DEU":"DE","GBR":"GB","TWN":"TW","KOR":"KR","MAC":"MO","VNM":"VN","MYS":"MY","IDN":"ID","PHL":"PH","NZL":"NZ","CHE":"CH","AUT":"AT","DNK":"DK","SWE":"SE","IRL":"IE","PRT":"PT","GRC":"GR","CZE":"CZ","UKR":"UA","TUR":"TR","ISR":"IL","ARE":"AE","ZAF":"ZA","CHL":"CL","RUS":"RU","CHN":"CN","PRK":"KP","IRN":"IR","SYR":"SY","CUB":"CU","BLR":"BY"}
    region=mp.get(m.group(1),m.group(1)[:2]) if m else None
    if st in (403,451): return {"ok":False,"region":region}
    if st==200 and region:
        return {"ok":region not in ("CN","RU","BY","IR","KP","CU","SY"),"region":region}
    return {"ok":None,"region":region}
def _iprisk():
    # 出口IP(api64优先v6) -> proxycheck免费risk分 + ip-api proxy/hosting交叉; 测不到标未知不编分
    st,_,ip=_get("https://api64.ipify.org",256)
    ip=ip.strip()
    if st!=200 or not re.fullmatch(r'[0-9a-fA-F.:]+',ip or ''):
        return {"ok":None,"region":None,"score":None}
    q=urllib.parse.quote(ip)
    out={"ok":None,"region":None,"score":None,"ip":ip,"proxy":None,"hosting":None,"type":None}
    st,_,txt=_get("https://proxycheck.io/v2/"+q+"?vpn=1&risk=1",8192)
    try:
        d=json.loads(txt); v=d.get(ip) or {}
        if d.get("status")=="ok" and isinstance(v.get("risk"),(int,float)):
            out["score"]=int(v["risk"]); out["region"]=v.get("isocode")
            out["proxy"]=(v.get("proxy")=="yes"); out["type"]=v.get("type")
    except Exception: pass
    st,_,txt=_get("http://ip-api.com/json/"+q+"?fields=status,countryCode,proxy,hosting",4096)
    try:
        d=json.loads(txt)
        if d.get("status")=="success":
            out["hosting"]=bool(d.get("hosting"))
            if out["proxy"] is None: out["proxy"]=bool(d.get("proxy"))
            if not out["region"]: out["region"]=d.get("countryCode")
    except Exception: pass
    if out["score"] is not None: out["ok"]=out["score"]<50
    return out
def unlock_all():
    fns={"netflix":_netflix,"disney":_disney,"youtube":_youtube,"chatgpt":_chatgpt,"tiktok":_tiktok,"claude":_claude,"gemini":_gemini,"iprisk":_iprisk}
    out={"ts":int(time.time())}
    with ThreadPoolExecutor(8) as ex:
        for k,v in zip(fns,ex.map(lambda f:f(),fns.values())): out[k]=v
    return out
prev_cpu=cpu(); prev_net=net(); prev_t=time.time(); last_trace=0; trace_out=""; last_unlock=0; unlock_out=None
while True:
    time.sleep(60)
    try:
        now=time.time(); c=cpu(); n=net(); dt=max(now-prev_t,1)
        idle=c[3]-prev_cpu[3]; total=sum(c)-sum(prev_cpu)
        cpu_pct=round(100*(1-idle/total),1) if total else 0
        mem={}
        for line in open("/proc/meminfo"):
            k,v=line.split(":",1); mem[k]=int(v.split()[0])*1024
        du=shutil.disk_usage("/")
        data={"name":NAME,"ts":int(now),"cpu":cpu_pct,
          "host":socket.gethostname(),"kernel":os.uname().release,
          "mem_used":mem.get("MemTotal",0)-mem.get("MemAvailable",0),"mem_total":mem.get("MemTotal",0),
          "disk_used":du.used,"disk_total":du.total,
          "rx":n[0],"tx":n[1],"rx_rate":round((n[0]-prev_net[0])/dt),"tx_rate":round((n[1]-prev_net[1])/dt),
          "uptime":int(float(open("/proc/uptime").read().split()[0])),
          "load":open("/proc/loadavg").read().split()[:3],
          "ping":dict(ThreadPoolExecutor(6).map(lambda kv:(kv[0],tcp_probe(kv[1])),TARGETS.items()))}
        if now-last_trace>3600:
            trace_out=trace(); last_trace=now
        data["trace"]=trace_out
        if now-last_unlock>3600:
            try: unlock_out=unlock_all()
            except Exception: pass
            last_unlock=now
        data["unlock"]=unlock_out
        prev_cpu,prev_net,prev_t=c,n,now
        req=urllib.request.Request(PANEL,data=json.dumps(data).encode(),
            headers={"Content-Type":"application/json","X-Token":TOKEN})
        urllib.request.urlopen(req,timeout=10).read()
    except Exception as e:
        print("err",e,flush=True)
