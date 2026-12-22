  function sectionView(){
    const bands=levels(),m=state.spread,shift=compact?8:17,
      gutter=compact?12:24,depth=compact?19:45,freeWidth=W-2*gutter-2*shift-depth,
      tag=compact?0:86,interval=(compact?26:46)+(m-1)*(compact?26:44),cy=compact?22:32;
    let top=cy;
    const positions=new Map(),blocks=[],plates=[];
    const order=graph.active.map(n=>n.id);
    const grouped=bands.map(i=>graph.active.filter(n=>n.layer===i));
    const idx=new Map();
    grouped.forEach(gr=>gr.forEach((n,j)=>idx.set(n.id,(j+.5)/gr.length)));
    for(let pass=0;pass<5;pass++)for(const gr of grouped){
      const target=n=>{
        const friends=graph.links.filter(e=>incident(e,n.id)).map(e=>idx.get(other(e,n.id))).filter(v=>v!=null);
        return (friends.reduce((a,b)=>a+b,0)+idx.get(n.id)*1.8)/(friends.length+1.8)
      };
      gr.sort((a,b)=>target(a)-target(b)||order.indexOf(a.id)-order.indexOf(b.id));
      gr.forEach((n,j)=>idx.set(n.id,(j+.5)/gr.length))
    }
    for(let bi=0;bi<bands.length;bi++){
      const i=bands[bi],group=grouped[bi],active=state.layer===i;
      const rowLimit=Math.max(2,Math.floor((freeWidth-tag-6)/(85)));
      const nrow=Math.ceil(group.length/rowLimit),ncol=Math.ceil(group.length/nrow);
      const h=(compact?53:16)+(m===0?49:55)*nrow+(active?14:0);
      const x=gutter+shift+(bands.length>1?(bi/(bands.length-1)-.5)*1.4*shift:0)-(active?shift:0),y=top,slant=compact?6:18;
      const plate={i,x,y,h,w:freeWidth,slant,depth,active};
      plates.push(plate);
      const label={x:x+depth*.5+(compact?37:45),y:compact?y+17+slant:y+h*.5+slant,w:68,h:44};
      blocks.push(label);plate.label=label;
      for(let j=0;j<nrow;j++){
        const row=group.slice(j*ncol,(j+1)*ncol),w=(freeWidth-tag-10)/row.length;
        row.forEach((n,k)=>{
          const rx=(w*(k+.5)+tag+5),t=(j+.5)/nrow,
                xx=x+rx+depth*(1-t),yy=y+(compact?47:0)+(h-(compact?47:0))*t+slant*(1-rx/freeWidth);
          const die=n.id===state.a||n.id===state.b;
          const ww=Math.min(compact&&i===2?(W<355?64:80):die?112:96,w-(compact?9:15));
          const cw=Math.max(snap(ww/2)*2,n.name.length>=4?64:48);
          positions.set(n.id,{n,x:snap(xx),y:snap(yy),w:cw,h:die?40:32,die})
        })
      }
      top+=h+interval+slant
    }
    const h=top-interval+cy;
    const {box,plane}=scene(h,'分层剖面，按主体类型分开。点层名隔离该层和跨层关系。');
    markerSet(plane);
    const toolbar=make(local,'div','ix-bar');
    action(toolbar,'layer:all','slice','显示全部层',state.layer==null?'全部层':'全部层','small',{'aria-pressed':state.layer==null});
    if(state.layer!=null){sep(toolbar);make(toolbar,'span','ix-label',layers[state.layer])}
    grow(toolbar);
    const sp=make(toolbar,'div','ix-flex');
    action(sp,'spacing:down','minus','收紧层距').disabled=m===0;
    make(sp,'span','ix-mini',['紧凑','层距','展开'][m]);
    action(sp,'spacing:up','plus','拉开层距').disabled=m===2;
    const contour=o=>[[o.x,o.y+o.slant+o.h],[o.x+o.w,o.y+o.h],[o.x+o.w+o.depth,o.y],[o.x+o.depth,o.y+o.slant]];
    for(let k=0;k<4;k++){
      const pts=plates.map(p=>contour(p)[k]);
      svg(plane,'path',{d:'M'+pts.join(' L'),stroke:'var(--i-silk)','stroke-dasharray':'3 4','stroke-width':1.1,opacity:.8,fill:'none'})
    }
    for(const p of plates){
      const {i,x,y,w,h:ph,label,active,depth:dep}=p,pts=contour(p);
      const light=state.layer==null||active;
      const g=svg(plane,'g',{'data-zone':i,opacity:light?1:.26});
      const edge=active?'var(--i-cap)':'var(--i-silk)';
      const face=active?'color-mix(in srgb,var(--i-cap) 13%,var(--i-card))':'color-mix(in srgb,var(--i-haze) 64%,var(--i-card))';
      const rear=pts.map(([a,b])=>[a,b+5]);
      svg(g,'path',{d:'M'+rear.join('L')+'Z',fill:'var(--i-edge)',stroke:edge});
      svg(g,'path',{d:'M'+pts.join('L')+'Z',fill:face,stroke:edge,'stroke-width':active?1.7:1});
      for(const [a,b] of pts)svg(g,'circle',{cx:a,cy:b,r:2.8,stroke:edge,fill:'var(--i-pane)'});
      const btn=action(box,'layer:'+i,i,(active?'恢复所有层':'隔离'+layers[i]+'层'),shortText(layers[i],4),'plane-btn'+(active?' ix-prime':''),{'aria-pressed':active});
      move(btn,label.x,label.y,Math.max(66,label.w),compact?33:44);
    }
    const cache=JSON.stringify(['sec',W,csv(graph.active),csv(graph.links),state.a,state.b,m,state.layer]);
    if(!routeCache.has(cache)){
      const records=graph.links.slice().sort((a,b)=>Number(graph.pathIDs.has(b.id))-Number(graph.pathIDs.has(a.id)));
      if(routeCache.size>18)routeCache.clear();
      routeCache.set(cache,wiring(W,h,positions,blocks,records))
    }
    const routes=routeCache.get(cache).slice().sort(({e:a},{e:b})=>Number(sel.hot.has(a.id))-Number(sel.hot.has(b.id)));
    for(const {e,line,fallback} of routes){
      const hot=sel.hot.has(e.id);
      wire(plane,e,bend(line,14),line[0],hot,hot?1:sel.highlight?.095:.36,fallback)
    }
    labelWires(plane,routes,[...positions.values(),...blocks],h,'slice');
    for(const b of positions.values())chip(box,b,b.w<82);
  }
