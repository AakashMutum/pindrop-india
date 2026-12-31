'use strict'
const $ = id => document.getElementById(id)
const map=$('map'), ctx=map.getContext('2d'), photo=$('photo'), viewer=$('viewer')
const clamp=(v,min,max)=>Math.max(min,Math.min(max,v))
const km=n=>Math.round(n).toLocaleString('en-IN')+' km'
let cards=[], index=0, historyRows=[], pin, answer, busy=false, report, paths
let w,h,s,lat,lon,zoom
function home(){lat=22; lon=82.6; zoom=1; draw()}
const point=([y,x])=>[w/2+(x-lon)*s*.93,h/2+(lat-y)*s]
const coords=(x,y)=>[lat+(h/2-y)/s,lon+(x-w/2)/(s*.93)]
const cities=[
 [28.61,77.21,'Delhi'],[19.08,72.88,'Mumbai'],[12.97,77.59,'Bengaluru'],[22.57,88.36,'Kolkata'],
 [17.39,78.49,'Hyderabad'],[26.14,91.74,'Guwahati'],[34.08,74.8,'Srinagar'],
 [13.08,80.27,'Chennai'],[23.02,72.57,'Ahmedabad'],[23.26,77.41,'Bhopal'],[26.85,80.95,'Lucknow'],
 [9.93,76.27,'Kochi'],[26.91,75.79,'Jaipur'],[21.15,79.09,'Nagpur'],[20.3,85.82,'Bhubaneswar'],
 [30.73,76.78,'Chandigarh'],[15.49,73.83,'Panaji'],[25.6,85.13,'Patna'],[18.52,73.86,'Pune'],
 [27.34,88.61,'Gangtok'],[23.34,85.31,'Ranchi'],[26.24,73.02,'Jodhpur'],[11.01,76.96,'Coimbatore'],
 [17.69,83.22,'Visakhapatnam'],[24.81,93.94,'Imphal'],[25.32,83,'Varanasi'],[30.32,78.03,'Dehradun']]
function rings(polys){
 const path=new Path2D()
 for(const ring of polys){
  path.moveTo(...ring[0])
  for(let i=1;i<ring.length;i++)path.lineTo(...ring[i])
  path.closePath()
 }
 return path
}
function dot(p,r,color,border,line){
 ctx.beginPath();ctx.arc(...p,r,0,Math.PI*2)
 ctx.fillStyle=color;ctx.fill()
 ctx.lineWidth=line;ctx.strokeStyle=border;ctx.stroke()
}
function draw(){
 if(!paths||!zoom)return
 const d=devicePixelRatio||1
 w=map.clientWidth;h=map.clientHeight
 if(!w||!h)return
 if(map.width!==Math.round(w*d)||map.height!==Math.round(h*d)){
  map.width=Math.round(w*d);map.height=Math.round(h*d)
 }
 s=Math.min((w-18)/30,(h-26)/32)*zoom
 const origin=point([0,0])
 ctx.setTransform(d,0,0,d,0,0)
 ctx.fillStyle='#010402';ctx.fillRect(0,0,w,h)
 ctx.strokeStyle='#12ff1233';ctx.lineWidth=1;ctx.beginPath()
 const spacing=5*s/Math.pow(2,Math.floor(Math.log2(zoom)))
 for(let x=origin[0]%(spacing*.93);x<w;x+=spacing*.93){ctx.moveTo(x,0);ctx.lineTo(x,h)}
 for(let y=origin[1]%spacing;y<h;y+=spacing){ctx.moveTo(0,y);ctx.lineTo(w,y)}
 ctx.stroke()
 ctx.setTransform(s*.93*d,0,0,-s*d,origin[0]*d,origin[1]*d)
 ctx.lineJoin='round'
 for(const [path,fill,edge] of [[paths.world,'#041204','#144b13'],[paths.states,'#073008','#00b824']]){
  ctx.fillStyle=fill;ctx.fill(path,'evenodd')
  ctx.strokeStyle=edge;ctx.lineWidth=.9/s;ctx.stroke(path)
 }
 ctx.setTransform(d,0,0,d,0,0)
 ctx.textAlign='center';ctx.font='12px Arial, sans-serif';ctx.fillStyle='#6aaf72'
 for(const [y,x,t] of [[14,68,'Arabian Sea'],[14,88,'Bay of Bengal']])ctx.fillText(t,...point([y,x]))
 ctx.font='600 '+(h<350?10:12)+'px Arial, sans-serif'
 const used=[]
 for(const city of cities.slice(0,zoom<1.45?13:cities.length)){
  const [x,y]=point(city),t=city[2],tw=ctx.measureText(t).width
  if(x<0||x>w||y<0||y>h)continue
  const tx=clamp(x,tw/2+4,w-tw/2-4),ty=y-6
  if(used.some(([a,b,c])=>Math.abs(tx-a)<(tw+c)/2+5&&Math.abs(ty-b)<19))continue
  used.push([tx,ty,tw])
  dot([x,y],2.3,'#2eff32','#122f22',1)
  ctx.strokeStyle='#001800';ctx.lineWidth=3;ctx.strokeText(t,tx,ty)
  ctx.fillStyle='#edfff4';ctx.fillText(t,tx,ty)
 }
 const unit=111.2*Math.cos(lat*Math.PI/180)/(s*.93)
 const length=[1000,500,200,100,50,20,10,5].find(n=>n/unit<85)||5
 $('scale').style.width=length/unit+'px';$('scale').textContent=length+' km'
 if(answer){
  const target=point(answer.actual)
  ctx.setLineDash([5,4]);ctx.lineWidth=2;ctx.strokeStyle='#c8ffdb'
  for(const p of [answer.pin,answer.guess]){
   ctx.beginPath();ctx.moveTo(...target);ctx.lineTo(...point(p));ctx.stroke()
  }
  ctx.setLineDash([])
  for(const [p,c,r] of [[answer.pin,'#17ff28',9],[answer.guess,'#ff3030',8],[answer.actual,'#fff',7]]){
   dot(point(p),r,c,'#031009',2.5)
  }
 }else if(pin){
  const [x,y]=point(pin)
  ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x-8,y-14);ctx.lineTo(x+8,y-14);ctx.closePath()
  ctx.fillStyle='#17ff28';ctx.fill();dot([x,y-18],11,'#17ff28','#06170b',2);dot([x,y-18],3,'#06170b','#06170b',1)
 }
}
function showGuesses(){
 const points=[answer.pin,answer.guess,answer.actual]
 const bounds=i=>{
  const values=points.map(p=>p[i])
  return [Math.min(...values),Math.max(...values)]
 }
 const [south,north]=bounds(0),[west,east]=bounds(1)
 lat=(north+south)/2;lon=(west+east)/2
 const base=Math.min((w-18)/30,(h-26)/32)
 zoom=clamp(Math.min((w-138)/(.93*(east-west)),(h-118)/(north-south))/base,1,12)
 if(zoom===1)home()
 else draw()
}
function magnify(f,x=w/2,y=h/2){
 const old=coords(x,y)
 zoom=clamp(zoom*f,1,24);s=Math.min((w-18)/30,(h-26)/32)*zoom
 const next=coords(x,y)
 lat=clamp(lat+old[0]-next[0],5,38);lon=clamp(lon+old[1]-next[1],66,99)
 draw()
}
function place([y,x]){
 if(answer||busy||!cards.length)return
 pin=[clamp(y,5,38),clamp(x,66,99)]
 $('submit').disabled=false
 $('hint').classList.add('coords')
 $('hint').textContent=pin[0].toFixed(2)+'° N  ·  '+pin[1].toFixed(2)+'° E'
 draw()
}
function gestures(el,pan,tap,scroll){
 let down
 el.onpointerdown=e=>{
  el.setPointerCapture(e.pointerId)
  down={x:e.clientX,y:e.clientY,moved:false}
 }
 el.onpointermove=e=>{
  if(!down)return
  const dx=e.clientX-down.x,dy=e.clientY-down.y
  if(down.moved||Math.hypot(dx,dy)>4){
   pan(dx,dy);down={x:e.clientX,y:e.clientY,moved:true}
  }
 }
 el.onpointerup=e=>{if(down&&!down.moved)tap(e.offsetX,e.offsetY);down=null}
 el.onpointercancel=()=>down=null
 el.onwheel=e=>{e.preventDefault();scroll(e.deltaY>0?.8:1.25,e.offsetX,e.offsetY)}
}
gestures(map,(dx,dy)=>{
 lat=clamp(lat+dy/s,5,38);lon=clamp(lon-dx/(s*.93),66,99);draw()
},(x,y)=>place(coords(x,y)),magnify)
$('plus').onclick=()=>magnify(1.6)
$('minus').onclick=()=>magnify(1/1.6)
$('reset').onclick=home
map.onkeydown=e=>{
 const dir={ArrowLeft:[0,-1],ArrowRight:[0,1],ArrowUp:[1,0],ArrowDown:[-1,0]}[e.key]
 if(dir){
  e.preventDefault()
  place(dir.map((k,i)=>(pin||[lat,lon])[i]+k*8/s))
 }
 if(e.key==='+')magnify(1.5)
 if(e.key==='-')magnify(1/1.5)
 if(e.key==='Enter')$('submit').click()
}
let mode='cover',z=1,px=0,py=0
function sizePhoto(){
 if(!photo.naturalWidth)return
 const W=viewer.clientWidth,H=viewer.clientHeight
 const ratio=(mode==='cover'?Math.max:Math.min)(W/photo.naturalWidth,H/photo.naturalHeight)*z
 const X=photo.naturalWidth*ratio,Y=photo.naturalHeight*ratio
 const dx=Math.max(0,(X-W)/2),dy=Math.max(0,(Y-H)/2)
 px=clamp(px,-dx,dx);py=clamp(py,-dy,dy)
 photo.style.width=X+'px';photo.style.height=Y+'px'
 photo.style.transform='translate(-50%,-50%) translate('+px+'px,'+py+'px)'
}
function frame(m){mode=m;z=1;px=py=0;sizePhoto()}
function zoomPhoto(f){z=clamp(z*f,1,6);sizePhoto()}
gestures(viewer,(dx,dy)=>{px+=dx;py+=dy;sizePhoto()},()=>{},zoomPhoto)
$('in').onclick=()=>zoomPhoto(1.35)
$('out').onclick=()=>zoomPhoto(1/1.35)
$('fit').onclick=()=>frame(mode==='cover'||z>1?'fit':'cover')
$('expand').onclick=()=>{
 const big=viewer.parentElement.classList.toggle('big')
 $('expand').setAttribute('aria-label',big?'Collapse photo':'Expand photo')
 frame(big?'fit':'cover')
}
document.fonts.ready.then(draw)
$('mapSize').onclick=()=>{
 const big=$('mapbox').parentElement.classList.toggle('big')
 $('mapSize').setAttribute('aria-label',big?'Collapse map':'Expand map')
 $('mapSize').title=big?'Collapse map (M)':'Expand map (M)'
}
document.addEventListener('keydown',e=>{
 if($('modal').open||e.ctrlKey||e.altKey||e.metaKey)return
 const largeMap=$('mapbox').parentElement.classList.contains('big')
 if((e.key==='m'&&!viewer.parentElement.classList.contains('big'))||(largeMap&&e.key==='Escape'))$('mapSize').click()
 if(largeMap)return
 if(!$('modal').open&&(e.key==='f'||(e.key==='Escape'&&viewer.parentElement.classList.contains('big'))))$('expand').click()
})
new ResizeObserver(draw).observe(map)
new ResizeObserver(sizePhoto).observe(viewer)

async function request(url,body){
 const response=await fetch(url,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})
 if(!response.ok)throw Error('Request failed: '+response.status)
 return response.json()
}
function status(){
 const score=historyRows.at(-1)?.score || [0,0]
 $('you').textContent=score[0]
 $('ai').textContent=score[1]
 $('progress').innerHTML=cards.map((_,i)=>{
  const r=historyRows[i]
  const cls=r?(r.player<r.model?'win':r.player>r.model?'lose':'tie'):i===index?'now':''
  return '<i class="'+cls+'"></i>'
 }).join('')
}
async function next(){
 answer=pin=null
 const card=cards[index]
 $('round').textContent='ROUND 0'+(index+1)+' / 05'
 $('title').innerHTML='Where in <em>India?</em>'
 $('frame').textContent='0'+(index+1)+' / 05'
 $('pool').textContent=report.available.toLocaleString('en-IN')+' street photos  ·  OpenStreetView-5M'
 document.body.classList.remove('revealed')
 $('caption').textContent='Drop a pin. Closest guess wins.'
 $('hint').classList.remove('coords')
 $('hint').textContent='Loading photo…'
 $('submit').disabled=true
 $('submit').innerHTML='Lock in guess <span>→</span>'
 $('credit').textContent='© '+card.author+' · CC BY-SA 4.0'
 home();status()
 photo.style.visibility='hidden'
 const src=window.hostedGame ? URL.createObjectURL(await hostedGame.photo(index)) : '/photo/'+card.key
 photo.src=src
 try{await photo.decode()}finally{if(window.hostedGame)URL.revokeObjectURL(src)}
 frame('cover');photo.style.visibility='visible'
 $('hint').textContent='Click or tap to place your pin'
 window.scrollTo(0,0)
}
async function run(fn){
 if(busy)return
 busy=true
 try{await fn()}catch(e){
  console.error(e);$('hint').textContent='Couldn’t load this round. Start a new match.'
  $('submit').disabled=true
 }finally{busy=false}
}
function start(){
 run(async()=>{
  if(!paths){
   $('hint').textContent='Loading map and photo deck…'
   const [geo,meta]=await Promise.all([request('map.json'),window.hostedGame ? request('report.json') : request('/report')])
   paths={states:rings(geo.states),world:rings(geo.world)}
   report=meta
  }
  cards=window.hostedGame ? await hostedGame.start() : await request('/start',{})
  index=0;historyRows=[]
  await next()
 })
}
function show(title,html,label='PINDROP INDIA'){
 $('content').innerHTML='<div class="eyebrow">'+label+'</div><h2>'+title+'</h2>'+html
 $('modal').showModal()
}
$('close').onclick=()=>$('modal').close()
$('restart').onclick=start
$('help').onclick=()=>show('How to play','<p>Look for clues in the landscape, road signs and buildings. Drag the photo to look around, use Fit to see the full frame or press F to expand.</p><p>Click or tap to place your pin. Press M to expand the map. Drag to pan, zoom with + and −, or move your pin with the arrow keys. Lock in your guess to reveal the result.</p><p>Closest to the photo’s GPS coordinates wins a point. Distances are rounded for display. Most points after five rounds wins.</p><p>Each round features a different photographer and state. The model made its guesses in advance.</p>')
$('sources').onclick=()=>show('Map credits','<p>State outlines from <a href="https://github.com/datameet/maps/tree/master/States" target="_blank">DataMeet India</a> under <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank">CC BY 4.0</a>. Surrounding land from <a href="https://www.naturalearthdata.com/" target="_blank">Natural Earth</a> (public domain).</p><p>Boundaries have been simplified for gameplay and may differ from current administrative borders.</p>')
$('credit').onclick=()=>{
 const card=cards[index]
 if(!card)return
 const source=answer ? '<a href="https://www.mapillary.com/app/?pKey='+encodeURIComponent(answer.id)+'" target="_blank" rel="noreferrer">Mapillary</a>' : 'Mapillary'
 show('Street photograph','<p>© <b id="author"></b> via '+source+' and <a href="https://huggingface.co/datasets/osv5m/osv5m" target="_blank">OpenStreetView-5M</a>.</p><p>Resized and recompressed. Licensed under <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank">CC BY-SA 4.0</a>.</p><small>The original photo link is available after you lock your guess.</small>')
 $('author').textContent=card.author
}
$('report').onclick=()=>{
 if(!report)return
 const r=report.report,a=r.result,b=r.no_photo
 const pct=n=>(100*n).toFixed(1)+'%'
 const row=(title,key,fmt)=>'<tr><td>'+title+'</td><td class="good">'+fmt(a[key])+'</td><td>'+fmt(b[key])+'</td></tr>'
 show('How close is the model?','<p id="method"></p><table><tr><th>Test metric</th><th>Model</th><th>No photo</th></tr>'+
 row('Median error','median_km',km)+row('Within 200 km','within_200km',pct)+row('Correct state','state',pct)+
 (a.state_top3!=null?row('State in top 3','state_top3',pct):'')+
 '</table><p>Photographers are kept separate across training, validation and testing. This helps check whether the model can generalize to new people.</p><small id="baseline"></small>','MODEL REPORT')
 $('method').textContent=r.model+' · '+r.split+'. Tested on '+a.photos+' photos by '+a.people+' unseen photographers. '+report.available+' images available in the game.'
 $('baseline').textContent='The baseline always guesses the training median latitude and longitude, and the most frequent training state ('+r.baseline_state+'). State prediction is scored separately. Coverage is uneven, and five-round matches don’t represent the test distribution.'
}
function finish(){
 const diff=Number($('you').textContent)-Number($('ai').textContent)
 show(diff>0?'You win!':diff<0?'Model wins':'It’s a draw',
 '<table><tr><th>Location</th><th>You</th><th>Model</th></tr>'+
 historyRows.map(r=>'<tr><td></td><td class="'+(r.player<r.model?'good':'')+'">'+km(r.player)+'</td><td class="'+(r.player>r.model?'good':'')+'">'+km(r.model)+'</td></tr>').join('')+
 '</table><button class="primary" id="again">Play again →</button>','FINAL SCORE  ·  '+$('you').textContent+' – '+$('ai').textContent)
 document.querySelectorAll('#content td:first-child').forEach((cell,i)=>cell.textContent=historyRows[i].state)
 $('again').onclick=()=>{$('modal').close();start()}
}
$('submit').onclick=()=>run(async()=>{
 if(answer){
  if(index===4)return finish()
  index++;return next()
 }
 if(!pin)return
 $('submit').disabled=true
 $('submit').textContent='Checking guess…'
 answer=window.hostedGame ? await hostedGame.score(index,pin) : await request('/guess',{key:cards[index].key,pin})
 historyRows.push(answer)
 const {player,model,city,state}=answer
 document.body.classList.add('revealed')
 if($('mapbox').parentElement.classList.contains('big'))$('mapSize').click()
 $('title').textContent=[city,state].filter(Boolean).join(', ')
 $('caption').textContent=player===model?'Tie this round.':(player<model?'You win':'Model wins')+' this round by '+(Math.abs(player-model)<1?'less than 1 km':km(Math.abs(player-model)))+'.'
 $('hint').classList.remove('coords')
 $('hint').innerHTML='<span><i class="dot"></i>You '+km(player)+'</span><span><i class="dot red"></i>Model '+km(model)+'</span><span><i class="dot green"></i>Actual</span>'
 $('submit').innerHTML=(index===4?'See results':'Next round')+' <span>→</span>'
 $('submit').disabled=false
 showGuesses();status()
})
start()
