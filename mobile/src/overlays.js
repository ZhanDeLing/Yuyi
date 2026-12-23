/* 《余忆》网页/手机版弹窗视图层（View - Overlays）：医学知识、回忆档案、多槽位存档、3D 拆信 */
function openMedSheet(cardId){
 pauseAutoTimer();modal=false;showLog=false;activeSheet='med'
 if(cardId)selCardId=cardId
 else if(profile.unlocked_cards.length){
  const unread=profile.unlocked_cards.find(id=>!profile.read_cards.includes(id))
  selCardId=unread||profile.unlocked_cards[profile.unlocked_cards.length-1]
 }
 if(profile.unlocked_cards.includes(selCardId)&&!profile.read_cards.includes(selCardId)){profile.read_cards.push(selCardId);persist()}
 hideToast();draw();renderOverlay()
}
function openArchivesSheet(tabName){
 pauseAutoTimer();modal=false;showLog=false;activeSheet='archives'
 arcTab=tabName||'endings';arcDetail=''
 draw();renderOverlay()
}
function openSavesSheet(){
 pauseAutoTimer();modal=false;showLog=false;activeSheet='saves';savePending=null;saveMsg=''
 draw();renderOverlay()
}
function openFastSheet(){
 stopAuto();modal=false;showLog=false;activeSheet='fast';fastMsg=''
 draw();renderOverlay()
}
function openResetConfirm(){
 stopAuto();modal=false;showLog=false;activeSheet='reset'
 draw();renderOverlay()
}
function openLetterCeremony(fromStory){
 pauseAutoTimer();modal=false;showLog=false;activeSheet='letter'
 letterMode={fromStory:!!fromStory,phase:'sealed'}
 if(!profile.archives.includes('letter_full')){profile.archives.push('letter_full');persist()}
 draw();renderOverlay()
}
function closeOverlay(){
 activeSheet=null;letterMode=null;savePending=null
 overlay.className='';overlay.textContent='';draw()
 if(autoPlay)scheduleAuto()
}
function oel(tag,cl,t,p){
 let e=document.createElement(tag);if(cl)e.className=cl
 if(t!==undefined&&t!=='')e.textContent=t
 if(p)p.appendChild(e);return e
}

function exportSavesJson(){
 const blob=new Blob([JSON.stringify({version:8,exportedAt:new Date().toISOString(),s:saved,autoTime,slots,profile},null,2)],{type:'application/json'})
 const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='余忆-进度备份.json';a.click()
 saveMsg='已导出进度备份文件（不含个人 API Key）。';renderOverlay()
}
function validateBackupObj(obj){
 if(!obj||typeof obj!=='object'||Array.isArray(obj))return {ok:false,err:'备份文件不是有效的 JSON 对象。'}
 if(obj.version!==undefined&&![6,7,8].includes(obj.version))return {ok:false,err:'不支持的备份版本号。'}
 const nextAuto=obj.s?migrate(obj.s):null
 if(obj.s&&!nextAuto)return {ok:false,err:'备份中的自动存档节点无效或已损坏。'}
 let nextSlots=null,validSlotCount=0
 if(obj.slots!==undefined){
  if(!Array.isArray(obj.slots)||obj.slots.length>3)return {ok:false,err:'备份中的手动存档槽位格式无效。'}
  nextSlots=[0,1,2].map(i=>{
   const e=obj.slots[i];if(!e)return null
   const ms=migrate(e.state);if(!ms)throw Error('手动存档 '+(i+1)+' 节点无效')
   validSlotCount++;return {state:ms,time:Number(e.time)||Date.now()}
  })
 }
 const validCardIds=new Set(medKB.cards.map(c=>c.id)),validArcIds=new Set(ARCHIVES_META.map(a=>a.id)),validEnds=new Set(ENDINGS_META.map(e=>e.id))
 let nextProf=null
 if(obj.profile!==undefined){
  if(!obj.profile||typeof obj.profile!=='object'||Array.isArray(obj.profile))return {ok:false,err:'备份中的档案记录格式无效。'}
  nextProf={
   unlocked_cards:(Array.isArray(obj.profile.unlocked_cards)?obj.profile.unlocked_cards:[]).filter(id=>validCardIds.has(id)),
   read_cards:(Array.isArray(obj.profile.read_cards)?obj.profile.read_cards:[]).filter(id=>validCardIds.has(id)),
   archives:(Array.isArray(obj.profile.archives)?obj.profile.archives:[]).filter(id=>validArcIds.has(id)),
   collection:(Array.isArray(obj.profile.collection)?obj.profile.collection:[]).filter(id=>validEnds.has(id)),
   seen:(Array.isArray(obj.profile.seen)?obj.profile.seen:[]).filter(x=>typeof x==='string')
  }
 }
 if(!nextAuto&&validSlotCount===0&&(!nextProf||(!nextProf.collection.length&&!nextProf.unlocked_cards.length&&!nextProf.archives.length&&!nextProf.seen.length))){
  return {ok:false,err:'备份文件为空或不含可恢复的《余忆》有效进度。'}
 }
 return {ok:true,nextAuto,autoTime:Number(obj.autoTime)||Date.now(),nextSlots,validSlotCount,nextProf}
}
function importSavesJson(file){
 const reader=new FileReader()
 reader.onload=()=>{
  try{
   const obj=JSON.parse(reader.result)
   const parsed=validateBackupObj(obj)
   if(!parsed.ok){saveMsg='导入失败：'+parsed.err+'（本地原存档未受影响）';renderOverlay();return}
   savePending={type:'import',parsed}
  }catch(err){saveMsg='导入失败：'+(err.message||'JSON 格式不正确')+'（本地原存档未受影响）'}
  renderOverlay()
 }
 reader.readAsText(file)
}

function renderOverlay(){
 if(!activeSheet){overlay.className='';overlay.textContent='';return}
 overlay.className='open';overlay.textContent=''

 /* 1. 锁定 V0.7 信封 3D 开合与手写信纸动画 */
 if(activeSheet==='letter'&&letterMode){
  let wrap=oel('div','env-stage','',overlay)
  if(letterMode.phase==='sealed'||letterMode.phase==='opening'){
   let box=oel('div','envelope-box'+(letterMode.phase==='opening'?' opening':''),'',wrap)
   oel('div','env-flap','',box);oel('div','rising-sheet','',box);oel('div','env-pocket','',box)
   oel('div','env-stamp','旧邮票',box)
   let ad=oel('div','env-addr','',box);oel('div','to',LETTER_DATA.to,ad);oel('div','pencil',LETTER_DATA.addr,ad)
   oel('div','env-tip',letterMode.phase==='opening'?'正在抽出信纸……':'轻触信封封口，展开妈妈写的信',wrap)
   box.onclick=()=>{
    if(letterMode.phase!=='sealed')return
    sound('paper');letterMode.phase='opening';renderOverlay()
    setTimeout(()=>{if(letterMode){letterMode.phase='paper';renderOverlay()}},620)
   }
   if(!letterMode.fromStory){let cb=oel('button','smbtn','返回档案',wrap);cb.style.marginTop='14px';cb.onclick=()=>{activeSheet='archives';arcTab='items';letterMode=null;renderOverlay()}}
   return
  }
  let paper=oel('div','letter-paper'+(largeText?' big':'')+(letterMode.phase==='closing'?' closing':''),'',wrap)
  let firstLine=oel('div','','',paper)
  for(let cx of LETTER_DATA.crossed)oel('span','strike',cx,firstLine)
  oel('b','',LETTER_DATA.salutation,firstLine)
  for(let p of LETTER_DATA.paras)oel('p','letter-p',p,paper)
  let sg=oel('div','letter-sign','',paper)
  oel('span','',LETTER_DATA.signMom,sg);let dot=oel('span','ink-dot','',sg);dot.title='钢笔尖在纸上洇出的小蓝点';oel('span','','　'+LETTER_DATA.signName,sg)
  let ft=oel('div','letter-ft','',paper)
  let doneBtn=oel('button','smbtn active',letterMode.fromStory?'把信轻轻铺平（继续剧情）':'折好收起',ft)
  doneBtn.onclick=()=>{
   if(letterMode.phase==='closing')return
   sound('paper');letterMode.phase='closing';renderOverlay()
   const isStory=letterMode.fromStory
   setTimeout(()=>{
    if(isStory&&s){closeOverlay();go(s,'read_after');checkUnlocks(s.at);persist();draw()}
    else{activeSheet='archives';arcTab='items';letterMode=null;renderOverlay()}
   },330)
  }
  return
 }

 /* 2. 清空所有进度二次确认 */
 if(activeSheet==='reset'){
  let sh=oel('div','sheet','',overlay);sh.style.height='auto';sh.style.width='min(560px,88%)'
  let hd=oel('div','sheet-hd','',sh);oel('b','','确定清空所有进度吗？',hd)
  let m=oel('div','med-main','',sh)
  oel('div','sec warnbox','自动存档、三个手动存档、已读对白记录、医学手记解锁状态、回忆旧物和已解锁的结局收藏都会全部清空且无法恢复。音量、字号和个人 API 接口设置会保留。',m)
  let rw=oel('div','row','',m)
  let b1=oel('button','smbtn colbtn','取消',rw);b1.onclick=closeOverlay
  let b2=oel('button','smbtn colbtn danger','确认全部清空',rw)
  b2.onclick=()=>{
   s=saved=null;autoTime=0;slots=[null,null,null]
   profile={unlocked_cards:[],read_cards:[],archives:[],collection:[],seen:[]}
   chatHistory=[];bgm.pause();effect.pause();track=''
   try{localStorage.removeItem('yuyi8');localStorage.removeItem('yuyi7');localStorage.removeItem('yuyi6')}catch(e){}
   closeOverlay()
  }
  return
 }

 /* 3. 对白快进与自动播放弹窗 */
 if(activeSheet==='fast'){
  let sh=oel('div','sheet','',overlay);sh.style.height='auto';sh.style.width='min(560px,88%)'
  let hd=oel('div','sheet-hd','',sh);oel('b','','对白快进与自动播放',hd)
  let cls=oel('button','smbtn','返回游戏',hd);cls.onclick=closeOverlay
  let m=oel('div','med-main','',sh)
  oel('div','sec',fastMsg||'快进与自动播放遇到选项、客厅探索、合照、信件或关键互动时都会自动停止，绝不替你做决定，也不会遗漏医学手记解锁与变量记录。',m)
  let bRead=oel('button','smbtn fullbtn','跳过已读对白（遇到未读或互动立即停下）',m)
  bRead.disabled=!canFast(s)||!isSeen(s);bRead.onclick=()=>{fastRun('read');closeOverlay()}
  let bAll=oel('button','smbtn fullbtn','快进至下一互动节点（含未读对白）',m)
  bAll.disabled=!canFast(s);bAll.onclick=()=>{fastRun('all');closeOverlay()}
  let bAuto=oel('button','smbtn fullbtn'+(autoPlay?' active':''),autoPlay?'停止自动播放':'开启自动播放对白（按字数节奏自动翻页）',m)
  bAuto.disabled=!canFast(s);bAuto.onclick=()=>{autoPlay=!autoPlay;closeOverlay();if(autoPlay)scheduleAuto()}
  return
 }

 /* 4. 多槽位存读档系统（自动档 + 3 个手动档 + 导出/导入 + 二次确认） */
 if(activeSheet==='saves'){
  let sh=oel('div','sheet','',overlay)
  let hd=oel('div','sheet-hd','',sh)
  oel('b','','存档与读档（结局收藏独立于单个存档永久保留）',hd)
  let tbar=oel('div','tabs','',hd)
  let expB=oel('button','smbtn','导出备份',tbar);expB.onclick=exportSavesJson
  let impB=oel('button','smbtn','导入备份',tbar)
  impB.onclick=()=>{let fi=document.createElement('input');fi.type='file';fi.accept='.json';fi.onchange=e=>{if(e.target.files[0])importSavesJson(e.target.files[0])};fi.click()}
  let cls=oel('button','smbtn','返回游戏',tbar);cls.onclick=closeOverlay
  let m=oel('div','med-main','',sh)

  if(savePending){
   let box=oel('div','sec warnbox','',m)
   const tips={
    save:'确定覆盖「手动存档 '+(savePending.slot+1)+'」吗？',
    load:'确定读取该存档吗？当前未手动保存的自动进度将被替换，已解锁的结局收藏保留。',
    del:'确定删除「手动存档 '+(savePending.slot+1)+'」吗？删除后无法恢复。',
    import:'确定导入这份备份吗？'
   }
   oel('h4','',tips[savePending.type],box)
   if(savePending.type==='import'){
    const p=savePending.parsed
    const loc=p.nextAuto?(CP_MAP[p.nextAuto.at]||book[p.nextAuto.at].hint||p.nextAuto.at):'无'
    oel('div','','备份预览：自动存档（'+loc+'）｜ 有效手动档 '+p.validSlotCount+' 个 ｜ 结局收藏与医学手记将与本机记录合并去重，不误删已有收藏。',box)
   }
   let rw=oel('div','row','',box)
   let bc=oel('button','smbtn colbtn','取消',rw);bc.onclick=()=>{savePending=null;renderOverlay()}
   let bo=oel('button','smbtn colbtn '+(savePending.type==='del'?'danger':'active'),'确认',rw)
   bo.onclick=()=>{
    const cur=savePending;savePending=null
    const {type,slot}=cur
    if(type==='save'&&s){
     slots[slot]={state:JSON.parse(JSON.stringify(s)),time:Date.now()}
     saveMsg=persist()?'已保存到手动存档 '+(slot+1)+'。':'已暂存到当前页，但浏览器存储失败（空间不足或禁写），请及时「导出备份」。'
    }else if(type==='del'){
     slots[slot]=null
     saveMsg=persist(false)?'已删除手动存档 '+(slot+1)+'。':'当前页已移除，但浏览器存储写入失败。'
    }else if(type==='load'){
     const src=slot===-1?saved:(slots[slot]&&slots[slot].state)
     const ms=migrate(src)
     if(ms){s=ms;helpStep=0;lastLineTs=0;persist();sound();closeOverlay();return}
     saveMsg='该存档损坏或无法读取。'
    }else if(type==='import'){
     const p=cur.parsed
     if(p.nextProf){
      const merge=(a,b)=>Array.from(new Set([...(a||[]),...(b||[])]))
      profile.unlocked_cards=merge(profile.unlocked_cards,p.nextProf.unlocked_cards)
      profile.read_cards=merge(profile.read_cards,p.nextProf.read_cards)
      profile.archives=merge(profile.archives,p.nextProf.archives)
      profile.collection=merge(profile.collection,p.nextProf.collection)
      profile.seen=merge(profile.seen,p.nextProf.seen)
     }
     if(p.nextSlots)for(let i=0;i<3;i++)if(p.nextSlots[i])slots[i]=p.nextSlots[i]
     if(p.nextAuto){saved=p.nextAuto;autoTime=p.autoTime;if(s){s=JSON.parse(JSON.stringify(p.nextAuto));helpStep=0;lastLineTs=0}}
     const okWrite=persist(false)
     saveMsg=okWrite?'已成功导入备份并合并结局收藏！':'已恢复到当前页，但浏览器存储写入失败，刷新后可能丢失，请检查存储权限。'
     sound()
    }
    renderOverlay()
   }
   return
  }

  if(saveMsg)oel('div','sec',saveMsg,m)
  let grid=oel('div','save-grid','',m)
  const renderTile=(title,slotIdx,entry)=>{
   let tile=oel('div','save-tile','',grid)
   oel('b','',title,tile)
   if(entry&&entry.state&&book[entry.state.at]){
    const st=entry.state,v=book[st.at]
    let img=oel('img','save-prev','',tile);img.src=files[v.bg];img.alt=''
    const loc=CP_MAP[st.at]||v.hint||(v.end?'结局：'+v.hint:'剧情进行中')
    const tm=entry.time?new Date(entry.time).toLocaleString('zh-CN'):'上次自动保存'
    oel('div','',loc+' ｜ '+tm,tile)
   }else{
    oel('div','','空存档位',tile)
   }
   let rw=oel('div','row','',tile)
   if(slotIdx>=0){
    let bs=oel('button','smbtn colbtn',entry?'覆盖保存':'保存到此位',rw)
    bs.disabled=!s
    bs.onclick=()=>{if(!s)return;if(entry){savePending={type:'save',slot:slotIdx};renderOverlay()}else{slots[slotIdx]={state:JSON.parse(JSON.stringify(s)),time:Date.now()};saveMsg=persist()?'已保存到手动存档 '+(slotIdx+1)+'。':'已暂存到当前页，但浏览器存储失败（空间不足或禁写），请及时「导出备份」。';renderOverlay()}}
   }
   let bl=oel('button','smbtn colbtn','读取',rw)
   bl.disabled=!(entry&&entry.state)
   bl.onclick=()=>{savePending={type:'load',slot:slotIdx};renderOverlay()}
   if(slotIdx>=0&&entry){
    let bd=oel('button','smbtn danger','删除',rw)
    bd.onclick=()=>{savePending={type:'del',slot:slotIdx};renderOverlay()}
   }
  }
  renderTile('自动存档（每步自动更新）',-1,saved?{state:saved,time:autoTime}:null)
  for(let i=0;i<3;i++)renderTile('手动存档 '+(i+1),i,slots[i])
  return
 }

 /* 5. 回忆档案（锁定为唯一结局收藏入口 + 《底特律》式抉择回溯流程图 + 旧物原件） */
 if(activeSheet==='archives'){
  let sh=oel('div','sheet','',overlay)
  let hd=oel('div','sheet-hd','',sh)
  oel('b','','回忆档案（已发现结局 '+profile.collection.length+'/4）',hd)
  let tabs=oel('div','tabs','',hd)
  const addTab=(id,lbl)=>{let b=oel('button','smbtn'+(arcTab===id?' active':''),lbl,tabs);b.onclick=()=>{arcTab=id;arcDetail='';renderOverlay()}}
  addTab('endings','结局收藏 '+profile.collection.length+'/4')
  addTab('flow','抉择流程图与回溯')
  addTab('items','旧物与信件原件')
  let cls=oel('button','smbtn','返回游戏',hd);cls.onclick=closeOverlay
  let main=oel('div','med-main','',sh)

  if(arcTab==='endings'){
   if(arcDetail){
    const meta=ENDINGS_META.find(x=>x.id===arcDetail),open=profile.collection.includes(arcDetail)
    let box=oel('div','sec','',main);box.style.display='flex';box.style.flexDirection='column';box.style.gap='12px'
    oel('h4','',open?('结局 '+meta.id+' · 《'+meta.title+'》'):'未解锁结局 · 探索提示',box)
    if(open){
     let im=oel('img','end-detail-img','',box);im.src=files[meta.bg];im.alt=''
     oel('div','',meta.epilogue,box)
    }else{
     oel('div','',meta.clue,box)
    }
    let bk=oel('button','smbtn','返回结局收藏',box);bk.onclick=()=>{arcDetail='';renderOverlay()}
    return
   }
   oel('div','sec','所有收藏画作均取自《余忆》游戏原画。点击未解锁卡片可查看探索提示；重开游戏、读档或回溯均保留已解锁的结局收藏。',main)
   let grid=oel('div','end-grid','',main)
   const cnNum=['一','二','三','四']
   ENDINGS_META.forEach((meta,idx)=>{
    const open=profile.collection.includes(meta.id)
    let c=oel('div','end-card'+(open?'':' locked'),'',grid)
    let pw=oel('div','end-pic','',c),im=oel('img','','',pw);im.src=files[meta.bg];im.alt=''
    if(!open)oel('div','end-mask','未解锁 · 点击查看探索提示',pw)
    let ft=oel('div','','',c);ft.style.display='flex';ft.style.justifyContent='space-between';ft.style.alignItems='center'
    oel('b','',open?('结局'+cnNum[idx]+' ·《'+meta.title+'》'):('结局'+cnNum[idx]+' · ？？？'),ft)
    oel('span','',open?'查看结局回忆 ›':'探索提示 ›',ft)
    c.onclick=()=>{arcDetail=meta.id;renderOverlay()}
   })
   return
  }

  if(arcTab==='flow'){
   const curState=s||saved
   const m=assess(curState?curState.flags:{})
   let note=oel('div','sec','',main)
   oel('h4','','故事倾向记录（源自组员 A 姚诗语「焦躁值」构想 · 仅用于多结局叙事分支，绝非道德或医学风险评分）',note)
   if(!curState)oel('div','','尚未开始本轮游玩，下面预览 9 个关键抉择节点；推进剧情经过后会自动点亮并支持随时回溯重选。',note)
   let mr=oel('div','meter-row','',note)
   const addMeter=(lbl,val,max)=>{
    let box=oel('div','meter','',mr)
    let mh=oel('div','meter-hd','',box);oel('span','',lbl,mh);oel('b','',val+' / '+max,mh)
    let bar=oel('div','meter-bar','',box),fl=oel('div','meter-fill','',bar);fl.style.width=(Math.min(100,val/max*100))+'%'
   }
   addMeter('小满的焦躁',m.tension,5);addMeter('独自承担',m.burden,4);addMeter('停下倾听',m.listen,4)

   let sec2=oel('div','sec','',main)
   oel('h4','','9 个关键剧情回溯点（点击已到达节点可还原当时完整状态与数值，绝不重复叠加；结局收藏保留）',sec2)
   let fg=oel('div','flow-grid','',sec2)
   for(let [k,ch,title] of CP_ORDER){
    const has=!!(curState&&curState.cp&&curState.cp[k])
    let nb=oel('button','flow-node '+(has?'reach':'miss'),'',fg)
    oel('small','',ch+(has?' · 已到达（点击回溯）':' · 未到达'),nb)
    oel('b','',title,nb)
    if(has){
     nb.onclick=()=>{
      let kept={};for(let [ck] of CP_ORDER){if(curState.cp[ck])kept[ck]=curState.cp[ck];if(ck===k)break}
      s=JSON.parse(JSON.stringify(curState.cp[k]));s.cp=kept;helpStep=0;lastLineTs=0
      persist();sound();closeOverlay()
     }
    }
   }
   return
  }

  // arcTab === 'items'
  for(let item of ARCHIVES_META){
   const unlocked=profile.archives.includes(item.id)
   let sec=oel('div','sec','',main)
   oel('h4','',(unlocked?'【已收录】':'【尚未在剧情中遇到】')+item.title+'（'+item.when+'）',sec)
   oel('div','',unlocked?item.summary:'推进对应章节或支线后自动收录。',sec)
   if(unlocked&&item.kind==='letter'){let b=oel('button','smbtn active','重温开信动画与手写信纸原件',sec);b.style.marginTop='10px';b.onclick=()=>openLetterCeremony(false)}
   if(unlocked&&item.kind==='audio'){let b=oel('button','smbtn','试听渡轮汽笛声',sec);b.style.marginTop='10px';b.onclick=()=>sound('ferry')}
  }
  return
 }

 /* 6. 严格锁定 V0.7 原版「医学知识与照护助手（MK01-MK08 + 左右分栏 + 接口设置 + 推荐问题）」 */
 let sh=oel('div','sheet','',overlay)
 let hd=oel('div','sheet-hd','',sh)
 oel('b','','医学知识与照护助手（'+profile.unlocked_cards.length+'/'+medKB.cards.length+' 已解锁）',hd)
 let tabs=oel('div','tabs','',hd)
 let t1=oel('button','smbtn'+(medTab==='cards'?' active':''),'知识卡片与问答',tabs);t1.onclick=()=>{medTab='cards';renderOverlay()}
 let t2=oel('button','smbtn'+(medTab==='cfg'?' active':''),apiCfg.online&&apiCfg.apiKey?'接口设置（在线已启用）':'接口设置（当前离线模式）',tabs);t2.onclick=()=>{medTab='cfg';renderOverlay()}
 let cls=oel('button','smbtn','返回游戏',hd);cls.onclick=closeOverlay

 if(medTab==='cfg'){
  let main=oel('div','med-main','',sh)
  let s1=oel('div','sec','',main)
  oel('h4','','离线知识库 vs 在线 AI 双模式说明',s1)
  oel('div','','1. 离线模式（默认推荐）：100% 使用内置的权威医学知识库（WHO / NIA / CDC / Alzheimer\'s Association / NICE NG97）与本地检索算法，无需联网、无需任何密钥。',s1)
  oel('div','','2. 在线模式（可选）：你可自行填入兼容 OpenAI 格式的个人接口与密钥。在线提问时，系统会把你的问题、相关科普卡片和接口凭据直接发往你填写的服务地址（请勿输入个人病历或隐私信息）；断网或失败时自动无缝回退到离线知识库。默认仅保存在内存，关闭页面即销毁。',s1)
  let s2=oel('div','sec','',main)
  oel('h4','','接口参数配置（支持 DeepSeek / 通义千问 / 智谱 / Kimi / OpenAI 等兼容接口）',s2)
  let pRow=oel('div','qchips','',s2)
  const PRESETS=[
   ['一键填 DeepSeek','https://api.deepseek.com/v1/chat/completions','deepseek-chat'],
   ['一键填 通义千问','https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions','qwen-plus'],
   ['一键填 智谱 GLM','https://open.bigmodel.cn/api/paas/v4/chat/completions','glm-4-flash'],
   ['一键填 Kimi','https://api.moonshot.cn/v1/chat/completions','moonshot-v1-8k'],
   ['一键填 OpenAI','https://api.openai.com/v1/chat/completions','gpt-4o-mini']
  ]
  for(let [lbl,u,m] of PRESETS){
   let pb=oel('button','qchip',lbl,pRow)
   pb.onclick=()=>{apiCfg.apiUrl=u;apiCfg.model=m;apiCfg.online=true;saveApiCfg();renderOverlay()}
  }
  let g=oel('div','cfggrid','',s2)
  oel('span','','当前模式',g)
  let mBtn=oel('button','smbtn'+(apiCfg.online?' active':''),apiCfg.online?'在线 AI 模式（点击切回离线）':'离线知识库模式（点击开启在线）',g)
  mBtn.onclick=()=>{apiCfg.online=!apiCfg.online;saveApiCfg();renderOverlay()}
  oel('span','','接口地址',g)
  let inpUrl=oel('input','','',g);inpUrl.value=apiCfg.apiUrl;inpUrl.placeholder='如 https://api.deepseek.com/v1/chat/completions（填根域名会自动补全）';inpUrl.onchange=e=>{apiCfg.apiUrl=e.target.value;saveApiCfg()}
  oel('span','','模型名称',g)
  let inpModel=oel('input','','',g);inpModel.value=apiCfg.model;inpModel.placeholder='如 deepseek-chat / gpt-4o-mini / qwen-plus';inpModel.onchange=e=>{apiCfg.model=e.target.value;saveApiCfg()}
  oel('span','','API Key',g)
  let inpKey=oel('input','','',g);inpKey.type='password';inpKey.value=apiCfg.apiKey;inpKey.placeholder='填写你自己的 API Key（绝不明文显示）';inpKey.onchange=e=>{apiCfg.apiKey=e.target.value;saveApiCfg()}
  oel('span','','本机保存',g)
  let remWrap=oel('div','','',g)
  let remBtn=oel('button','smbtn',apiCfg.remember?'已勾选：仅在本机浏览器记住配置':'默认：仅本次打开有效（关页面即销毁）',remWrap)
  remBtn.onclick=()=>{apiCfg.remember=!apiCfg.remember;saveApiCfg();renderOverlay()}
  let clrBtn=oel('button','smbtn','一键清除本机 Key',remWrap);clrBtn.style.marginLeft='8px'
  clrBtn.onclick=()=>{apiCfg.apiKey='';apiCfg.online=false;apiCfg.remember=false;saveApiCfg();renderOverlay()}
  return
 }

 let body=oel('div','med-body','',sh),list=oel('div','med-list','',body)
 for(let c of medKB.cards){
  const isUn=profile.unlocked_cards.includes(c.id),isUnread=isUn&&!profile.read_cards.includes(c.id)
  let b=oel('button','card-tab'+(selCardId===c.id?' sel':'')+(!isUn?' locked':''),'',list)
  if(isUnread)oel('span','dot','',b)
  oel('span','',c.id+' · '+(isUn?c.title:'待剧情解锁（可提前查阅）'),b)
  b.onclick=()=>{selCardId=c.id;if(isUn&&!profile.read_cards.includes(c.id)){profile.read_cards.push(c.id);persist();draw()}renderOverlay()}
 }
 let main=oel('div','med-main','',body)
 const card=medKB.cards.find(x=>x.id===selCardId)||medKB.cards[0],isUn=profile.unlocked_cards.includes(card.id)
 oel('div','',medKB.meta.disclaimer,oel('div','sec warnbox','',main))
 let sStory=oel('div','sec','',main)
 oel('h4','',card.id+' · '+card.title+(isUn?'':'（尚未在当前剧情触发，你正在提前浏览科普）'),sStory)
 oel('div','','【对应剧情】'+card.story,sStory)
 oel('div','','【医学解释】'+card.explanation,sStory)
 let sMan=oel('div','sec','',main)
 oel('h4','','现实中可能出现的表现 & 日常照护注意事项',sMan)
 let ul1=oel('ul','','',sMan);for(let m of card.manifestations)oel('li','','表现：'+m,ul1);for(let t of card.care_tips)oel('li','','照护：'+t,ul1)
 let sMis=oel('div','sec warnbox','',main)
 oel('h4','','需要注意的误区 & 权威参考资料',sMis)
 let ul2=oel('ul','','',sMis);for(let m of card.misconceptions)oel('li','',m,ul2)
 oel('div','','参考来源：'+card.references.join(' ｜ '),sMis)
 let sAI=oel('div','sec','',main)
 oel('h4','','医学科普问答（当前：'+(apiCfg.online&&apiCfg.apiKey?'在线 AI + 本地知识库护栏':'离线权威知识库检索')+'）',sAI)
 oel('div','','点击推荐问题或输入你的疑问：',sAI)
 let chips=oel('div','qchips','',sAI);for(let item of (card.qa||[])){let qb=oel('button','qchip',item.q,chips);qb.onclick=()=>askMedAI(item.q)}
 let bar=oel('div','askbar','',sAI)
 let inp=oel('input','','',bar);inp.placeholder='输入问题，例如：什么情况下需要去记忆门诊？母亲患病一定会遗传吗？'
 inp.onkeydown=e=>{e.stopPropagation();if(e.key==='Enter')askMedAI(inp.value)}
 let send=oel('button','smbtn active',aiBusy?'检索中…':'提问',bar);send.disabled=aiBusy;send.onclick=()=>askMedAI(inp.value)
 if(chatHistory.length){
  let clog=oel('div','chatlog','',sAI)
  for(let m of chatHistory.slice(-8)){
   let row=oel('div','msg '+(m.role==='user'?'u':'a'),m.text,clog)
   if(m.sources&&m.sources.length){let sr=oel('div','','依据卡片：'+m.sources.join('、'),row);sr.style.fontSize='13px';sr.style.marginTop='6px';sr.style.color='#7a5c47'}
  }
 }
 if(scrollChatBottom){scrollChatBottom=false;setTimeout(()=>{main.scrollTop=main.scrollHeight},0)}
}

