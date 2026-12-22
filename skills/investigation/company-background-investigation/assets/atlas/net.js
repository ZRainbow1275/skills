  function organic(){
    const count=graph.active.length,linkset=graph.links;
    const h=Math.round(Math.max(count<12?405:505,count*(compact?W<370?38:31:17)+65));
    const {box,plane}=scene(h,'关联网络。节点越大，当前直接关系越多。点主体可突出其周边。');
    markerSet(plane);
    const map=new Map();
    const degree=new Map(graph.active.map(n=>[n.id,linkset.filter(e=>incident(e,n.id)).length]));
    const left=state.a,right=state.b;
    const phi=Math.PI*(3-Math.sqrt(5));
    const pts=graph.active.map((n,j)=>{
      const A=n.id===left,B=n.id===right,k=degree.get(n.id)||0;
      const rad=A||B?20:clamp(8+Math.sqrt(k)*2.8,10,19);
      const spin=(n.order+2)*phi;
      const home=A&&!right?[.5,.5]:A?compact?[.5,.31]:[.305,.5]:B?compact?[.5,.69]:[.695,.5]:[.5+.39*Math.cos(spin),.5+.39*Math.sin(spin)];
      const w=clamp(n.name.length*13+14,54,80);
      const item={n,z:j,x:W*home[0],y:h*home[1],x0:W*home[0],y0:h*home[1],w,h:61,r:rad,anchor:A||B};
      map.set(n.id,item);return item
    });
    const links=linkset.map(e=>[map.get(e.from),map.get(e.to),e]);
    const unit=Math.min(count<10?166:120,Math.max(75,Math.sqrt(W*h/count)*.85));
    const boxIt=p=>{p.x=clamp(p.x,p.w*.5+9,W-p.w*.5-9);p.y=clamp(p.y,32,h-46)};
    function rearrange(loops,live){
      for(let c=0;c<loops;c++){
        const cooling=1-c/loops,T=live?0:Math.pow(cooling,.8);
        for(const [a,b,e] of links){
          const dx=b.x-a.x,dy=b.y-a.y,r=Math.sqrt(dx*dx+dy*dy)||1,q=.056*T*(r-unit)/r;
          a.x+=dx*q;a.y+=dy*q;b.x-=dx*q;b.y-=dy*q
        }
        for(const [i,a] of pts.entries()){
          if(a.anchor){a.x+=(a.x0-a.x)*.4*T;a.y+=(a.y0-a.y)*.4*T}
          else {a.x+=(W*.5-a.x)*.008*T;a.y+=(h*.5-a.y)*.008*T}
          for(let j=i+1;j<pts.length;j++){
            const b=pts[j];
            let dx=b.x-a.x,dy=b.y-a.y;if(!dx&&!dy){dx=1;dy=-1}
            const r=Math.sqrt(dx*dx+dy*dy)||1;
            const q=clamp(unit*unit*3*T/(r*r*r),0,.15);
            let fx=dx*q,fy=dy*q;
            const xover=(a.w+b.w)*.5+8-Math.abs(dx),yover=68-Math.abs(dy);
            if(xover>0&&yover>0){
              if(xover<yover)fx+=Math.sign(dx||1)*xover*.58;else fy+=Math.sign(dy||1)*yover*.58
            }
            a.x-=fx;a.y-=fy;b.x+=fx;b.y+=fy
          }
          boxIt(a)
        }
      }
    }
    rearrange(275,false);
    if(pts.some((a,i)=>pts.slice(i+1).some(b=>collide(a,b,2)))){
      const cols=Math.max(1,Math.floor((W-16)/86)),stride=(W-16)/cols;
      const crowd=pts.slice().sort((a,b)=>a.y-b.y),nr=Math.ceil(crowd.length/cols);
      for(let i=0;i<nr;i++){
        const row=crowd.slice(i*cols,(i+1)*cols).sort((a,b)=>a.x-b.x);
        row.forEach((p,j)=>{
          p.x=(W-stride*row.length)/2+stride*(j+.5)+Math.cos(j*phi+i)*3;
          p.y=(i+.5)*h/nr+Math.cos(i*phi+j)*6;boxIt(p)
        })
      }
    }
    const pairs=new Map();
    for(const [a,b,e] of links){if(!pairs.has(e.pair))pairs.set(e.pair,[]);pairs.get(e.pair).push(e.id)}
    const labels=[];
    for(const [a,b,e] of links.sort((a,b)=>Number(sel.hot.has(a[2].id))-Number(sel.hot.has(b[2].id)))){
      const ids=pairs.get(e.pair),d=ids.indexOf(e.id)-(ids.length-1)*.5;
      const distance=Math.hypot(b.x-a.x,b.y-a.y)||1;
      const dx=(b.x-a.x)/distance,dy=(b.y-a.y)/distance;
      const k=d*(a.n.id<b.n.id?1:-1),curve=clamp(k*38,-108,108);
      const cx=(a.x+b.x)*.5-dy*curve,cy=(a.y+b.y)*.5+dx*curve;
      function towards(n){
        const x=cx-n.x,y=cy-n.y,l=Math.hypot(x,y)||1;
        return [n.x+x*(n.r+2)/l,n.y+y*(n.r+2)/l]
      }
      const p=towards(a),q=towards(b),hot=sel.hot.has(e.id);
      const g=wire(plane,e,'M'+p+'Q'+[cx,cy]+' '+q,p,hot,hot?1:sel.highlight?.1:.4);
      if(hot||isPlan(e)||isCapital(e)){
        const text=compactLabel(e);
        if(isCapital(e)||isPlan(e)||state.edge===e.id){
          const w=Math.max(32,Array.from(text).reduce((s,c)=>s+(c.charCodeAt(0)>127?12:8),0)+6);
          for(const t of [.5,.35,.65,.25,.75]){
            const pos={x:(1-t)**2*p[0]+2*t*(1-t)*cx+t*t*q[0],y:(1-t)**2*p[1]+2*t*(1-t)*cy+t*t*q[1],w,h:18};
            if([...pts.map(o=>({...o,y:o.y+6})),...labels].some(o=>collide(o,pos,2)))continue;
            if(pos.x<pos.w*.5||pos.x>W-pos.w*.5)continue;
            labels.push({...pos,text,e});break
          }
        }
      }
    }
    for(const b of labels){
      const g=svg(plane,'g',{'data-op':'edge:'+b.e.id,'pointer-events':'all',class:'cursor-interaction'});
      svg(g,'rect',{x:b.x-b.w*.5,y:b.y-9,width:b.w,height:18,rx:3,fill:'var(--i-pane)'});
      svg(g,'text',{x:b.x,y:b.y,fill:color(b.e.kind),'font-size':12,'font-weight':600,'text-anchor':'middle','dominant-baseline':'central'}).textContent=b.text
    }
    for(const p of pts){
      const on=state.node===p.n.id,dim=sel.highlight&&!sel.lit.has(p.n.id);
      const b=action(box,'node:'+p.n.id,null,p.n.name+' · '+layers[p.n.layer]+' · '+degree.get(p.n.id)+' 条关联','','target ix-orbit'+(dim?' ix-dim':'')+(on?' ix-on':'')+(p.anchor?' ix-hub':''),{'aria-pressed':on,'data-node':p.n.id});
      move(b,p.x,p.y,p.w,50);
      const spot=make(b,'span','ix-atom');
      spot.style.width=spot.style.height=p.r*2+'px';
      spot.innerHTML=xicon(p.n.layer,p.anchor?19:14);
      const cap=make(b,'span','ix-atom-name',p.n.name);cap.style.top=(25+p.r+3)+'px'
    }
  }
