"""Fit on frozen image embeddings, select by validation photographer, score once on test."""
import csv, json, sys, zipfile
from collections import Counter
from pathlib import Path
import numpy as np

game = Path(__file__).resolve().parents[1]
root = game.parent
cache = game / 'cache'


def km(a,b):
    a,b=np.radians(a),np.radians(b)
    h=np.sin((a[...,0]-b[...,0])/2)**2+np.cos(a[...,0])*np.cos(b[...,0])*np.sin((a[...,1]-b[...,1])/2)**2
    return 12742*np.arcsin(np.sqrt(h.clip(0,1)))


def metadata():
    meta={}
    for split in ('train','test'):
        with (root/f'india_{split}.csv').open(encoding='utf8') as f:
            for row in csv.DictReader(f):
                meta[split+'_'+row['id']]=row
    people=np.random.default_rng(0).permutation(sorted({r['creator_id'] for r in meta.values()}))
    part={p: 'train' if i<.7*len(people) else 'val' if i<.85*len(people) else 'test' for i,p in enumerate(people)}
    return meta,part


def train(meta,part):
    vectors={}
    for file in sorted(cache.glob('*.npz')):
        with np.load(file) as data:
            vectors.update(zip(data['ids'],data['x']))
    assert len(vectors)==len(list((root/'photos336').glob('*.jpg')))
    keys=[k for k,r in meta.items() if r['id'] in vectors and r['creator_id'] and r['region']]
    x=np.stack([vectors[meta[k]['id']] for k in keys]).astype('float64')
    assert np.isfinite(x).all()
    who=np.array([meta[k]['creator_id'] for k in keys])
    regions=np.array([meta[k]['region'] for k in keys])
    coords=np.array([[float(meta[k][v]) for v in ('latitude','longitude')] for k in keys])
    tr,va,te=[np.flatnonzero([part[p]==s for p in who]) for s in ('train','val','test')]
    assert not (set(who[tr]) & set(who[te]) or set(who[va]) & set(who[te]) or set(who[tr]) & set(who[va]))
    cells,idx=np.unique(coords[tr].round(0),axis=0,return_inverse=True)
    centers=np.array([np.median(coords[tr][idx==j],axis=0) for j in range(len(cells))])
    labels,labels_id=np.unique(regions[tr],return_inverse=True)
    target=np.column_stack([np.exp(-km(coords[tr,None],centers[None])/120),np.eye(len(labels))[labels_id]])
    # Tune on people, so a prolific photographer cannot decide the winner.
    def evaluate(sub,pred,names):
        err=km(coords[sub],pred)
        return dict(photos=len(sub),people=len(set(who[sub])),median_km=float(np.median(err)),
            median_km_per_person=float(np.median([np.median(err[who[sub]==p]) for p in sorted(set(who[sub]))])),
            state=float(np.mean(names==regions[sub])),within_200km=float(np.mean(err<200)))
    def predict(sub,weights):
        z=(x[sub]-mean)@weights+bias
        return centers[z[:,:len(cells)].argmax(1)],labels[z[:,len(cells):].argmax(1)]
    mean=x[tr].mean(0)
    X=x[tr]-mean
    gram=X.T@X
    candidates=[]
    for prior in (0,.25,1):
        bias=target.mean(0)*prior
        for penalty in (.1,1,10,100):
            w=np.linalg.solve(gram+penalty*np.eye(gram.shape[0]),X.T@(target-bias))
            metrics=evaluate(va,*predict(va,w))
            candidates.append((metrics['median_km_per_person'],penalty,prior,w,bias))
    val,penalty,prior,w,bias=min(candidates,key=lambda c:c[0])
    np.savez(game/'local-head.npz',mean=mean,weights=w,bias=bias,centers=centers,labels=labels)
    pred,names=predict(te,w)
    top=Counter(regions[tr]).most_common(1)[0][0]
    report=dict(model='CLIP ViT-B/32 + ridge',split='Local subset',train=len(tr),validation=len(va),
        train_people=len(set(who[tr])),val_people=len(set(who[va])),val_median_by_creator=val,
        penalty=penalty,prior=prior,baseline_state=str(top),result=evaluate(te,pred,names),
        no_photo=evaluate(te,np.broadcast_to(np.median(coords[tr],0),pred.shape),top))
    return report, [(keys[i],p) for i,p in zip(te,pred)]


def read_kaggle(path,meta,part):
    import io
    with zipfile.ZipFile(path) as z:
        info=json.loads(z.read('results.json'))
        rows=list(csv.DictReader(io.TextIOWrapper(z.open('guesses.csv'),encoding='utf8')))
    if len(rows)!=info['test_photos'] or len(rows)!=len(set(r['photo'] for r in rows)):
        raise ValueError('Incomplete or duplicate predictions')
    expected={k for k,r in meta.items() if part[r['creator_id']]=='test' and r['region']}
    if {r['photo'] for r in rows}!=expected:
        raise ValueError('Expected full photographer-held-out Kaggle results')
    predictions=[]
    for row in rows:
        k=row['photo']
        p=np.array([float(row['guess_lat']),float(row['guess_lon'])])
        if row['creator']!=meta[k]['creator_id'] or not (5<=p[0]<=39 and 66<=p[1]<=100):
            raise ValueError(k)
        predictions.append((k,p))
    for key in ('result','no_photo'):
        info[key].update(photos=len(rows),people=info['test_people'])
    info['baseline_state']=Counter(meta[k]['region'] for k in sorted(meta)
        if part[meta[k]['creator_id']]=='train' and meta[k]['region']).most_common(1)[0][0]
    info['split']='Full Kaggle test'
    return info,predictions


def export(report,predictions,meta,part):
    cards=[]
    for key,p in predictions:
        r=meta[key]
        assert part[r['creator_id']]=='test'
        filename = f"{r['id']}.jpg"
        if not any((folder/filename).is_file() for folder in (cache/'test-photos',root/'photos336')):
            continue
        cards.append(dict(id=r['id'],city=r['city'],state=r['region'],author=r['creator_username'] or r['creator_id'],
            creator=r['creator_id'],actual=[float(r['latitude']),float(r['longitude'])],guess=list(map(float,p))))
    assert len(cards)>=5 and len(set(r['creator'] for r in cards))>=5
    out=game/'rounds.json'
    out.with_suffix('.tmp').write_text(json.dumps(dict(report=report,cards=cards),allow_nan=False),encoding='utf8')
    out.with_suffix('.tmp').replace(out)
    print(json.dumps(report,indent=2)[:980],len(cards),'playable')


if __name__=='__main__':
    meta,part=metadata()
    export(*(read_kaggle(sys.argv[1],meta,part) if len(sys.argv)>1 else train(meta,part)),meta,part)
