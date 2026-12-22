  function pathTitle(p){
    if(p.edges.length===1)return labelOf(p.edges[0]);
    if(p.edges.length===2){
      const [e,f]=p.edges,middle=p.ids[1];
      if(Object.hasOwn(meta.path_titles,middle))return meta.path_titles[middle];
      if(e.type==='ownership'&&f.type==='ownership'&&e.from===f.from)return '共同股东';
      if(e.type==='employment'&&f.type==='employment'&&e.from===f.from)return '跨企任职';
      if(N.get(middle).type==='product'&&e.to===f.to)return '共同产品';
      if(e.type==='ownership'&&f.type==='ownership'&&e.to===f.to)return '共同投资';
      if([e,f].some(x=>x.type==='proposed_acquisition'&&x.from===middle))return '拟收购方';
    }
    return p.ids.slice(1,-1).map(name).join(' · ')
  }
  function routeTabs(){
    const list=graph.paths;
    if(!list.length)return;
    const bar=make(local,'div','ix-bar ix-routes');
    const count=small?1:compact?2:3;
    const first=Math.floor(state.rank/count)*count;
    if(list.length>count)action(bar,'pathprev','prev','上一条路径','','icon-dot').disabled=state.rank===0;
    list.slice(first,first+count).forEach((p,i)=>{
      const str=pathTitle(p);
      const dup=list.filter(q=>pathTitle(q)===str).length>1;
      const text=(str.length>9?str.slice(0,8)+'…':str)+(dup?' · '+p.edges.map(e=>e.id).join('/'):'');
      action(bar,'route:'+(first+i),null,str+' '+p.edges.map(e=>e.id).join('、'),text,'route',{'aria-pressed':state.rank===first+i})
    });
    if(list.length>count){make(bar,'span','ix-mini',(state.rank+1)+' / '+list.length+(list.more?'+':''));action(bar,'pathnext','next','下一条路径','','icon-dot').disabled=state.rank===list.length-1&&!list.more}
    grow(bar);
    action(bar,'extract-path','cut','抽离所选路径',small?'':'抽离','op');
  }
  function endpoints(){
    const bar=make(local,'div','ix-bar ix-pair');
    const a=action(bar,'pick:a',null,'更换起点',name(state.a),'op');a.insertAdjacentHTML('beforeend',xicon('down',13));
    action(bar,'swap','swap','交换两端','','icon-dot').disabled=!state.b;
    const b=action(bar,'pick:b',null,'更换终点',state.b?name(state.b):'终点','op');b.insertAdjacentHTML('beforeend',xicon('down',13));
    grow(bar);
    action(bar,'direction',state.dir==='both'?'both':'right',state.dir==='both'?'当前双向查找，切换到顺向':'当前顺向查找，切换到双向',state.dir==='both'?'双向':'顺向','dir')
  }
  function edgeButton(box,e,x,y,w=90){
    const a=ink(action(box,'edge:'+e.id,null,e.id+' · '+caption(e),labelOf(e),'edge-button',{'aria-pressed':state.edge===e.id}),e.kind);
    const s=make(a,'span','ix-line-hit');
    s.innerHTML=xicon(e.kind,14);
    a.prepend(s);
    if(labelOf(e).length>=5||w<75)s.remove();
    move(a,x,y,w,40);
    return a
  }
  function routeStrip(p){
    const ids=p.ids,es=p.edges,vert=W<(ids.length*89+es.length*96+54);
    const boxH=vert?60+es.length*103+50:153;
    const {box,plane}=scene(boxH,'事实方向。'+es.map(caption).join('。'));
    markerSet(plane);
    const pp=ids.map((id,j)=>{
      const x=vert?W*.38:76+(W-152)*j/es.length,y=vert?52+j*103:80;
      const entry={n:N.get(id),x,y,w:vert?112:102,h:44,die:j===0||j===ids.length-1};
      chip(box,entry,false);
      return entry
    });
    es.forEach((e,j)=>{
      const a=pp[j],b=pp[j+1],forward=e.from===a.n.id;
      const after=vert?[a.x,a.y+a.h/2]:[a.x+a.w/2,a.y];
      const before=vert?[b.x,b.y-b.h/2]:[b.x-b.w/2,b.y];
      const line=forward?[after,before]:[before,after];
      wire(plane,e,bend(line),line[0],true,1);
      const ex=vert?Math.min(W-61,a.x+68):(a.x+b.x)/2,ey=vert?(a.y+b.y)/2:a.y-22;
      const a1=edgeButton(box,e,ex,ey,vert?113:Math.min(120,b.x-a.x-90));
      a1.setAttribute('data-step',j);
      a1.setAttribute('data-edge',e.id)
    });
  }
  function missingRoute(){
    const a=state.a,b=state.b;
    const from=graph.pool.filter(e=>incident(e,a)),to=graph.pool.filter(e=>incident(e,b));
    let mismatch=null;
    if(!disclosure()&&state.period!=='current'){
      for(const x of from)for(const y of to){
        if(other(x,a)!==other(y,b))continue;
        if(state.dir==='forward'&&(x.from!==a||y.to!==b))continue;
        if((x.hi&&x.hi<y.lo)||(y.hi&&y.hi<x.lo)){mismatch=[x,y];break}
      }
    }
    const turned=state.dir==='forward'&&shortest(graph.pool,{...state,dir:'both'}).length;
    const msg=make(stage,'div','ix-empty');
    msg.innerHTML=xicon('trace',24);
    make(msg,'span','ix-label',mismatch?'有效期未重合':turned?'没有顺向路径':disclosure()?'当前筛选下没有可用路径':'没有同期路径');
    if(mismatch){make(msg,'span','ix-mini','共同对象 · '+name(other(mismatch[0],a)));ribbon(mismatch,true)}
    else if(turned)action(msg,'direction','both','改为双向查找','双向查找','op');
    else action(msg,'filter','filter','调整筛选','调整筛选','op')
  }
  function ribbon(es,miss=false){
    if(!es.length)return;
    const rack=make(stage,'div','ix-ribbon');
    const note=make(rack,'div','ix-flex ix-ribbon-head');
    note.innerHTML=xicon('date',15);
    make(note,'span','ix-label',dayLabel()+(disclosure()?'日':''));
    grow(note);
    if(!disclosure()&&!miss&&path()&&es.length>1){
      const p=path();
      make(note,'span','ix-mini','重合 '+stamp(p.from)+' — '+stamp(p.to))
    }else if(disclosure())make(note,'span','ix-mini','截至 '+stamp(state.date));
    rack.classList.toggle('ix-has-dates',!disclosure()&&es.some(e=>e.validTo));
    const first=es.map(e=>disclosure()?e.known:e.lo).sort()[0],last=state.date;
    const f=d=>100*clamp((Date.parse(d)-Date.parse(first))/Math.max(1,Date.parse(last)-Date.parse(first)),0,1);
    for(const e of es){
      const time=periodText(e);
      const row=ink(action(rack,'edge:'+e.id,null,caption(e)+' · '+dayLabel()+' '+time,'','time-row',{'aria-pressed':state.edge===e.id}),e.kind);
      row.removeAttribute('data-tooltip');
      const title=make(row,'span','ix-time-caption');
      title.innerHTML=xicon(e.kind,15);row.setAttribute('data-edge',e.id);
      make(title,'span','ix-edge-summary',miss?name(e.from)+' → '+name(e.to):labelOf(e));
      const lane=make(row,'span','ix-track');
      const laneBar=make(lane,'span','ix-track-line'+(isPlan(e)?' ix-future':''));
      const x1=f(disclosure()?e.known:e.lo),x2=disclosure()?x1:f(e.hi||last);
      laneBar.style.left=x1+'%';laneBar.style.width=(x2-x1)+'%';
      if(effective(e))laneBar.classList.add('ix-old');
      make(row,'span','ix-start',time);
      row.insertAdjacentHTML('beforeend',xicon('next',14));
    }
    const conditions=unique(es.filter(isPlan).flatMap(e=>e.evidence.filter(v=>v.context).map(v=>v.excerpt)).filter(Boolean));
    for(const text of conditions)make(rack,'div','ix-mini ix-conditional',text);
    const docs=make(rack,'div','ix-flex ix-docs');
    const links=unique(es.flatMap(e=>e.evidence.map(v=>v.source)));
    make(docs,'span','ix-mini',miss?'记录依据':'路径依据');
    links.forEach(id=>action(docs,'source:'+id,'doc',S.get(id).title,id,'ref',{'aria-pressed':state.source===id}));
  }
  function trace(){
    endpoints();
    if(!state.b){
      const list=graph.pool.filter(e=>incident(e,state.a)&&(state.dir!=='forward'||e.from===state.a));
      if(list.length){flow(state.a,list);return}
      const empty=make(stage,'div','ix-empty');make(empty,'span','ix-label','当前范围无直接关系');return
    }
    if(!path()){missingRoute();return}
    if(!state.cut)routeTabs();
    routeStrip(path());ribbon(path().edges)
  }
  function flow(id,links){
    const size=compact?9:16;
    if(links.length>size){
      if(state.edge&&links.some(e=>e.id===state.edge))state.branches=Math.floor(links.findIndex(e=>e.id===state.edge)/size);
      const total=Math.ceil(links.length/size);
      state.branches=clamp(state.branches,0,total-1);
      paging(local,state.branches,total,'branches');
      links=links.slice(state.branches*size,(state.branches+1)*size)
    }
    const inbound=links.filter(e=>e.to===id),outbound=links.filter(e=>e.from===id);
    const vertical=W<720,step=vertical?57:58,lc=inbound.length,rc=outbound.length;
    const height=vertical?(lc+rc)*step+120:Math.max(Math.max(lc,rc)*step+60,284);
    const {box,plane}=scene(height,name(id)+'的直接关系。'+links.map(caption).join('。'));
    markerSet(plane);
    const x=vertical?W*.5:!lc?W*.22:!rc?W*.78:W*.5,y=vertical?51:height*.5;
    const pivot={n:N.get(id),x,y,w:vertical?130:138,h:58,die:true};
    chip(box,pivot);
    if(!links.length){make(box,'span','ix-mini','无直接关系');return}
    for(const [side,items] of [[-1,inbound],[1,outbound]]){
      if(!items.length)continue;
      for(const [i,e] of items.entries()){
        const n=N.get(other(e,id)),tx=vertical?W-73:side<0?83:W-83;
        const ty=vertical?127+((side===1?lc:0)+i)*step:y+(i-(items.length-1)/2)*step;
        const margin=vertical?42:138/2+27,xx=vertical?30:x+side*margin;
        const pos={n,x:tx,y:ty,w:vertical?104:110,h:36,die:false};
        chip(box,pos);
        const st=vertical?[[x-65,y],[xx,y],[xx,ty],[tx-pos.w/2,ty]]:
          [[x+side*pivot.w/2,y],[xx,y],[xx,ty],[tx-side*pos.w/2,ty]];
        if(side<0)st.reverse();
        const on=!state.edge||state.edge===e.id||state.source&&supports(e,state.source);
        wire(plane,e,bend(st),st[0],true,on?1:.27);
        const mx=((vertical?xx:xx)+(tx-(vertical?1:side)*pos.w/2))*.5;
        const room=Math.abs(xx-(tx-(vertical?1:side)*pos.w/2))-22;
        const w=Math.min(90,Math.max(room-20,46));
        if(side<0){
          const head=tx+pos.w/2+19;
          const xh=vertical?tx-pos.w/2-19:head;
          svg(plane,'path',{d:'M'+xh+' '+ty+'h'+(vertical?-9:9),'marker-end':'url(#ix-arr-'+e.kind+')',stroke:color(e.kind),'stroke-width':1.5,opacity:on?1:.27})
        }
        const eb=edgeButton(box,e,mx,ty,w);
        if(!on)eb.style.opacity=.56;
        eb.classList.add('ix-branch-label')
      }
    }
  }
