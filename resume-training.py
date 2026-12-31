# Paste into one new cell in the existing Kaggle session.
import os
from pathlib import Path
work_dir = Path(os.environ.get('WORK', '/kaggle/temp'))
if not (work_dir / 'ph').is_dir() or not all((work_dir / f'india_{s}.csv').is_file() for s in ('train','test')):
    raise RuntimeError('Missing Kaggle cache. Run the fixed notebook instead.')
os.environ['QUICK']='0'


import csv, io, json, os, time, zipfile, urllib.request, concurrent.futures as cf
from collections import Counter, defaultdict
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
from PIL import Image

QUICK = os.environ.get('QUICK') == '1'   # tiny run to check that everything works
MODEL = 'laion/CLIP-ViT-B-32-laion2B-s34B-b79K' if QUICK else 'laion/CLIP-ViT-L-14-laion2B-s32B-b82K'
WORK, OUT = os.environ.get('WORK', '/kaggle/temp'), os.environ.get('OUT', '/kaggle/working')
PH = f'{WORK}/ph'; os.makedirs(PH, exist_ok=True); os.makedirs(OUT, exist_ok=True)
DEV = 'cuda' if torch.cuda.is_available() else 'cpu'
assert QUICK or DEV == 'cuda', 'Turn on the GPU first: right panel, Accelerator, GPU T4 x2'
HF = 'https://huggingface.co/datasets/osv5m/osv5m/resolve/main/'
torch.manual_seed(0); np.random.seed(0); print(DEV, torch.cuda.device_count(), 'GPU')


def india(split):
    f = f'{WORK}/india_{split}.csv'
    if not os.path.exists(f):
        for tries in range(5):
            try:
                rows = [r for r in csv.DictReader(io.TextIOWrapper(urllib.request.urlopen(f'{HF}{split}.csv', timeout=120), 'utf8', newline='')) if r['country'] == 'IN']; break
            except Exception as e: print('trying again', e); time.sleep(20*(tries+1))
        else: raise RuntimeError('could not read the photo list')
        with open(f, 'w', newline='') as o: w = csv.DictWriter(o, rows[0].keys()); w.writeheader(); w.writerows(rows)
    return {f"{split}_{r['id']}": r for r in csv.DictReader(open(f))}
meta = {**india('train'), **india('test')}
print(len(meta), 'photos of India')


from pathlib import Path
folder = Path(PH)
keys = sorted(k for k,r in meta.items() if r['region'] and (folder / (k+'.jpg')).is_file())
print(len(keys), 'photos ready')
if len(keys) != 57129 or len(keys) != len(meta):
    raise RuntimeError('This is not the full cached run. Use the fixed notebook in this session to fetch missing files.')


who = np.array([meta[k]['creator_id'] for k in keys]); state = np.array([meta[k]['region'] for k in keys])
where = np.array([[float(meta[k]['latitude']), float(meta[k]['longitude'])] for k in keys])
people = np.random.default_rng(0).permutation(sorted(set(who))); n = len(people)
part = {p: 'train' if i < .7*n else 'val' if i < .85*n else 'test' for i, p in enumerate(people)}
side = np.array([part[w] for w in who]); tr, va, te = (np.flatnonzero(side == s) for s in ('train', 'val', 'test'))
states = sorted(set(state[tr])); sid = {s: i for i, s in enumerate(states)}; y = np.array([sid.get(s, -1) for s in state])

def km(a, b):
    a, b = np.radians(a), np.radians(b); h = np.sin((a[..., 0]-b[..., 0])/2)**2 + np.cos(a[..., 0])*np.cos(b[..., 0])*np.sin((a[..., 1]-b[..., 1])/2)**2
    return 12742*np.arcsin(np.sqrt(np.clip(h, 0, 1)))

# cut India into areas, smaller where there are more photographers
from sklearn.cluster import KMeans
spots = np.unique(np.c_[where[tr].round(1), np.unique(who[tr], return_inverse=True)[1]], axis=0)[:, :2]
CELLS = KMeans(20 if QUICK else 160, n_init=2, random_state=0).fit(spots).cluster_centers_
near = np.exp(-km(where[:, None], CELLS[None])/75.); near /= near.sum(1, keepdims=True).clip(1e-9)   # nearby areas count as partly right
for s, i in (('train', tr), ('val', va), ('test', te)): print(s, len(i), 'photos', len(set(who[i])), 'photographers')


from torch.utils.data import Dataset, DataLoader
from torchvision import transforms as T
import transformers; from transformers import CLIPConfig, CLIPVisionModelWithProjection
NORM = T.Compose([T.ToTensor(), T.Normalize([.4815, .4578, .4082], [.2686, .2613, .2758])])
# no mirror flips: that would turn signs and the side of the road around
AUG = T.Compose([T.RandomResizedCrop(224, (.5, 1), (.8, 1.25), T.InterpolationMode.BICUBIC), T.ColorJitter(.3, .3, .3, .05), T.RandomGrayscale(.05), NORM])
PLAIN = T.Compose([T.Resize(224, T.InterpolationMode.BICUBIC), T.CenterCrop(224), NORM])
class Photos(Dataset):
    def __init__(s, idx, tf): s.idx, s.tf = idx, tf
    def __len__(s): return len(s.idx)
    def __getitem__(s, j): i = s.idx[j]; return s.tf(Image.open(f'{PH}/{keys[i]}.jpg').convert('RGB')), i

class Guesser(nn.Module):
    def __init__(s):
        super().__init__()
        config = CLIPConfig.from_pretrained(MODEL)
        d = config.projection_dim
        config.vision_config.projection_dim = d
        s.clip, info = CLIPVisionModelWithProjection.from_pretrained(
            MODEL, config=config.vision_config, output_loading_info=True
        )
        if info.get("mismatched_keys") or info.get("missing_keys"):
            raise RuntimeError(f"Incomplete vision checkpoint: {info.get('missing_keys')}, {info.get('mismatched_keys')}")
        print("vision projection", tuple(s.clip.visual_projection.weight.shape))
        s.drop = nn.Dropout(.2); s.cell, s.state = nn.Linear(d, len(CELLS)), nn.Linear(d, len(states))
    def forward(s, x): z = s.drop(F.normalize(s.clip(x).image_embeds.float(), dim=1)*10); return s.cell(z), s.state(z)
net = Guesser()
blocks = net.clip.vision_model.encoder.layers; OPEN = 2 if QUICK else 8
for p in net.clip.parameters(): p.requires_grad = False
groups = [dict(params=[*net.cell.parameters(), *net.state.parameters()], lr=1e-3)]
for depth, b in enumerate(reversed(blocks[-OPEN:])):
    for p in b.parameters(): p.requires_grad = True
    groups.append(dict(params=list(b.parameters()), lr=2e-5*.8**depth))
rest = [*net.clip.vision_model.post_layernorm.parameters(), *net.clip.visual_projection.parameters()]
for p in rest: p.requires_grad = True
groups.append(dict(params=rest, lr=2e-5)); net.to(DEV)
run = nn.DataParallel(net) if torch.cuda.device_count() > 1 else net
amp = lambda: torch.autocast(DEV, torch.float16 if DEV == 'cuda' else torch.bfloat16)

def pick(rng, cap=60, top=16000):   # no photographer or state gets to dominate a round
    by = defaultdict(list); [by[who[i]].append(i) for i in rng.permutation(tr)]
    i = np.array([j for v in by.values() for j in v[:cap]]); c = Counter(state[i]); w = np.array([c[s]**-.5 for s in state[i]])
    return rng.choice(i, min(top, len(i)), replace=False, p=w/w.sum())

@torch.no_grad()
def guess(idx):
    net.eval(); A, B = [], []
    for x, _ in DataLoader(Photos(idx, PLAIN), 64, num_workers=min(4, os.cpu_count() or 1)):
        with amp(): c, s = run(x.to(DEV))
        A.append(c.float().softmax(1).cpu()); B.append(s.float().softmax(1).cpu())
    return torch.cat(A).numpy(), torch.cat(B).numpy()
SPREAD = np.exp(-km(CELLS[:, None], CELLS[None])/150.)
def spot(c): return CELLS[(c@SPREAD).argmax(1)]   # the area with the most belief in and around it

def score(idx, c, s):
    d = km(spot(c), where[idx]); o = np.argsort(-s, 1); ok = o[:, 0] == y[idx]; t3 = (o[:, :3] == y[idx][:, None]).any(1); w = who[idx]
    each = lambda v, f: np.array([f(v[w == p]) for p in sorted(set(w))])
    return dict(state=ok.mean(), state_top3=t3.mean(), state_per_person=each(ok, np.mean).mean(), median_km=np.median(d), median_km_per_person=np.median(each(d, np.median)), within_200km=(d < 200).mean())


EPOCHS = 1 if QUICK else 10; BS = 16 if QUICK else 48; rng = np.random.default_rng(1)
per = len(pick(np.random.default_rng(0)))//BS; per = min(per, 4) if QUICK else per; total = EPOCHS*per
opt = torch.optim.AdamW(groups, weight_decay=.05); sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda i: min(1, (i+1)/(.05*total+1))*(.5+.5*np.cos(np.pi*min(1, i/total))))
scaler = torch.amp.GradScaler(DEV, enabled=DEV == 'cuda'); NEAR = torch.tensor(near, dtype=torch.float32); Y = torch.tensor(y); log = []; best = 1e9
small = va if not QUICK else va[:64]
for ep in range(EPOCHS):
    net.train(); t = time.time(); L = []
    for k, (x, i) in enumerate(DataLoader(Photos(pick(rng), AUG), BS, shuffle=True, num_workers=min(4, os.cpu_count() or 1), drop_last=True)):
        if k >= per: break
        with amp(): c, s = run(x.to(DEV))
        loss = F.cross_entropy(c.float(), NEAR[i].to(DEV)) + .5*F.cross_entropy(s.float(), Y[i].to(DEV), label_smoothing=.1)
        opt.zero_grad(); scaler.scale(loss).backward(); scaler.unscale_(opt); nn.utils.clip_grad_norm_([p for g in groups for p in g['params']], 1.); scaler.step(opt); scaler.update(); sched.step(); L.append(loss.item())
    m = score(small, *guess(small)); log.append({'epoch': ep+1, 'loss': np.mean(L), **m}); print(f"round {ep+1}  loss {np.mean(L):.3f}  " + '  '.join(f'{k} {v:.3g}' for k, v in m.items()) + f'  {time.time()-t:.0f}s', flush=True)
    if m['median_km_per_person'] < best: best = m['median_km_per_person']; torch.save({k: v.half() if v.is_floating_point() else v for k, v in net.state_dict().items()}, f'{WORK}/best.pt')


net.load_state_dict({k: v.float() if v.is_floating_point() else v for k, v in torch.load(f'{WORK}/best.pt', map_location='cpu').items()}); net.to(DEV)
idx = te if not QUICK else te[:64]; c, s = guess(idx); mine = score(idx, c, s)
top = Counter(state[tr]).most_common(3); mid = np.median(where[tr], 0); d0 = km(mid[None], where[idx]); w = who[idx]
base = dict(state=(state[idx] == top[0][0]).mean(), state_top3=np.isin(state[idx], [a for a, _ in top]).mean(), median_km=np.median(d0), median_km_per_person=np.median([np.median(d0[w == p]) for p in set(w)]), within_200km=(d0 < 200).mean())
print('model         ', {k: round(float(v), 3) for k, v in mine.items()}); print('no photo guess', {k: round(float(v), 3) for k, v in base.items()})
o = np.argsort(-s, 1); g = spot(c); d = km(g, where[idx])
per_state = {a: dict(photos=int((state[idx] == a).sum()), people=len(set(w[state[idx] == a])), right=float((o[state[idx] == a, 0] == sid.get(a, -2)).mean()), median_km=float(np.median(d[state[idx] == a]))) for a in sorted(set(state[idx]))}
json.dump(dict(model=MODEL, test_photos=len(idx), test_people=len(set(w)), result={k: float(v) for k, v in mine.items()}, no_photo={k: float(v) for k, v in base.items()}, per_state=per_state, rounds=[{k: float(v) for k, v in r.items()} for r in log]), open(f'{OUT}/results.json', 'w'), indent=1)
with open(f'{OUT}/guesses.csv', 'w', newline='') as f:
    q = csv.writer(f); q.writerow('photo creator true_state lat lon guess_lat guess_lon km state1 p1 state2 p2 state3 p3'.split())
    for j, i in enumerate(idx): q.writerow([keys[i], who[i], state[i], *where[i], *g[j].round(4), round(d[j], 1), *[v for a in o[j, :3] for v in (states[a], round(float(s[j, a]), 3))]])
with zipfile.ZipFile(f'{OUT}/india_result.zip', 'w', zipfile.ZIP_DEFLATED) as z: [z.write(f'{OUT}/{n}', n) for n in ('results.json', 'guesses.csv')]
import shutil; shutil.copy(f'{WORK}/best.pt', f'{OUT}/model.pt')
print('done. download india_result.zip. model.pt stays here in case we need it later')

if not QUICK:
    with zipfile.ZipFile(f'{OUT}/pindrop_data.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
        for split in ('train', 'test'):
            archive.write(f'{WORK}/india_{split}.csv', f'india_{split}.csv')
        for i in np.random.default_rng(42).permutation(idx)[:1000]:
            k = keys[i]
            archive.write(f'{PH}/{k}.jpg', f"photos336/{meta[k]['id']}.jpg")
    print('Optional game data for a fresh checkout: pindrop_data.zip')
