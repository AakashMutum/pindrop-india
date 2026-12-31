"""Local-only game. Keep locations and guesses server-side until a pin is submitted."""
import json, math, secrets, random, sys, webbrowser
from collections import OrderedDict
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parent
STATIC=ROOT/'public'
PORT=4179
sessions=OrderedDict()
rng=random.SystemRandom()

def distance(a,b):
    y,x=map(math.radians,a)
    v,u=map(math.radians,b)
    h=math.sin((v-y)/2)**2+math.cos(y)*math.cos(v)*math.sin((x-u)/2)**2
    return 12742*math.asin(min(1,math.sqrt(h)))

def deck(cards):
    selected=[]
    creators=set()
    states=set()
    shuffled = cards.copy()
    while shuffled:
        card = shuffled.pop(rng.randrange(len(shuffled)))
        if card['creator'] not in creators and card['state'] not in states:
            selected.append(card)
            states.add(card['state'])
            creators.add(card['creator'])
            if len(selected)==5:return selected
    raise ValueError('Insufficient photo diversity')

def photo(card):
    path = ROOT/'cache'/'test-photos'/(card['id']+'.jpg')
    return path if path.is_file() else ROOT.parent/'photos336'/path.name

class Handler(BaseHTTPRequestHandler):
    def send(self,obj,mime='application/json'):
        data=obj if isinstance(obj,bytes) else json.dumps(obj,allow_nan=False).encode()
        self.send_response(200)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'")
        self.end_headers()
        try:self.wfile.write(data)
        except (ConnectionError, OSError):pass

    def do_GET(self):
        path=urlsplit(self.path).path
        files={'/oxanium.woff2':('oxanium.woff2','font/woff2'),'/':('index.html','text/html; charset=utf-8'),'/game.js':('game.js','text/javascript; charset=utf-8'),'/style.css':('style.css','text/css'),'/map.json':('map.json','application/json')}
        if path in files:
            f,mime=files[path]
            return self.send((STATIC/f).read_bytes(),mime)
        if path=='/report':
            data=load_rounds()
            return self.send(dict(report=data['report'],available=len(data['cards'])))
        if path.startswith('/photo/'):
            s=sessions.get(path[7:])
            if s:return self.send(photo(s).read_bytes(),'image/jpeg')
        self.send_error(404)

    def do_POST(self):
        if self.headers.get('Origin') not in (None,f'http://127.0.0.1:{PORT}',f'http://localhost:{PORT}'):
            return self.send_error(403)
        if self.path=='/start':
            result=[]
            score=[0,0]
            for card in deck(load_rounds()['cards']):
                key=secrets.token_urlsafe(18)
                sessions[key]=dict(card,score=score)
                result.append(dict(key=key,author=card['author']))
            while len(sessions)>500:sessions.popitem(last=False)
            return self.send(result)
        if self.path=='/guess':
            try:
                length=int(self.headers.get('Content-Length','0'))
                if not 0<length<500:raise ValueError
                body=json.loads(self.rfile.read(length))
                row=sessions.get(body['key'])
                lat,lon=map(float,body['pin'])
                if not -90<=lat<=90 or not -180<=lon<=180:raise ValueError
            except (KeyError,TypeError,ValueError,OverflowError):
                return self.send_error(400)
            if not row:return self.send_error(410)
            if 'answer' not in row:
                actual=row['actual']
                row['answer']=dict(city=row['city'],state=row['state'],actual=actual,guess=row['guess'],pin=[lat,lon],
                    player=distance([lat,lon],actual),model=distance(row['guess'],actual))
                answer=row['answer']
                if answer['player']!=answer['model']:
                    row['score'][int(answer['player']>answer['model'])]+=1
                answer.update(id=row['id'],score=row['score'].copy())
            return self.send(row['answer'])
        self.send_error(404)

    def log_message(self,*args):pass

def load_rounds():
    path = ROOT/'rounds.json'
    return read_rounds(path, path.stat().st_mtime_ns)

@lru_cache(maxsize=1)
def read_rounds(path, modified):
    return json.loads(path.read_bytes())

if __name__=='__main__':
    with HTTPServer(('127.0.0.1',PORT),Handler) as server:
        print(f'http://127.0.0.1:{PORT}/',flush=True)
        if '--open' in sys.argv:webbrowser.open(f'http://127.0.0.1:{PORT}/')
        server.serve_forever()
