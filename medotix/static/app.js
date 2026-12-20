import {initializeApp} from './vendor/firebase-app.js'
import {getAuth,connectAuthEmulator,onAuthStateChanged,signOut,signInWithEmailAndPassword,createUserWithEmailAndPassword,sendPasswordResetEmail,setPersistence,browserSessionPersistence} from './vendor/firebase-auth.js'

const $=selector=>document.querySelector(selector)
const dialog=$('dialog'), login=$('#login'), desk=$('#private'), notice=$('#notice')
const data=form=>Object.fromEntries(new FormData(form))
let params=new URLSearchParams(), busy=false, timer, auth
function say(message){
  clearTimeout(timer)
  notice.textContent=message
  timer=setTimeout(()=>notice.textContent='',6000)
}
function access(mode){
  $('dialog p[role]').textContent=''
  $('#authTitle').textContent=login.querySelector('button').textContent=mode
  const reset=mode==='Reset password', password=login.elements.password
  password.disabled=password.parentElement.hidden=reset
  password.autocomplete=mode==='Sign in'?'current-password':'new-password'
  dialog.querySelectorAll('[data-login]').forEach(b=>b.hidden=b.dataset.login===mode)
  dialog.showModal()
}
dialog.querySelector('.close').onclick=()=>dialog.close()
login.onsubmit=async e=>{
  e.preventDefault()
  const {email,password}=data(login), msg=$('dialog p[role]'), mode=$('#authTitle').textContent
  msg.textContent='Connecting…'
  try{
    if(mode==='Reset password'){
      await sendPasswordResetEmail(auth,email)
      msg.textContent='Check your inbox or the local emulator console.'
    }else{
      await (mode==='Sign in'?signInWithEmailAndPassword:createUserWithEmailAndPassword)(auth,email,password)
      login.reset()
    }
  }catch{msg.textContent='Could not continue. Check your email, password and connection.'}
}
async function api(path,payload,retry=true){
  const token=await auth.currentUser.getIdToken(!retry)
  const r=await fetch(path,{method:payload?'POST':'GET',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:JSON.stringify(payload)})
  if(r.status===401){
    if(retry)return api(path,payload,false)
    await signOut(auth)
    throw Error('Session expired. Sign in again.')
  }
  if(!r.ok)throw Error(r.status>=500?'Service unavailable. Try refreshing.':await r.text())
  return r
}
async function show(){
  const user=auth.currentUser
  const html=await (await api('/workspace?'+params)).text()
  if(user!==auth.currentUser)return
  desk.innerHTML=html
  if($('#email'))$('#email').textContent=user.email
  desk.classList.remove('open')
  $('.desk h1').focus({preventScroll:true})
  scrollTo(0,0)
}
async function work(task){
  if(busy)return
  busy=true
  say('Working…')
  try{await task();say('')}
  catch(error){say(error instanceof TypeError?'Connection lost. Refresh to check the latest state.':error.message)}
  finally{busy=false}
}
async function save(action,d,extra={}){
  if(!confirm('Confirm this change in the synthetic network?'))return
  await work(async()=>{
    await api('/command',{action,revision:Number(d.rev||0),target:d.target||'',key:crypto.randomUUID(),...extra})
    await show()
    setTimeout(()=>say('Saved to the network.'),10)
  })
}
document.addEventListener('click',async e=>{
  const site=e.target.closest('.graph a')
  if(site)$(site.getAttribute('href')).open=true
  const b=e.target.closest('button')
  if(!b||busy)return
  const d=b.dataset
  if(d.login)return access(d.login)
  if(b.id==='logout')return signOut(auth)
  if(b.id==='menu')return desk.classList.toggle('open')
  if(b.id==='compact')return desk.classList.toggle('compact')
  if(d.view)params=new URLSearchParams({section:d.view})
  if(d.page)params.set('page',d.page)
  if(d.view||d.page||b.id==='refresh')return work(show)
  if(d.file)return work(async()=>{
    const link=document.createElement('a')
    link.href=URL.createObjectURL(await (await api('/results/'+d.file)).blob())
    link.download='medotix.'+d.file
    link.click()
    setTimeout(()=>URL.revokeObjectURL(link.href),2000)
  })
  if(d.choice){
    const [service,zone,radius,accessible]=JSON.parse(d.pref)
    const [origin,,earliest,period]=d.choice.split('.')
    return save('reschedule',d,{preference:{chosen:d.choice,service,zone,radius,accessible,origin,period,earliest,latest:earliest}})
  }
  if(d.command==='reschedule'){
    $('#request').open=true
    Object.assign($('#preferences').dataset,{target:d.target,rev:d.rev})
    $('#preferences button').textContent='Replace request '+d.target
    return $('#preferences select').focus()
  }
  if(d.command)return save(d.command,d,d.command==='review'?{priority:Number(b.parentNode.querySelector('select').value)}:{})
})
desk.onsubmit=e=>{
  e.preventDefault()
  const form=e.target, d=form.dataset, values=data(form)
  if(form.id==='preferences')return save(d.target?'reschedule':'create',d,{preference:values})
  if(form.id==='scenario')return save('simulate',d,{scenario:values})
  if(d.action)return save(d.action,d,{amount:values.amount})
  params=new URLSearchParams({...values,section:params.get('section')||'overview'})
  work(show)
}
try{
  const config=await (await fetch('/config')).json()
  auth=getAuth(initializeApp(config.web))
  if(config.local)connectAuthEmulator(auth,'http://127.0.0.1:9099',{disableWarnings:true})
  await setPersistence(auth,browserSessionPersistence)
  onAuthStateChanged(auth,user=>{
    dialog.close()
    $('#public').hidden=!!user
    desk.hidden=!user
    desk.replaceChildren()
    params=new URLSearchParams()
    if(user){
      const retry=document.createElement('button')
      retry.id='refresh'
      retry.textContent='Reload workspace'
      desk.append(retry)
      work(show)
    }
  })
}catch{say('Sign in unavailable. Check your connection and refresh.')}
