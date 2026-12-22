  let pop=null,opener='',term='',matchpage=0;
  function findControl(op){return Array.from(root.querySelectorAll('button[data-op]')).find(b=>b.dataset.op===op)}
  function goControl(op){const b=findControl(op);if(b)b.focus({preventScroll:true});return b}
  function popClose(returnFocus=false){
    if(!pop)return;
    const button=findControl(opener);if(button){button.setAttribute('aria-expanded','false');if(returnFocus)button.focus({preventScroll:true})}
    tray.hidden=true;tray.replaceChildren();pop=null;opener='';root.style.minHeight=''
  }
  function present(key,origin){
    popClose();pop=key;opener=origin||key;
    const src=findControl(opener);
    if(src){src.setAttribute('aria-expanded','true');src.setAttribute('aria-controls','ix-options-54k')}
    tray.hidden=false;tray.className='ix-tray';
    set(tray,{id:'ix-options-54k',role:'dialog'});
    const end=['date','stats'].includes(key);
    tray.classList.toggle('ix-from-bottom',end);
    const cap=make(tray,'div','ix-pop-header');
    const title={search:'搜索',a:'起点',b:'终点',filter:'筛选',date:dateTitle(),stats:'资料集'}[key];
    tray.setAttribute('aria-label',title);
    make(cap,'span','ix-label',title);grow(cap);action(cap,'close','close','关闭');
    const panel=make(tray,'div','ix-inside');
    if(['search','a','b'].includes(key)){
      term='';matchpage=0;
      const input=make(panel,'input','ix-find','',{type:'search','aria-label':key==='search'?'搜索主体、别名、关系或来源':'搜索主体或别名',placeholder:key==='search'?'名称、别名、关系或来源编号':'名称或别名',autocomplete:'off'});
      make(panel,'div','ix-matches');
      matches();input.focus({preventScroll:true});
    }else if(key==='filter')filters(panel);
    else if(key==='date')dates(panel);
    else statistics(panel);
    if(!tray.querySelector('input:focus'))(panel.querySelector('button:not(:disabled),input')||tray.querySelector('button'))?.focus({preventScroll:true});
    popSize()
  }
  function popSize(){
    const need=tray.offsetHeight+head.offsetHeight+22;
    root.style.minHeight=need+'px';
  }
  function matches(){
    const list=el('matches');list.replaceChildren();
    const q=term.trim().toLowerCase(),has=(...xs)=>xs.join(' ').toLowerCase().includes(q);
    const rows=[];
    if(pop==='b'&&!q)rows.push({op:'endpoint:b:',name:'仅查周边',sub:'清除终点',ico:'pin'});
    for(const n of nodes){
      if(!has(n.id,n.name,n.full,n.alias,n.role,n.type,n.cluster,layers[n.layer]))continue;
      const same=pop==='a'&&state.b===n.id||pop==='b'&&state.a===n.id;
      rows.push({op:pop==='search'?'find:'+n.id:'endpoint:'+pop+':'+n.id,name:n.name,sub:same?'已在另一端':[layers[n.layer],n.id,n.full!==n.name&&n.full,n.alias].filter(Boolean).join(' · '),ico:n.layer,disabled:same})
    }
    if(pop==='search'&&q){
      for(const e of graph.pool)if(has(e.id,e.label,e.value,e.type,name(e.from),name(e.to),types[e.kind]))rows.push({op:'edge:'+e.id,ico:e.kind,name:name(e.from)+' → '+name(e.to),sub:e.id+' · '+labelOf(e)});
      const known=unique(graph.pool.flatMap(e=>e.evidence.map(v=>v.source)));
      for(const id of known){const s=S.get(id);if(has(s.id,s.kind,s.title,s.publisher,s.locator))rows.push({op:'source:'+s.id,ico:'doc',name:s.title,sub:s.id})}
    }
    if(!rows.length){make(list,'div','ix-nothing','当前筛选内无匹配');return}
    const pageSize=6;
    for(const r of rows.slice(matchpage*pageSize,(matchpage+1)*pageSize)){
      const item=action(list,r.op,r.ico,r.name+' · '+r.sub,r.name,'option');item.disabled=!!r.disabled;
      make(item,'span','ix-mini',r.sub)
    }
    if(rows.length>pageSize)paging(list,matchpage,Math.ceil(rows.length/pageSize),'matches');
    popSize()
  }
  function paging(p,num,total,scope){
    const top=make(p,'div','ix-paging');
    action(top,scope+'prev','prev','上一页').disabled=num===0;
    make(top,'span','ix-mini',(num+1)+' / '+total);
    action(top,scope+'next','next','下一页').disabled=num+1>=total
  }
  function options(p,label,choices,selected,key){
    const box=make(p,'div','ix-filter-group');
    make(box,'div','ix-mini',label);
    const row=make(box,'div','ix-options','',{role:'group','aria-label':label});
    for(const [id,str] of choices)action(row,key+':'+id,null,str,str,'option-pill',{'aria-pressed':selected===id})
  }
  const periodNames={current:'当日有效',historical:'仅已结束',all:'含历史'};
  const hops={0:'仅路径',1:'一跳',2:'两跳',99:'全图'};
  function filters(p){
    const pair=make(p,'div','ix-options');
    for(const k of ['a','b']){
      if(k==='b')action(pair,'swap','swap','交换两端').disabled=!state.b;
      const label=(k==='a'?'起点':'终点');
      const b=action(pair,'pick:'+k,null,'更换'+label,state[k]?name(state[k]):label,'option-pill');
      b.insertAdjacentHTML('beforeend',xicon('down',14))
    }
    options(p,'显示范围',Object.entries(hops).filter(([id])=>id!=='0'||state.b),String(state.hop),'hop');
    options(p,'路径方向',[['both','双向查找'],['forward','顺向查找']],state.dir,'dir');
    if(edges.some(e=>e.blocked||isPlan(e)||e.attribution||e.status==='historical')){
      options(p,'关系状态',[['all','按原状态展示'],['fact','仅事实 · 排除拟议与历史']],state.confirmed?'fact':'all','confidence');
      make(p,'div','ix-mini','待核、争议、用户转述和分析关系可逐条查阅，路径查找会跳过这些关系。')
    }
    const box=make(p,'div','ix-filter-group');
    const cap=make(box,'div','ix-flex');make(cap,'span','ix-mini','仅看一类');grow(cap);action(cap,'alltypes',null,'全部关系','全部','quiet');
    const row=make(box,'div','ix-options ix-kinds');
    for(const k of K)ink(action(row,'only:'+k,k,'仅看'+types[k],types[k],'option-pill',{'aria-pressed':state.kinds.length===1&&state.kinds.includes(k)}),k);
    const t=make(p,'div','ix-flex ix-footer-actions');
    action(t,'date','date',dateTitle(),stamp(state.date),'quiet');
    grow(t);action(t,'stats','info','查看资料统计','资料','quiet');
  }
  function dates(p){
    if(hasPeriod||!disclosure())options(p,'时间口径',[['disclosed_at',reported?'披露截至日':'资料截至日'],['valid','有效日']],state.mode,'mode');
    const row=make(p,'div','ix-options');
    make(row,'input','ix-day','',{type:'date',value:state.date,max:meta.as_of,'aria-label':dateTitle(),required:'required'});
    action(row,'setday','yes','应用日期','应用','prime');
    if(!disclosure()){
      options(p,'记录范围',Object.entries(periodNames),state.period,'period');
      make(p,'div','ix-mini','只查有时点或有效区间的事实。依据可包含事后披露的材料。')
    }else if(!reported)make(p,'div','ix-mini','无发布日期的材料按首次记录的访问日计入。');
    const recent=make(p,'div','ix-filter-group');
    make(recent,'div','ix-mini',disclosure()?'资料日期':'变更日期');
    const picker=make(recent,'div','ix-options');
    const points=edges.flatMap(e=>disclosure()?[e.known,...ERefs.get(e.id).map(v=>v.known)]:[e.lo,e.hi]);
    const days=unique([...points,meta.as_of].filter(d=>d&&d<=meta.as_of)).sort();
    const shown=days.length>8?[days[0],...days.slice(-7)]:days;
    for(const d of shown)action(picker,'day:'+d,null,stamp(d),stamp(d),'option-pill',{'aria-pressed':d===state.date});
  }
  function statistics(p){
    make(p,'div','ix-label',meta.title);
    const all=stats(data.relationships),part=stats(graph.links);
    all.nodes=nodes.length;part.nodes=graph.active.length;
    for(const [label,key] of [['主体','nodes'],['主体对','pairs'],['关系','edges'],['关系来源','sources'],['来源家族','families']]){
      const row=make(p,'div','ix-flex ix-stat');
      make(row,'span','ix-mini',label);grow(row);make(row,'span','ix-label',part[key]+' / '+all[key])
    }
    make(p,'div','ix-mini','当前图页 / 全部档案');
  }
  function selectionBar(){
    const has=state.node||state.edge||state.source||state.focus||state.cut;
    const filter=state.confirmed||state.omit.length||state.period!=='current'||state.hop!==99||state.dir!=='both'||state.kinds.length<K.length;
    if(!has&&!filter&&!stack.length&&(state.view!=='trace'||styles.length===1))return;
    const bar=make(state.tree?local:tail,'div','ix-bar ix-context');
    if(stack.length||state.view==='trace'&&styles.length>1)action(bar,'back','back','返回上一状态',small&&!state.tree?'':'返回','icon-dot');
    if(state.node||state.focus&&!state.edge){
      const id=state.node||state.focus,n=N.get(id);
      const text=make(bar,'span','ix-selected');text.innerHTML=xicon(n.layer,15);make(text,'span','',n.name);
      grow(bar);
      if(!state.tree||state.focus!==id)action(bar,'extract','cut','抽离'+n.name+'的直接关系','抽离','prime');
      if(data.embedded)btn(bar,'档案',{'data-open-entity':id,'aria-label':'查看'+n.full+'的档案'},'ix-quiet');
      action(bar,'ledger','ledger','查看直接关系与依据','','icon-dot');
      action(bar,'use:a',null,'设为起点','A','icon-dot');
      action(bar,'use:b',null,'设为终点','B','icon-dot');
      if(!small&&![state.a,state.b].includes(id))action(bar,'omit:'+id,'omit','排除'+n.name,'','icon-dot')
    }else if(state.edge){
      const e=E.get(state.edge);
      const text=ink(make(bar,'span','ix-selected'),e.kind);text.innerHTML=xicon(e.kind,15);make(text,'span','',name(e.from)+' → '+name(e.to));
      if(!small)make(bar,'span','ix-mini',labelOf(e));
      grow(bar);
      if(state.source&&(!state.open||!small))action(bar,'source:'+state.source,'doc','查看选中来源',state.source,'ref');
      action(bar,'details','ledger',state.open?'收起依据':'展开依据',small?'':'依据','icon-dot')
    }else if(state.cut){
      make(bar,'span','ix-label','已抽离 · '+pathTitle(path()));grow(bar)
    }else if(state.view==='trace'&&!filter){grow(bar)}
    else {if(state.kinds.length===0)make(bar,'span','ix-mini','未选择关系');else if(!state.edge&&!state.node&&stack.length)make(bar,'span','ix-mini','上一步');grow(bar)}
    if(has&&!state.tree&&!state.cut)action(bar,'clear','close','清除选择','','icon-dot');
    if(filter){
      const strip=make(tail,'div','ix-filters');
      if(state.confirmed)action(strip,'confidence:all','refresh','取消关系状态筛选','仅事实','quiet');
      if(state.period!=='current')action(strip,'date','date','更改记录范围',periodNames[state.period],'quiet');
      if(state.hop!==99&&!state.cut)action(strip,'filter','pin','更改显示范围',hops[state.hop],'quiet');
      if(state.dir!=='both'&&state.view!=='trace')action(strip,'direction','right','恢复双向查询','顺向','quiet');
      for(const id of state.omit)action(strip,'restore:'+id,'close','取消排除'+name(id),'已排除 '+name(id),'quiet');
      if(state.kinds.length<K.length)action(strip,'alltypes','refresh','恢复全部关系','全部关系','quiet')
    }
  }
  function ledger(){
    const records=state.source?graph.pool.filter(e=>supports(e,state.source)):state.node?graph.pool.filter(e=>incident(e,state.node)):fullGraph.links;
    const part=make(tail,'div','ix-pages');
    const h=make(part,'div','ix-flex');
    make(h,'span','ix-label',state.source?'同源关系':'关系明细');grow(h);
    if(state.node){
      action(h,'use:a',null,'设为起点','起点','quiet');action(h,'use:b',null,'设为终点','终点','quiet');
      if(![state.a,state.b].includes(state.node))action(h,'omit:'+state.node,'omit','排除'+name(state.node),'排除','quiet')
    }
    action(h,'ledger-close','close','收起关系明细');
    if(state.node){
      const n=N.get(state.node);
      make(part,'div','ix-paragraph',[n.full,n.id,n.alias].filter(Boolean).join(' · '));
      if(n.summary&&state.date===meta.as_of)make(part,'div','ix-mini',n.summary);
    }
    if(!records.length){make(part,'span','ix-mini','无匹配记录');return}
    const per=6;state.page=clamp(state.page,0,Math.ceil(records.length/per)-1);
    for(const e of records.slice(state.page*per,(state.page+1)*per)){
      const row=ink(action(part,'edge:'+e.id,null,e.id+' · '+caption(e),'','record',{'aria-pressed':state.edge===e.id}),e.kind);
      row.removeAttribute('data-tooltip');
      make(row,'span','ix-tag',e.id);make(row,'span','ix-label',name(e.from));row.insertAdjacentHTML('beforeend',xicon('right',15));
      make(row,'span','ix-label',name(e.to));make(row,'span','ix-attribute',labelOf(e));grow(row);
      if(!small)make(row,'span','ix-mini',periodText(e));
      row.insertAdjacentHTML('beforeend',xicon('next',14))
    }
    if(records.length>per)paging(part,state.page,Math.ceil(records.length/per),'ledger')
  }
  function evidence(){
    if(!state.edge)return;
    const e=E.get(state.edge),part=make(tail,'div','ix-pages ix-evidence');
    const header=make(part,'div','ix-flex ix-wrap');
    ink(make(header,'span','ix-tag',e.id),e.kind);
    make(header,'span','ix-label',caption(e));
    make(header,'span','ix-mini',dayLabel()+' '+periodText(e));
    grow(header);action(header,'details','close','收起依据');
    const facts=[e.stage,e.amount!=null&&e.amount+' '+e.unit+' '+e.currency,
      e.percent!=null&&!e.label.includes(e.percent+'%')&&e.percent+'%',
      e.date&&'记录日期 '+e.date,e.validFrom&&e.validFrom!==e.date&&'有效期 '+e.validFrom+(e.validTo?' 至 '+e.validTo:' 起'),
      e.event&&'事件 '+e.event].filter(Boolean);
    if(facts.length)make(part,'div','ix-mini',facts.join(' · '));
    if(e.detail&&e.detail!==e.label)make(part,'div','ix-paragraph',e.detail);
    const ids=unique(e.evidence.map(v=>v.source)),chosen=state.source&&ids.includes(state.source)?state.source:ids[0];
    if(!chosen){make(part,'span','ix-mini','该日期前暂无公开依据');return}
    const nav=make(part,'div','ix-docs ix-flex');
    ids.forEach(id=>action(nav,'source:'+id,'doc',S.get(id).title,id,'ref',{'aria-pressed':chosen===id}));
    grow(nav);
    const doc=S.get(chosen);
    const row=make(part,'div','ix-source-title');
    make(row,'span','ix-label',doc.title);
    make(row,'span','ix-mini',[doc.kind,doc.publisher,doc.issued?'发布 '+doc.issued:'发布日未载明','访问 '+doc.observed,doc.status].filter(Boolean).join(' · '));
    const provenance={fact:'事实',analysis:'分析',company_statement:'公司自述',user_report:'用户转述'};
    for(const ref of e.evidence.filter(v=>v.source===chosen)){
      const sample=make(part,'div','ix-excerpt');
      const loc=typeof ref.locator==='object'&&ref.locator?JSON.stringify(ref.locator):ref.locator;
      make(sample,'div','ix-mini',[ref.context&&'旁证',loc,ref.claim,provenance[ref.kind],ref.stage,
        ref.asOf&&'统计 '+ref.asOf,ref.effective&&'生效 '+ref.effective,
        ref.issued&&ref.issued!==doc.issued&&'发布 '+ref.issued,
        ref.observed!==doc.observed&&'访问 '+ref.observed,ref.snapshot].filter(Boolean).join(' · '));
      if(ref.excerpt&&ref.excerpt!==e.detail)make(sample,'div','ix-paragraph',ref.excerpt);
      if(ref.statement&&ref.statement!==e.detail&&ref.statement!==ref.excerpt)make(sample,'div','ix-paragraph',ref.statement);
      for(const text of [ref.reasoning,ref.uncertainty])if(text)make(sample,'div','ix-paragraph',text);
      if(ref.scope)make(sample,'div','ix-mini',Object.entries(ref.scope).map(([key,v])=>key+' '+(typeof v==='object'?JSON.stringify(v):v)).join(' · '));
      if(data.embedded&&ref.claim&&!ref.claim.includes(','))btn(sample,'主张依据',{'data-claims':ref.claim,'aria-label':'查阅主张 '+ref.claim},'ix-quiet')
    }
    const r=make(part,'div','ix-flex ix-wrap');
    if(data.embedded)btn(r,'来源档案',{'data-source':chosen,'aria-label':'查看来源档案 '+chosen},'ix-quiet');
    if(doc.url.startsWith('https://')){
      make(r,'a','ix-origin','打开原文 ↗',{href:doc.url,target:'_blank',rel:'noopener noreferrer'});
      grow(r);action(r,'address:'+chosen,'link','查看原文地址','原文地址','quiet');
      if(state.address===chosen){
        const field=make(part,'input','ix-url','',{type:'text','aria-label':'原文地址，可复制',value:doc.url,readonly:'readonly'});
        field.addEventListener('click',()=>field.select())
      }
    }
    const more=graph.pool.filter(r=>supports(r,chosen));
    if(more.length>1){
      const otherRows=make(part,'div','ix-flex ix-same');
      make(otherRows,'span','ix-mini','同源');
      const size=small?8:14;
      const page=clamp(state.relatedPage??Math.floor(more.indexOf(e)/size),0,Math.ceil(more.length/size)-1);
      for(const r of more.slice(page*size,(page+1)*size)){
        const sid=sourceFor(r,chosen);
        action(otherRows,'related:'+JSON.stringify([sid,r.id]),null,caption(r)+' · '+sid,r.id,'ref',{'aria-pressed':r.id===e.id})
      }
      if(more.length>size){
        state.relatedPage=page;
        paging(part,state.relatedPage,Math.ceil(more.length/size),'related')
      }
    }
  }
  function panels(){
    tail.replaceChildren();
    selectionBar();
    if(state.ledger)ledger();
    if(state.open)evidence()
  }
