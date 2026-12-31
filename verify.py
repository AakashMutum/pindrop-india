"""Run against the local game server with the project virtual environment."""
import csv, io, json, math, statistics, zipfile
from urllib.request import urlopen
from urllib.error import HTTPError
from tools.train import metadata, read_kaggle
from server import ROOT, distance, photo, deck

def post(route,body):
    with urlopen('http://127.0.0.1:4179/'+route,json.dumps(body).encode(),timeout=5) as response:
        return json.load(response)

data=json.loads((ROOT/'rounds.json').read_bytes())
cards=data['cards']
assert all(photo(c).is_file() for c in cards)
assert len(set(c['id'] for c in cards))==len(cards)
meta,part=metadata()
assert all(part[c['creator']]=='test' for c in cards)
for _ in range(100):
    sample=deck(cards)
    for k in ('state','creator'):
        assert len({c[k] for c in sample})==5
if len(cards)==data['report']['result']['photos']:
    assert len({c['creator'] for c in cards})==data['report']['result']['people']
    assert all(c['author'] for c in cards)
    median=statistics.median(distance(c['actual'],c['guess']) for c in cards)
    assert math.isclose(median,data['report']['result']['median_km'],abs_tol=0.01)
items=post('start',{})
assert len(items)==5 and all(set(c)=={'key','author'} for c in items)
key=items[0]['key']
try:
    post('guess',dict(key=key,pin=[91,77]))
    raise AssertionError('Accepted invalid pin')
except HTTPError as error:
    assert error.code==400
result=post('guess',dict(key=key,pin=[20,80]))
row=next(c for c in cards if c['id']==result['id'])
assert math.isclose(result['player'],distance([20,80],row['actual']))
assert result['guess']==row['guess'] and sum(result['score'])<=1
assert result==post('guess',dict(key=key,pin=[0,0]))
print(len(cards),'held-out photos verified. Deck, score, input and answer lock checks passed.')

# Exercise the full importer schema in memory, with dummy predictions.
rows=[(k,r['creator_id'],20,80) for k,r in meta.items() if r['region'] and part[r['creator_id']]=='test']
archive=io.BytesIO()
out=io.StringIO()
writer=csv.writer(out)
writer.writerow(['photo','creator','guess_lat','guess_lon'])
writer.writerows(rows)
with zipfile.ZipFile(archive,'w') as z:
    z.writestr('guesses.csv',out.getvalue())
    z.writestr('results.json',json.dumps(dict(test_photos=len(rows),test_people=len(set(r[1] for r in rows)),result={},no_photo={})))
info,pred=read_kaggle(archive,meta,part)
assert len(pred)==8212 and info['baseline_state']
print('Kaggle importer fixture passed')
