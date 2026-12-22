  const glyphs={
    board:'<rect x="2" y="2" width="16" height="16" rx="3"/><path d="M2 6h5v3m11 5h-5v-3m-5 7v-4M13 2v4"/><circle cx="7" cy="10.5" r="1.4"/><circle cx="13" cy="9.5" r="1.4"/>',
    slice:'<path d="m1.7 6 8.3-4.1L18.3 6 10 10.1ZM2 10l8 4 8-4M2 14l8 4 8-4"/>',
    trace:'<path d="M5 3.5h9.5c4.3 0 4.3 6.5 0 6.5h-9a3.25 3.25 0 0 0 0 6.5H14m-2.3-2.8 3 2.8-3 2.4"/><circle cx="3.5" cy="3.5" r="1.8"/>',
    net:'<circle cx="10" cy="10" r="2.65"/><circle cx="15" cy="3.5" r="1.8"/><circle cx="16.5" cy="15.5" r="1.8"/><circle cx="3.5" cy="5.5" r="1.8"/><circle cx="4.5" cy="16.5" r="1.8"/><path d="M5 7l2.7 1.7m4-1 2.2-2.8m.9 9.6-2.9-2.9m-6 3.4 2.5-3"/>',
    search:'<circle cx="8.3" cy="8.3" r="5.9"/><path d="m12.6 12.6 4.9 4.9"/>',
    filter:'<path d="M2 6h3m4 0h9M2 14h9m4 0h3"/><circle cx="7" cy="6" r="2"/><circle cx="13" cy="14" r="2"/>',
    date:'<rect x="2.5" y="4" width="15" height="13.7" rx="2"/><path d="M6 1.9v4m8-4v4M3 8.5h14m-11 4h2m3 0h2"/>',
    data:'<ellipse cx="10" cy="4.5" rx="7" ry="2.7"/><path d="M3 4.5v11c.2 3.6 13.8 3.6 14 0v-11M3 10c.2 3.6 13.8 3.6 14 0"/>',
    close:'<path d="M5 5l10 10M5 15 15 5"/>',
    ledger:'<rect x="3" y="2" width="14" height="16" rx="1.7"/><path d="M6.5 6h7m-7 4h7m-7 4h4"/>',
    back:'<path d="M8.5 4 2.5 10l6 6m-5.5-6h14.5"/>',
    next:'<path d="m7.5 4.5 5.5 5.5-5.5 5.5"/>',
    prev:'<path d="m12.5 4.5-5.5 5.5 5.5 5.5"/>',
    down:'<path d="m4.5 7.5 5.5 5.5 5.5-5.5"/>',
    refresh:'<path d="M2.5 3v5h5M3 7a7.3 7.3 0 1 1 0 6"/>',
    cut:'<path d="M2 7V3a1 1 0 0 1 1-1h4m6 0h4a1 1 0 0 1 1 1v4M2 13v4a1 1 0 0 0 1 1h4m6 0h4a1 1 0 0 0 1-1v-4"/><circle cx="10" cy="10" r="3"/>',
    link:'<path d="M7.5 12.5 12.5 7.5M7 6l2.5-2.5a4.9 4.9 0 0 1 7 7L14 13m-1 1-2.5 2.5a4.9 4.9 0 0 1-7-7L6 7"/>',
    omit:'<circle cx="10" cy="10" r="7.6"/><path d="M4.7 4.7 15.3 15.3"/>',
    swap:'<path d="M3 6h14l-4-4m4 12H3l4 4"/>',
    right:'<path d="M2 10h16m-5-5 5 5-5 5"/>',
    both:'<path d="M2 10h16m-5-5 5 5-5 5M7 5l-5 5 5 5"/>',
    yes:'<path d="m3.5 10.5 4.1 4.1L16.5 5"/>',
    plus:'<path d="M3 10h14M10 3v14"/>',
    minus:'<path d="M3 10h14"/>',
    expand:'<path d="m6 5 4-4 4 4M6 15l4 4 4-4M10 2v5m0 6v5M3 10h14"/>',
    open:'<path d="M10 3h7v7M17 3 8 12m-1-8H4a1 1 0 0 0-1 1v11a1 1 0 0 0 1 1h11a1 1 0 0 0 1-1v-3"/>',
    eye:'<path d="M1 10q9-13 18 0-9 13-18 0Z"/><circle cx="10" cy="10" r="2.7"/>',
    pin:'<circle cx="10" cy="10" r="6.5"/><circle cx="10" cy="10" r="1.6"/><path d="M10 1v3m9 6h-3M10 19v-3m-9-6h3"/>',
    doc:'<path d="M4 2h8l4 4v12H4ZM12 2v5h4M7 10h6m-6 4h5"/>',
    info:'<circle cx="10" cy="10" r="7.5"/><path d="M10 9v5M10 6v.1"/>',
  };
  const shapes=[
    '<path d="M1 10h18"/><circle cx="10" cy="10" r="3.8" fill="var(--i-card)"/>',
    '<path d="M1 10h4m10 0h4"/><rect x="7.5" y="7.5" width="5" height="5" fill="currentColor"/>',
    '<path d="m8 5-5 5 5 5m4-10 5 5-5 5"/>',
    '<path d="m2 9 16-6-6 15-3-6Zm7 3 9-9"/>',
    '<path d="M2 10h4l2-6 4 12 2-6h4"/>',
    '<path d="M2 8h16M2 12h16"/>'
  ];
  const labelOf=e=>e.value;
  const isCapital=e=>e.nature==='capital'||e.type==='ownership';
  const pattern=e=>e.blocked?'2 5':isPlan(e)?e.type==='proposed_payment'?'4 4':'7 4':effective(e)?'3 4':isCapital(e)?'none':e.type==='employment'?'5 3':'none';
  const compactLabel=e=>{
    if(e.type==='proposed_payment'&&compact&&!e.attribution&&!e.blocked&&types[e.kind].includes('拟'))return types[e.kind];
    if(e.type==='investment'&&e.percent!=null&&!e.attribution&&!e.blocked&&!isPlan(e))return e.percent+'%';
    return shortText(labelOf(e),compact?7:11)
  };
  const shortText=(str,limit)=>Array.from(str).length>limit?Array.from(str).slice(0,limit-1).join('')+'…':str;
  const el=key=>root.querySelector('.ix-'+key);
  const head=el('head'),local=el('local'),stage=el('stage'),status=el('status'),tail=el('tail'),tray=el('tray');
  const xicon=(key,size=16)=>'<svg class="ix-glyph" width="'+size+'" height="'+size+'" viewBox="0 0 20 20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">'+(glyphs[key]||shapes[K.indexOf(key)%shapes.length]||iconPaths[meta.icons[key]]||glyphs.doc)+'</svg>';
  function action(parent,op,ic,label,text='',cls='',attrs={}){
    const a=btn(parent,'',{'data-op':op,'aria-label':label,...(!text||label!==text?{'data-tooltip':label}:{}),...attrs},'ix-'+cls);
    if(ic!==null)a.innerHTML=xicon(ic,['board','slice','trace','net'].includes(ic)?18:16);
    if(text)make(a,'span','',text);
    return a
  }
  function sep(p){make(p,'div','ix-sep')}
  function grow(p){make(p,'div','ix-grow')}
  function tell(s){el('talk').textContent=s}
  const snap=x=>Math.round(x/4)*4;
  const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
  const csv=arr=>arr.map(x=>x.id);
  const caption=(e)=>name(e.from)+' → '+name(e.to)+' · '+labelOf(e)+(labelOf(e)!==e.label?' · '+e.label:'');
  const stamp=(date)=>date?date.split('T')[0].replaceAll('-','.'): '未载明';
  const effective=e=>e.status==='historical'||e.hi&&e.lo!==e.hi&&e.hi<state.date;
  const periodText=e=>disclosure()?stamp(dayOf(e)):stamp(e.validFrom)+(e.validTo===e.validFrom?'':e.validTo?' — '+stamp(e.validTo):' 起');
  const levels=()=>unique(graph.active.map(n=>n.layer)).sort((a,b)=>a-b);
  const getwidth=()=>Math.floor(stage.clientWidth);
  const styles=data.views,titles={board:'版图',slice:'剖面',trace:'轨迹',net:'关系网'};
  let W=0,compact=false,small=false,sel=null;
  function scene(h,alt){
    const box=make(stage,'div','ix-canvas');
    box.style.height=h+'px';
    const plane=svg(box,'svg',{class:'ix-scene',viewBox:'0 0 '+W+' '+h,role:'img','aria-label':alt});
    return {box,plane,w:W,h}
  }
  function move(el,x,y,w,h){
    Object.assign(el.style,{left:x-w/2+'px',top:y-h/2+'px',width:w+'px',height:h+'px'});
    return el
  }
  function markerSet(plane){
    const defs=svg(plane,'defs',{});
    K.forEach(k=>{
      const m=svg(defs,'marker',{id:'ix-arr-'+k,viewBox:'0 0 8 8',refX:7.5,refY:4,markerWidth:7.5,markerHeight:7.5,markerUnits:'userSpaceOnUse',orient:'auto-start-reverse'});
      svg(m,'path',{d:'M.6.5 8 4 .6 7.5 2 4Z',fill:color(k)});
    })
  }
  function highlight(){
    const hot=new Set(),direct=new Set(),lit=new Set();
    const chosen=state.node,focus=state.edge,src=state.source,zone=state.layer;
    if(chosen)lit.add(chosen);
    if(zone!=null&&state.view==='slice')graph.active.filter(n=>n.layer===zone).forEach(n=>lit.add(n.id));
    let highlight=!!(chosen||focus||src||state.focus||state.route||zone!=null&&state.view==='slice');
    for(const e of graph.links){
      const related=chosen&&incident(e,chosen);
      const is=src?supports(e,src):focus?e.id===focus:chosen?related:zone!=null&&state.view==='slice'?N.get(e.from).layer===zone||N.get(e.to).layer===zone:state.focus?true:state.route?path()?.edges.includes(e):graph.pathIDs.has(e.id);
      if(is){hot.add(e.id);lit.add(e.from);lit.add(e.to)}
      if(e.id===focus||related||src&&is)direct.add(e.id)
    }
    return {hot,direct,lit,highlight}
  }
  function chrome(){
    head.replaceChildren();status.replaceChildren();local.replaceChildren();
    const nav=make(head,'div','ix-nav','',{role:'group','aria-label':'切换视图'});
    styles.forEach(k=>action(nav,'view:'+k,k,titles[k],titles[k],'tab',{'aria-pressed':state.view===k}));
    grow(head);
    action(head,'search','search','搜索主体、关系或来源','搜索','search');
    action(head,'filter','filter','筛选范围与关系', '', 'filter',{'aria-expanded':false});
    const legend=make(status,'div','ix-legend','',{role:'group','aria-label':'关系类型'});
    K.forEach(k=>ink(action(legend,'kind:'+k,k,types[k],types[k],'type',{'aria-pressed':state.kinds.includes(k)}),k));
    grow(status);
    action(status,'date','date',dateTitle(),(disclosure()?dayLabel()+'至 ':'有效日 ')+stamp(state.date),'date');
    sep(status);
    if(meta.is_example)make(status,'span','ix-mini','虚构样本');
    action(status,'ledger','ledger','核对关系与来源');
    action(status,'reset','refresh','重置工作台');
  }
