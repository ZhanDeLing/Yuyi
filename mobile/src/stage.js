/* 《余忆》网页/手机版主舞台与交互层（View - Stage）：标题页、对白、探索热点、快捷键与启动 */
function helpText(st,step){
 const at=st.at,node=book[at],f=st.flags
 if(at==='look'){
  const items=[['cup','茶几上的水杯'],['kitchen','厨房电饭煲'],['note','卧室门边'],['shirt','阳台旧衬衣']]
  const rem=items.filter(x=>!f[x[0]]).map(x=>x[1]),done=4-rem.length
  if(done<3)return '等饭时看看屋里，还差'+('一二三'[2-done])+'处：'+rem.join('、')+'。'
  if(rem.length)return '已经可以点下方「回去吃饭」，也可以再看看'+rem[0]+'。'
  return '点下方的「回去吃饭」，去餐桌开饭。'
 }
 if(at==='news'||at==='news_retry'){
  if(step<=1)return '在合照里找妈妈：找找谁没看镜头，正悄悄往旁边瞟。'
  if(step===2)return '她在中间那一排靠左，正侧过头朝右边笑。'
  return '第二排左起第三位就是年轻时的林秀兰（已为你标出）。'
 }
 if(at==='outside')return !f.voice?'可以点门右边的门铃进屋，也可以先看陈姨前几天的消息或看看走廊。':'点门右边的门铃进屋，也可以再看看信箱、门牌。'
 if(at==='entry')return !f.voice?'可以先看看鞋柜上的蓝边钥匙碟，或直接打开鞋柜换鞋。':'点右下角的鞋柜换鞋进屋。'
 if(at==='treasures'){
  const items=[['badge','出入证'],['braid','辫子'],['postcard','明信片']],rem=items.filter(x=>!f[x[0]]).map(x=>x[1]),need=2-(3-rem.length)
  if(need>0)return '在铁盒底层再挑'+(need===1?'一':'两')+'样看看：'+rem.join('、')+'。'
 }
 if(at==='desk')return '趁妈妈穿针，可以从线抽屉、账本、旧相册里选一样细看（只能选一样）。'
 if(node.guide)return node.guide
 if(node.hint)return node.hint
 const opts=(node.options||[]).filter(o=>ok(o.if,f)).map(o=>o.label)
 return opts.length?'当前可点：'+opts.join('、'):'点对话框继续往下读。'
}

function recordLine(st,q){
 if(!Array.isArray(st.log))st.log=[]
 const entry={role:q.role||'',text:q.text||''},last=st.log[st.log.length-1]
 if(!last||last.role!==entry.role||last.text!==entry.text){st.log.push(entry);if(st.log.length>MAX_LOG)st.log.splice(0,st.log.length-MAX_LOG)}
}

function stepSfx(prev,next,chosen){
 if(chosen)return chosen
 if(prev.at!==next.at){
  if(next.at==='look'){
   const cnt=['cup','kitchen','note','shirt'].filter(k=>next.flags[k]).length
   if(cnt===3&&!next.flags.look_bell){next.flags.look_bell=1;return 'bowls'}
  }
  if(book[next.at].sfx)return book[next.at].sfx
 }
 return null
}

function go(st,to){
 st.at=to==='outcome'?assess(st.flags).end:to;st.idx=0
 resolveState(st)
}

/* ---------- 五、 主舞台交互分发 act() 与 16:9 响应式绘制 draw() ---------- */
function act(id){
 if(activeSheet)return
 let fx=null
 if(id==='@menu'){pauseAutoTimer();if(showLog)showLog=false;else modal=!modal}
 else if(id==='@med'){openMedSheet();return}
 else if(id==='@archives'){openArchivesSheet('endings');return}
 else if(id==='@rewind'){openArchivesSheet('flow');return}
 else if(id==='@saves'){openSavesSheet();return}
 else if(id==='@fast'){openFastSheet();return}
 else if(id==='@reset'){openResetConfirm();return}
 else if(id==='@auto'){autoPlay=!autoPlay;draw();if(autoPlay)scheduleAuto();else stopAuto();return}
 else if(id==='@log'){pauseAutoTimer();showLog=true}
 else if(id==='@log_close'){showLog=false}
 else if(id==='@hint_mode'){alwaysHint=!alwaysHint}
 else if(id==='@font'){largeText=!largeText}
 else if(id==='@bgm-'){quiet=false;bgmVol=Math.max(0,bgmVol-10)}
 else if(id==='@bgm+'){quiet=false;bgmVol=Math.min(100,bgmVol+10)}
 else if(id==='@sfx-'){quiet=false;sfxVol=Math.max(0,sfxVol-10);fx='tap'}
 else if(id==='@sfx+'){quiet=false;sfxVol=Math.min(100,sfxVol+10);fx='tap'}
 else if(id==='@help'){pauseAutoTimer();helpStep++}
 else if(id==='@sound'){quiet=!quiet;if(!quiet&&bgmVol<=0&&sfxVol<=0){bgmVol=35;sfxVol=55}}
 else if(id==='@start'){stopAuto();s={version:8,at:'door',idx:0,flags:{},log:[],cp:{}};helpStep=0;modal=showLog=false;checkUnlocks('door')}
 else if(id==='@resume'&&saved){stopAuto();s=JSON.parse(JSON.stringify(saved));helpStep=0;modal=showLog=false;checkUnlocks(s.at)}
 else if(id==='@home'){stopAuto();s=null;modal=showLog=false;helpStep=0}
 else if(id==='@full'){
  const elDoc=document.documentElement
  const req=elDoc.requestFullscreen||elDoc.webkitRequestFullscreen
  const ex=document.exitFullscreen||document.webkitExitFullscreen
  if(document.fullscreenElement||document.webkitFullscreenElement){
   fullTip='';if(ex)ex.call(document)
  }else if(req){
   fullTip=''
   Promise.resolve(req.call(elDoc)).then(()=>{if(screen.orientation&&screen.orientation.lock)screen.orientation.lock('landscape').catch(()=>{})}).catch(()=>{fullTip='当前浏览器限制网页全屏：建议点右上角用 Safari / 系统浏览器打开，并横屏握持或「添加到主屏幕」即可全屏体验。';draw()})
  }else{
   fullTip='当前手机预览 / iOS 浏览器不支持网页按钮全屏：请点右上角「在 Safari / 浏览器中打开」并横屏握持，或点底部分享「添加到主屏幕」即可全屏运行。'
  }
 }else if(s){
  let v=book[s.at]
  if(s.at==='A'&&id==='read'){sound('paper');openLetterCeremony(true);return}
  if(id==='@skip'&&v.skip){
   stopAuto();let prev=JSON.parse(JSON.stringify(s));modal=showLog=false;go(s,v.skip);helpStep=0;checkUnlocks(s.at);fx=stepSfx(prev,s,null)
  }else if(modal||showLog)return
  else if(v.lines[s.idx]){
   if(id!=='@next')return
   hideToast()
   let prev=JSON.parse(JSON.stringify(s))
   if(!profile.seen.includes(lineKey(s)))profile.seen.push(lineKey(s))
   recordLine(s,v.lines[s.idx]);s.idx++
   if(s.idx>=v.lines.length){
    lastLineTs=performance.now()
    if(!v.options.length){go(s,v.to);checkUnlocks(s.at);fx=stepSfx(prev,s,null)}
    if(book[s.at]&&book[s.at].end)stopAuto();else if(!canFast(s))pauseAutoTimer()
   }
   helpStep=0
  }else{
   pauseAutoTimer()
   if(performance.now()-lastLineTs<220)return
   let o=v.options.find(a=>a.id===id&&ok(a.if,s.flags))
   if(!o)return
   let prev=JSON.parse(JSON.stringify(s))
   Object.assign(s.flags,o.set||{})
   if(CHOICE_ECHO[o.id])showChoiceEcho(CHOICE_ECHO[o.id])
   if(o.to){go(s,o.to);checkUnlocks(s.at)}
   fx=stepSfx(prev,s,o.sfx);helpStep=0
  }
 }
 persist();sound(fx);draw()
 if(autoPlay)scheduleAuto()
}

function el(tag,cl,t,parent=stage){let e=document.createElement(tag);e.className=cl;if(t)e.textContent=t;parent.appendChild(e);return e}
function btn(t,id,p=stage,cl=''){let b=el('button',cl,t,p);b.onclick=()=>act(id);return b}
function art(path,parent){let img=el('img','','',parent);img.src=files['art/'+path+'.png'];img.alt='';return img}

function draw(){
 let v=s&&book[s.at],src=v?v.bg:'art/bg/cover.png'
 if(src!==old){pic.src=files[src];old=src}
 stage.textContent=''
 const W=game.offsetWidth,H=game.offsetHeight
 const focus=v&&(v.options.some(o=>o.y>=78)||src.includes('resident')||src.includes('community')) ? .72 : .50
 pic.style.objectPosition='50% '+focus*100+'%'
 const z=Math.max(W/1280,H/720)
 const rawX=x=>W/2+(x-50)*12.8*z,rawY=y=>(H-720*z)*focus+y*7.2*z
 const px=x=>Math.max(46,Math.min(W-46,rawX(x)))+'px',py=y=>Math.max(56,Math.min(H-56,rawY(y)))+'px'
 const unread=unreadMedCount()

 if(!v){
  /* 严格锁定 V0.7 主菜单五个按钮及原有布局 */
  el('div','title','余忆');el('div','sub','六楼  ·  二单元  ·  602')
  el('div','hook','三年没回家，门上的钥匙与她想亲口说的话')
  let st=el('div','stack start')
  btn('开始游戏','@start',st);btn('继续游戏','@resume',st).disabled=!saved
  let mb=btn('医学知识','@med',st);mb.style.position='relative'
  if(unread>0)el('span','badge','',mb)
  btn(profile.collection.length?'回忆档案　'+profile.collection.length+'/4':'回忆档案','@archives',st)
  btn('设置与说明','@menu',st)
 }else{
  for(let [k,x,y,w] of v.layer){
   let im=art(k,stage);im.className='layer';Object.assign(im.style,{left:rawX(x)+'px',top:rawY(y)+'px',width:(w*12.8*z)+'px'})
  }
  let q=v.lines[s.idx]
  if(q){
   if(canFast(s)){
    let rb=el('div','readbar'+(largeText?' big':''))
    btn(autoPlay?'自动中':'自动','@auto',rb,'rpill'+(autoPlay?' on':''))
    btn('快进','@fast',rb,'rpill')
    btn('存读档','@saves',rb,'rpill')
   }
   let b=btn('','@next',stage,'say'+(q.face?' face':'')+(largeText?' big':''))
   if(q.face)art('faces/'+q.face,b)
   if(q.role)el('b','',q.role,b)
   el('span','',q.text,b)
  }else if(v.end){
   const em=ENDINGS_META.find(x=>x.id===v.end)
   let end=el('div','tint fill')
   el('b','',v.hint,end)
   if(em)el('small','',em.epilogue,end)
   el('span','','余 忆　·　完',end)
   btn('回看关键选择','@rewind',end)
   btn('回忆档案（结局收藏 '+profile.collection.length+'/4）','@archives',end)
   btn('查看医学知识','@med',end)
   btn('回到标题','@home',end)
  }else{
   let banner=v.hint||''
   if(helpStep>0)banner=helpText(s,helpStep)
   else if(alwaysHint&&!banner)banner=helpText(s,1)
   if(banner)el('div','hint'+(largeText?' big':''),banner)
   let all=v.options.filter(o=>ok(o.if,s.flags)),mix=all.some(o=>o.x),st=null
   for(let o of all){
    if(o.x){
     if(s.at==='A'&&o.id==='read'){let eb=btn('展开信纸',o.id,stage,'envspot');eb.style.left=px(o.x);eb.style.top=py(o.y);continue}
     let icon=((s.at==='news'||s.at==='news_retry')&&o.id==='foundmom'&&helpStep>=3)?'inspect':o.icon
     let b=btn('',o.id,stage,'obj');b.setAttribute('aria-label',o.label)
     if(o.w&&o.h){b.style.left=rawX(o.x)+'px';b.style.top=rawY(o.y)+'px';b.style.width=(o.w*12.8*z)+'px';b.style.height=(o.h*7.2*z)+'px'}
     else{b.style.left=px(o.x);b.style.top=py(o.y)}
     if(icon!=='hidden')art('ui/'+icon,b)
    }else{
     if(!st)st=el('div','opt stack'+(mix?' mixed':'')+(s.at==='outside'?' voice':''))
     btn(o.label,o.id,st)
    }
   }
   btn('提示','@help',stage,'help')
  }
  let mbtn=btn('医学知识','@med',stage,'medbtn')
  if(unread>0)el('span','badge','',mbtn)
  btn('菜单','@menu',stage,'menu')
 }
 el('span','credit','部分 AI 生成')
 if(showLog){
  let card=el('div','stack','',el('div','dialog fill'))
  el('b','','最近对白',card)
  let box=el('div','logbox'+(largeText?' big':''),'',card)
  let list=(s&&Array.isArray(s.log))?s.log.slice(-12):[]
  if(!list.length)el('div','','暂无已读对白。',box)
  else for(let item of list){let row=el('div','','',box);if(item.role)el('b','',item.role+'：',row);el('span','',item.text,row)}
  btn('返回','@log_close',card,'fullbtn')
  setTimeout(()=>{box.scrollTop=box.scrollHeight},0)
 }else if(modal){
  let bv=quiet?0:bgmVol,sv=quiet?0:sfxVol
  let card=el('div','stack','',el('div','dialog fill'))
  el('b','','设置与说明',card)
  el('div','','组长/程序与交互：占德龄 ｜ 原创剧本与焦躁值构想：姚诗语 ｜ 美术制作：杜紫云（部分 AI 辅助，故事虚构，不能用于诊断）',card)

  let r1=el('div','row','',card),v1=el('div','vol','',r1)
  el('span','lbl','配乐音量',v1);btn('－','@bgm-',v1);el('span','val',bv>0?bv+'%':'关',v1);btn('＋','@bgm+',v1)
  btn(quiet?'全部静音：开':'全部静音：关','@sound',r1,'colbtn')

  let r2=el('div','row','',card),v2=el('div','vol','',r2)
  el('span','lbl','动作声音',v2);btn('－','@sfx-',v2);el('span','val',sv>0?sv+'%':'关',v2);btn('＋','@sfx+',v2)
  btn(largeText?'对白字号：大字':'对白字号：标准','@font',r2,'colbtn')

  let r3=el('div','row','',card)
  btn(alwaysHint?'探索提示：一直打开':'探索提示：按需查看','@hint_mode',r3,'colbtn')
  btn('存档与读档','@saves',r3,'colbtn')
  btn((document.fullscreenElement||document.webkitFullscreenElement)?'退出全屏':'切换全屏','@full',r3,'colbtn')
  if(fullTip){let ft=el('div','',fullTip,card);ft.style.fontSize='16px';ft.style.color='#8c4b32'}

  let r4=el('div','row','',card)
  btn('回忆档案 '+profile.collection.length+'/4','@archives',r4,'colbtn')
  btn('抉择回溯','@rewind',r4,'colbtn')
  btn('清空所有进度','@reset',r4,'colbtn danger')

  if(s){
   let r5=el('div','row','',card)
   btn('最近对白','@log',r5,'colbtn')
   if(canFast(s))btn('对白快进','@fast',r5,'colbtn')
   if(v&&v.skip)btn('略过这段','@skip',r5,'colbtn')
   let r6=el('div','row','',card)
   btn('从头开始','@start',r6,'colbtn')
   btn('回到标题','@home',r6,'colbtn')
  }
  el('div','','快捷键：空格/回车 下一句 ｜ A 自动播放 ｜ F 快进 ｜ S 存读档 ｜ L 最近对白 ｜ M 医学知识 ｜ H 回忆档案 ｜ Esc 菜单',card)
  btn('返回游戏','@menu',card,'fullbtn')
 }
}
window.onkeydown=e=>{
 if(e.repeat)return
 const tag=(document.activeElement&&document.activeElement.tagName||'').toUpperCase()
 if(tag==='INPUT'||tag==='TEXTAREA')return
 const k=e.key.toLowerCase()
 if(activeSheet){if(e.key==='Escape')closeOverlay();return}
 if(e.key==='Escape'){if(showLog)act('@log_close');else act('@menu');return}
 if(e.key===' '||e.key==='Enter'){
  e.preventDefault()
  if(!modal&&!showLog&&s&&book[s.at].lines[s.idx])act('@next')
  return
 }
 if(modal||showLog)return
 if(k==='m'){act('@med');return}
 if(k==='h'){act('@archives');return}
 if(k==='s'){act('@saves');return}
 if(s&&k==='l'){act('@log');return}
 if(s&&k==='a'&&canFast(s)){act('@auto');return}
 if(s&&k==='f'&&canFast(s)){act('@fast');return}
}
draw()
