import csv, io, json, re, sqlite3, math, os
from pathlib import Path
from datetime import datetime, timedelta, date, timezone
from zoneinfo import ZoneInfo
import truststore
truststore.inject_into_ssl()
import requests
from flask import Flask, render_template, request, redirect, url_for, Response

ROOT=Path(__file__).parent
DB=ROOT/'data'/'tempeko.db'
TZ=ZoneInfo('Europe/Podgorica')
ZHMS='https://www.meteo.co.me/Meteorologija/aws_m.php?vrsta=&stanica=&vrijeme=24h&reset=reset'
ARCHIVE='https://archive-api.open-meteo.com/v1/archive'
app=Flask(__name__)

@app.template_filter('datum')
def datum(value):
    if not value: return '—'
    try:
        t=datetime.fromisoformat(value)
        return t.strftime('%d.%m.%Y. u %H:%M' if len(value)>10 else '%d.%m.%Y.')
    except (ValueError, TypeError): return value

def now(): return datetime.now(TZ).replace(tzinfo=None)
def db():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c

def parse(text):
    m=re.search(r'var\s+posljednje\s*=\s*(\{.*?\})\s*;',text,re.S)
    if not m: raise ValueError('Nema promjenljive posljednje')
    return json.loads(re.sub(r',\s*([}\]])',r'\1',m.group(1)))['glavna']

snapshot=(ROOT/'data'/'zhms_snapshot.txt').read_text(encoding='utf-8')
CITIES={r[2]:r[0] for r in parse(snapshot)}
COORD={m[1]:(float(m[2]),float(m[3])) for m in re.finditer(r'\[\s*"(\w+)"\s*,\s*(?:\d+|"-")\s*,\s*([\d.]+)\s*,\s*([\d.]+)',snapshot)}

def init():
    with db() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS readings(city TEXT, time TEXT, source TEXT, temp REAL, humidity REAL, wind REAL, rain REAL, direction TEXT, gust REAL, PRIMARY KEY(city,time,source)); CREATE TABLE IF NOT EXISTS results(id INTEGER PRIMARY KEY, city TEXT, time TEXT, before REAL, after REAL, minutes REAL, outside REAL, outside_time TEXT);''')
    save_zhms(snapshot,'ZHMS arhivski snimak')

def number(x):
    try:
        v=float(x); return v if math.isfinite(v) else None
    except (ValueError,TypeError): return None

def save_zhms(text,source='ZHMS mjerenje'):
    rows=[]
    for r in parse(text):
        t=datetime.strptime(r[3],'%d.%m.%Y %H:%M')
        if t>now(): continue
        rows.append((r[2],t.isoformat(timespec='minutes'),source,number(r[4]),None,number(r[6]),number(r[5]),r[7],number(r[8])))
    with db() as c: c.executemany('INSERT OR REPLACE INTO readings VALUES(?,?,?,?,?,?,?,?,?)',rows)
    return len(rows)

def save_graph(text,city):
    # Vremenska konvencija grafikona nije potvrđena.
    # Konvencija se provjerava poređenjem sa tabelom stanice prije uvoza.
    m=re.search(r'var\s+DataAll\s*=\s*(\{.*?\})\s*;',text,re.S)
    if not m: raise ValueError('Nema DataAll')
    raw=re.sub(r'([A-Za-z][A-Za-z0-9]*):',r'"\1":',m.group(1))
    data=json.loads(re.sub(r',\s*([}\]])',r'\1',raw))
    g=data['G1']; wind=dict(data.get('G2',{}).get('BRV',[])); rain=dict(g.get('RR',[])); hum=dict(g.get('H',[]))
    rows=[]
    for stamp,temp in g['T']:
        t=datetime.fromtimestamp(stamp/1000,timezone.utc).replace(tzinfo=None)
        if t>now(): continue
        rows.append((city,t.isoformat(timespec='minutes'),'ZHMS grafikon (vrijeme izvora)',number(temp),number(hum.get(stamp)),number(wind.get(stamp)),number(rain.get(stamp)),None,None))
    with db() as c: c.executemany('INSERT OR REPLACE INTO readings VALUES(?,?,?,?,?,?,?,?,?)',rows)
    return len(rows)


def zhms_verify():
    import certifi
    bundle = ROOT / 'zhms-ca-bundle.pem'
    bundle.write_bytes(
        Path(certifi.where()).read_bytes()
        + b'\n'
        + (ROOT / 'zhms-chain.pem').read_bytes()
    )
    return str(bundle)


def fetch_graph(city):
    r = requests.get(
        'https://www.meteo.co.me/Meteorologija/aws-graph.php',
        params={
            'v': 'glavna',
            's': CITIES[city],
            'name': city,
            'p': '',
            'd': ''
        },
        timeout=20,
        verify=zhms_verify()
    )
    r.raise_for_status()
    return save_graph(r.text, city)


def fetch_zhms():
    r = requests.get(
        ZHMS,
        timeout=15,
        verify=zhms_verify()
    )
    r.raise_for_status()
    return save_zhms(r.text)



def fetch_history(city,start,end):
    if city not in CITIES or not date.fromisoformat(start)<=date.fromisoformat(end)<now().date() or (date.fromisoformat(end)-date.fromisoformat(start)).days>92: raise ValueError('Izaberite prošli period do 93 dana.')
    lat,lon=COORD[CITIES[city]]
    r=requests.get(ARCHIVE,params={'latitude':lat,'longitude':lon,'start_date':start,'end_date':end,'hourly':'temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation','wind_speed_unit':'ms','timezone':'Europe/Belgrade'},timeout=25); r.raise_for_status(); h=r.json()['hourly']
    rows=[(city,t,'Open-Meteo istorijski model',number(a),number(b),number(w),number(p),None,None) for t,a,b,w,p in zip(h['time'],h['temperature_2m'],h['relative_humidity_2m'],h['wind_speed_10m'],h['precipitation']) if datetime.fromisoformat(t)<now()]
    with db() as c: c.executemany('INSERT OR REPLACE INTO readings VALUES(?,?,?,?,?,?,?,?,?)',rows)
    return len(rows)

def nights(rows,step):
    groups={}
    for r in rows:
        t=datetime.fromisoformat(r['time']); d=t.date() if t.hour>=22 else t.date()-timedelta(days=1)
        start=datetime.combine(d,datetime.min.time()).replace(hour=22); offset=(t-start).total_seconds()/60
        if 0<=offset<=480: groups.setdefault(d,{})[int(offset)]=r['temp']
    out=[]; streak=0; prev=None; prevkind=None
    for d,g in sorted(groups.items()):
        expected=list(range(0,481,step)); complete=all(g.get(i) is not None for i in expected) and datetime.combine(d+timedelta(days=1),datetime.min.time()).replace(hour=6)<=now()
        # DST transition nights are excluded from fixed-interval analysis.
        a=datetime.combine(d,datetime.min.time()).replace(hour=22,tzinfo=TZ); b=(a+timedelta(hours=8))
        complete=complete and a.utcoffset()==b.utcoffset()
        if not complete:
            out.append(dict(day=str(d),kind='Nepotpuna',streak=0)); streak=0; prev=None; continue
        v=[g[i] for i in expected]; kind='Topla' if min(v)>=20 else 'Hladna' if max(v)<=5 else 'Ostala'
        streak=streak+1 if prev==d-timedelta(days=1) and prevkind==kind else 1
        out.append(dict(day=str(d),kind=kind,low=min(v),high=max(v),avg=round(sum(v)/len(v),1),drop=round(v[0]-v[-1],1),heat=round(sum(max(0,x-20)*step/60 for x in v[:-1]),1),cold=round(sum(max(0,5-x)*step/60 for x in v[:-1]),1),streak=streak,values=v)); prev=d; prevkind=kind
    return out

def dew(t,h):
    g=math.log(h/100)+17.62*t/(243.12+t); return 243.12*g/(17.62-g)

def latest(city):
    with db() as c: return c.execute("SELECT * FROM readings WHERE city=? AND source IN ('ZHMS mjerenje','ZHMS arhivski snimak') ORDER BY time DESC, source DESC LIMIT 1",(city,)).fetchone()

@app.route('/')
def home():
    city=request.args.get('city','Podgorica'); city=city if city in CITIES else 'Podgorica'
    source=request.args.get('source','ZHMS mjerenje'); source=source if source in ['Open-Meteo istorijski model','ZHMS mjerenje','ZHMS grafikon (vrijeme izvora)'] else 'Open-Meteo istorijski model'
    start=request.args.get('start',str(now().date()-timedelta(days=7))); end=request.args.get('end',str(now().date()))
    try: date.fromisoformat(start); date.fromisoformat(end)
    except ValueError: start,end='2026-07-01','2026-07-31'
    with db() as c:
        rows=c.execute('SELECT * FROM readings WHERE city=? AND source=? AND time>=? AND time<? ORDER BY time',(city,source,start,(date.fromisoformat(end)+timedelta(days=2)).isoformat())).fetchall()
        allrows=c.execute('SELECT * FROM readings WHERE source=? AND time>=? AND time<? ORDER BY time',(source,start,(date.fromisoformat(end)+timedelta(days=2)).isoformat())).fetchall()
        results=c.execute('SELECT * FROM results WHERE city=? ORDER BY id DESC',(city,)).fetchall()
    step=60 if source.startswith('Open') else 10
    ns=[n for n in nights(rows,step) if start<=n['day']<=end] if not source.startswith('ZHMS grafikon') else []
    compare=[]
    for name in CITIES:
        nn=[n for n in nights([r for r in allrows if r['city']==name],step) if start<=n['day']<=end and n['kind']!='Nepotpuna']; nn=[] if source.startswith('ZHMS grafikon') else nn; compare.append((name,len(nn),sum(n['kind']=='Topla' for n in nn),sum(n['kind']=='Hladna' for n in nn),round(sum(n['heat'] for n in nn),1)))
    last=latest(city); fresh=bool(last and last['source']=='ZHMS mjerenje' and 0<=(now()-datetime.fromisoformat(last['time'])).total_seconds()<=1800)
    return render_template('index.html',cities=CITIES,city=city,last=last,fresh=fresh,ns=ns,compare=compare,results=results,start=start,end=end,source=source,graphrows=rows if source.startswith('ZHMS grafikon') else [],msg=request.args.get('msg',''))

@app.post('/refresh')
def refresh():
    try:
        broj = fetch_zhms()
        msg = f'Preuzeto {broj} zapisa sa ZHMS-a.'
    except Exception as e:
        app.logger.exception('ZHMS greska')
        msg = 'Preuzimanje ZHMS mjerenja nije uspjelo. Sačuvani podaci ostaju.'

    return redirect(url_for('home', city=request.form.get('city'), msg=msg, _anchor='live'))
@app.post('/graph')
def graph():
    city=request.form['city']
    try: msg=f'Uvezeno {fetch_graph(city)} zapisa grafikona.'
    except Exception as e: msg='Uvoz grafikona nije uspio: '+str(e)[:160]
    return redirect(url_for('home',city=city,source='ZHMS grafikon (vrijeme izvora)',msg=msg,_anchor='noc'))

@app.post('/history')
def history():
    city=request.form['city']; start=request.form['start']; end=request.form['end']
    try: msg=f'Uvezeno {fetch_history(city,start,(date.fromisoformat(end)+timedelta(days=1)).isoformat())} istorijskih zapisa.'
    except Exception as e: msg='Uvoz nije uspio: '+str(e)[:180]
    return redirect(url_for('home',city=city,start=start,end=end,source='Open-Meteo istorijski model',msg=msg,_anchor='noc'))

@app.post('/result')
def result():
    city=request.form['city']; last=latest(city); vals=[number(request.form.get(k)) for k in ('before','after','minutes')]
    if city in CITIES and all(v is not None for v in vals) and -10<=vals[0]<=60 and -10<=vals[1]<=60 and 0<vals[2]<=480:
        fresh=last and last['source']=='ZHMS mjerenje' and 0<=(now()-datetime.fromisoformat(last['time'])).total_seconds()<=1800
        with db() as c: c.execute('INSERT INTO results(city,time,before,after,minutes,outside,outside_time) VALUES(?,?,?,?,?,?,?)',(city,now().isoformat(timespec='minutes'),*vals,last['temp'] if fresh else None,last['time'] if fresh else None))
    return redirect(url_for('home',city=city,_anchor='rezultati'))

@app.get('/csv')
def export():
    with db() as c: rows=c.execute('SELECT * FROM readings WHERE city=? ORDER BY time',(request.args.get('city','Podgorica'),)).fetchall()
    f=io.StringIO(); w=csv.writer(f); w.writerow(['grad','vrijeme','izvor','temperatura_C','vlaznost_pct','vjetar_ms','padavine_mm','smjer_kod','udar_ms']); w.writerows(rows)
    return Response('\ufeff'+f.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=tempeko.csv'})

init()
# Arhivski grafikon je odvojen od aktuelnih mjerenja.
save_graph((ROOT/'data'/'istrazivanje'/'zhms_grafikon.txt').read_text(encoding='utf-8'),'Podgorica')
if __name__=='__main__': app.run(host='127.0.0.1',port=5000,debug=False)
