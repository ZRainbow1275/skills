  const routeCache=new Map();
  function boardPositions(active){
    const grp=layers.map((_,i)=>active.filter(n=>n.layer===i));
    const positions=new Map(),blocks=[],zones=[];
    const pad=compact?10:18;
    const start=(i)=>grp[i].length;
    const die=n=>n.id===state.a||n.id===state.b;
    function place(n,x,y,tw=88,th=32,d=false){
      const w=snap(tw/2)*2,h=snap(th/2)*2;
      positions.set(n.id,{n,x:snap(x),y:snap(y),w,h,die:die(n)||d})
    }
    function region(i,x,y,w,h){
      if(!start(i)&&!folded.has(i))return;
      x=snap(x);y=snap(y);w=snap(w);h=snap(h);
      const tag={x:x+40,y:y+16,w:72,h:24};
      blocks.push(tag);zones.push({i,x,y,w,h,tag});
      if(folded.has(i))blocks.push({x:x+w-27,y:y+18,w:48,h:31})
    }
    function rows(i,x,y,w,h,nc,wide=96,high=32){
      const nn=grp[i],count=Math.ceil(nn.length/nc);
      if(!nn.length)return;
      for(let j=0;j<count;j++){
        const pack=nn.slice(j*nc,(j+1)*nc),slot=w/pack.length;
        pack.forEach((n,k)=>place(n,x+slot*(k+.5),y+(j+.5)*h/count,Math.min(wide,slot-(compact?12:16)),high))
      }
    }
    let h;
    if(folded.size){
      const inside=W-28;
      let y=17;
      function group(i,x,t,w){
        if(!start(i)&&!folded.has(i))return 0;
        const isCore=i===2,nc=isCore?(w<220?1:2):Math.max(1,Math.floor((w-6)/87));
        const rowsN=Math.ceil(start(i)/nc),height=rowsN?rowsN*(isCore?76:53)+40:45;
        region(i,x,t,w,height);
        let items=grp[i].slice();
        if(isCore)items.sort((a,b)=>Number(die(b))-Number(die(a)));
        for(let r=0;r<rowsN;r++){
          const row=items.slice(r*nc,(r+1)*nc),slot=(w-8)/row.length;
          row.forEach((n,j)=>place(n,x+4+slot*(j+.5),t+34+(r+.5)*(isCore?76:53),Math.min(isCore?128:104,slot-15),isCore?56:32))
        }
        return height
      }
      if(layers.length>=2&&W>=300&&start(0)<=1&&start(1)<=1&&start(0)+start(1)>0){
        const left=group(0,14,y,(inside-14)*.5),right=group(1,W*.5+7,y,(inside-14)*.5);
        y+=Math.max(left,right)+42
      }else for(const i of [...layers.keys()].slice(0,2)){const hh=group(i,14,y,inside);if(hh)y+=hh+34}
      for(const i of [...layers.keys()].slice(2)){const hh=group(i,14,y,inside);if(hh)y+=hh+(i===2?44:29)}
      h=y-12;
    }else if(compact||layers.length!==5||Math.max(start(0),start(4))>7||!start(0)||!start(4)||!start(1)||!start(3)||!start(2)){
      let t=20;
      const order=layers.keys(),inside=Math.min(W-36,750),x=(W-inside)/2;
      for(const i of order){
        if(!start(i))continue;
        const core=i===2,cols=core?Math.max(2,Math.floor((inside-10)/120)):Math.max(2,Math.floor((inside-8)/85));
        const rowHeight=core?64:48,gh=Math.ceil(start(i)/cols)*rowHeight+32;
        region(i,x,t,inside,gh);
        rows(i,x+5,t+25,inside-10,gh-26,cols,core?(W<302?64:W<355?72:100):106,core?40:32);
        t+=gh+(compact?44:55)
      }
      h=t-(compact?44:55)+20;
    }else{
      const wide=W>=850,side=snap(Math.min(156,W*.16)),gap=snap(Math.max(28,W*.05));
      const l=pad+side+gap,r=W-l,cw=r-l,rowsD=Math.ceil(start(3)/Math.max(3,Math.floor((cw-6)/88))),rowsA=Math.ceil(start(1)/Math.max(3,Math.floor((cw-6)/95)));
      const center=grp[2],core=center.filter(die),others=center.filter(n=>!die(n));
      if(!core.length)core.push(...others.splice(0,2));
      const rowsC=Math.ceil(others.length/Math.min(4,Math.floor(cw/100)));
      const capH=rowsA*62+40,prodH=rowsD*58+40,dieH=Math.max(1,rowsC)*56+132;
      const band=60,top=pad+capH+band;
      h=snap(top+dieH+band+prodH+pad);
      const bottom=h-pad-prodH;
      region(1,l,pad,cw,capH);
      rows(1,l+4,pad+27,cw-8,capH-28,Math.ceil(start(1)/rowsA),wide?112:96,40);
      region(3,l,bottom,cw,prodH);
      rows(3,l+5,bottom+27,cw-10,prodH-28,Math.ceil(start(3)/rowsD),wide?120:88,40);
      for(const i of [0,4]){
        const height=Math.min(h-2*pad,Math.max(168,start(i)*(wide?68:60)+54));
        const y=i===0?pad+(h-2*pad-height)*.26:h-pad-height-(h-2*pad-height)*.27;
        const x=i===0?pad:W-pad-side;
        region(i,x,y,side,height);
        rows(i,x+5,y+30,side-10,height-37,1,i===0?88:104,32)
      }
      region(2,l+8,top,cw-16,dieH);
      core.forEach((n,k)=>place(n,l+cw*(k+.5)/core.length,top+(others.length?73:dieH*.55),Math.min(148,cw*.32),64));
      if(others.length){
        const slots=Math.ceil(others.length/rowsC);
        others.forEach((n,j)=>{
          const row=Math.floor(j/slots),cnt=Math.min(slots,others.length-row*slots);
          const x=cnt===2&&cw>400?l+cw*(j%slots?.83:.17):l+cw*(j%slots+.5)/cnt;
          place(n,x,top+dieH-38-(rowsC-1-row)*56,Math.min(104,cw/cnt-20),32)
        })
      }
    }
    return {positions,blocks,zones,h}
  }
  function boardZone(plane,z){
    const {x,y,w,h,i}=z;
    const g=svg(plane,'g',{'data-zone':i});
    const d='M'+(x+9)+' '+y+'H'+(x+w-12)+'l12 12V'+(y+h-8)+'l-8 8H'+(x+10)+'l-10-10V'+(y+9)+'Z';
    svg(g,'path',{d,fill:'var(--i-surface)','fill-opacity':.62,stroke:'var(--i-line)','stroke-width':1});
    svg(g,'path',{d:'M'+(x+7)+' '+(y+27)+'h'+Math.min(w-14,63),stroke:'var(--i-edge)',fill:'none'});
    svg(g,'text',{x:x+11,y:y+19,fill:'var(--i-faint)','font-family':'ui-monospace,monospace','font-size':11,'font-weight':500}).textContent=i<26?String.fromCharCode(65+i):String(i+1);
    svg(g,'text',{x:x+27,y:y+19,fill:'var(--i-sub)','font-size':12,'font-weight':500}).textContent=shortText(layers[i],5);
    for(const [cx,cy] of [[x+w-10,y+h-11]])svg(g,'circle',{cx,cy,r:2.6,stroke:'var(--i-line)',fill:'var(--i-pane)'})
  }
  function chip(box,b,simple=false,forceDim=false){
    const {n,x,y,w,h}=b;
    const on=state.node===n.id,dim=forceDim||sel.highlight&&!sel.lit.has(n.id);
    const a=action(box,'node:'+n.id,null,(n.name+' · '+(n.full!==n.name?n.full:layers[n.layer])+(on?' · 再次选择可抽离':'')).trim(),'','target'+(on?' ix-on':'')+(dim?' ix-dim':''),{'aria-pressed':on,'data-node':n.id});
    move(a,x,y,Math.max(44,w),Math.max(44,h));
    const c=make(a,'span','ix-chip ix-t'+n.layer+(b.die?' ix-die':''));
    c.style.width=w+'px';c.style.height=h+'px';
    if(!simple&&w>=n.name.length*(b.die?16:13)+(b.die?38:30)&&w>=78)c.innerHTML=xicon(n.layer,b.die?18:15);
    make(c,'span','',n.name);
    if(b.die&&h>=48){make(c,'span','ix-pin');if(n.id===state.a||n.id===state.b)make(c,'span','ix-index',n.id===state.a?'A':'B')}
    if(w<80&&n.name.length>=4)c.style.fontSize='12px';
    if(h===32&&b.die)c.style.fontSize='13px';
    if(b.die&&w<94)c.style.fontSize='13px';
    return a
  }
  function board(){
    const {positions,blocks,zones,h}=boardPositions(graph.active);
    const {box,plane}=scene(h,'系统地图。'+levels().map(i=>layers[i]).join('、')+'。圆点为来源，箭头指向对象。');
    markerSet(plane);
    zones.forEach(z=>boardZone(plane,z));
    for(const b of positions.values())if(b.die&&b.h>=48){
      for(const s of [-1,1]){
        for(let j=-b.w/2+12;j<=b.w/2-12;j+=12)svg(plane,'path',{d:'M'+(b.x+j)+' '+(b.y+b.h/2*s)+'v'+(4*s),stroke:'var(--i-silk)','stroke-width':3.5,'stroke-linecap':'round'});
        for(let j=-b.h/2+12;j<=b.h/2-12;j+=12)svg(plane,'path',{d:'M'+(b.x+b.w/2*s)+' '+(b.y+j)+'h'+(4*s),stroke:'var(--i-silk)','stroke-width':3.5,'stroke-linecap':'round'})
      }
    }
    const key=JSON.stringify([W,state.a,state.b,csv(graph.active),csv(graph.links),[...folded.keys()]]);
    if(!routeCache.has(key)){
      const edgesFirst=graph.links.slice().sort((a,b)=>Number(graph.pathIDs.has(b.id))-Number(graph.pathIDs.has(a.id)));
      if(routeCache.size>15)routeCache.clear();
      routeCache.set(key,wiring(W,h,positions,blocks,edgesFirst))
    }
    const routes=routeCache.get(key).slice().sort(({e:a},{e:b})=>Number(sel.hot.has(a.id))-Number(sel.hot.has(b.id)));
    for(const {line,e,fallback} of routes){
      const hot=sel.hot.has(e.id);
      wire(plane,e,bend(line),line[0],hot,hot?1:sel.highlight?.11:.73,fallback)
    }
    labelWires(plane,routes,[...positions.values(),...blocks],h,'board');
    for(const b of positions.values())chip(box,b);
    for(const z of zones){
      if(!folded.has(z.i))continue;
      const f=folded.get(z.i);
      const b=action(box,'fold:'+z.i,null,(f.open?'收起':'展开')+layers[z.i]+'分区中的'+f.count+'个主体',f.open?'收起':'+'+f.count,'fold',{'aria-expanded':f.open});
      move(b,z.x+z.w-25,z.y+18,44,38)
    }
  }
