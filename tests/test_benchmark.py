import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import build_data as data
import collect
import report
import review


class TestData(unittest.TestCase):
    def test_splits(self):
        core = data.read('core')
        extended = data.read('extended')
        for name, rows in [('core',core),('extended',extended)]:
            self.assertEqual(len(rows),len(set(r['event_id'] for r in rows)))
            self.assertEqual(len(rows),len(set((r['query'],r['anchor'][:10]) for r in rows)))
            self.assertEqual(Counter(int(r['year']) for r in rows),
                             dict(zip(data.YEARS,data.SIZES[name])))
            self.assertTrue(all(r['region'] and r['origin'].startswith(r['year']) for r in rows))
        indexed={r['event_id']:r for r in extended}
        self.assertTrue(all(indexed[r['event_id']]==r for r in core))

    def test_rebuild(self):
        with tempfile.TemporaryDirectory() as folder:
            for name,rows in data.build().items():
                path=Path(folder)/(name+'.csv')
                data.write(path,rows)
                self.assertEqual(path.read_bytes(),(data.DATA/path.name).read_bytes())

    def test_dates(self):
        for service in collect.URLS:
            p=list(collect.plan(service))
            self.assertEqual(len(p),400)
            self.assertEqual(p[1]['boundary'],'2024-01-01T00:00:00Z')
            self.assertEqual(p[1]['param'], '2023-12-31' if service in ('tavily','linkup') else
                             '2024-01-01' if service=='exa' else p[1]['boundary'])
            self.assertEqual(p[0]['query'],p[3]['query'])

    @patch('collect.fetch',side_effect=AssertionError('Unexpected network request'))
    def test_dry_run(self,fetch):
        with tempfile.TemporaryDirectory() as folder:
            collect.collect('exa',folder,limit=1)
        fetch.assert_not_called()

    def test_no_unreviewed_labels(self):
        with tempfile.TemporaryDirectory() as folder:
            sheet=list(review.prepare(folder,'exa','core'))
            p=next(collect.plan('exa'))
            collect.store(folder,dict(p,status=200,state='ok',results=[]))
            with self.assertRaises(ValueError):
                list(review.export(folder,'exa','core',sheet))
            sheet=list(review.prepare(folder,'exa','core'))
            sheet[0]['rank']='0'
            result=list(review.export(folder,'exa','core',sheet))
            self.assertEqual(result[0]['label'],'no_match')
            self.assertEqual(result[1]['label'],'not_run')

    def test_synthetic_scores(self):
        rows=[]
        events=data.read('core')
        for i,p in enumerate(collect.plan('exa')):
            rows.append(dict(p,day=str(p['day']),year=events[i//4]['year'],
                             http='200' if i==0 else '',rank='0' if i==0 else '',
                             result_count='0' if i==0 else '',url='',valid_from='',acquired_at='',
                             label='no_match' if i==0 else 'not_run'))
        summary={r['group']:r for r in report.summarize(rows)}
        self.assertEqual(summary['all']['ok'],1)
        self.assertEqual(summary['all']['pre_checks'],1)
        self.assertEqual(summary['all']['leaks'],0)
        self.assertEqual(summary['shared']['planned'],0)
        with self.assertRaises(ValueError):
            report.validate(rows[:-1])

    def test_synthetic_timing(self):
        event=data.read('core')[0]
        article=dict(event_id=event['event_id'],url='https://example.org/article',
                     timestamp=event['anchor'][:10]+'T12:00:00Z')
        with patch('report.load',return_value=[article]):
            rows=list(report.delays())
        self.assertGreater(rows[0]['seconds'],0)
        self.assertEqual(rows[1]['seconds'],'')


if __name__=='__main__':
    unittest.main()
