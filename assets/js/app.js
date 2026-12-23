/* ---------------- 状态与持久化 ---------------- */
const KEY = 'fashi.wb.v1';
const store = Object.assign({
  status:{}, notes:{}, quiz:{}, glyph:'sim', tab:'read', filter:'all', idx:0
}, JSON.parse(localStorage.getItem(KEY) || '{}'));

let saveTimer;
function persist(){
  localStorage.setItem(KEY, JSON.stringify(store));
  clearTimeout(saveTimer);
  saveTimer = setTimeout(()=>{
    const d = new Date();
    $('#saved').textContent = '已保存 ' + d.toTimeString().slice(0,8);
  }, 260);
}

const $ = s => document.querySelector(s);
const LAYER_CLS = {'律文':'law','注':'note','疏议':'disc','问答':'qa','其他':'disc'};
const LAYER_TAG = {'律文':'律文','注':'注','疏议':'疏议','问答':'问答','其他':'续文'};
const ST_NAME = ['未学','在读','已熟'];

function toast(m){ const t=$('#toast'); t.textContent=m; t.classList.add('on');
  clearTimeout(t._h); t._h=setTimeout(()=>t.classList.remove('on'),1400); }
function copy(txt){
  navigator.clipboard.writeText(txt).then(()=>toast('已复制'),()=>toast('复制失败'));
}
function esc(s){ return String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])); }

/* ---------------- 取当前条 ---------------- */
const cur = () => DB.tiaos[store.idx] || DB.tiaos[0];
const stat = no => store.status[no] || 0;

/* ---------------- 错题回流 ----------------
   错题不做独立存储：一律从 store.quiz 里现算。
   这样「答错→进队列」「重做答对→自动出队」是同一个事实的两种视图，不会出现两份记录打架。 */
const wrongQs   = () => DB.quiz.filter(q => store.quiz[q.id] !== undefined && store.quiz[q.id] !== q.ans);
const wrongTiao = () => { const s = new Set(); wrongQs().forEach(q => s.add(q.tiao)); return s; };
const qRight    = () => DB.quiz.filter(q => store.quiz[q.id] === q.ans).length;

/* 按字形模式输出一段正文：简体为阅读层，繁体为引用层 */
function segHTML(seg, opt={}){
  const g = store.glyph;
  const prim = g === 'tran' ? seg.t : seg.s;
  const showTran = g === 'dual';
  let body = esc(prim);
  if(opt.blank) body = body.replace(/[\u4e00-\u9fa5]{2}/g, (m,i)=> ((i % 6) === 0)
      ? `<span class="blank" data-t="${m}">${m}</span>` : m);
  if(!opt.veil && opt.veilable) body = `<span class="veil" data-v>${body}</span>`;
  const tran = showTran ? `<span class="tran">${esc(seg.t)}</span>` : '';
  return `<div class="seg ${LAYER_CLS[seg.layer]||'disc'}">
    <span class="tag">${LAYER_TAG[seg.layer]||seg.layer}</span>
    <span class="tx">${body}${tran}<span class="cp" data-copytex="${esc(seg.t)}">取繁体</span></span>
  </div>`;
}

/* ---------------- 窄屏抽屉：左条文 / 右工具 ---------------- */
function closeDrawers(){
  document.querySelectorAll('.col-l.open,.col-r.open').forEach(el=>el.classList.remove('open'));
  const sc = $('#scrim'); if(sc) sc.classList.remove('on');
}
function toggleDrawer(sel){
  const el = document.querySelector(sel);
  if(!el) return;
  const willOpen = !el.classList.contains('open');
  closeDrawers();
  if(willOpen){ el.classList.add('open'); $('#scrim').classList.add('on'); }
}
const _btnL = $('#btnL'), _btnR = $('#btnR'), _scrim = $('#scrim');
if(_btnL) _btnL.onclick = ()=>toggleDrawer('.col-l');
if(_btnR) _btnR.onclick = ()=>toggleDrawer('.col-r');
if(_scrim) _scrim.onclick = closeDrawers;
document.querySelectorAll('[data-close]').forEach(b=> b.onclick = closeDrawers);

/* ---------------- 左栏 ---------------- */
function renderTree(){
  const q = ($('#q').value || '').trim();
  const f = store.filter;
  const wSet = wrongTiao();
  let html = '', lastJ = null, lastP = null, n = 0;
  DB.tiaos.forEach((t,i)=>{
    const st = stat(t.no);
    if(f==='todo' && st!==0) return;
    if(f==='doing' && st!==1) return;
    if(f==='done' && st!==2) return;
    if(f==='wrong' && !wSet.has(t.no)) return;
    if(q){
      const hay = t.segs.map(s=>s.s+s.t).join('') + t.no + t.label + (t.pian||'');
      if(!hay.includes(q)) return;
    }
    n++;
    if(t.pian !== lastP){ html += `<div class="ph">${t.pian||'—'}</div>`; lastP = t.pian; lastJ = null; }
    if(t.juan !== lastJ){ html += `<div class="jh">${t.juan}</div>`; lastJ = t.juan; }
    html += `<div class="ti ${i===store.idx?'on':''} ${wSet.has(t.no)?'isWrong':''}" data-i="${i}">
      <span class="no">${t.no}</span><span class="lb">${esc(t.label||'')}</span>
      ${wSet.has(t.no)?'<span class="wtag">错</span>':''}
      <span class="dot s${st}"></span></div>`;
  });
  $('#tree').innerHTML = html || `<div class="empty" style="margin:12px">无匹配条目</div>`;
  $('#tree').querySelectorAll('.ti').forEach(el=>{
    el.onclick = ()=>{ go(+el.dataset.i); closeDrawers(); };
  });
  const fw = $('#fWrongN'); if(fw) fw.textContent = wSet.size;
}

/* ---------------- 五个工作栏 ---------------- */
function paneRead(t){
  const segs = t.segs.map(s=>segHTML(s)).join('');
  return `<div class="head"><h2>第 ${t.no} 条</h2>
      <span class="w">${t.juan} · ${t.pian||''}</span>
      ${t.page?`<span class="chip">第${t.page}页</span>`:`<span class="chip warn">页码待核</span>`}
      <span class="chip">${t.segs.length} 段</span></div>
    <hr class="rule">
    <div class="bar">
      <span class="note">简体为阅读层，繁体为引用层；「取繁体」只复制原文，不做字形转换</span>
    </div>
    ${segs}`;
}

function paneRecite(t){
  const segs = t.segs.map(s=>segHTML(s, {veilable:true, blank:true})).join('');
  return `<div class="head"><h2>第 ${t.no} 条 · 背诵</h2>
      <span class="w">${t.label||''}</span></div>
    <hr class="rule">
    <div class="bar">
      <button class="btn pri" id="revealAll">全部揭示 (b)</button>
      <button class="btn" id="hideAll">重新遮住</button>
      <span class="note">点灰块揭示整段；点虚下划线补出挖空字</span>
    </div>
    ${segs}`;
}

function paneColl(t){
  const list = (t.collation&&t.collation.length)
    ? `<ul class="clist">${t.collation.map(c=>
        `<li><span class="mk">〔${esc(c.marker)}〕</span>${esc(store.glyph==='tran'?c.text:c.sim)}
         ${store.glyph==='dual'?`<span class="sm">${esc(c.text)}</span>`:''}</li>`).join('')}</ul>`
    : `<div class="empty">本条在本卷校勘记中<b>未见校改条目</b><br>不代表无版本差异，仅说明转录的校勘记未涉及本条</div>`;
  return `<div class="head"><h2>第 ${t.no} 条 · 校勘</h2><span class="w">${t.juan}</span></div>
    <hr class="rule">
    <div class="card"><h3>版本校勘（古人说法）</h3>
      <p style="font-size:11.5px;color:var(--ink3)">点校者与历代刻本的分歧记录，可直接复核；此为古人说法，非本台判断。</p>
      ${list}</div>
    <div class="card"><h3>现代研究</h3>
      <div class="empty"><b>尚未录入</b><br>录入须含 作者 + 文献 + 卷期或版本 + 页码 + 观点摘要，<br>并区分学术共识与孤例。空缺不以模型生成补位。</div>
    </div>`;
}

function paneGraph(){
  const names=['笞','杖','徒','流','死'];
  const ladder = DB.fivePunish.map((f,i)=>
    `<div class="rung"><span class="lv" style="background:var(--ink3)">${names[i]}刑</span>
      <span style="flex:1">${esc(store.glyph==='tran'?f.t:f.s)}</span>
      <span class="go" data-goto="${f.no}">第${f.no}条</span></div>`).join('');
  const cell = (e,no)=>`<div class="ec" data-goto="${no}">
      <div class="o">${esc(e.ord)}曰</div><div class="n">${esc(e.name)}</div>
      <div class="d">${esc((store.glyph==='tran'?e.t:e.s).replace(/^[一二三四五六七八九十]+曰[^。]*。/,''))}</div></div>`;
  const checks = DB.checks.map(c=>
    `<tr><td>${c.juan}</td><td>${c.pian||''}</td><td>${c.declared??'—'}</td>
     <td>${c.extracted}</td><td class="${c.ok?'ok':''}">${c.ok?'自洽':'待核'}</td></tr>`).join('');
  const maxT = Math.max(...DB.pianStat.map(p=>p.tiao));
  const dist = DB.pianStat.map(p=>
    `<div class="row">
       <span class="pn">${esc(p.pianSim)}</span>
       <span class="pb"><i style="width:${(p.tiao/maxT*100).toFixed(1)}%"></i></span>
       <span class="pv">${p.tiao}条</span>
       <span class="pj" data-goto="${p.firstNo}">${p.juanLabel}</span>
     </div>`).join('');
  const totalT = DB.pianStat.reduce((a,p)=>a+p.tiao,0);
  return `<div class="head"><h2>制度图谱</h2>
      <span class="w">全书 ${totalT} 条 · ${DB.pianStat.length} 篇 · ${DB.checks.length} 卷</span></div>
    <hr class="rule">
    <div class="card"><h3>十二篇条数分布</h3>
      <p style="font-size:11.5px;color:var(--ink3)">口径：全书${DB.tiaos.length}条，按篇汇总；点右下卷号跳到该篇首条。</p>
      <div class="dist">${dist}</div></div>
    <div class="card"><h3>五刑等第（第1–5条）</h3>
      <p style="font-size:11.5px;color:var(--ink3)">律文原样照录，点击条号跳转。</p>
      ${ladder}</div>
    <div class="card"><h3>十恶十目（第6条）</h3><div class="g10">${DB.tenEvil.map(e=>cell(e,6)).join('')}</div></div>
    <div class="card"><h3>八议八目（第7条）</h3><div class="g10">${DB.eightDelib.map(e=>cell(e,7)).join('')}</div></div>
    <div class="card"><h3>逐卷条次自洽核验</h3>
      <p style="font-size:11.5px;color:var(--ink3)">卷首「凡N條」自称数与解析条数对账，30 卷全量。</p>
      <div class="tw"><table class="ck"><thead><tr><th>卷</th><th>篇</th><th>自称</th><th>实切</th><th>结果</th></tr></thead>
      <tbody>${checks}</tbody></table></div></div>`;
}

function buildScript(t){
  const law = t.segs.find(s=>s.layer==='律文');
  const disc = t.segs.find(s=>s.layer==='疏议');
  const lawS = law ? law.s : '';
  const lawT = law ? law.t : '';
  const discS = disc ? disc.s.replace(/^【疏】议曰：/,'').slice(0,70) : '';
  const n = (t.collation||[]).length;
  return `《唐律疏议》名例篇第${t.no}条。
律文说：「${lawS}」（原文：${lawT}）
${discS?`疏议的解释是：「${discS}…」\n`:''}${n?`这一条在点校本里有 ${n} 处校改，改字依据见校勘记。\n`:''}出处：${t.footnote}`;
}

function paneScript(t){
  const s = buildScript(t);
  return `<div class="head"><h2>第 ${t.no} 条 · 口播稿</h2>
      <span class="w">每条史实均带可回溯引注</span></div>
    <hr class="rule">
    <div class="bar"><button class="btn pri" data-copyfull>复制口播稿</button>
      <span class="note">约 ${Math.round(s.length/4.2)} 秒（按每秒 4 字计）</span></div>
    <div class="card" style="white-space:pre-wrap;font-size:14px;line-height:2.05">${esc(s)}</div>`;
}

const PANES = {read:paneRead, scene:paneScene, quiz:paneQuiz, recite:paneRecite,
               coll:paneColl, graph:paneGraph, script:paneScript};

/* ---------------- 右栏 ---------------- */
/* ---- 图景：四种图型 ---- */
function diaHTML(d){
  if(!d) return '';
  if(d.type === 'tree'){
    return `<div class="dia"><div class="cap">图景 · 判定树</div>
      <div class="tq">${esc(d.q)}</div><div class="tb">
        <div class="tbr"><div class="tlab yes">${esc(d.yes.label)}</div>
          <div class="tbox">${esc(d.yes.text)}<span class="tsub">${esc(d.yes.sub||'')}</span></div></div>
        <div class="tbr"><div class="tlab no">${esc(d.no.label)}</div>
          <div class="tbox">${esc(d.no.text)}<span class="tsub">${esc(d.no.sub||'')}</span></div></div>
      </div>${d.tail?`<div class="tfoot">${esc(d.tail)}</div>`:''}</div>`;
  }
  if(d.type === 'ladder'){
    return `<div class="dia"><div class="cap">图景 · ${esc(d.caption||'等第')}</div>
      <div class="lad">${d.rows.map(r=>`<div class="r"><span class="k">${esc(r.k)}</span>
        <span class="v">${esc(r.v)}</span></div>`).join('')}</div></div>`;
  }
  if(d.type === 'cols'){
    const col = (c,cls)=>`<div class="c ${cls}"><h5>${esc(c.title)}</h5>
      <ul>${c.items.map(i=>`<li>${esc(i)}</li>`).join('')}</ul></div>`;
    return `<div class="dia"><div class="cap">图景 · 对照</div>
      <div class="cmp">${col(d.left,'l')}${col(d.right,'r')}</div>
      ${d.caption?`<div class="cap" style="margin:10px 0 0">${esc(d.caption)}</div>`:''}</div>`;
  }
  if(d.type === 'line'){
    return `<div class="dia"><div class="cap">图景 · ${esc(d.caption||'时限')}</div>
      <div class="axis">${d.points.map(p=>`<div class="p"><div class="d">${esc(p.d)}</div>
        <div class="t">${esc(p.t)}</div></div>`).join('')}</div>
      ${d.foot?`<div class="tfoot" style="margin-top:6px">${esc(d.foot)}</div>`:''}</div>`;
  }
  return '';
}

/* 延伸观看：外部视频，只作入口，不搬运、不背书。页内史实一律以引注为准。 */
function vidHTML(sid){
  const list = DB.videos || [];
  if(!list.length) return '';
  const mine = list.filter(v => (v.scenes||[]).includes(sid)).length;
  const card = v => {
    const rel = (v.scenes||[]).includes(sid);
    return `<a class="vc ${rel?'rel':''}" href="${esc(v.url)}" target="_blank" rel="noopener noreferrer">
      <span class="vt">${rel?'<i>本则相关</i>':''}${esc(v.title)}</span>
      <span class="vn">${esc(v.note)}</span>
      <span class="vh">${esc(v.host)} · 外部链接 ↗</span></a>`;
  };
  const stories = list.filter(v => v.kind === 'story');
  const courses = list.filter(v => v.kind !== 'story');
  return `<div class="vbox">
    <h3>延伸观看 · 外部视频（${list.length}）
      <span class="hint">${mine?'其中 '+mine+' 条与本则情境相关　·　':''}抖音站外内容，本台未逐条核校，只作延伸；史实一律以上方引注为准</span></h3>
    ${stories.length ? `<div class="vgrp"><div class="vgt">当故事看 · 剧情向（${stories.length}）
        <em>背书背乏了就先看这个：有人物、有冲突，但剧情是演的，刑度要回条文核</em></div>
      ${stories.map(card).join('')}</div>` : ''}
    ${courses.length ? `<div class="vgrp"><div class="vgt">当复习看 · 讲解向（${courses.length}）
        <em>讲制度与体例，适合对照本台引注过一遍</em></div>
      ${courses.map(card).join('')}</div>` : ''}
  </div>`;
}

function paneScene(t){
  const idx = DB.sceneByTiao[String(t.no)];
  const chips = `<div class="chipsRow">${DB.scenes.map(s=>
      `<span class="sc" data-goto="${s.tiao}"><i>第${s.tiao}条</i>${esc(s.title)}</span>`).join('')}</div>`;
  if(idx === undefined){
    return `<div class="head"><h2>第 ${t.no} 条 · 情境</h2>
        <span class="w">${t.juan} · ${t.pian||''}</span></div>
      <hr class="rule">
      <div class="empty" style="text-align:left;line-height:2.05">
        <b>本条暂无情境</b><br>
        情境不是把律文改写成故事。本台只做「场景—争点—判定」的推演：
        场景与人物是教学假设，律文与引注原文照录，结论只写依本条律意推演，不冒充判例。<br>
        每则情境须落定四件事：<span class="chip">场景</span>
        <span class="chip">争点</span><span class="chip">律文原文</span><span class="chip">判定与存疑</span>。<br>
        未录入处不生成，避免用想象补史。
      </div>
      <div class="card"><h3>已有情境（${DB.scenes.length} 则）</h3>${chips}</div>
      ${vidHTML('')}`;
  }
  const s = DB.scenes[idx];
  const art = s.img ? `<div class="sceneArt"><img src="${s.img}" alt="${esc(s.title)}">
      <div class="cap"><b>示意图 · 非史料图像</b>（AI 依场景描述生成，服饰器物未逐项考订，不作复原依据）　·　点图放大</div></div>` : '';
  return `<div class="sHead"><h2>${esc(s.title)}</h2>
      <span class="chip">第${s.tiao}条 · ${esc(s.pian)}</span>
      <span class="fake">场景为教学假设</span></div>
    <div class="sMeta">地点：${esc(s.place)}　｜　人物：${esc(s.cast)}</div>
    ${art}
    ${diaHTML(s.dia)}
    <ol class="plot">${s.plot.map(p=>`<li>${esc(p)}</li>`).join('')}</ol>
    <div class="issueQ">争点：${esc(s.issue)}</div>
    <div class="rule"><div class="rl">本条律文 · 繁体原文照录</div>
      <div class="rt">${esc(s.ruleT)}<span class="cp" data-copytex="${esc(s.ruleT)}"
        style="opacity:1;margin-left:8px">取繁体</span></div>
      <div class="cap" style="font-family:var(--sans);font-size:10.5px;color:var(--ink3);margin-top:9px">
        引注：${esc(s.footnote)}</div></div>
    <div class="verdict"><b>依律推演：</b>${esc(s.verdict)}</div>
    <div class="memo">${esc(s.memo)}</div>
    <div class="warnbox"><b>存疑与边界：</b>${esc(s.caution)}</div>
    <div class="card"><h3>换一则情境</h3>${chips}</div>
    ${vidHTML(s.id)}`;
}

/* ---------------- 右栏 ---------------- */
/* ---------------- 断案闯关 ---------------- */
function paneQuiz(){
  const ans = store.quiz = store.quiz || {};
  const done = DB.quiz.filter(q => ans[q.id] !== undefined);
  const right = DB.quiz.filter(q => ans[q.id] === q.ans);
  const wq = wrongQs();
  const onlyW = !!store.quizOnlyWrong;
  const bar = `<div class="scoreBar">
      <span class="big">${right.length}/${DB.quiz.length}</span>
      <span class="sm">已答 ${done.length} 题　·　答对给条号与理由，答错也能就地翻到本条<br>
      题面取自情境栏 ${DB.scenes.length} 则，判定依律文推演，不是猜谜</span>
      <span style="margin-left:auto;display:flex;gap:6px">
        <button class="btn ${onlyW?'pri':''}" id="qOnlyWrong">只做错题${wq.length?'（'+wq.length+'）':''}</button>
        <button class="btn" id="qReset">全部重做</button></span>
    </div>`;
  // 错题本：只列答错的题，点条号直接翻原文；重做答对后自动消失
  const wb = wq.length ? `<div class="wrongBook">
      <h3>错题本 · ${wq.length} 题<span class="hint">答错的条已自动并入「复习队列」，左栏条文带红色「错」标</span></h3>
      ${wq.map(q => `<div class="wr" data-goto="${q.tiao}">
          <b>第${q.tiao}条</b>　${esc(q.q)}
          <span class="go2">→ 翻原文</span></div>`).join('')}
    </div>` : `<div class="wrongBook ok">
      <h3>错题本 · 空</h3>
      <div class="hint">还没有答错的题。答错会自动回到复习队列，重做对了自动出队。</div>
    </div>`;
  const boxes = DB.quiz.map((q, i) => {
    const picked = ans[q.id];
    const judged = picked !== undefined;
    const isWrong = judged && picked !== q.ans;
    if(onlyW && !isWrong) return '';   // 只做错题：未答与答对的一律不占版面
    const opts = q.opts.map((o, oi) => {
      let cls = 'opt';
      if(judged){
        if(oi === q.ans) cls += ' ok';
        else if(oi === picked) cls += ' bad';
      }
      return `<button class="${cls}" data-q="${q.id}" data-o="${oi}">${'ABCD'[oi]}. ${esc(o)}</button>`;
    }).join('');
    const fb = judged ? `<div class="fb ${picked === q.ans ? '' : 'no'}">
        ${picked === q.ans ? '对。' : '不对，正解是 ' + 'ABCD'[q.ans] + '。'}${esc(q.why)}
        ${picked === q.ans ? '' : '<span class="reloop">已回流复习队列</span>'}
        <span class="go" data-goto="${q.tiao}">→ 翻到第${q.tiao}条原文</span></div>` : '';
    return `<div class="qbox ${isWrong?'isWrong':''}"><div class="qn">第 ${i+1} 题　·　见第${q.tiao}条
      ${isWrong?'<span class="badge">错题</span>':''}</div>
      <div class="qt">${esc(q.q)}</div>${opts}${fb}</div>`;
  }).join('');
  return `<div class="head"><h2>断案闯关</h2>
      <span class="w">${DB.quiz.length} 题：律文识字 + 适用判断　·　错题自动回流</span></div>
    <hr class="rule"><div class="quizWrap">${bar}${wb}${boxes || '<div class="empty">错题已清空，点「全部重做」可再练一遍</div>'}</div>`;
}


function renderRight(){
  const t = cur();
  $('#cInline').textContent = t.inline;
  $('#cFoot').textContent = t.footnote;
  $('#noteBox').value = store.notes[t.no] || '';
  document.querySelectorAll('#status button').forEach(b=>
    b.classList.toggle('on', +b.dataset.s === stat(t.no)));
  const done = DB.tiaos.filter(x=>stat(x.no)===2).length;
  const doing = DB.tiaos.filter(x=>stat(x.no)===1).length;
  const total = DB.tiaos.length;
  const p = Math.round(done/total*100);
  $('#ring').style.setProperty('--p', p);
  $('#pct').textContent = p + '%';
  $('#progTxt').textContent = `已熟 ${done} · 在读 ${doing} · 共 ${total}`;
  const wN = wrongQs().length;
  $('#statLine').textContent = `未学 ${total-done-doing} 条 · 笔记 ${Object.keys(store.notes).length} 条` +
    (wN ? ` · 错题 ${wN} 题待回流` : ' · 无错题');

  // 官称：按已熟条数解锁下一级
  let curRank = DB.ranks[0], nextRank = null;
  for(let i=0;i<DB.ranks.length;i++){
    if(done >= DB.ranks[i].at){ curRank = DB.ranks[i]; nextRank = DB.ranks[i+1] || null; }
  }
  $('#rkName').textContent = curRank.name;
  if(nextRank){
    const span = nextRank.at - curRank.at;
    const p = Math.min(100, Math.round((done - curRank.at) / span * 100));
    $('#rkBar').style.width = p + '%';
    $('#rkNext').textContent = `已熟 ${done} 条　·　再 ${nextRank.at - done} 条升「${nextRank.name}」`;
  } else {
    $('#rkBar').style.width = '100%';
    $('#rkNext').textContent = `已熟 ${done} 条　·　已至顶阶`;
  }
}

/* ---------------- 渲染总控 ---------------- */
function render(){
  const t = cur();
  $('#pane').innerHTML = PANES[store.tab](t);
  $('#pane').scrollTop = 0;
  document.querySelectorAll('#tabs button').forEach(b=>
    b.classList.toggle('on', b.dataset.t === store.tab));
  document.querySelectorAll('#glyph button').forEach(b=>
    b.classList.toggle('on', b.dataset.g === store.glyph));
  document.querySelectorAll('#filters button').forEach(b=>
    b.classList.toggle('on', b.dataset.f === store.filter));

  // 段落内部交互
  const pane = $('#pane');
  pane.querySelectorAll('[data-copytex]').forEach(el=>
    el.onclick = e=>{ e.stopPropagation(); copy(el.dataset.copytex); });
  pane.querySelectorAll('[data-copyfull]').forEach(el=>
    el.onclick = ()=> copy(buildScript(cur())));
  pane.querySelectorAll('.veil').forEach(el=>
    el.onclick = ()=> el.classList.add('open'));
  pane.querySelectorAll('.blank').forEach(el=>
    el.onclick = ()=>{ el.classList.add('on'); el.textContent = el.dataset.t; });
  const ra = $('#revealAll'), ha = $('#hideAll');
  if(ra) ra.onclick = ()=> pane.querySelectorAll('.veil,.blank').forEach(e=>{
    e.classList.add('open'); e.classList.add('on');
    if(e.dataset.t) e.textContent = e.dataset.t;
  });
  if(ha) ha.onclick = ()=> render();
  pane.querySelectorAll('[data-goto]').forEach(el=>
    el.onclick = ()=>{
      const no = +el.dataset.goto;
      const i = DB.tiaos.findIndex(x=>x.no===no);
      if(i>=0) go(i);
    });
  // 断案闯关：答过即锁定，避免刷答案
  store.quiz = store.quiz || {};
  pane.querySelectorAll('.opt').forEach(el=>
    el.onclick = ()=>{
      const qid = el.dataset.q;
      if(store.quiz[qid] !== undefined) return;
      store.quiz[qid] = +el.dataset.o;
      render();
    });
  const qr = $('#qReset');
  if(qr) qr.onclick = ()=>{ store.quiz = {}; store.quizOnlyWrong = false; render(); toast('已全部重做'); };
  const qo = $('#qOnlyWrong');
  if(qo) qo.onclick = ()=>{ store.quizOnlyWrong = !store.quizOnlyWrong; render(); };
  // 插画点击放大／收起
  pane.querySelectorAll('.sceneArt').forEach(el=>
    el.onclick = ()=> el.classList.toggle('open'));

  renderTree();
  renderRight();
  persist();
}

function go(i){
  store.idx = Math.max(0, Math.min(DB.tiaos.length-1, i));
  store.status[cur().no] = Math.max(stat(cur().no), 1);   // 打开即记为「在读」
  render();
}

/* ---------------- 事件 ---------------- */
document.querySelectorAll('#tabs button').forEach(b=>
  b.onclick = ()=>{ store.tab = b.dataset.t; render(); });
document.querySelectorAll('#glyph button').forEach(b=>
  b.onclick = ()=>{ store.glyph = b.dataset.g; render(); });
document.querySelectorAll('#filters button').forEach(b=>
  b.onclick = ()=>{ store.filter = b.dataset.f; renderTree(); persist(); });
document.querySelectorAll('#status button').forEach(b=>
  b.onclick = ()=>{ store.status[cur().no] = +b.dataset.s; renderRight(); renderTree(); persist(); });
document.querySelectorAll('.citeRow .c').forEach(el=>
  el.onclick = ()=> copy(el.dataset.copy === 'inline' ? cur().inline : cur().footnote));

$('#noteBox').oninput = e => {
  const no = cur().no, v = e.target.value.trim();
  if(v) store.notes[no] = v; else delete store.notes[no];
  persist();
};

let qt;
$('#q').oninput = ()=>{ clearTimeout(qt); qt = setTimeout(renderTree, 130); };

$('#nextTodo').onclick = ()=>{
  const wSet = wrongTiao();
  const cand = DB.tiaos
    .filter(t=>stat(t.no) < 2 || wSet.has(t.no))          // 错题即使标了「已熟」也拉回来
    .sort((a,b)=> (wSet.has(b.no)-wSet.has(a.no))         // ① 错题优先
                || (stat(a.no)-stat(b.no))                // ② 再按掌握度
                || (a.no-b.no));
  if(!cand.length){ toast('全部已熟，无待复习条目'); return; }
  const i = DB.tiaos.findIndex(t=>t.no === cand[0].no);
  go(i);
  toast(wSet.has(cand[0].no) ? `回流出错题：第 ${cand[0].no} 条` : `跳到第 ${cand[0].no} 条`);
};

$('#exportMd').onclick = ()=>{
  const t = cur();
  const legs = t.segs.map(s=>`【${s.layer}】${s.t}`).join('\n\n');
  const md = `# 第 ${t.no} 条（${t.juan}·${t.pian}）\n\n${legs}\n\n---\n\n` +
    `夹注：${t.inline}\n\n脚注：${t.footnote}\n\n` +
    (store.notes[t.no] ? `## 笔记\n\n${store.notes[t.no]}\n` : '');
  download(`唐律第${t.no}条.md`, md);
};
$('#exportJson').onclick = ()=>{
  download('fashi-workbench-backup.json', JSON.stringify(store, null, 2));
};
function download(name, text){
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], {type:'text/plain;charset=utf-8'}));
  a.download = name; a.click(); URL.revokeObjectURL(a.href);
  toast('已导出 ' + name);
}

document.addEventListener('keydown', e=>{
  if(e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') {
    if(e.key === 'Escape') e.target.blur();
    return;
  }
  const k = e.key.toLowerCase();
  if(k==='j'){ go(store.idx+1); } else if(k==='k'){ go(store.idx-1); }
  else if(k>='1'&&k<='7'){ store.tab = ['read','scene','quiz','recite','coll','graph','script'][+k-1]; render(); }
  else if(k==='g'){ const o=['sim','tran','dual']; store.glyph = o[(o.indexOf(store.glyph)+1)%3]; render(); }
  else if(k==='m'){ store.status[cur().no]=2; renderRight(); renderTree(); persist(); toast('标记为已熟'); }
  else if(k==='b'){ const ra=$('#revealAll'); if(ra){ ra.click(); } }
  else if(k==='/'){ e.preventDefault(); $('#q').focus(); }
  else if(e.key==='Escape'){ closeDrawers(); }
});

/* ---------------- 启动 ---------------- */
store.idx = Math.min(store.idx, DB.tiaos.length-1);
render();
