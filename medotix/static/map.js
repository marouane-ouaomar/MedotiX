// One local projection for the background, routes and facility controls.
export function mountMap(root){
 const box=root.querySelector('.atlas')
 if(!box || box.dataset.ready)return
 box.dataset.ready='1'
 const get=s=>box.querySelector(s), all=s=>Array.from(box.querySelectorAll(s))
 const view=get('.viewport'), geo=get('.geo'), list=get('.places'), search=get('[type=search]')
 const points = new Map(all('.place').map(row=>{
   const {key,x,y}=row.dataset
   return [key,{key,x:+x,y:+y,row,pin:get('[data-pin="'+key+'"]'),button:row.querySelector('.placeBtn')}]
 }))
 const edges=all('.route')
 let active='',kind='all',zoom=1,dx=0,dy=0,drag=null,skip=false
 for(const e of edges){
   const a=points.get(e.dataset.from), b=points.get(e.dataset.to)
   const x=(a.x+b.x)/2+(b.y-a.y)*.13, y=(a.y+b.y)/2-(b.x-a.x)*.13
   e.setAttribute('d','M'+a.x+' '+a.y+' Q'+x+' '+y+' '+b.x+' '+b.y)
 }
 function draw(){
   const w=view.clientWidth,h=view.clientHeight
   if(!w||!h)return
   const scale=Math.min((w-88)/700,(h-169)/850)*zoom
   const fit=Math.max(scale,0.2), cx=w/2-777*fit,cy=h/2-17-642*fit
   dx=Math.max(-cx-1050*fit+40,Math.min(w-420*fit-cx-40,dx))
   dy=Math.max(-cy-1000*fit+40,Math.min(h-240*fit-cy-40,dy))
   geo.setAttribute('transform','translate('+(cx+dx)+' '+(cy+dy)+') scale('+fit+')')
   view.classList.toggle('tight',fit<.46)
   for(const p of points.values()){
     const x=cx+dx+p.x*fit,y=cy+dy+p.y*fit
     p.pin.style.left=x+'px'
     p.pin.style.top=y+'px'
     p.pin.classList.toggle('flip',x>w-68)
   }
 }
 function focus(key,scroll=false){
   active=key
   let near=new Set()
   for (const e of edges){
     const {from,to}=e.dataset, hit=key===from||key===to
     if(hit){near.add(from);near.add(to)}
     e.classList.toggle('lit',hit)
     e.classList.toggle('quiet',!!key&&!hit)
   }
   for(const p of points.values()){
     const on=p.key===key
     p.button.setAttribute('aria-expanded',on)
     p.row.querySelector('.linked').hidden=!on
     p.pin.setAttribute('aria-pressed',on)
     p.pin.classList.toggle('dim',!!key&&!near.has(p.key)&&!on)
     p.pin.hidden=p.row.hidden&&!near.has(p.key)
   }
   if(key){
     const p=points.get(key)
     if(scroll)list.scrollTop=p.row.offsetTop
     const x=parseFloat(p.pin.style.left),y=parseFloat(p.pin.style.top)
     dx+=Math.max(56,Math.min(view.clientWidth-65,x))-x
     dy+=Math.max(72,Math.min(view.clientHeight-86,y))-y
     draw()
   }
 }
 function filter(){
   const term=search.value.trim().toLowerCase()
   let count=0
   for(const p of points.values()){
     const hospital=p.row.classList.contains('hospital')
     const name=p.button.textContent+' '+p.row.querySelector('.linked p').textContent
     p.row.hidden=!(kind==='all'||(kind==='hospital')===hospital)||!name.toLowerCase().includes(term)
     if(!p.row.hidden)count++
   }
   get('.nothing').hidden=count!==0
   all('[data-kind]').forEach(b=>b.setAttribute('aria-pressed',kind===b.dataset.kind))
   for(const e of edges)e.classList.toggle('filtered',points.get(e.dataset.from).row.hidden&&points.get(e.dataset.to).row.hidden)
   focus('');list.scrollTop=0
 }
 search.addEventListener('input',filter)
 function scale(by){
   const old=zoom
   zoom=Math.max(.85,Math.min(3.6,zoom*by))
   dx*=zoom/old;dy*=zoom/old
   draw()
 }
 box.addEventListener('click',e=>{
   if(skip){skip=false;return}
   const b=e.target.closest('button')
   if(!b){if(view.contains(e.target))focus('');return}
   const d=b.dataset
   if(d.kind){kind=d.kind;filter()}
   if(d.zoom==='fit'){zoom=1;dx=dy=0;draw()}
   if(d.zoom==='in')scale(1.3)
   if(d.zoom==='out')scale(1/1.3)
   if(b.hasAttribute('data-routes'))b.setAttribute('aria-pressed',!view.classList.toggle('hideLines'))
   if(d.related){kind='all';search.value='';filter();focus(d.related,true)}
   const k=d.pin||(b.matches('.placeBtn')&&b.closest('.place').dataset.key)
   if(k)focus(k===active?'':k,true)
 })
 view.addEventListener('pointerdown',e=>{
   if(e.target.closest('button')||e.button!==0)return
   view.setPointerCapture(e.pointerId)
   drag=[e.clientX,e.clientY,dx,dy];skip=false
 })
 view.addEventListener('pointermove',e=>{
   if(!drag)return
   const x=e.clientX-drag[0], y=e.clientY-drag[1]
   if(Math.hypot(x,y)>3)skip=true
   dx=drag[2]+x;dy=drag[3]+y;draw()
 })
 view.addEventListener('lostpointercapture',()=>{drag=null;setTimeout(()=>skip=false,50)})
 view.addEventListener('keydown',e=>{
   if(e.key==='Escape')focus('')
   if(e.key==='+'||e.key==='=')scale(1.3)
   if(e.key==='-')scale(1/1.3)
   if(e.key.startsWith('Arrow')){
     e.preventDefault()
     dx+=({'ArrowLeft':45,'ArrowRight':-45}[e.key]||0)
     dy+=({'ArrowUp':45,'ArrowDown':-45}[e.key]||0)
     draw()
   }
 })
 const observer=new ResizeObserver(draw)
 observer.observe(view)
 draw()
 return ()=>observer.disconnect()
}
