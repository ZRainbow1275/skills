/* Supplemental views share the same evidence as the report. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const D = JSON.parse($('dossierData').textContent);
  const M = D.meta, F = M.spotlight || {};
  const esc = x => String(x ?? '').replace(/[&<>'"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[c]));
  const E = new Map(D.entities.map(e=>[e.id,e]));
  const S = new Map(D.sources.map(s=>[s.id,s]));
  const short = id=>esc(E.get(id)?.short_name || E.get(id)?.name || id);
  const deck = F.deck || [];
  const two = n => String(n).padStart(2,'0');
  const body=document.body;
  const value=(t,v)=>v.toLocaleString('zh-CN',{minimumFractionDigits:t.decimals??1,maximumFractionDigits:t.decimals??1});
  let pos=0,point=0;
  const sheet=$('foChart'),tabs=$('foTabs'),plots=[...sheet.querySelectorAll('.subPlot')];
  const map=$('companyMap'),switcher=document.querySelector('.mapSwitch');
  function mode(isMap){
    switcher.setAttribute('aria-pressed',String(isMap));
    map.hidden=!isMap;sheet.hidden=isMap;
    if(isMap)tabs.querySelectorAll('button').forEach(btn=>btn.setAttribute('aria-pressed','false'));
  }
  switcher.onclick=()=>mode(true);
  function pointAt(j){
   const t=D.trends[deck[pos].trend],p=t.points[j];
   if(!p)return;
   point=j;
   plots[pos].querySelectorAll('[data-point]').forEach(b=>b.setAttribute('aria-pressed',+b.dataset.point===point));
   $('foMarker').querySelector('span').textContent=p.label;
   $('foMarker').querySelector('b').textContent=value(t,p.value)+t.unit;
  }
  function showScene(i){
   mode(false);pos=i;const e=deck[i],t=D.trends[e.trend];
   tabs.querySelectorAll('button').forEach((b,j)=>b.setAttribute('aria-pressed',i===j));
   plots.forEach((p,j)=>p.hidden=i!==j);
   $('chartName').textContent=e.axis_title;$('chartUnit').textContent=t.unit;
   pointAt(t.points.length-1);
  }
  tabs.onclick=e=>{let b=e.target.closest('[data-scene]');if(b)showScene(+b.dataset.scene)};
  switcher.parentElement.onkeydown=e=>followArrows(e,[switcher,...tabs.querySelectorAll('button')]);
  sheet.onkeydown=e=>{const b=e.target.closest('[data-point]');if(!b)return;
   if(['Enter',' '].includes(e.key)){e.preventDefault();pointAt(+b.dataset.point)}
   else followArrows(e,[...plots[pos].querySelectorAll('[data-point]')])};
  sheet.onclick=e=>{const b=e.target.closest('[data-point]');if(b)pointAt(+b.dataset.point)};
  $('foProof').onclick=()=>proof(deck[pos]);
  $('foSearch').onclick=()=>$('openSearch').click();
  $('foFocus').onclick=()=>{const enabled=body.classList.toggle('bookView');$('foFocus').setAttribute('aria-pressed',enabled);$('foFocus').title=enabled?'退出专注模式':'专注阅读'};
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!document.querySelector('dialog[open]')){if(body.classList.contains('bookView'))$('foFocus').click();if($('sidebar').classList.contains('open'))$('menuToggle').click()}});


  function refs(ids){
    return [...new Set(ids)].filter(id=>S.has(id)).map(id=>`<a href="#source-${encodeURIComponent(id)}" data-source="${esc(id)}" title="${esc(S.get(id).title)}">${esc(id)} ↗</a>`).join('');
  }
  function followArrows(e,buttons){
    const i=buttons.indexOf(e.target);
    if(i<0|| !['ArrowRight','ArrowLeft'].includes(e.key))return;
    e.preventDefault();const b=buttons[(i+(e.key==='ArrowRight'?1:-1)+buttons.length)%buttons.length];
    b.focus();b.dispatchEvent(new MouseEvent('click',{bubbles:true}));
  }
  const dialog=document.createElement('dialog');dialog.id='foDialog';dialog.setAttribute('aria-labelledby','foDialogTitle');
  body.append(dialog);
  const rows=D.sources.filter(s=>s.reviewed===true);
  function proof(x){
    const t=x?D.trends[x.trend]:null;
    const list=x?[...new Set([...x.sources,...t.points.flatMap(p=>p.sources)])].map(i=>S.get(i)).filter(Boolean):rows;
    const draw=q=>{
      const items=list.filter(s=>[s.title,s.publisher,s.id,s.locator,s.observation].join(' ').toLowerCase().includes(q.toLowerCase()));
      $('foCount').textContent=items.length+' / '+list.length;
      $('foRows').innerHTML=items.map(s=>`<article><small>${esc(s.id)}　 ${esc(s.publisher)}　 ${esc(s.published_at||'')}</small>
        <h4>${esc(s.title)}</h4>${s.observation?`<p>${esc(s.observation)}</p>`:''}
        <div>${esc(s.locator)}</div><aside><button data-source="${esc(s.id)}">定位资料 ↗</button>${/^https:\/\//i.test(s.url)?`<a href="${esc(s.url)}" target="_blank" rel="noreferrer noopener">打开原件 ↗</a>`:''}</aside></article>`).join('')||'<p class="empty">未找到匹配记录</p>';
    };
    dialog.innerHTML=`<div class="dialog-bar"><h3 id="foDialogTitle">${x?esc(x.title)+' · 判断依据':'逐篇核读清单'}</h3><button id="foDismiss">关闭 ×</button></div>
    <div class="fo-pad">${t?`<h4>${esc(x.headline)}</h4><b>${esc(t.scope)}</b><p>${esc(x.caption)}</p><p class="focal"></p><p>${esc(t.note)}</p><p>后续观察　${esc(x.check)}</p>`:''}<div class="fo-find"><input id="foFilter" type="search" aria-label="检索出处" placeholder="检索标题、出处或数据"><span id="foCount"></span></div><div id="foRows"></div></div>`;
    const pt=t.points[point];dialog.querySelector('.focal').textContent=pt.label+'　'+value(t,pt.value)+t.unit+'　'+(pt.basis||'');draw('');$('foFilter').oninput=e=>draw(e.target.value.trim());
    $('foDismiss').onclick=()=>dialog.close();
    dialog.onclick=e=>{if(e.target.closest('[data-source]')) dialog.close();};
    dialog.showModal();dialog.scrollTop=0;
  }
  map.addEventListener('click',e=>{
    const btn=e.target.closest('[data-edge]');
    if(!btn)return;
    const edge=D.relationships.find(r=>r.id===btn.dataset.edge);
    const peer=edge.from===M.root_id?edge.to:edge.from;
    dialog.innerHTML=`<div class="dialog-bar"><h3 id="foDialogTitle">关系依据</h3><button id="foDismiss">关闭 ×</button></div>
      <div class="fo-pad"><h4>${esc(E.get(edge.from).name)} → ${esc(E.get(edge.to).name)}</h4>
      <p class="focal">${esc(edge.label)}　${esc(edge.date||edge.valid_from||'')}</p>
      <p>${esc(edge.detail)}</p><div class="source-refs">${refs(edge.sources)}</div>
      <div class="edgeActions"><button data-open-entity="${esc(peer)}">主体档案 ↗</button>
      <button data-atlas-locate="${esc(peer)}">在图谱定位 ↗</button></div></div>`;
    dialog.onclick=ev=>{if(ev.target.closest('button,[data-source]'))dialog.close()};
    dialog.showModal();dialog.scrollTop=0;
  });
  function edges(u,v){return D.relationships.filter(e=>e.sources?.length && ['current','historical'].includes(e.status || 'current') && ((e.from===u&&e.to===v)||(e.from===v&&e.to===u)));}
  const routes=(F.routes||[]).filter(r=>r.nodes?.length>=2 && r.nodes.every((v,i)=>E.has(v)&&(!i||edges(r.nodes[i-1],v).length)));
  if(routes.length){
    $('network').querySelector('.section-head').insertAdjacentHTML('afterend',`<section id="foPaths" aria-label="重点关系穿透"><div class="fo-path-menu">${routes.map((r,i)=>`<button data-route="${i}">${esc(r.title)}</button>`).join('')}</div><div id="foRoad"></div><div id="foDetail"></div></section>`);
    $('foPaths').insertAdjacentHTML('beforeend',`<div class="fo-print-paths">${routes.map(r=>
      `<section><h3>${esc(r.title)}</h3>${r.nodes.slice(1).map((v,i)=>edges(r.nodes[i],v).map(a=>
        `<p>${short(a.from)} → ${short(a.to)}　${esc(a.label)}　${esc(a.date)}　${esc(a.detail)} ${refs(a.sources)}</p>`
      ).join('')).join('')}</section>`).join('')}</div>`);
    let track=0;
    function node(j){
      const r=routes[track],v=r.nodes[j],ent=E.get(v);
      $('foRoad').querySelectorAll('button').forEach((b,i)=>b.setAttribute('aria-pressed',i===j));
      const adjacent=r.nodes.flatMap((x,i)=>Math.abs(j-i)===1?edges(x,v):[]);
      $('foDetail').innerHTML=`<div><h3>${esc(ent.name)}</h3><p>${esc(ent.summary)}</p><div class="fo-node-actions"><button data-open-entity="${esc(v)}">主体档案 ↗</button><button data-atlas-locate="${esc(v)}">在全图定位 ↗</button></div></div>
      <div class="fo-edge-list">${adjacent.map(a=>`<article><b>${short(a.from)} → ${short(a.to)}　${esc(a.label)}</b><p>${esc(a.detail)}</p><div>${refs(a.sources)}</div></article>`).join('')}</div>`;
    }
    function road(i){
      track=i;const r=routes[i];
      $('foPaths').querySelectorAll('[data-route]').forEach((b,j)=>b.setAttribute('aria-pressed',j===i));
      $('foRoad').innerHTML=r.nodes.map((v,j)=>{
        const link=j?edges(r.nodes[j-1],v)[0]:null;
        const dir=link?.to===v;
        return `${link?`<div class="fo-wire ${dir?'':'fo-back'}"><span>${esc(link.label)}</span><i></i></div>`:''}
          <button data-node="${j}"><i>${two(j+1)}</i><b>${short(v)}</b></button>`;
      }).join('');
      node(Math.max(0,r.nodes.indexOf(M.root_id)<0?1:r.nodes.indexOf(M.root_id)));
    }
    $('foPaths').onclick=e=>{
      const t=e.target.closest('button');
      if(t?.dataset.route!==undefined)road(+t.dataset.route);
      if(t?.dataset.node!==undefined)node(+t.dataset.node);
    };road(0);
  }
  document.querySelectorAll('#reportSections .block-grid').forEach((grid,i)=>{
    const cards=[...grid.children];
    if(cards.length<=4)return;
    const extra=document.createElement('details');extra.className='fo-extra';
    extra.innerHTML=`<summary>继续查阅　${cards.length-4} 项分析与原始图表</summary><div class="block-grid"></div>`;
    grid.after(extra);cards.slice(4).forEach(c=>extra.lastElementChild.append(c));
  });
  const calc=F.contrast;
  if(calc?.options?.length && calc.labels?.length && calc.options.every(t=>Array.isArray(t[1])&&t[1].length===calc.labels.length&&t[1].every(v=>Number.isFinite(v)&&v>=0))){
    const max=Math.max(1,...calc.options.flatMap(t=>t[1]));

    $('foCompare').innerHTML=`<div class="fo-test"><div class="fo-kicker"><i></i>${esc(calc.kind)}</div><h2>${esc(calc.title)}</h2><p>${esc(calc.scope)}</p>
      <div class="fo-choices" role="group" aria-label="切换测算口径">${calc.options.map((t,i)=>`<button data-option="${i}">${esc(t[0])}</button>`).join('')}</div>
      <div class="fo-out" aria-live="polite"><strong id="foResult"></strong><p id="foExplain"></p></div></div>
      <div class="fo-compare-figure"><span>${esc(calc.unit)}</span><div id="foBars">${calc.labels.map(l=>`<div class="fo-hbar"><span>${esc(l)}</span><i><u></u></i><b></b></div>`).join('')}</div><small>${esc(calc.note)}</small><div class="source-refs">${refs(calc.sources)}</div></div>
      <div class="fo-print-scenarios">${calc.options.map(a=>`<p>${esc(a[0])}　${a[1].map((v,i)=>esc(calc.labels[i])+" "+esc(v)+esc(calc.unit)).join("　")}　${esc(a[2])}　${esc(a[3])}</p>`).join('')}</div>`;
    function compare(j){
      const [,vals,hero,note]=calc.options[j];
      $('foCompare').querySelectorAll('button').forEach((b,i)=>b.setAttribute('aria-pressed',i===j));
      $('foResult').textContent=hero;$('foExplain').textContent=note;
      $('foBars').querySelectorAll('.fo-hbar').forEach((el,i)=>{
        el.querySelector('u').style.width=(100*vals[i]/max)+'%';
        el.querySelector('b').textContent=vals[i].toLocaleString('zh-CN',{maximumFractionDigits:2});
      });
    }
    $('foCompare').onclick=e=>{const el=e.target.closest('[data-option]');if(el)compare(+el.dataset.option);};
    $('foCompare').onkeydown=e=>followArrows(e,[...$('foCompare').querySelectorAll('button')]);compare(0);
  }
  document.querySelectorAll('.source-card[data-source-card]').forEach(el=>{
    const s=S.get(el.dataset.sourceCard);if(!s?.observation)return;
    const p=document.createElement('p');p.className='fo-observation';p.textContent=s.observation;
    (el.querySelector('.source-locator')||el.querySelector('.source-heading'))?.after(p);
  });
  const tools=$('operatingTrends')?.querySelector('.plot-tools');
  if(tools){
  tools.insertAdjacentHTML('afterend',`<div class="fo-index"><label for="foJump">指标直达</label><select id="foJump"><option value="">选择指标 · ${D.trends.length} 组</option>${D.trends.map((t,i)=>`<option value="${i}">${two(i+1)}　${esc(t.title)}</option>`).join('')}</select></div>`);
  $('foJump').onchange=e=>{if(e.target.value!==''){$('trend-'+e.target.value).scrollIntoView({block:'center'});e.target.value='';}};
  }
  window.addEventListener('beforeprint',()=>document.querySelectorAll('.fo-extra:not([open]),.scopeDetails:not([open]),.operatingNote:not([open]),.report-scope details:not([open])').forEach(x=>{x.dataset.wasClosed='1';x.open=true;}));
  window.addEventListener('afterprint',()=>document.querySelectorAll('details[data-was-closed]').forEach(x=>{x.open=false;delete x.dataset.wasClosed;}));
})();
