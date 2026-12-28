"""Build both frozen QuakeBench splits from the USGS catalog, without network access."""
import csv
import datetime as dt
import json
import math
from pathlib import Path
import re
import sys

DATA = Path(__file__).resolve().parent / 'data'
URL = ('https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&starttime=2024-01-01'
       '&endtime=2026-12-20T23:59:59.999&minmagnitude=5&eventtype=earthquake&orderby=time-asc')
MONTHS = 'January February March April May June July August September October November December'.split()
YEARS = (2024, 2025, 2026)
SIZES = {'core': (25, 25, 50), 'extended': (250, 250, 500)}


def write(path, rows):
    with path.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def read(name):
    with (DATA / (name+'.csv')).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def time(t):
    return dt.datetime.fromisoformat(t.replace('Z','+00:00'))


def freeze(path):
    src = json.loads(Path(path).read_text())
    if src['metadata']['url'] != URL:
        raise ValueError('Wrong catalog query')
    rows = []
    for f in src['features']:
        p = f['properties']
        if p['status'] != 'reviewed' or p['type'] != 'earthquake':
            continue
        lon, lat, z = f['geometry']['coordinates']
        origin = dt.datetime.fromtimestamp(p['time']/1000, dt.timezone.utc)
        rows.append(dict(event_id=f['id'], origin=origin.isoformat(timespec='milliseconds').replace('+00:00','Z'),
                         magnitude=p['mag'], mag_type=p['magType'], latitude=lat, longitude=lon,
                         depth_km=z, place=p['place']))
    write(DATA/'catalog.csv', sorted(rows, key=lambda r: (r['origin'],r['event_id'])))


def distance(a, b):
    x, y = (math.radians(float(r['latitude'])) for r in (a,b))
    delta = math.radians(float(a['longitude'])-float(b['longitude']))
    h = math.sin((x-y)/2)**2 + math.cos(x)*math.cos(y)*math.sin(delta/2)**2
    return 12742*math.asin(math.sqrt(min(1,h)))


def region(row):
    place = re.sub(r'^\d+ km [NSEW]+ of |^(The )?20\d\d ', '', row['place'])
    return re.sub(r' Earthquake$', '', place).replace(',', '')


def build():
    catalog = read('catalog')
    overrides = {r['event_id']: r['region'] for r in read('regions')}
    lookup = {r['event_id']:r for r in catalog}
    ordered = sorted(catalog, key=lambda r: (-float(r['magnitude']),r['origin'],r['event_id']))
    selected, outputs = [], {}
    for split, targets in SIZES.items():
        for year, n in zip(YEARS, targets):
            count = sum(r['year']==year for r in selected)
            for r in ordered:
                if count >= n:
                    break
                if int(r['origin'][:4]) != year:
                    continue
                if any(abs((time(s['origin'])-time(r['origin'])).total_seconds()) <= 604800
                       and distance(r,s) <= 300 for s in selected):
                    continue
                eid = r['event_id']
                anchor_id = 'us6000t7zc' if eid == 'us6000t7zp' else eid
                anchor = lookup[anchor_id]['origin']
                month = MONTHS[time(anchor).month-1]
                label = overrides.get(eid, region(r))
                query = f'{label} earthquake {month} {year}'
                if any(s['query']==query and s['anchor'][:10]==anchor[:10] for s in selected):
                    continue
                count += 1
                selected.append(dict(r,year=year,rank=count,anchor_id=anchor_id,anchor=anchor,region=label,
                                     query=query,usgs_url='https://earthquake.usgs.gov/earthquakes/eventpage/'+eid))
            if count != n:
                raise ValueError(f'Insufficient events for {year}')
        outputs[split] = sorted(selected, key=lambda r:r['origin'])
    return outputs


if __name__ == '__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--freeze':
        freeze(sys.argv[2])
    for split, rows in build().items():
        write(DATA/(split+'.csv'),rows)
        print(split,len(rows))
