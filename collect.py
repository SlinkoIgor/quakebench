"""QuakeBench daily collection. Offline unless --execute is passed."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta, datetime, timezone
from pathlib import Path
import json
import os
import re
import subprocess
import threading
import time

from build_data import read, SIZES, DATA

DAYS = (-1, 0, 1, 7)
URLS = {
    'linkup': 'https://api.linkup.so/v1/rewind/search',
    'exa': 'https://api.exa.ai/search',
    'tavily': 'https://api.tavily.com/search',
    'epochal': 'https://api.epochal.com/v1/time-portal/search',
}


def plan(service, split='core'):
    for e in read(split):
        for day in DAYS:
            date = datetime.fromisoformat(e['anchor'][:10]).date() + timedelta(days=day)
            boundary = date.isoformat()+'T00:00:00Z'
            param = (date-timedelta(days=1)).isoformat() if service in ('linkup','tavily') else (
                date.isoformat() if service=='exa' else boundary)
            yield dict(service=service,event_id=e['event_id'],day=day,query=e['query'],
                       boundary=boundary,param=param)


def request(p):
    q, t, s = p['query'], p['param'], p['service']
    if s=='exa':
        return dict(query=q, numResults=10, contents=dict(snapshotAsOf=t, highlights=dict(maxCharacters=1000)))
    if s=='linkup':
        return dict(q=q, asOf=t, maxResults=10)
    if s=='tavily':
        return dict(query=q, max_results=10, search_depth='basic', end_date=t,
                    filter_by_published_date=True, include_published_date=True, include_usage=True)
    if s=='epochal':
        return dict(query=q, num_results=10, max_snippet_characters=1000)
    raise ValueError(s)


def window(text, query, size=1000):
    if len(text)<=size:
        return text
    words = {w for w in re.findall(r'\w+', query.lower()) if len(w)>2}
    low = text.lower()
    starts = range(0,len(text)-size+1,size//4)
    pos = max(starts, key=lambda i:(sum(w in low[i:i+size] for w in words),
                                    sum(low[i:i+size].count(w) for w in words),-i))
    return text[pos:pos+size]


def normalize(p, h):
    if p['service']=='linkup':
        content = h.get('content') or ''
        title = h.get('name') or next((x.strip() for x in content.splitlines() if x.strip()),'')
        return dict(title=title[:200], url=h['url'], snippet=window(content,p['query']),
                    valid_from=h.get('validFrom'), valid_to=h.get('validTo'))
    text = h.get('snippet') or h.get('content') or ' ... '.join(h.get('highlights') or [])
    return dict(title=h.get('title'),url=h['url'],snippet=text[:1000],
                acquired_at=h.get('acquired_at'),
                published_at=h.get('published_at') or h.get('published_date') or h.get('publishedDate'))


def credential(service):
    name = service.upper()+'_API_KEY'
    key = os.getenv(name)
    if not key or '\r' in key or '\n' in key:
        raise ValueError('Set '+name)
    return key


def fetch(p):
    name = p['service']
    key = credential(name)
    headers = ('X-API-Key: '+key if name=='epochal' else 'Authorization: Bearer '+key)
    if name=='epochal':
        headers += '\nAccept-Datetime: '+p['param']
    cmd = ['curl','-q','-sS','--compressed','--max-time','65','-H','@-','-H','Content-Type: application/json',
           '--write-out','\n%{http_code}','--data',json.dumps(request(p)),URLS[name]]
    t0 = time.monotonic()
    r = subprocess.run(cmd, input=headers+'\n', capture_output=True,text=True)
    raw, _, code = r.stdout.rpartition('\n')
    status = int(code) if code.isdigit() and not r.returncode else 0
    row = dict(p, status=status, collected=datetime.now(timezone.utc).isoformat(),
               ms=round(1000*(time.monotonic()-t0)))
    if status==200:
        d = json.loads(raw)
        if name=='epochal' and d.get('as_of')!=p['boundary']:
            raise ValueError('Unexpected cutoff for '+p['event_id'])
        row.update(state='ok',results=[normalize(p,h) for h in d['results'][:10]])
        if name=='tavily':
            row['credits'] = d['usage']['credits']
        elif name=='exa' and d.get('costDollars'):
            row['usd'] = str(d['costDollars']['total'])
    elif ((name=='exa' and status==403 and 'lookback' in raw)
          or (name=='linkup' and status==400 and 'not available' in raw)):
        row['state'] = 'unavailable'
    else:
        row['state'] = 'error'
    return row


def path_for(folder, p):
    return Path(folder)/p['service']/(p['event_id']+'_'+str(p['day'])+'.json')


def store(folder, row):
    path = path_for(folder,row)
    path.parent.mkdir(exist_ok=True,parents=True)
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(row,ensure_ascii=False),encoding='utf-8')
    temp.replace(path)


def collect(service, folder, split='core', workers=2, execute=False, limit=None, since=None):
    tasks = []
    for p in plan(service,split):
        path = path_for(folder,p)
        if path.exists():
            old = json.loads(path.read_text(encoding='utf-8'))
            if any(old.get(k)!=v for k,v in p.items()):
                raise ValueError('Stale cache '+str(path))
            if old['state'] in ('ok','unavailable'):
                continue
        if since and p['param'][:10]<since:
            continue
        tasks.append(p)
    tasks = tasks[:limit]
    print(service,len(tasks),'pending',flush=True)
    if not execute or not tasks:
        return
    credential(service)
    stop = threading.Event()
    lock = threading.Lock()
    last = [0.0]
    count = [0]

    def run(p):
        for attempt in range(4):
            with lock:
                if stop.is_set():
                    return
                time.sleep(max(0, last[0]+(0.27 if service=='linkup' else 0.18)-time.monotonic()))
                last[0] = time.monotonic()
            try:
                row = fetch(p)
                store(folder,row)
            except Exception:
                stop.set()
                raise
            if row['state']!='error':
                with lock:
                    count[0]+=1
                    if count[0]%20==0 or count[0]==len(tasks):
                        print(service,count[0],len(tasks),flush=True)
                return
            status = row['status']
            print(service,p['event_id'],p['day'],'HTTP',status,flush=True)
            if status not in (0,408,429) and status<500:
                stop.set()
                raise RuntimeError('Provider rejected request. Check plan, region and credentials.')
            time.sleep(2**(attempt+1))
        stop.set()
        raise RuntimeError('Transient errors persisted. Resume with the same arguments.')

    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(run,tasks))


if __name__=='__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('service',choices=URLS)
    ap.add_argument('--split',choices=SIZES,default='core')
    ap.add_argument('--folder',type=Path,default=DATA.parent/'runs')
    ap.add_argument('--workers',type=int,choices=range(1,7),default=2)
    ap.add_argument('--limit',type=int)
    ap.add_argument('--since',type=lambda s:datetime.strptime(s,'%Y-%m-%d').date().isoformat())
    ap.add_argument('--execute',action='store_true')
    args=ap.parse_args()
    collect(**vars(args))
