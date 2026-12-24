// Every map owns its layers. The public map remains mounted behind the workspace.
let geography
export function mountMap(root){
 const box=root.querySelector('.atlas')
 if(!box||box.dataset.ready)return
 box.dataset.ready='1'
 const get=s=>box.querySelector(s), view=get('.viewport'), list=get('.places')
 const search=get('[type=search]'), systems=get('.systems'), trip=get('.trip')
 const features=get('.features').content
 let active='',kind='all',selected=null,request=0,closed=false
 const points=new Map([...box.querySelectorAll('.place')].map(row=>{
   const {key,lat,lon}=row.dataset
   const pin=features.querySelector('[data-pin="'+key+'"]')
   return [key,{key,row,pin,latlng:[+lat,+lon],title:pin.textContent.trim()}]
 }))
 const map=L.map(view,{
   attributionControl:false,zoomControl:false,zoomSnap:.25,zoomDelta:1,
   maxZoom:19,maxBounds:[[-85.0511,-180],[85.0511,180]],maxBoundsViscosity:1,
   bounceAtZoomLimits:false,zoomAnimation:false,fadeAnimation:false
 })
 const bounds=()=>L.latLngBounds([...points.values()].filter(p=>!p.row.hidden).map(p=>p.latlng))
 function fit(area=bounds(),maxZoom=13){
   if(area.isValid())map.fitBounds(area,{paddingTopLeft:[52,76],paddingBottomRight:[58,84],maxZoom,animate:false})
 }
 function resize(){
   if(!view.clientWidth||!view.clientHeight)return
   map.invalidateSize({pan:false})
   const span=Math.max(view.clientWidth,view.clientHeight)
   map.setMinZoom(Math.ceil(Math.log2((span+4)/256)*4)/4)
 }
 resize()
 fit()
 const observer=new ResizeObserver(resize)
 observer.observe(view)

 // A local vector layer remains underneath the normal interactive tiles.
 const pane=map.createPane('land')
 pane.style.zIndex=150
 const renderer=L.svg({pane:'land',padding:.15})
 const paint={renderer,interactive:false,fillColor:'#e8efe6',fillOpacity:1,color:'#abbdba',weight:1}
 if(!geography)geography=fetch('/static/land.json').then(r=>r.json())
 geography.then(data=>{
   if(closed)return
   const world=L.geoJSON(data.world,paint),city=L.geoJSON(data.city,paint)
   function background(){
     const local=map.getZoom()>=9&&L.latLngBounds([[40.47,-74.25],[40.94,-73.68]]).contains(map.getCenter())
     if(local){world.remove();city.addTo(map)}
     else{city.remove();world.addTo(map)}
   }
   map.on('moveend',background)
   background()
 }).catch(()=>{geography=null})
 const tiles=L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{
   referrerPolicy:'origin',maxZoom:19,updateWhenIdle:true,keepBuffer:1,noWrap:true
 })
 tiles.on('tileerror',()=>{get('.offline').hidden=false})
 tiles.on('load',()=>{get('.offline').hidden=![...view.querySelectorAll('.leaflet-tile')].some(img=>img.complete&&!img.naturalWidth)})
 tiles.addTo(map)
 const edges=[...features.querySelectorAll('i[data-from]')].map(e=>{
   const {from,to,tone,active:amount,km}=e.dataset
   const layer=L.polyline(JSON.parse(e.textContent),{interactive:false,smoothFactor:.6,
     className:'route '+tone+(amount==='1'?' shipping':'')}).addTo(map)
   return {from,to,km,layer,path:layer.getElement()}
 })
 for(const p of points.values()){
   const icon=L.divIcon({html:p.pin,iconSize:[0,0],className:'marker'})
   p.marker=L.marker(p.latlng,{icon,keyboard:false,interactive:false}).addTo(map)
   L.DomEvent.disableClickPropagation(p.pin)
   p.pin.onclick=()=>focus(active===p.key?'':p.key)
 }
 const cityButton=document.createElement('button')
 cityButton.className='cluster'
 cityButton.textContent='New York City'
 cityButton.onclick=()=>fit()
 L.DomEvent.disableClickPropagation(cityButton)
 L.marker([40.744,-73.94],{keyboard:false,interactive:false,
   icon:L.divIcon({html:cityButton,iconSize:[0,0],className:'marker'})}).addTo(map)
 function labels(){
   const z=map.getZoom()
   view.classList.toggle('tight',z<11.9)
   view.classList.toggle('compactMap',z<11.45)
   view.classList.toggle('regional',z<8.75)
   view.classList.toggle('smallMap',z<10.5)
   cityButton.hidden=z>=8.75
   view.dataset.zoom=z
 }
 labels()
 map.on('zoomend',labels)
 function clearTrip(){
   request++
   selected?.remove()
   selected=null
   trip.hidden=true
   view.classList.remove('tracing')
   box.querySelectorAll('.compare').forEach(s=>s.value='')
 }
 function focus(key){
   clearTrip()
   active=key
   const near=new Set()
   for(const {from,to,path,layer} of edges){
     const hit=key===from||key===to
     if(hit){near.add(from);near.add(to);layer.bringToFront()}
     path.classList.toggle('lit',hit)
     path.classList.toggle('quiet',!!key&&!hit)
     path.classList.toggle('filtered',points.get(from).row.hidden&&points.get(to).row.hidden)
   }
   for(const p of points.values()){
     const on=p.key===key
     p.row.querySelector('.placeBtn').setAttribute('aria-expanded',on)
     p.row.querySelector('.linked').hidden=!on
     p.pin.setAttribute('aria-pressed',on)
     p.pin.classList.toggle('dim',!!key&&!near.has(p.key)&&!on)
     p.pin.hidden=p.row.hidden&&!near.has(p.key)
     p.marker.setZIndexOffset(on?2000:p.row.classList.contains('hospital')?0:500)
   }
   if(key){
     const p=points.get(key)
     list.scrollTop=p.row.offsetTop
     if(p.row.classList.contains('hospital')){
       map.setView(p.latlng,Math.max(12.25,map.getZoom()),{animate:false})
     }else fit(L.latLngBounds([...near,key].map(k=>points.get(k).latlng)))
   }
 }
 function filter(){
   const term=search.value.trim().toLowerCase()
   for(const p of points.values()){
     const hospital=p.row.classList.contains('hospital')
     const name=p.row.querySelector('.placeBtn').textContent+' '+p.row.querySelector('.linked p').textContent+' '+p.row.dataset.system
     p.row.hidden=!!((kind!=='all'&&(kind==='hospital')!==hospital)||
       (systems.value&&systems.value!==p.row.dataset.system)||!name.toLowerCase().includes(term))
   }
   get('.nothing').hidden=bounds().isValid()
   box.querySelectorAll('[data-kind]').forEach(b=>b.setAttribute('aria-pressed',kind===b.dataset.kind))
   focus('');list.scrollTop=0;fit()
 }
 function trace(from,to,km,line){
   selected?.remove()
   selected=L.polyline(line,{className:'roadPreview',color:'#006a62',weight:5,interactive:false}).addTo(map)
   view.classList.add('tracing')
   trip.textContent=points.get(from).title+' → '+points.get(to).title+' · '+km+' km  ×'
   trip.hidden=false
   for(const p of points.values()){
     const endpoint=p.key===from||p.key===to
     p.pin.classList.toggle('dim',!endpoint)
     if(endpoint)p.pin.hidden=false
   }
   fit(selected.getBounds(),16)
 }
 box.addEventListener('change',async e=>{
   if(e.target===systems){kind='all';search.value='';filter();return}
   if(!e.target.matches('.compare'))return
   const from=active,to=e.target.value
   if(!to)return focus(active)
   const version=++request
   try{
     const response=await fetch('/roads/'+from+'/'+to)
     const {km,line}=await response.json()
     if(version===request&&!closed)trace(from,to,km,line)
   }catch{if(version===request){trip.textContent='Route unavailable ×';trip.hidden=false}}
 })
 search.addEventListener('input',filter)
 map.on('click',()=>focus(''))
 view.addEventListener('keydown',e=>{if(e.key==='Escape')focus('')})
 box.addEventListener('click',e=>{
   const b=e.target.closest('button')
   if(!b||view.contains(b))return
   const d=b.dataset
   if(b===trip)return focus(active)
   if(d.kind){kind=d.kind;systems.value='';filter()}
   if(d.systemFilter){systems.value=d.systemFilter;search.value='';kind='all';filter()}
   if(d.zoom==='fit'){search.value=systems.value='';kind='all';filter()}
   if(d.zoom==='in')map.zoomIn()
   if(d.zoom==='out')map.zoomOut()
   if(b.hasAttribute('data-routes'))b.setAttribute('aria-pressed',!view.classList.toggle('hideLines'))
   if(d.related){
     clearTrip()
     const edge=edges.find(r=>r.from===d.source&&r.to===d.end)
     trace(edge.from,edge.to,edge.km,edge.layer.getLatLngs())
   }
   if(b.matches('.placeBtn')){
     const key=b.closest('.place').dataset.key
     focus(key===active?'':key)
   }
 })
 return ()=>{closed=true;observer.disconnect();map.remove()}
}
