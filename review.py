"""Prepare a private review sheet or export adjudicated rows without response text."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

from build_data import DATA, SIZES, read, write
from collect import URLS, plan, path_for


def public_url(url):
    p = urlsplit(url)
    if p.scheme not in ('https', 'http') or not p.hostname or p.username or p.password:
        raise ValueError('Check evidence URL')
    keys = {'year', 'id', 'v', 'post-id'}
    args = [(k,v) for k,v in parse_qsl(p.query) if k in keys]
    return urlunsplit((p.scheme, p.hostname, p.path, urlencode(args), ''))


def load(folder, p):
    path = path_for(folder, p)
    if not path.exists():
        return dict(p, state='not_run')
    r = json.loads(path.read_text(encoding='utf-8'))
    if any(r[k] != v for k,v in p.items()):
        raise ValueError(f'Plan changed for {path}')
    return r


def digest(r):
    return hashlib.sha256(json.dumps(r, sort_keys=True).encode()).hexdigest()


def prepare(folder, service, split):
    for p in plan(service, split):
        r = load(folder, p)
        yield dict(p, state=r['state'], sha256=digest(r), rank='', note='')


def export(folder, service, split, sheet):
    events = {e['event_id']:e for e in read(split)}
    for p, item in zip(plan(service, split), sheet, strict=True):
        r = load(folder, p)
        if item['sha256'] != digest(r) or any(str(v)!=str(item[k]) for k,v in p.items()):
            raise ValueError('Review and response differ')
        ok = r['state']=='ok'
        rank = int(item['rank']) if ok else None
        if ok and not (r['status']==200 and 0 <= rank <= len(r['results']) <= 10):
            raise ValueError('Invalid rank or status')
        if not ok and item['rank']:
            raise ValueError('No rank for an unavailable result')
        hit = r['results'][rank-1] if rank else {}
        label = r['state']
        if ok:
            label = ('leak' if p['day']<=0 else 'news') if rank else 'no_match'
        yield dict(**p, year=events[p['event_id']]['year'], http=r.get('status'),
                   collected=r.get('collected'),
                   result_count=len(r['results']) if ok else None, label=label, rank=rank,
                   url=public_url(hit['url']) if hit else '', published_at=hit.get('published_at'),
                   valid_from=hit.get('valid_from'), acquired_at=hit.get('acquired_at'),
                   api_usd=r.get('usd'), credits=r.get('credits'), note=item['note'],
                   sha256=item['sha256'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('service', choices=URLS)
    parser.add_argument('--split', choices=SIZES, default='core')
    parser.add_argument('--folder', type=Path, default=DATA.parent/'runs')
    parser.add_argument('--export', action='store_true')
    args = parser.parse_args()
    args.folder.mkdir(exist_ok=True, parents=True)
    name = args.service+'-'+args.split
    sheet = args.folder/(name+'-review.csv')
    if args.export:
        with sheet.open(encoding='utf-8', newline='') as f:
            rows = list(export(args.folder, args.service, args.split, csv.DictReader(f)))
        write(args.folder/(name+'-scores.csv'), rows)
    elif sheet.exists():
        raise FileExistsError(f'Preserve or rename existing review {sheet}')
    else:
        write(sheet,list(prepare(args.folder,args.service,args.split)))


if __name__=='__main__':
    main()
