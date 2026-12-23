/* 《余忆》网页/手机版医学检索与 AI 服务层（Service）：离线双字检索 + 可选在线兼容 API */
function bigrams(t){
 const c=(t||'').toLowerCase().replace(/[\s，。？！、：；“”‘’「」『』（）()【】《》·\-—,.?!:;]/g,'')
 if(c.length<=1)return c?new Set([c]):new Set()
 const out=new Set();for(let i=0;i<c.length-1;i++)out.add(c.slice(i,i+2));return out
}
function contentBigrams(t){
 let low=(t||'').toLowerCase()
 for(let p of STOP_PHRASES)low=low.split(p).join(' ')
 return bigrams(low)
}
function expandQuery(q){
 let low=(q||'').toLowerCase(),extra=[],syn=medKB.synonyms||{}
 for(let k in syn){const arr=syn[k];if(low.includes(k)||arr.some(w=>low.includes(w)))extra.push(k,...arr)}
 return low+' '+extra.join(' ')
}
function searchOfflineKB(query,curId){
 const raw=(query||'').trim()
 if(!raw)return {mode:'offline',answer:'请输入你想了解的阿尔茨海默病科普或日常照护问题，或直接点击上方的推荐问题。',sources:[]}
 for(let c of medKB.cards)for(let item of (c.qa||[]))if(item.q.trim()===raw)return {mode:'offline',answer:item.a,sources:[c.id+'《'+c.title+'》']}
 const exp=expandQuery(raw),qbi=contentBigrams(raw);let scored=[]
 for(let c of medKB.cards){
  let kwHits=(c.keywords||[]).reduce((acc,kw)=>acc+(exp.includes(kw.toLowerCase())?2.8:0),0)
  for(let item of (c.qa||[])){
   let qaBi=contentBigrams(item.q+item.a),qOnly=contentBigrams(item.q),overlap=0,exact=0
   qbi.forEach(b=>{if(qaBi.has(b))overlap++;if(qOnly.has(b))exact++})
   if(kwHits<=0&&exact<=0&&overlap<2)continue
   let bonus=(c.id===curId&&(kwHits>0||overlap>=2))?0.6:0
   let sc=kwHits+exact*2.2+overlap*0.55+bonus
   if(sc>=2.6)scored.push({sc,c,item})
  }
 }
 scored.sort((a,b)=>b.sc-a.sc)
 if(scored.length&&scored[0].sc>=2.8){
  const top=scored[0];let ans=top.item.a,srcs=[top.c.id+'《'+top.c.title+'》']
  if(scored.length>1&&scored[1].c.id!==top.c.id&&scored[1].sc>=top.sc*0.72){
   ans+='\n\n—— 补充参考（'+scored[1].c.title+'）——\n'+scored[1].item.a;srcs.push(scored[1].c.id+'《'+scored[1].c.title+'》')
  }
  return {mode:'offline',answer:ans,sources:srcs}
 }
 let cScored=[]
 for(let c of medKB.cards){
  let kwHits=(c.keywords||[]).reduce((acc,kw)=>acc+(exp.includes(kw.toLowerCase())?2.8:0),0)
  let fbi=contentBigrams(c.title+c.explanation+(c.care_tips||[]).join('')+(c.misconceptions||[]).join('')),ov=0
  qbi.forEach(b=>{if(fbi.has(b))ov++})
  if(kwHits<=0&&ov<2)continue
  let bonus=(c.id===curId&&(kwHits>0||ov>=2))?0.5:0
  let sc=kwHits+ov*0.45+bonus;if(sc>=2.4)cScored.push({sc,c})
 }
 cScored.sort((a,b)=>b.sc-a.sc)
 if(cScored.length){
  let parts=['【离线知识库检索结果】'],srcs=[]
  for(let x of cScored.slice(0,2)){
   srcs.push(x.c.id+'《'+x.c.title+'》')
   parts.push('● '+x.c.title+'：\n  医学解释：'+x.c.explanation+'\n  照护建议：'+(x.c.care_tips||[]).slice(0,2).join('；')+'\n  常见误区：'+(x.c.misconceptions||[''])[0])
  }
  parts.push('（注：游戏剧情中的单一行为不能等同于临床诊断；如有现实就医需求请前往医院记忆门诊或神经内科。）')
  return {mode:'offline',answer:parts.join('\n\n'),sources:srcs}
 }
 return {mode:'offline',answer:'【离线知识库提示】未在本地医学知识库中检索到与该问题直接匹配的条目。\n你可以尝试询问：反复问同一个问题、贴便签与钥匙碟、做饭忘关火、迷路与联系卡、记忆门诊就诊准备、遗传风险、走失打 110 或晚期陪伴等话题；也可以在「接口设置」中填写个人兼容 API 开启在线对话。',sources:[]}
}

async function askMedAI(query){
 const q=(query||'').trim();if(!q||aiBusy)return
 chatHistory.push({role:'user',text:q});scrollChatBottom=true
 if(!apiCfg.online||!apiCfg.apiKey.trim()){
  const res=searchOfflineKB(q,selCardId);chatHistory.push({role:'assistant',text:res.answer,sources:res.sources});renderOverlay();return
 }
 aiBusy=true;renderOverlay()
 const exp=expandQuery(q),qbi=contentBigrams(q)
 let ranked=medKB.cards.map(c=>{
  let kw=(c.keywords||[]).reduce((a,k)=>a+(exp.includes(k.toLowerCase())?2.8:0),0),fbi=contentBigrams(c.title+c.explanation+(c.care_tips||[]).join('')),ov=0
  qbi.forEach(b=>{if(fbi.has(b))ov++});return {sc:kw+ov*0.5+(c.id===selCardId?1.5:0),c}
 }).sort((a,b)=>b.sc-a.sc).slice(0,3).map(x=>x.c)
 const ctx=ranked.map(c=>`[${c.id} ${c.title}]\n- 剧情：${c.story}\n- 医学解释：${c.explanation}\n- 照护注意：${c.care_tips.join(' ')}\n- 误区：${c.misconceptions.join(' ')}\n- 参考：${c.references.join('; ')}`).join('\n\n')
 const sysPrompt='你是互动叙事游戏《余忆》内置的阿尔茨海默病医学科普与照护助手。必须优先依据附带的【本地权威医学知识库】（源自 WHO、NIA、CDC、Alzheimer\'s Association、NICE NG97）作答，语气温暖、克制、客观。严禁给虚构角色划定临床分期，严禁对玩家或其家属下达医学诊断或开具处方药剂量。\n\n【本地权威医学知识库】\n'+ctx
 const ctrl=new AbortController(),timer=setTimeout(()=>ctrl.abort(),12000)
 try{
  let u=apiCfg.apiUrl.trim().replace(/\/+$/,'')
  if(!/^https?:\/\//i.test(u))throw Error('接口地址需以 http:// 或 https:// 开头')
  if(u.endsWith('/v1'))u+='/chat/completions'
  else if(!u.endsWith('/chat/completions')&&!u.split('://')[1].includes('/'))u+='/v1/chat/completions'
  const resp=await fetch(u,{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+apiCfg.apiKey.trim()},body:JSON.stringify({model:apiCfg.model.trim()||'gpt-4o-mini',messages:[{role:'system',content:sysPrompt},{role:'user',content:q}],temperature:0.3,max_tokens:600}),signal:ctrl.signal})
  if(!resp.ok){
   const hints={401:'HTTP 401：API Key 无效、未激活或余额不足',404:'HTTP 404：接口地址或模型名称不正确（如 DeepSeek 应填 deepseek-chat）',429:'HTTP 429：请求过于频繁或额度不足'}
   throw Error(hints[resp.status]||('HTTP '+resp.status))
  }
  const data=await resp.json(),txt=(data&&data.choices&&data.choices[0]&&data.choices[0].message&&data.choices[0].message.content||'').trim()
  if(!txt)throw Error('接口返回空内容')
  chatHistory.push({role:'assistant',text:txt,sources:['在线 AI 助手 · 参考 '+ranked.map(c=>c.id+'《'+c.title+'》').join('、')]})
 }catch(err){
  const fb=searchOfflineKB(q,selCardId)
  chatHistory.push({role:'assistant',text:'（在线接口连接失败 ['+(err.message||'网络或跨域受限')+']，已自动回退至本地离线医学知识库）\n\n'+fb.answer,sources:fb.sources})
 }finally{clearTimeout(timer);aiBusy=false;scrollChatBottom=true;renderOverlay()}
}

/* ---------- 四、 顶层弹窗打开与渲染（医学知识 / 回忆档案3页签 / 存读档 / 快进 / 信封3D动画） ---------- */
