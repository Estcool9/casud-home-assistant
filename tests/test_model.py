import json
from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'custom_components'/'casud'))
from engine import source,model

CONF={'query':'TEST','street':'RUE TEST','commune':'Tampon','sector':'Tampon-D'}
PDF='https://www.casud.re/sites/default/files/calendriers/A4-Calendrier-de-collecte-Tampon-2026-Secteur-D.pdf'
PDF27=PDF.replace('2026','2027')
NOW=datetime(2026,12,9,4,tzinfo=model.TZ)

def row(street,city,detail,*links):
    return ('<div class="views-field-field-adresse-nom"><span class="field-content">'+street+', '+city+'<br /><small>'+detail+'</small></span></div>'
            '<div class="views-field-field-adresse-secteur-1"><span class="field-content">'+''.join(f'<a href="{u}">Secteur</a>' for u in links)+'</span></div>')

def search(*links):
    return json.dumps([{'data':row('RUE TEST','Tampon','test',*links)}]).encode()

def dates(year):
    return {'OM':[f'{year}-12-09',f'{year}-12-17'],'CS':[f'{year}-12-11',f'{year}-12-26'],'DV':[f'{year}-12-14'],'EN':[f'{year}-12-09']}

class Tests(unittest.TestCase):
    def test_exact_sector(self):
        self.assertEqual(source.discover(CONF,get=lambda _:search(PDF)),{2026:PDF})
        with self.assertRaises(ValueError):source.discover(CONF,get=lambda _:search(PDF.replace('Secteur-D','Secteur-G')))
        with self.assertRaises(ValueError):source.discover(CONF,get=lambda _:search(PDF.replace('www.casud.re','example.org')))
    def test_selection_of_street_segment(self):
        result=[{'data':row('RUE TEST','Tampon','from 1 to 50',PDF)+row('RUE TEST','Tampon','from 51 to 100',PDF.replace('Secteur-D','Secteur-G'))+row('RUE TEST','Saint-Joseph','test',PDF.replace('Tampon','Saint-Joseph'))}]
        rows=source.matches(result,'Tampon');self.assertEqual(len(rows),2)
        self.assertEqual(len({r['key'] for r in rows}),2)
        self.assertEqual({r['sector'] for r in rows},{'Tampon-D','Tampon-G'})
        chosen=next(r for r in rows if r['sector']=='Tampon-D');config={**CONF,'key':chosen['key']}
        self.assertEqual(source.discover(config,get=lambda _:json.dumps(result).encode()),{2026:PDF})
        with self.assertRaises(ValueError):source.discover(config,get=lambda _:search(PDF))
    def test_ambiguous_same_sector(self):
        payload=[{'data':row('RUE TEST','Tampon','first',PDF)+row('RUE TEST','Tampon','second',PDF)}]
        with self.assertRaises(ValueError):source.discover(CONF,get=lambda _:json.dumps(payload).encode())
    def test_cache_rollover_failure_and_recovery(self):
        with TemporaryDirectory() as td:
            path=Path(td)/'schedule.json'
            def run(links,body,now=NOW,parser=lambda b,y,s:dates(y)):
                return source.update(CONF,path,get=lambda url:search(*links) if url.startswith(source.SEARCH) else body,parser=parser,now=now,delay=0)
            a=run([PDF],b'one');self.assertEqual(a['status'],'missing_next');self.assertEqual(len(model.events(a)),6)
            b=run([PDF],b'one',NOW+timedelta(days=1),parser=lambda *args:self.fail('unchanged PDF reparsed'))
            self.assertEqual(a['revision'],b['revision']);self.assertEqual(a['years']['2026']['changed_at'],b['years']['2026']['changed_at'])
            def broken(*args):raise ValueError('bad_pdf')
            c=run([PDF],b'bad',NOW+timedelta(days=1),broken);self.assertEqual(c['status'],'error');self.assertEqual(c['years'],b['years']);self.assertEqual(c['last_success'],b['last_success'])
            d=run([PDF,PDF27],b'two',NOW+timedelta(days=2));self.assertEqual(d['status'],'ok');self.assertEqual(set(d['years']),{'2026','2027'})
            e=run([PDF27],b'two',datetime(2027,1,1,tzinfo=model.TZ));self.assertEqual(set(e['years']),{'2026','2027'});self.assertEqual(model.health(e,datetime(2027,1,1,tzinfo=model.TZ)),'ok')
            self.assertTrue(all(x[0].year==2027 for x in model.events(e,date(2027,1,1))))
    def test_new_year_survives_retired_old_pdf(self):
        with TemporaryDirectory() as td:
            path=Path(td)/'schedule.json'
            old=source.update(CONF,path,get=lambda url:search(PDF) if url.startswith(source.SEARCH) else b'old',parser=lambda b,y,s:dates(y),now=NOW,delay=0)
            def get(url):
                if url.startswith(source.SEARCH):return search(PDF27)
                if url==PDF:raise OSError('retired')
                return b'new'
            new=source.update(CONF,path,get=get,parser=lambda b,y,s:dates(y),now=NOW,delay=0)
            self.assertEqual(new['status'],'error');self.assertEqual(new['years']['2026'],old['years']['2026']);self.assertIn('2027',new['years']);self.assertIn('2026',new['error'])
    def test_changed_dates_archive(self):
        with TemporaryDirectory() as td:
            path=Path(td)/'schedule.json'
            a=source.update(CONF,path,get=lambda url:search(PDF) if url.startswith(source.SEARCH) else b'old',parser=lambda b,y,s:dates(y),now=NOW,delay=0)
            updated=dates(2026);updated['CS']=['2026-12-11','2026-12-27']
            b=source.update(CONF,path,get=lambda url:search(PDF) if url.startswith(source.SEARCH) else b'new',parser=lambda b,y,s:updated,now=NOW+timedelta(days=1),delay=0)
            self.assertNotEqual(a['revision'],b['revision']);history=list((path.parent/'archive').glob('*.json'));self.assertEqual(len(history),1);self.assertEqual(json.loads(history[0].read_text())['record'],a['years']['2026'])
    def data(self):
        return {'schema':1,'sector':'Tampon-D','years':{'2026':{'pdf':PDF,'dates':dates(2026),'changed_at':NOW.isoformat()}},'last_success':NOW.isoformat()}
    def test_calendar(self):
        data=self.data();model.validate(data,'Tampon-D');rows=model.events(data,date(2026,12,9),date(2026,12,27));self.assertEqual(len(rows),6);self.assertEqual([x[0] for x in rows if x[1]=='CS'],[date(2026,12,11),date(2026,12,26)])
        self.assertEqual(len([r for r in rows if r[0]==date(2026,12,9)]),2);feed=model.ical(data);self.assertEqual(feed.count('BEGIN:VEVENT'),6);self.assertEqual(len(set(x for x in feed.splitlines() if x.startswith('UID:'))),6);self.assertEqual(feed,model.ical(data));self.assertIn('DTSTART;VALUE=DATE:20261226',feed);self.assertTrue(all(len(x.encode())<=75 for x in feed.splitlines()));self.assertEqual(model.health(data,NOW),'missing_next');self.assertEqual(model.health(data,NOW+timedelta(days=2)),'stale')
    def test_completion_updates_same_event(self):
        data=self.data();key=model.uid(data,date(2026,12,9),'OM');old=model.ical(data);done=model.ical(data,{key:{'done':True,'changed_at':(NOW+timedelta(hours=1)).isoformat()}})
        self.assertIn('SUMMARY:✓ Poubelle verte',done);self.assertEqual(old.count('BEGIN:VEVENT'),done.count('BEGIN:VEVENT'));self.assertEqual([x for x in old.splitlines() if x.startswith('UID:')],[x for x in done.splitlines() if x.startswith('UID:')]);self.assertEqual([x for x in old.splitlines() if x.startswith('DTSTART')],[x for x in done.splitlines() if x.startswith('DTSTART')]);self.assertNotIn('SUMMARY:✓',model.ical(data))
        undone=model.ical(data,{key:{'done':False,'changed_at':(NOW+timedelta(hours=2)).isoformat()}});self.assertNotIn('SUMMARY:✓',undone)
    def test_reject_empty_and_duplicate(self):
        data=self.data();data['years']['2026']['dates']['CS']=[]
        with self.assertRaises(ValueError):model.validate(data,'Tampon-D')
        data['years']['2026']['dates']['CS']=['2026-12-11']*2
        with self.assertRaises(ValueError):model.validate(data,'Tampon-D')
    def test_year_and_sector_url(self):
        self.assertEqual(source.link_identity(PDF),(2026,'Tampon-D'))
        self.assertEqual(source.link_identity(PDF.replace('Tampon','Entre-Deux')),(2026,'Entre-Deux-D'))
        for url in (PDF.replace('https:','http:'),PDF+'?secret=bad',PDF.replace('www.casud.re','example.org')):
            with self.assertRaises(ValueError):source.link_identity(url)

if __name__=='__main__':unittest.main()
