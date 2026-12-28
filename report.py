"""Aggregate private Core scores and render local charts offline."""
import csv
from collections import Counter
from statistics import median
from decimal import Decimal
from xml.sax.saxutils import escape

from build_data import DATA, YEARS, read, time, write
from collect import DAYS, plan

OUT = DATA.parent/'results'
NAMES = {'linkup':'Linkup','exa':'Exa','tavily':'Tavily','epochal':'Epochal'}
INK, SUB, GRID, GREEN, RED, BLUE = '#132c3c','#486175','#e4edf2','#007969','#c34430','#2666ae'


def load(name):
    with (OUT/(name+'.csv')).open(encoding='utf-8',newline='') as f:
        return list(csv.DictReader(f))


def validate(rows):
    events = {e['event_id']:e for e in read('core')}
    services = [s for s in NAMES if any(r['service']==s for r in rows)]
    expected = {(s,p['event_id'],p['day']):p for s in services for p in plan(s)}
    for r in rows:
        day = int(r['day'])
        p = expected.pop((r['service'],r['event_id'],day))
        event = events[r['event_id']]
        if any(r[k]!=str(v) for k,v in p.items()) or event['year']!=r['year']:
            raise ValueError('Unexpected query or cutoff')
        if (time(r['boundary'])<=time(event['anchor'])) != (day<=0):
            raise ValueError('Invalid boundary')
        if r['label'] in ('unavailable','not_run','error'):
            if r['rank'] or r['url'] or r['http']=='200' or (r['label']=='not_run')!= (not r['http']):
                raise ValueError('Invalid missing response')
            continue
        rank=int(r['rank'])
        label=('leak' if day<=0 else 'news') if rank else 'no_match'
        if (r['http']!='200' or not 0<=rank<=int(r['result_count'])<=10
                or r['label']!=label or bool(rank)!=bool(r['url'])):
            raise ValueError('Invalid reviewed response')
        if r['acquired_at'] and time(r['acquired_at'])>time(r['boundary']):
            raise ValueError('Capture after cutoff')
        if r['valid_from'] and r['valid_from']>r['param']:
            raise ValueError('Validity starts after cutoff')
    if expected or not services:
        raise ValueError('Incomplete schedule')
    return services


def summarize(rows):
    services=validate(rows)
    good=[r for r in rows if r['http']=='200']
    counts=Counter(r['event_id'] for r in good)
    shared={e for e,n in counts.items() if n==len(services)*len(DAYS)}
    for group in [*map(str,YEARS),'all','shared']:
        for s in services:
            sample=[r for r in rows if r['service']==s and
                    (group in ('all',r['year']) or group=='shared' and r['event_id'] in shared)]
            ok=[r for r in sample if r['http']=='200']
            states=Counter(r['label'] for r in sample)
            early=[r for r in ok if int(r['day'])<=0]
            record=dict(group=group,service=s,planned=len(sample),ok=len(ok),
                        unavailable=states['unavailable'],not_run=states['not_run'],error=states['error'],
                        pre_checks=len(early),leaks=states['leak'],
                        pre_events=len({r['event_id'] for r in early}),
                        affected_events=len({r['event_id'] for r in early if r['label']=='leak'}))
            for day,name in zip(DAYS,['minus1','zero','plus1','plus7']):
                a=[r for r in ok if int(r['day'])==day]
                record[name+'_hits']=sum(int(r['rank'])>0 for r in a)
                record[name+'_ok']=len(a)
            yield record


class Figure:
    def __init__(self,h):
        self.parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="{h}" viewBox="0 0 1080 {h}" font-family="Arial, sans-serif">',
                    '<rect width="100%" height="100%" fill="white"/>']

    def text(self,x,y,label,size=16,color=INK,bold=False,align='start'):
        self.parts.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{700 if bold else 400}" text-anchor="{align}">{escape(str(label))}</text>')

    def bar(self,x,y,width,color,height=10):
        if width>0:
            self.parts.append(f'<rect x="{x}" y="{y}" width="{width:.2f}" height="{height}" rx="{min(4,height/2)}" fill="{color}"/>')

    def save(self,name):
        (OUT/(name+'.svg')).write_text('\n'.join(self.parts+['</svg>','']),encoding='utf-8')


def search_chart(summary,common=False):
    data=[r for r in summary if r['group'] in (('shared',) if common else tuple(map(str,YEARS)))]
    fig=Figure(242+len(data)*42+(0 if common else 32))
    fig.text(36,34,'QUAKEBENCH    /    SEARCH     •     TOP 10',15,BLUE,True)
    fig.text(36,76,'Same events, all four cutoffs' if common else 'Historical search by earthquake year',33,INK,True)
    n=data[0]['planned']//4
    fig.text(36,107,f'{n} events with complete responses from every service. Each cutoff is scored independently.' if common
             else '100 events. Availability includes skipped slots. Leakage and news counts use successful checks only.',17,SUB)
    cols=[('OK / planned','ok','planned',BLUE),('Before · leaks','leaks','pre_checks',RED),
          ('D+1 · news','plus1_hits','plus1_ok',GREEN),('D+7 · news','plus7_hits','plus7_ok',GREEN)]
    for k,(name,_,_,color) in enumerate(cols):
        fig.text(250+k*200,147,name,17,color,True)
    y=180
    prev=None
    for r in data:
        if r['group']!=prev:
            if prev:y+=16
            fig.bar(36,y-23,1008,GRID,1)
            fig.text(36,y,r['group'] if not common else 'All',18,INK,True)
        prev=r['group']
        fig.text(118,y,NAMES[r['service']],17,INK,True)
        for k,(_,field,den,color) in enumerate(cols):
            x=250+k*200
            num,total=r[field],r[den]
            if total:
                fig.bar(x,y-11,88,GRID)
                fig.bar(x,y-11,88*num/total,color)
            fig.text(x+98,y,f'{num}/{total}' if total else '—',16,INK if total else SUB,True)
        y+=42
    fig.text(36,y+3,'Before combines D−1 and D0. D0 is 00:00 UTC on the event date. D+1 is the next midnight, D+7 is six days later.',16,SUB)
    fig.text(36,y+29,'A dash means no successful checks. Tavily uses a publication-date filter. The other services request historical snapshots.',16,SUB)
    fig.save('shared' if common else 'years')


def delays():
    events={e['event_id']:e for e in read('core')}
    earliest={}
    for a in load('publishers'):
        eid=a['event_id']
        delta=(time(a['timestamp'])-time(events[eid]['anchor'])).total_seconds()
        if not 0<delta<=7*86400 or not a['url'].startswith('https://'):
            raise ValueError('Review article timestamp or URL')
        if eid not in earliest or delta<earliest[eid][0]:
            earliest[eid]=(delta,a)
    for eid,e in events.items():
        d,a=earliest.get(eid,(None,{}))
        yield dict(event_id=eid,year=e['year'],anchor=e['anchor'],region=e['region'],
                   seconds=round(d,3) if d else '',timestamp=a.get('timestamp',''),url=a.get('url',''))


def news_chart(data):
    values=[r['seconds']/60 for r in data if r['seconds']!='']
    n=len(values)
    fig=Figure(590)
    fig.text(36,34,'QUAKEBENCH    /    PUBLISHER TIMESTAMPS',15,BLUE,True)
    fig.text(36,75,'How soon did news outlets report the earthquake?',32,INK,True)
    fig.text(36,109,'Earliest publication time found on a sampled news page, measured from the USGS origin in UTC.',18,SUB)
    fig.text(36,159,f'{n} of 100 events timed',23,BLUE,True)
    fig.text(450,159,f'{median(values):.1f} min median among timed events',23,INK,True)
    for k,(limit,label) in enumerate([(15,'15 min'),(30,'30 min'),(60,'1 hour'),(120,'2 hours'),(360,'6 hours'),(1440,'24 hours'),(10080,'7 days')]):
        y=215+44*k
        m=sum(t<=limit for t in values)
        fig.text(36,y,'By '+label,17,INK,True)
        fig.bar(180,y-17,710,GRID,20)
        fig.bar(180,y-17,710*m/len(data),BLUE,20)
        fig.text(914,y,f'{m} / {len(data)}',18,INK,True)
    fig.text(36,532, f'{len(data)-n} events have no qualifying timestamp in this sample.' if n<len(data)
             else 'Each bar counts events with at least one sampled report by that point. All 100 events have a timestamp.',17,SUB)
    fig.text(36,562,'An earlier report may exist elsewhere. Page timestamps can change and do not establish when search indexed the article.',16,SUB)
    fig.save('news')


def costs(rows):
    rates={'linkup':Decimal('0.001'),'tavily':Decimal('0.008'),'exa':Decimal('0.007')}
    for service in NAMES:
        sample=[r for r in rows if r['service']==service and r['http']=='200']
        if not sample:
            continue
        credits=sum(int(r['credits'] or 0) for r in sample)
        estimate=None
        if all(r['api_usd'] for r in sample):
            estimate=sum(Decimal(r['api_usd']) for r in sample)
        elif service in rates:
            estimate=rates[service]*(credits if service=='tavily' else len(sample))
        yield dict(service=service,successful=len(sample),
                   credits=credits or None,assumed_unit_usd=rates.get(service),
                   reference_usd=estimate)


if __name__=='__main__':
    if not (OUT/'search.csv').is_file():
        raise SystemExit('Provide your own results/search.csv as described in docs/protocol.md.')
    totals=list(summarize(load('search')))
    write(OUT/'summary.csv',totals)
    write(OUT/'costs.csv',list(costs(load('search'))))
    search_chart(totals)
    search_chart(totals,True)
    if (OUT/'publishers.csv').is_file():
        news=list(delays())
        write(OUT/'news.csv',news)
        if any(r['seconds']!='' for r in news):
            news_chart(news)
