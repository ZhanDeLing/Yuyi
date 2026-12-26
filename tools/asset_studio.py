"""《余忆》可视化素材与台词工坊（图片 / 画面 / UI / 配乐 / 音效 / 剧情台词 一体化可视化工具）。

特点（零第三方依赖，仅用 Python 标准库 + 系统浏览器）：
1. 任意电脑 / 学校机房直接双击 `双击打开可视化素材工具.bat` 即可在浏览器打开可视化管理界面；
2. 独立双滚动区布局：左侧节点列表与右侧编辑区各自独立滚动，点选节点、保存台词或替换图片绝不跳回顶部；
3. 自动防丢保护：点击「一键同步三端」或切换节点前，若当前有未保存的台词修改会自动先写入 book.json；
4. 顶部自带「直接预览最新游戏」按钮（无缓存直读最新打包的离线网页版），改完立刻看到效果。
"""
import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import urllib.parse
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "game"
BACKUP = ROOT / "素材原稿备份"

CAT_META = [
    ("bg", "场景背景 (bg)", "art/bg", ".png"),
    ("cg", "关键插画/结局原画 (cg)", "art/cg", ".png"),
    ("ui", "界面与图标 (ui)", "art/ui", ".png"),
    ("faces", "人物表情头像 (faces)", "art/faces", ".png"),
    ("props", "场景物件与道具 (props)", "art/props", ".png"),
    ("print", "旧物与纸张特写 (print)", "art/print", ".png"),
    ("actors", "人物立绘参考 (actors)", "art/actors", ".png"),
    ("music", "背景配乐 (music)", "music", ".mp3"),
    ("sfx", "交互与点击音效 (sfx)", "sfx", ".mp3"),
]

ALLOWED_PREFIXES = {sub for _, _, sub, _ in CAT_META}


def load_otf_chars(otf_path: Path) -> str:
    """纯标准库读取 song.otf 的 cmap 字形表（零第三方依赖）。"""
    if not otf_path.is_file():
        return ""
    data = otf_path.read_bytes()
    num_tables = struct.unpack(">H", data[4:6])[0]
    cmap_off = None
    for i in range(num_tables):
        tag, _, off, _ = struct.unpack(">4sIII", data[12 + i * 16:28 + i * 16])
        if tag == b"cmap":
            cmap_off = off
            break
    if not cmap_off:
        return ""
    nsub = struct.unpack(">H", data[cmap_off + 2:cmap_off + 4])[0]
    chars = set()
    for i in range(nsub):
        _, _, so = struct.unpack(">HHI", data[cmap_off + 4 + i * 8:cmap_off + 12 + i * 8])
        t = cmap_off + so
        fmt = struct.unpack(">H", data[t:t + 2])[0]
        if fmt == 4:
            segc = struct.unpack(">H", data[t + 6:t + 8])[0] // 2
            ends = struct.unpack(f">{segc}H", data[t + 14:t + 14 + segc * 2])
            starts = struct.unpack(f">{segc}H", data[t + 16 + segc * 2:t + 16 + segc * 4])
            for a, b in zip(starts, ends):
                if a == 0xFFFF:
                    continue
                for cp in range(a, b + 1):
                    chars.add(chr(cp))
        elif fmt == 12:
            ng = struct.unpack(">I", data[t + 12:t + 16])[0]
            for g in range(ng):
                a, b, _ = struct.unpack(">III", data[t + 16 + g * 12:t + 28 + g * 12])
                for cp in range(a, b + 1):
                    chars.add(chr(cp))
    return "".join(sorted(chars))


OTF_GLYPHS = load_otf_chars(GAME / "song.otf")


def build_usage_map():
    """扫描 book.json，统计每个图片和音频素材在哪些剧情节点被使用。"""
    usage = {}
    book_path = GAME / "book.json"
    if not book_path.is_file():
        return usage
    book = json.loads(book_path.read_text(encoding="utf8"))

    def add(key, label):
        usage.setdefault(key, [])
        if label not in usage[key]:
            usage[key].append(label)

    add("art/bg/cover.png", "主菜单封面")
    add("art/ui/dialogue.png", "剧情对话框底图")
    add("art/ui/inspect.png", "探索放大镜图标")
    for k, v in book.items():
        if v.get("bg"):
            add(v["bg"], k)
        if v.get("music"):
            add("music/" + v["music"] + ".mp3", k)
        if v.get("sfx"):
            add("sfx/" + v["sfx"] + ".mp3", k)
        for o in v.get("options", []):
            if o.get("icon") and o["icon"] != "hidden":
                add("art/ui/" + o["icon"] + ".png", f"{k}:{o.get('label', '')}")
            if o.get("sfx"):
                add("sfx/" + o["sfx"] + ".mp3", f"{k}:{o.get('label', '')}")
        for q in v.get("lines", []):
            if q.get("face"):
                add("art/faces/" + q["face"] + ".png", k)
        for layer in v.get("layer", []):
            add("art/" + layer[0] + ".png", k)
    return usage


def safe_rel(rel: str):
    """严格校验相对路径，防止路径越界，只允许访问游戏素材子目录。"""
    rel = rel.replace("\\", "/").lstrip("/")
    if ".." in rel or "/" not in rel:
        return None
    parts = rel.split("/")
    prefix = "/".join(parts[:-1])
    if prefix not in ALLOWED_PREFIXES:
        return None
    target = (GAME / rel).resolve()
    if not str(target).startswith(str(GAME.resolve())):
        return None
    return rel, target


def list_assets():
    usage = build_usage_map()
    out = []
    for cid, cname, sub, ext in CAT_META:
        folder = GAME / sub
        items = []
        if folder.is_dir():
            for f in sorted(folder.glob(f"*{ext}")):
                rel = f"{sub}/{f.name}"
                bak = BACKUP / rel
                st = f.stat()
                uses = usage.get(rel, [])
                items.append({
                    "rel": rel,
                    "name": f.name,
                    "size_kb": round(st.st_size / 1024, 1),
                    "mtime": int(st.st_mtime),
                    "has_backup": bak.is_file(),
                    "uses": uses[:5],
                    "use_count": len(uses),
                    "is_audio": ext == ".mp3",
                })
        out.append({"id": cid, "title": cname, "count": len(items), "items": items})
    return out


STUDIO_HTML = r"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>《余忆》可视化素材与台词工坊</title>
<style>
*{box-sizing:border-box}
html,body{height:100%;margin:0;overflow:hidden;background:#f7ede0;color:#3f3028;font:15px/1.55 "Songti SC","SimSun","Microsoft YaHei",serif}
body{display:flex;flex-direction:column}
header{flex-shrink:0;background:#f2e2ce;border-bottom:1.5px solid #d5bea6;padding:10px 20px;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
.htitle h1{margin:0;font-size:20px;color:#4a3529}
.htitle small{display:block;font-size:12px;color:#7a604d}
.hbar{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
input.search,input.txt,select,textarea{border-radius:9px;border:1.3px solid #967c68;background:#fff;color:#382a22;font:inherit;padding:6px 10px}
input.search{height:36px;width:230px}
button{height:36px;padding:0 13px;border-radius:10px;border:1.4px solid #755b49;background:#fff8ef;color:#443125;cursor:pointer;font:inherit}
button:hover{background:#efe0ce}
button.primary{background:#604737;color:#fff8ee;border-color:#4b3629}
button.primary:hover{background:#4f3a2c}
button.danger{color:#9a3c2f;border-color:#b56b5e}
button.sm{height:30px;padding:0 10px;font-size:13px}
button:disabled{opacity:.5;cursor:default}
.layout{flex:1;min-height:0;display:flex;overflow:hidden}
aside{width:244px;background:#fbf2e6;border-right:1.5px solid #dfd0be;padding:12px 10px;display:flex;flex-direction:column;gap:6px;flex-shrink:0;overflow-y:auto}
.catbtn{text-align:left;height:auto;padding:9px 12px;border-radius:10px;border:1.2px solid transparent;background:transparent;display:flex;justify-content:space-between;align-items:center}
.catbtn.sel{background:#604737;color:#fff8ee}
.catbtn.dialogue-tab{border:1.3px solid #b8987e;background:#fff8ee;margin-bottom:6px;font-weight:bold}
.catbtn.dialogue-tab.sel{background:#604737;color:#fff8ee;border-color:#4b3629}
.catbtn span.cnt{font-size:12px;opacity:.78}
main{flex:1;min-width:0;min-height:0;display:flex;flex-direction:column;overflow:hidden;padding:12px 18px}
#status{flex-shrink:0;display:none;margin-bottom:10px;padding:9px 14px;border-radius:11px;background:#fffdf8;border:1.4px solid #c5ab92;white-space:pre-wrap;font-size:14px}
#status.ok{border-color:#5b8a5a;background:#f3faf2;color:#2e542d}
#status.err{border-color:#b56b5e;background:#fdf1ee;color:#8a3326}
#view{flex:1;min-height:0;display:flex;overflow:hidden}

/* 素材网格独立滚动区 */
.grid-scroll{flex:1;overflow-y:auto;padding-right:4px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:15px}
.card{background:#fffdf9;border:1.4px solid #d9c5b0;border-radius:14px;padding:12px;display:flex;flex-direction:column;gap:8px;box-shadow:0 3px 10px rgba(70,50,35,.06)}
.thumb{width:100%;aspect-ratio:16/10;border-radius:9px;background:repeating-conic-gradient(#efe4d6 0% 25%,#f9f2e8 0% 50%) 50%/18px 18px;display:flex;align-items:center;justify-content:center;overflow:hidden;border:1px solid #e4d4c2}
.thumb img{max-width:100%;max-height:100%;object-fit:contain;display:block}
.thumb.audio{aspect-ratio:auto;padding:14px 8px;background:#f8efe4}
.thumb audio{width:100%}
.meta{font-size:13px;color:#745c4c;display:flex;justify-content:space-between}
.uses{font-size:12.5px;color:#8a6b54;min-height:18px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.acts{display:flex;gap:8px;margin-top:auto}
.acts button{flex:1;height:34px;font-size:13.5px;padding:0 8px}
.tip{font-size:13px;color:#7a5e4a;padding:10px 12px;background:#fff9f0;border:1px dashed #cdb49c;border-radius:10px;margin-top:10px;line-height:1.6}

/* 剧情台词独立双栏滚动区（左列表与右编辑区互不影响滚动条） */
.dlg-wrap{flex:1;min-height:0;display:flex;gap:14px;overflow:hidden}
.node-list{width:288px;height:100%;overflow-y:auto;background:#fffdf9;border:1.4px solid #d9c5b0;border-radius:14px;padding:8px;display:flex;flex-direction:column;gap:6px;flex-shrink:0}
.nitem{text-align:left;height:auto;padding:9px 11px;border-radius:10px;border:1.2px solid #e6d7c7;background:#fffaf3;display:flex;flex-direction:column;gap:3px;flex-shrink:0}
.nitem.sel{background:#604737;color:#fff8ee;border-color:#4b3629}
.nitem small{font-size:12px;opacity:.78;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.dlg-editor{flex:1;min-width:0;height:100%;overflow-y:auto;display:flex;flex-direction:column;gap:12px;padding-right:4px}
.sec{background:#fffdf9;border:1.4px solid #d9c5b0;border-radius:14px;padding:13px 15px;display:flex;flex-direction:column;gap:10px;flex-shrink:0}
.sec-hd{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
.scene-banner{display:flex;gap:14px;align-items:center}
.scene-banner img{width:168px;height:94px;object-fit:cover;border-radius:9px;border:1.2px solid #d5bea6;background:#efe4d6}
.line-row{border:1.2px solid #e5d5c5;border-radius:12px;padding:10px 12px;background:#fffaf4;display:flex;flex-direction:column;gap:8px}
.line-top{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.face-prev{width:42px;height:42px;border-radius:8px;object-fit:contain;background:#f2e6d8;border:1px solid #d8c4b0}
.line-txt{width:100%;min-height:54px;resize:vertical;font-size:16px;line-height:1.5}
.warn{font-size:13px;color:#b03526;font-weight:bold}
.oktxt{font-size:12.5px;color:#6c5749}
.opt-row{display:flex;gap:10px;align-items:center;flex-wrap:wrap;padding:8px 10px;background:#fffaf4;border:1.2px solid #e5d5c5;border-radius:10px}
</style></head>
<body>
<header>
 <div class="htitle">
  <h1>《余忆》可视化素材与台词工坊</h1>
  <small id="workdir">正在读取项目目录…</small>
 </div>
 <div class="hbar">
  <input class="search" id="q" placeholder="搜索台词、节点名或素材名…">
  <button id="previewBtn">直接试玩最新网页版</button>
  <button id="syncBtn" class="primary">一键同步三端并重打网页版</button>
 </div>
</header>
<div class="layout">
 <aside id="cats"></aside>
 <main>
  <div id="status"></div>
  <div id="view"></div>
 </main>
</div>
<input type="file" id="picker" style="display:none">
<script>
let assetsData=[], bookData={}, bookKeys=[], glyphs=new Set(), facesList=[], bookHasBackup=false;
let curTab='dialogue', curNode='door', pendingTarget=null, pendingCardEl=null;
let curDraft=null, isDirty=false;
let dlgListEl=null, dlgEditorEl=null;

const statusEl=document.getElementById('status'), viewEl=document.getElementById('view'), catsEl=document.getElementById('cats'), qEl=document.getElementById('q'), picker=document.getElementById('picker');

function showStatus(msg, cls=''){
 statusEl.textContent=msg; statusEl.className=cls; statusEl.style.display='block';
}
function checkText(txt, limit=46){
 const t=txt||'';
 const missing=[];
 for(const ch of t){
  if(/\s/.test(ch))continue;
  if(glyphs.size && !glyphs.has(ch) && !missing.includes(ch))missing.push(ch);
 }
 const badPrefix=/^[@+#~]/.test(t);
 return {len:t.length, over:t.length>limit, missing, badPrefix};
}

async function saveCurrentDraft(silent=false){
 if(!isDirty || !curDraft || !curNode) return true;
 for(let i=0;i<(curDraft.lines||[]).length;i++){
  const chk=checkText(curDraft.lines[i].text,46);
  if(chk.over||chk.badPrefix){
   showStatus('保存拦截：节点「'+curNode+'」第 '+(i+1)+' 句超出 46 字上限或开头含保留符号，请先修改。','err');
   return false;
  }
 }
 try{
  const r=await fetch('/api/save_node',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:curNode,node:curDraft})});
  const j=await r.json();
  if(!j.ok)throw Error(j.err||'保存失败');
  bookData[curNode]=JSON.parse(JSON.stringify(curDraft));
  bookHasBackup=true; isDirty=false;
  // 顺手更新左侧列表该项的预览文本，不重置滚动条
  if(dlgListEl){
   const itemBtn=dlgListEl.querySelector('[data-node="'+curNode+'"]');
   if(itemBtn){
    const v=bookData[curNode];
    const preview=(v.lines&&v.lines[0]&&v.lines[0].text)||v.hint||v.guide||'(交互/跳转节点)';
    itemBtn.innerHTML='<b>'+curNode+' <span style="font-weight:normal;opacity:.72">('+((v.lines||[]).length)+'句 / '+((v.options||[]).length)+'选项)</span></b><small>'+preview.replace(/</g,'&lt;')+'</small>';
   }
  }
  if(!silent)showStatus('已保存节点「'+curNode+'」的台词修改到 game/book.json！记得点右上角「一键同步三端」刷新网页版。','ok');
  return true;
 }catch(e){
  showStatus('保存失败：'+e.message,'err');
  return false;
 }
}

async function loadAll(){
 try{
  const [ra, rb]=await Promise.all([fetch('/api/list'), fetch('/api/book')]);
  assetsData=await ra.json();
  const bj=await rb.json();
  if(bj.err){
   showStatus('读取 game/book.json 失败：'+bj.err+'（常见原因：手动编辑时漏了逗号/引号，或编码不是 UTF-8）','err');
  }
  bookData=bj.book||{}; bookKeys=Object.keys(bookData);
  bookHasBackup=!!bj.has_backup;
  facesList=bj.faces||[];
  glyphs=new Set(bj.glyphs||'');
  document.getElementById('workdir').textContent='当前工作目录：'+(bj.root||'');
  if(!bookData[curNode] && bookKeys.length)curNode=bookKeys[0];
  renderCats(); renderMain();
 }catch(e){
  showStatus('工具初始化失败：'+e.message+'（请关闭旧的黑框后重新双击打开）','err');
 }
}

function renderCats(){
 catsEl.innerHTML='';
 let db=document.createElement('button');
 db.className='catbtn dialogue-tab'+(curTab==='dialogue'?' sel':'');
 db.innerHTML='<span>📝 剧情台词编辑</span><span class="cnt">'+bookKeys.length+'</span>';
 db.onclick=async ()=>{if(curTab!=='dialogue'){await saveCurrentDraft(true);curTab='dialogue';renderCats();renderMain()}};
 catsEl.appendChild(db);

 for(let c of assetsData){
  let b=document.createElement('button');
  b.className='catbtn'+(c.id===curTab?' sel':'');
  b.innerHTML='<span>'+c.title+'</span><span class="cnt">'+c.count+'</span>';
  b.onclick=async ()=>{await saveCurrentDraft(true);curTab=c.id;renderCats();renderMain()};
  catsEl.appendChild(b);
 }
 let tip=document.createElement('div'); tip.className='tip';
 tip.innerHTML='<b>防丢与流畅提示：</b><br>1. 切换节点或点「一键同步」前会自动保存当前台词。<br>2. 左列表与右编辑区各自独立滚动，不再跳回顶部。<br>3. 同步后点「直接试玩最新网页版」可立刻看到更新。';
 catsEl.appendChild(tip);
}

function renderMain(){
 if(curTab==='dialogue')mountDialogueView();
 else renderAssetGrid();
}

function mountDialogueView(){
 viewEl.innerHTML='';
 const wrap=document.createElement('div'); wrap.className='dlg-wrap';
 dlgListEl=document.createElement('div'); dlgListEl.className='node-list';
 dlgEditorEl=document.createElement('div'); dlgEditorEl.className='dlg-editor';
 wrap.appendChild(dlgListEl); wrap.appendChild(dlgEditorEl);
 viewEl.appendChild(wrap);
 renderNodeList();
 renderNodeEditor(false);
}

function renderNodeList(){
 if(!dlgListEl)return;
 const keepY=dlgListEl.scrollTop;
 const kw=qEl.value.trim().toLowerCase();
 const filtered=bookKeys.filter(k=>{
  if(!kw)return true;
  const v=bookData[k];
  if(k.toLowerCase().includes(kw))return true;
  if((v.hint||'').toLowerCase().includes(kw)||(v.guide||'').toLowerCase().includes(kw))return true;
  if((v.lines||[]).some(l=>(l.text||'').toLowerCase().includes(kw)||(l.role||'').toLowerCase().includes(kw)))return true;
  if((v.options||[]).some(o=>(o.label||'').toLowerCase().includes(kw)))return true;
  return false;
 });
 if(filtered.length && !filtered.includes(curNode))curNode=filtered[0];
 dlgListEl.innerHTML='';
 for(const k of filtered){
  const v=bookData[k];
  const preview=(v.lines&&v.lines[0]&&v.lines[0].text)||v.hint||v.guide||'(交互/跳转节点)';
  const btn=document.createElement('button');
  btn.className='nitem'+(k===curNode?' sel':'');
  btn.setAttribute('data-node', k);
  btn.innerHTML='<b>'+k+' <span style="font-weight:normal;opacity:.72">('+((v.lines||[]).length)+'句 / '+((v.options||[]).length)+'选项)</span></b><small>'+preview.replace(/</g,'&lt;')+'</small>';
  btn.onclick=async ()=>{
   if(k===curNode)return;
   const ok=await saveCurrentDraft(true);
   if(!ok)return;
   const prevSel=dlgListEl.querySelector('.nitem.sel');
   if(prevSel)prevSel.classList.remove('sel');
   btn.classList.add('sel');
   curNode=k;
   renderNodeEditor(false);
  };
  dlgListEl.appendChild(btn);
 }
 dlgListEl.scrollTop=keepY;
}

function renderNodeEditor(keepScroll=true){
 if(!dlgEditorEl)return;
 const keepY=keepScroll?dlgEditorEl.scrollTop:0;
 dlgEditorEl.innerHTML='';
 const node=bookData[curNode];
 if(!node){dlgEditorEl.textContent='未找到匹配的剧情节点。';return;}
 curDraft=JSON.parse(JSON.stringify(node));
 isDirty=false;

 const topSec=document.createElement('div'); topSec.className='sec';
 const topHd=document.createElement('div'); topHd.className='sec-hd';
 const ban=document.createElement('div'); ban.className='scene-banner';
 if(curDraft.bg){
  const im=document.createElement('img'); im.src='/file?rel='+encodeURIComponent(curDraft.bg)+'&t='+Date.now(); ban.appendChild(im);
 }
 const info=document.createElement('div');
 info.innerHTML='<b style="font-size:18px">节点：'+curNode+'</b><div style="font-size:13px;color:#745c4c">背景：'+(curDraft.bg||'无')+' ｜ 配乐：'+(curDraft.music||'无')+(curDraft.end?' ｜ 结局 '+curDraft.end:'')+'</div>';
 ban.appendChild(info); topHd.appendChild(ban);

 const topBtns=document.createElement('div'); topBtns.className='hbar';
 const saveBtn=document.createElement('button'); saveBtn.className='primary'; saveBtn.textContent='保存本节点修改';
 saveBtn.onclick=async ()=>{saveBtn.disabled=true; await saveCurrentDraft(false); saveBtn.disabled=false;};
 topBtns.appendChild(saveBtn);
 if(bookHasBackup){
  const resBtn=document.createElement('button'); resBtn.className='danger'; resBtn.textContent='还原原版全部剧本';
  resBtn.onclick=async ()=>{
   if(!confirm('确定把整份 book.json 还原为最初备份的原版剧本吗？'))return;
   const r=await fetch('/api/restore_book',{method:'POST'}); const j=await r.json();
   if(j.ok){isDirty=false; showStatus('已还原为原版剧本！请点右上角「一键同步」刷新网页版。','ok'); await loadAll();}
   else showStatus('还原失败：'+(j.err||'未知错误'),'err');
  };
  topBtns.appendChild(resBtn);
 }
 topHd.appendChild(topBtns); topSec.appendChild(topHd);

 const hRow=document.createElement('div'); hRow.style.display='grid'; hRow.style.gridTemplateColumns='1fr 1fr'; hRow.style.gap='10px';
 const mkField=(lbl,val,onch)=>{
  const d=document.createElement('div');
  d.innerHTML='<div style="font-size:13px;color:#745c4c;margin-bottom:4px">'+lbl+'</div>';
  const inp=document.createElement('input'); inp.className='txt'; inp.style.width='100%'; inp.value=val||'';
  inp.oninput=e=>{onch(e.target.value); isDirty=true;}; d.appendChild(inp); return d;
 };
 hRow.appendChild(mkField('顶部提示栏 (hint，可留空)', curDraft.hint, v=>curDraft.hint=v));
 hRow.appendChild(mkField('按需提示指引 (guide，可留空)', curDraft.guide, v=>curDraft.guide=v));
 topSec.appendChild(hRow);
 dlgEditorEl.appendChild(topSec);

 const linesSec=document.createElement('div'); linesSec.className='sec';
 const lHd=document.createElement('div'); lHd.className='sec-hd';
 const lTitle=document.createElement('b'); lHd.appendChild(lTitle);
 const addBtn=document.createElement('button'); addBtn.className='sm'; addBtn.textContent='＋ 在末尾新增一句';
 lHd.appendChild(addBtn); linesSec.appendChild(lHd);
 const linesBox=document.createElement('div'); linesBox.style.display='flex'; linesBox.style.flexDirection='column'; linesBox.style.gap='10px';
 linesSec.appendChild(linesBox);

 function renderLines(){
  const yNow=dlgEditorEl.scrollTop;
  lTitle.textContent='对白台词（共 '+(curDraft.lines||[]).length+' 句，每句 ≤ 46 字）';
  linesBox.innerHTML='';
  if(!(curDraft.lines||[]).length){
   linesBox.innerHTML='<div style="font-size:13.5px;color:#7a6250">本节点目前没有对白台词（属于探索/选项/分流节点）。</div>';
   return;
  }
  curDraft.lines.forEach((ln, idx)=>{
   const row=document.createElement('div'); row.className='line-row';
   const lt=document.createElement('div'); lt.className='line-top';
   const idxLbl=document.createElement('b'); idxLbl.textContent='#'+(idx+1); lt.appendChild(idxLbl);

   const fImg=document.createElement('img'); fImg.className='face-prev';
   const updateFace=()=>{if(ln.face){fImg.src='/file?rel='+encodeURIComponent('art/faces/'+ln.face+'.png');fImg.style.visibility='visible'}else{fImg.style.visibility='hidden'}};
   updateFace(); lt.appendChild(fImg);

   const roleInp=document.createElement('input'); roleInp.className='txt'; roleInp.style.width='110px'; roleInp.placeholder='旁白留空'; roleInp.value=ln.role||'';
   roleInp.oninput=e=>{ln.role=e.target.value; isDirty=true;}; lt.appendChild(roleInp);

   const faceSel=document.createElement('select');
   const optNone=document.createElement('option'); optNone.value=''; optNone.textContent='无头像'; faceSel.appendChild(optNone);
   for(const fn of facesList){
    const o=document.createElement('option'); o.value=fn; o.textContent=fn; if(fn===ln.face)o.selected=true; faceSel.appendChild(o);
   }
   faceSel.onchange=e=>{ln.face=e.target.value; isDirty=true; updateFace()}; lt.appendChild(faceSel);

   const bUp=document.createElement('button'); bUp.className='sm'; bUp.textContent='上移'; bUp.disabled=idx===0;
   bUp.onclick=()=>{[curDraft.lines[idx-1],curDraft.lines[idx]]=[curDraft.lines[idx],curDraft.lines[idx-1]]; isDirty=true; renderLines()};
   const bDn=document.createElement('button'); bDn.className='sm'; bDn.textContent='下移'; bDn.disabled=idx===curDraft.lines.length-1;
   bDn.onclick=()=>{[curDraft.lines[idx+1],curDraft.lines[idx]]=[curDraft.lines[idx],curDraft.lines[idx+1]]; isDirty=true; renderLines()};
   const bDel=document.createElement('button'); bDel.className='sm danger'; bDel.textContent='删除';
   bDel.onclick=()=>{curDraft.lines.splice(idx,1); isDirty=true; renderLines()};
   lt.appendChild(bUp); lt.appendChild(bDn); lt.appendChild(bDel);
   row.appendChild(lt);

   const ta=document.createElement('textarea'); ta.className='line-txt'; ta.value=ln.text||'';
   const msgEl=document.createElement('div');
   const refreshCheck=()=>{
    const chk=checkText(ln.text,46);
    let parts=[chk.len+' / 46 字'];
    let isWarn=false;
    if(chk.over){parts.push('⚠️ 超出 46 字上限，请精简或拆成两句'); isWarn=true;}
    if(chk.badPrefix){parts.push('⚠️ 不能以 @ + # ~ 开头'); isWarn=true;}
    if(chk.missing.length){parts.push('字库提示：「'+chk.missing.join('、')+'」将自动使用系统全字库宋体显示，三端均可正常保存');}
    msgEl.className=isWarn?'warn':'oktxt';
    msgEl.textContent=parts.join(' ｜ ');
   };
   ta.oninput=e=>{ln.text=e.target.value; isDirty=true; refreshCheck()};
   refreshCheck();
   row.appendChild(ta); row.appendChild(msgEl);
   linesBox.appendChild(row);
  });
  dlgEditorEl.scrollTop=yNow;
 }
 addBtn.onclick=()=>{curDraft.lines=curDraft.lines||[]; curDraft.lines.push({role:'',face:'',text:''}); isDirty=true; renderLines()};
 renderLines();
 dlgEditorEl.appendChild(linesSec);

 if((curDraft.options||[]).length){
  const optSec=document.createElement('div'); optSec.className='sec';
  optSec.innerHTML='<b>本节点交互选项文字（仅修改显示文字，不破坏分支逻辑）</b>';
  curDraft.options.forEach(op=>{
   const orow=document.createElement('div'); orow.className='opt-row';
   const tag=document.createElement('span'); tag.style.minWidth='120px'; tag.style.fontSize='13px'; tag.style.color='#745c4c';
   tag.textContent='选项 ID：'+op.id; orow.appendChild(tag);
   const inp=document.createElement('input'); inp.className='txt'; inp.style.flex='1'; inp.value=op.label||'';
   const omsg=document.createElement('span');
   const chkOpt=()=>{
    const chk=checkText(op.label,36);
    omsg.className='oktxt'; omsg.textContent=chk.missing.length?'系统全字库显示':'字库正常';
   };
   inp.oninput=e=>{op.label=e.target.value; isDirty=true; chkOpt()};
   chkOpt();
   orow.appendChild(inp); orow.appendChild(omsg);
   optSec.appendChild(orow);
  });
  dlgEditorEl.appendChild(optSec);
 }
 dlgEditorEl.scrollTop=keepY;
}

function renderAssetGrid(){
 const prevScroll=viewEl.querySelector('.grid-scroll');
 const keepY=prevScroll?prevScroll.scrollTop:0;
 const cat=assetsData.find(c=>c.id===curTab)||assetsData[0]; if(!cat)return;
 const kw=qEl.value.trim().toLowerCase();
 const list=cat.items.filter(it=>!kw||it.name.toLowerCase().includes(kw)||it.uses.join(' ').toLowerCase().includes(kw));
 viewEl.innerHTML='';
 const sc=document.createElement('div'); sc.className='grid-scroll';
 const gridEl=document.createElement('div'); gridEl.className='grid';
 for(let it of list){
  let card=document.createElement('div'); card.className='card';
  let th=document.createElement('div'); th.className='thumb'+(it.is_audio?' audio':'');
  const src='/file?rel='+encodeURIComponent(it.rel)+'&t='+it.mtime;
  if(it.is_audio){
   let au=document.createElement('audio'); au.controls=true; au.preload='none'; au.src=src; th.appendChild(au);
  }else{
   let im=document.createElement('img'); im.loading='lazy'; im.src=src; im.alt=it.name;
   im.onload=()=>{dim.textContent=im.naturalWidth+'×'+im.naturalHeight+' · '+it.size_kb+' KB'};
   th.appendChild(im);
  }
  card.appendChild(th);
  let title=document.createElement('b'); title.textContent=it.name; card.appendChild(title);
  let meta=document.createElement('div'); meta.className='meta';
  let dim=document.createElement('span'); dim.textContent=it.size_kb+' KB';
  let st=document.createElement('span'); st.textContent=it.has_backup?'已替换过（有备份）':'原版素材';
  meta.appendChild(dim); meta.appendChild(st); card.appendChild(meta);
  let us=document.createElement('div'); us.className='uses';
  us.title=it.uses.join(', ');
  us.textContent=it.use_count?('用于 '+it.use_count+' 处：'+it.uses.join('、')):'备用素材';
  card.appendChild(us);
  let acts=document.createElement('div'); acts.className='acts';
  let bRep=document.createElement('button'); bRep.className='primary'; bRep.textContent=it.is_audio?'替换 MP3':'替换图片';
  bRep.onclick=()=>{pendingTarget=it; pendingCardEl=card; picker.accept=it.is_audio?'.mp3,audio/mpeg':'image/*'; picker.value=''; picker.click()};
  acts.appendChild(bRep);
  if(it.has_backup){
   let bRes=document.createElement('button'); bRes.className='danger'; bRes.textContent=it.is_audio?'还原原音':'还原原图';
   bRes.onclick=()=>restoreAsset(it.rel);
   acts.appendChild(bRes);
  }
  card.appendChild(acts);
  gridEl.appendChild(card);
 }
 sc.appendChild(gridEl); viewEl.appendChild(sc);
 sc.scrollTop=keepY;
}
qEl.oninput=()=>{if(curTab==='dialogue')renderNodeList(); else renderAssetGrid();};

function fileToPngBase64(file){
 return new Promise((resolve,reject)=>{
  if(file.type==='image/png'){
   const rd=new FileReader(); rd.onload=()=>resolve(rd.result.split(',')[1]); rd.onerror=reject; rd.readAsDataURL(file); return;
  }
  const url=URL.createObjectURL(file), img=new Image();
  img.onload=()=>{
   const cv=document.createElement('canvas'); cv.width=img.naturalWidth; cv.height=img.naturalHeight;
   cv.getContext('2d').drawImage(img,0,0); URL.revokeObjectURL(url);
   resolve(cv.toDataURL('image/png').split(',')[1]);
  };
  img.onerror=e=>{URL.revokeObjectURL(url); reject(e)}; img.src=url;
 });
}
function fileToRawBase64(file){
 return new Promise((resolve,reject)=>{
  const rd=new FileReader(); rd.onload=()=>resolve(rd.result.split(',')[1]); rd.onerror=reject; rd.readAsDataURL(file);
 });
}

picker.onchange=async ()=>{
 const file=picker.files[0]; if(!file||!pendingTarget)return;
 showStatus('正在上传并替换 '+pendingTarget.name+' ……');
 try{
  const b64=pendingTarget.is_audio?(await fileToRawBase64(file)):(await fileToPngBase64(file));
  const r=await fetch('/api/replace',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({rel:pendingTarget.rel,data:b64})});
  const j=await r.json();
  if(!j.ok)throw Error(j.err||'替换失败');
  pendingTarget.mtime=Date.now(); pendingTarget.has_backup=true;
  showStatus('已替换 '+pendingTarget.rel+'（原文件已自动备份到 素材原稿备份/）。改完后请点右上角「一键同步三端并重打网页版」！','ok');
  // 原地刷新该卡片图片，保持当前滚动条完全不动
  const ra=await fetch('/api/list'); assetsData=await ra.json();
  renderAssetGrid();
 }catch(e){showStatus('替换失败：'+e.message,'err')}
};

async function restoreAsset(rel){
 if(!confirm('确定将 '+rel+' 还原为最初备份的原版素材吗？'))return;
 const r=await fetch('/api/restore',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({rel})});
 const j=await r.json();
 if(j.ok){
  showStatus('已还原 '+rel+' 为原版素材！请点右上角「一键同步」刷新网页版。','ok');
  const ra=await fetch('/api/list'); assetsData=await ra.json();
  renderAssetGrid();
 }else showStatus('还原失败：'+(j.err||'未知错误'),'err');
}

document.getElementById('previewBtn').onclick=()=>window.open('/preview?t='+Date.now(),'_blank');

document.getElementById('syncBtn').onclick=async ()=>{
 const btn=document.getElementById('syncBtn'); btn.disabled=true;
 const savedOk=await saveCurrentDraft(true);
 if(!savedOk){btn.disabled=false; return;}
 showStatus('正在自动保存并重新打包手机/网页离线版（刷入最新台词、图片与音频），请稍候 5~10 秒……');
 try{
  const r=await fetch('/api/sync',{method:'POST'});
  const j=await r.json();
  if(j.ok)showStatus('三端同步成功！点上方「直接试玩最新网页版」即可立刻查看最新效果。\n'+j.log,'ok');
  else showStatus('同步出现问题：\n'+j.log,'err');
 }catch(e){showStatus('请求失败：'+e.message,'err')}
 finally{btn.disabled=false}
};

loadAll();
</script></body></html>"""


class StudioHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            body = STUDIO_HTML.encode("utf8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if parsed.path == "/preview":
            html_file = ROOT / "mobile" / "余忆-手机横屏版.html"
            if not html_file.is_file():
                self.send_error(404)
                return
            data = html_file.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if parsed.path == "/api/list":
            self._json(list_assets())
            return
        if parsed.path == "/api/book":
            book_path = GAME / "book.json"
            book = {}
            err_msg = ""
            if book_path.is_file():
                try:
                    book = json.loads(book_path.read_text(encoding="utf-8-sig"))
                except Exception as e:
                    err_msg = str(e)
            else:
                err_msg = "未找到 game/book.json 文件"
            faces = sorted(p.stem for p in (GAME / "art" / "faces").glob("*.png"))
            self._json({
                "root": str(ROOT),
                "book": book,
                "faces": faces,
                "glyphs": OTF_GLYPHS,
                "has_backup": (BACKUP / "book.json").is_file(),
                "err": err_msg,
            })
            return
        if parsed.path == "/file":
            qs = urllib.parse.parse_qs(parsed.query)
            rel_arg = (qs.get("rel") or [""])[0]
            res = safe_rel(rel_arg)
            if not res or not res[1].is_file():
                self.send_error(404)
                return
            _, target = res
            mime = "audio/mpeg" if target.suffix == ".mp3" else "image/png"
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        self.send_error(404)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            body = json.loads(raw.decode("utf8"))
        except Exception:
            body = {}

        if parsed.path == "/api/save_node":
            nid = body.get("id", "")
            node = body.get("node")
            book_path = GAME / "book.json"
            try:
                book = json.loads(book_path.read_text(encoding="utf8"))
                if nid not in book or not isinstance(node, dict):
                    self._json({"ok": False, "err": "无效的节点 ID"}, 400)
                    return
                new_lines = []
                for idx, ln in enumerate(node.get("lines", [])):
                    txt = str(ln.get("text", ""))
                    if len(txt) > 46:
                        self._json({"ok": False, "err": f"第 {idx + 1} 句超过 46 字上限"}, 400)
                        return
                    if txt.startswith(("@", "+", "#", "~")):
                        self._json({"ok": False, "err": f"第 {idx + 1} 句不能以保留符号开头"}, 400)
                        return
                    new_lines.append({
                        "role": str(ln.get("role", "")),
                        "face": str(ln.get("face", "")),
                        "text": txt,
                    })
                target_node = book[nid]
                target_node["hint"] = str(node.get("hint", ""))
                target_node["guide"] = str(node.get("guide", ""))
                target_node["lines"] = new_lines
                opt_labels = {o.get("id"): str(o.get("label", "")) for o in node.get("options", []) if isinstance(o, dict)}
                for orig_o in target_node.get("options", []):
                    if orig_o.get("id") in opt_labels:
                        orig_o["label"] = opt_labels[orig_o["id"]]
                bak = BACKUP / "book.json"
                if not bak.is_file():
                    bak.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(book_path, bak)
                tmp = book_path.with_suffix(".json.tmp")
                tmp.write_text(json.dumps(book, ensure_ascii=False, indent=2), encoding="utf8")
                tmp.replace(book_path)
                self._json({"ok": True})
            except Exception as e:
                self._json({"ok": False, "err": str(e)}, 500)
            return

        if parsed.path == "/api/restore_book":
            bak = BACKUP / "book.json"
            if not bak.is_file():
                self._json({"ok": False, "err": "未找到原版剧本备份"}, 404)
                return
            shutil.copy2(bak, GAME / "book.json")
            self._json({"ok": True})
            return

        if parsed.path == "/api/replace":
            res = safe_rel(body.get("rel", ""))
            if not res:
                self._json({"ok": False, "err": "非法的素材路径"}, 400)
                return
            rel, target = res
            try:
                blob = base64.b64decode(body.get("data", ""))
                if not blob:
                    raise ValueError("空文件内容")
                bak = BACKUP / rel
                if target.is_file() and not bak.is_file():
                    bak.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(target, bak)
                target.write_bytes(blob)
                self._json({"ok": True})
            except Exception as e:
                self._json({"ok": False, "err": str(e)}, 500)
            return

        if parsed.path == "/api/restore":
            res = safe_rel(body.get("rel", ""))
            if not res:
                self._json({"ok": False, "err": "非法的素材路径"}, 400)
                return
            rel, target = res
            bak = BACKUP / rel
            if not bak.is_file():
                self._json({"ok": False, "err": "未找到原版备份文件"}, 404)
                return
            shutil.copy2(bak, target)
            self._json({"ok": True})
            return

        if parsed.path == "/api/sync":
            logs = []
            try:
                bp = ROOT / "mobile" / "build_pages.py"
                if bp.is_file():
                    r0 = subprocess.run([sys.executable, str(bp)], capture_output=True, text=True)
                    logs.append("[更新在线入口 index.html] " + (r0.stdout.strip() or r0.stderr.strip()))
                    if r0.returncode != 0:
                        self._json({"ok": False, "log": "\n".join(logs)})
                        return
                r1 = subprocess.run([sys.executable, str(ROOT / "mobile" / "rebuild.py")], capture_output=True, text=True)
                logs.append("[打包离线单文件] " + (r1.stdout.strip() or r1.stderr.strip()))
                if r1.returncode != 0:
                    self._json({"ok": False, "log": "\n".join(logs)})
                    return
                r2 = subprocess.run([sys.executable, str(ROOT / "tests" / "routes.py")], capture_output=True, text=True)
                logs.append("[回归校验] " + (r2.stdout.strip() or r2.stderr.strip()))
                self._json({"ok": r2.returncode == 0, "log": "\n".join(logs)})
            except Exception as e:
                self._json({"ok": False, "log": str(e)})
            return

        self.send_error(404)


if __name__ == "__main__":
    try:
        server = ThreadingHTTPServer(("127.0.0.1", 18028), StudioHandler)
    except OSError:
        server = ThreadingHTTPServer(("127.0.0.1", 0), StudioHandler)
    port = server.server_address[1]
    url = f"http://127.0.0.1:{port}/"
    print("=== 《余忆》可视化素材与台词工坊已启动 ===")
    print(f"工作目录：{ROOT}")
    print(f"请在浏览器操作：{url}（关闭本窗口或按 Ctrl+C 退出）")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
