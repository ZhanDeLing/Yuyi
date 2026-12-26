/* 《余忆》网页/手机版状态层（Model & ViewModel）：剧情数据、存读档、多结局判定、音频与快进 */
/* ============================================================================
 * 《余忆》V0.7+ 完整 Demo 手机/浏览器离线单文件版核心脚本
 * 严格锁定 V0.7 原版主菜单（5 按钮）、医学知识与照护助手（MK01-MK08 + 双模 AI）、3D 信封动画；
 * 增量合入：多维度综合结局判定、回忆档案三页签（结局收藏 / 《底特律》式抉择回溯 / 旧物）、
 * 多槽位存读档（含导出/导入与二次确认）、跳过已读/快进/自动播放。
 * ============================================================================ */
const book=BOOK_JSON,medKB=MED_KB_JSON,files=MEDIA_JSON,meta=META_JSON,MAX_LOG=18;
const ENDINGS_META=meta.endings;
const CP_ORDER=meta.checkpoints;
const CP_MAP=Object.fromEntries(CP_ORDER.map(x=>[x[0],x[2]]));
const CHOICE_ECHO=meta.choice_echo;
const ARCHIVES_META=meta.archives;
const LETTER_DATA={
 to:'小满　收',addr:'（铅笔字擦改了三回）……花店楼上',crossed:['小满','周小满'],salutation:'闺女，',
 paras:[
  '你三岁那年，有一回我下夜班，你爸把你送到厂门口。你一直哭，说袜子里有东西。回家一摸，是我缝袜子打的结。',
  '那天我困得厉害。蹲在路边给你穿鞋的时候，我真想自己一个人再往前走一段。',
  '你趴到我背上，说你帮我看路，叫我闭上眼睡。',
  '你长大以后有次说不想去外地，我气得两顿饭没吃。你还给我留了个菜包。其实我怕你留下来，过几年也蹲在路边，心里怪我。',
  '你有你的委屈。我以前听你一开口就想教你怎么办。有件事我现在才好意思问。你头一天上班，给我打电话，是不是哭了？',
  '要是哪天我问过又忘了，你肯讲就再讲一回。要是不想讲了，咱俩也能光坐一会儿。'
 ],
 signMom:'妈',signName:'林秀兰'
};
const NO_FAST=new Set(meta.no_fast);

const game=document.getElementById('game'),stage=document.getElementById('stage'),pic=document.getElementById('pic'),toastEl=document.getElementById('toast-layer'),echoEl=document.getElementById('echo-layer'),overlay=document.getElementById('overlay')
toastEl.onclick=()=>{hideToast();openMedSheet()}

let s=null,saved=null,autoTime=0,slots=[null,null,null],quiet=false,bgmVol=35,sfxVol=55,largeText=false,alwaysHint=false,modal=false,showLog=false,helpStep=0,lastLineTs=0,track='',old='',bgm=new Audio(),effect=new Audio()
let profile={unlocked_cards:[],read_cards:[],archives:[],collection:[],seen:[]},toastMsg='',toastTimer=null,echoTimer=null
let activeSheet=null,selCardId='MK01',medTab='cards',arcTab='endings',arcDetail='',chatHistory=[],aiBusy=false,scrollChatBottom=false
let savePending=null,saveMsg='',fastMsg='',fullTip='',confirmReset=false,autoPlay=false,autoTimer=null
let apiCfg={online:false,apiUrl:'https://api.openai.com/v1/chat/completions',model:'gpt-4o-mini',apiKey:'',remember:false}
let letterMode=null
bgm.loop=true

function applyVol(){
 bgm.muted=quiet||bgmVol<=0
 effect.muted=quiet||sfxVol<=0
 bgm.volume=quiet?0:Math.max(0,Math.min(1,bgmVol/100))
 effect.volume=quiet?0:Math.max(0,Math.min(1,sfxVol/100))
}
applyVol()

function resize(){
 const x=innerWidth,y=innerHeight,w=Math.max(x,y),h=Math.min(x,y)
 const scale=Math.min(w/1280,h/720)
 document.body.classList.toggle('compact-ui',scale<0.72)
 game.style.width=w/scale+'px';game.style.height=h/scale+'px'
 game.style.transform=(x<y?'translateX('+x+'px) rotate(90deg) ':'')+'scale('+scale+')';if(old)draw()
}
resize();window.addEventListener('resize',resize)

/* ---------- 一、 多维结局判定、状态机与 V0.6/V0.7/V0.8 存档兼容 ---------- */
function assess(f){
 f=f||{}
 const rush=(f.reply===1?1:0)+(f.taste===2?1:0)
 const pD=f.pace===1?2:(f.pace===2?-1:0)
 const plD=f.plan===1?1:(f.plan===2?-1:0)
 const tension=Math.min(5,Math.max(0,Math.max(0,rush+pD)+plD))
 const burden=['shift','train','work','pace'].filter(k=>f[k]===1).length
 const listen=(f.reply===2||f.reply===3?1:0)+(f.taste===1?1:0)+(f.visit===2||f.visit===3?1:0)+(f.pace===2?1:0)
 const end=(f.plan===1&&tension>=3)?'C':(f.letter&&f.address===1&&f.promise===1&&listen>=2)?'A':(burden>=3?'B':'D')
 return {tension,burden,listen,end}
}

function recordCheckpoint(st){
 if(!st||!CP_MAP[st.at]||st.idx!==0)return
 if(!st.cp||typeof st.cp!=='object')st.cp={}
 const {cp:omit,...snap}=st
 st.cp[st.at]=JSON.parse(JSON.stringify(snap))
}

function ok(r,fl){
 if(!r)return true
 let f=fl||(s&&s.flags)||{}
 if(r==='full')return ['shift','train','work'].every(k=>f[k]===1)
 if(r[0]==='!')return !ok(r.slice(1),f)
 if(r.includes(':')){let [a,b]=r.split(':');return a.split(',').filter(k=>f[k]).length>=+b}
 let [k,v]=r.split('=');return v!==undefined?f[k]===+v:!!f[k]
}

function resolveState(st){
 for(let i=0;i<100;i++){
  let node=book[st.at]
  if(!node)return null
  let r=(node.routes||[]).find(x=>ok(x[0],st.flags))
  if(!r){recordCheckpoint(st);return st}
  st.at=r[1]==='outcome'?assess(st.flags).end:r[1];st.idx=0
 }
 throw Error('场景存在自动跳转')
}

function migrate(raw){
 if(!raw||typeof raw!=='object'||!raw.flags||typeof raw.flags!=='object')return null
 if(raw.version!==6&&raw.version!==7&&raw.version!==8)return null
 let st=JSON.parse(JSON.stringify(raw))
 if(st.at==='contact'){st.at='call';st.idx=0}
 if(!book[st.at])return null
 st.version=8
 if(!Array.isArray(st.log))st.log=[]
 if(!st.cp||typeof st.cp!=='object')st.cp={}
 let len=book[st.at].lines.length
 if(typeof st.idx!=='number'||st.idx<0)st.idx=0
 if(st.idx>len)st.idx=len
 if(st.idx===len&&!(book[st.at].options&&book[st.at].options.length)&&!book[st.at].end){
  if(book[st.at].to){st.at=book[st.at].to==='outcome'?assess(st.flags).end:book[st.at].to;st.idx=0}
  else if(len>0)st.idx=len-1
 }
 st=resolveState(st)
 if(!st)return null
 let v=book[st.at]
 let hasOpt=(v.options||[]).some(o=>ok(o.if,st.flags))
 return (v.lines[st.idx]||hasOpt||v.end)?st:null
}

try{
 let data=JSON.parse(localStorage.getItem('yuyi8')||localStorage.getItem('yuyi7')||localStorage.getItem('yuyi6')||'null')
 if(data){
  quiet=!!data.quiet;alwaysHint=!!data.alwaysHint;largeText=!!data.largeText
  if(typeof data.bgmVol==='number')bgmVol=Math.max(0,Math.min(100,data.bgmVol))
  if(typeof data.sfxVol==='number')sfxVol=Math.max(0,Math.min(100,data.sfxVol))
  autoTime=Number(data.autoTime)||0
  if(data.profile&&typeof data.profile==='object'){
   profile.unlocked_cards=Array.isArray(data.profile.unlocked_cards)?data.profile.unlocked_cards:[]
   profile.read_cards=Array.isArray(data.profile.read_cards)?data.profile.read_cards:[]
   profile.archives=Array.isArray(data.profile.archives)?data.profile.archives:[]
   profile.collection=Array.isArray(data.profile.collection)?data.profile.collection:[]
   profile.seen=Array.isArray(data.profile.seen)?data.profile.seen:[]
  }
  if(Array.isArray(data.slots))slots=[0,1,2].map(i=>{
   const e=data.slots[i],ms=migrate(e&&e.state)
   return ms?{state:ms,time:Number(e.time)||0}:null
  })
  applyVol()
  let m=migrate(data.s)
  if(m)saved=m
 }
 let savedApi=JSON.parse(sessionStorage.getItem('yuyi_api')||localStorage.getItem('yuyi_api_local')||'null')
 if(savedApi){
  apiCfg.online=!!savedApi.online
  if(savedApi.apiUrl)apiCfg.apiUrl=savedApi.apiUrl
  if(savedApi.model)apiCfg.model=savedApi.model
  if(savedApi.apiKey)apiCfg.apiKey=savedApi.apiKey
  apiCfg.remember=!!localStorage.getItem('yuyi_api_local')
 }
}catch(e){}

function persist(syncCurrent=true){
 if(syncCurrent&&s){
  if(book[s.at]&&book[s.at].end&&!profile.collection.includes(book[s.at].end))profile.collection.push(book[s.at].end)
  saved=JSON.parse(JSON.stringify(s));autoTime=Date.now()
 }
 try{
  const payload=JSON.stringify({s:saved,autoTime,slots,quiet,bgmVol,sfxVol,largeText,alwaysHint,profile})
  localStorage.setItem('yuyi8',payload)
  return true
 }catch(e){return false}
}

function saveApiCfg(){
 try{
  const raw=JSON.stringify({online:apiCfg.online,apiUrl:apiCfg.apiUrl,model:apiCfg.model,apiKey:apiCfg.apiKey})
  if(apiCfg.remember)localStorage.setItem('yuyi_api_local',raw)
  else localStorage.removeItem('yuyi_api_local')
  sessionStorage.removeItem('yuyi_api')
 }catch(e){}
}

function unreadMedCount(){
 return profile.unlocked_cards.filter(id=>!profile.read_cards.includes(id)).length
}

function hideToast(){
 toastMsg=''
 if(toastTimer){clearTimeout(toastTimer);toastTimer=null}
 toastEl.classList.remove('show')
}
function showToastOnce(title){
 toastMsg='新增医学手记 · '+title
 toastEl.textContent=toastMsg
 toastEl.classList.add('show')
 if(toastTimer)clearTimeout(toastTimer)
 toastTimer=setTimeout(()=>hideToast(),2800)
}
function showChoiceEcho(txt){
 if(!txt)return
 echoEl.textContent='✦ '+txt
 echoEl.classList.add('show')
 if(echoTimer)clearTimeout(echoTimer)
 echoTimer=setTimeout(()=>echoEl.classList.remove('show'),2400)
}

function checkUnlocks(nodeId){
 if(!nodeId)return
 let latestTitle=''
 for(let c of medKB.cards){
  if((c.triggers||[]).includes(nodeId)&&!profile.unlocked_cards.includes(c.id)){
   profile.unlocked_cards.push(c.id)
   selCardId=c.id;latestTitle=c.title
  }
 }
 for(let a of ARCHIVES_META){
  if(a.triggers.includes(nodeId)&&!profile.archives.includes(a.id))profile.archives.push(a.id)
 }
 if(book[nodeId]&&book[nodeId].end&&!profile.collection.includes(book[nodeId].end)){
  profile.collection.push(book[nodeId].end)
 }
 if(latestTitle)showToastOnce(latestTitle)
}

function sound(fx){
 applyVol()
 const m=s?book[s.at].music:'arrival'
 if(track!==m){track=m;bgm.src=files['music/'+m+'.mp3']}
 if(!quiet&&bgmVol>0&&bgm.paused)bgm.play().catch(()=>{})
 if(!quiet&&sfxVol>0&&fx){effect.src=files['sfx/'+fx+'.mp3'];effect.play().catch(()=>{})}
}

/* ---------- 二、 自动播放与安全快进（遇到选项/探索/信件/结局强制刹车） ---------- */
function lineKey(st){return st.at+':'+st.idx}
function isSeen(st){return !!st&&profile.seen.includes(lineKey(st))}
function canFast(st){
 if(!st||!book[st.at])return false
 let n=book[st.at]
 return !!n.lines[st.idx]&&!n.end&&!NO_FAST.has(st.at)
}
function pauseAutoTimer(){
 if(autoTimer){clearTimeout(autoTimer);autoTimer=null}
}
function stopAuto(){
 autoPlay=false
 pauseAutoTimer()
}
function scheduleAuto(){
 pauseAutoTimer()
 if(!autoPlay||!s||!book[s.at]||book[s.at].end){if(autoPlay)stopAuto();return}
 if(modal||showLog||activeSheet||!canFast(s))return
 const q=book[s.at].lines[s.idx]
 const ms=Math.max(1400,Math.min(3400,1100+(q.text||'').length*55))
 autoTimer=setTimeout(()=>{
  if(!autoPlay||!s||!book[s.at]||book[s.at].end){stopAuto();draw();return}
  if(modal||showLog||activeSheet||!canFast(s))return
  act('@next')
 },ms)
}
function fastRun(mode){
 stopAuto()
 let count=0,fx=null
 while(count<200&&canFast(s)&&(mode==='all'||isSeen(s))){
  let v=book[s.at],q=v.lines[s.idx],prev={at:s.at,flags:JSON.parse(JSON.stringify(s.flags))}
  if(mode==='read'&&!profile.seen.includes(lineKey(s)))profile.seen.push(lineKey(s))
  recordLine(s,q);s.idx++
  if(s.idx>=v.lines.length){
   lastLineTs=performance.now()
   if(!v.options.length){go(s,v.to);checkUnlocks(s.at);fx=stepSfx(prev,s,null)||fx}
  }
  count++
 }
 helpStep=0
 fastMsg=count?('已快进 '+count+' 句，自动停在'+(canFast(s)?'未读对白处':'下一个互动或抉择节点')+'。'):'当前没有可跳过的已读对白。'
 persist();sound(fx)
}

/* ---------- 三、 锁定 V0.7 原版医学知识检索与在线双模 AI ---------- */
const STOP_PHRASES=['怎么办','怎么样','怎么','如何','为什么','为啥','什么情况','什么','老人','老年人','妈妈','母亲','爸爸','父母','家人','家属','患者','应该','可以','能否','需要','请问','一下','是不是','有没有','怎么处理','学习']
