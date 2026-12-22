  function wiring(w,h,positions,blocks,records){
    const nx=Math.floor(w/4),ny=Math.floor(h/4),L=nx*ny,free=new Uint8Array(L),used=new Uint8Array(L),pinned=new Uint8Array(L),at=(x,y)=>Math.round(y/4)*nx+Math.round(x/4);
    for(const b of [...positions.values(),...blocks]){
      for(let y=Math.floor((b.y-b.h/2-3)/4);y<=Math.ceil((b.y+b.h/2+3)/4);y++){
        for(let x=Math.floor((b.x-b.w/2-3)/4);x<=Math.ceil((b.x+b.w/2+3)/4);x++)if(x>=0&&x<nx)free[y*nx+x]=1
      }
    }
    for(let i=0;i<L;i++)if(i%nx<2||i%nx>=nx-1||i<nx*2||i>=L-nx)free[i]=1;
    const dirs=[1,nx,-1,-nx],ux=[1,0,-1,0],uy=[0,1,0,-1];
    function ports(a,b){
      const out=[];
      for(let i=0;i<4;i++){
        const horiz=i%2===0,span=(horiz?a.h:a.w)/2,gap=span>=24?12:8;
        for(let v=0;v<=Math.floor((span-5)/gap);v++)for(const sign of (v?[1,-1]:[1])){
          const offset=v*sign*gap,x=a.x+ux[i]*a.w/2+(horiz?0:offset),y=a.y+uy[i]*a.h/2+(horiz?offset:0);
          const pos=at(x,y),j=pos+dirs[i]*3;
          if(x<0||x>=w||y<0||y>=h||free[j]||j<=0||j>=L||free[pos+dirs[i]*2]||Math.abs(x-(j%nx)*4)>14)continue;
          const dirPenalty=(b.x-a.x)*ux[i]+(b.y-a.y)*uy[i];
          out.push({i,x,y,pos,j,c:(pinned[pos]?380:0)+(dirPenalty<=0?dirPenalty<0?90:35:0)+Math.abs(offset)*.9+used[j]*10})
        }
      }
      return out
    }
    const best=new Int32Array(2*L),prev=new Int32Array(2*L),goal=new Int32Array(L),closed=new Uint8Array(2*L),heap=new Int32Array(4*L),scores=new Int32Array(4*L);
    let len=0;
    function push(id,score){
      let k=++len;
      while(k>1&&scores[k>>1]>score){heap[k]=heap[k>>1];scores[k]=scores[k>>1];k>>=1}
      heap[k]=id;scores[k]=score
    }
    function pop(){
      const id=heap[1],s=scores[len],v=heap[len--];let k=1;
      while(k*2<=len){
        let c=k*2;if(c<len&&scores[c+1]<scores[c])c++;
        if(scores[c]>=s)break;
        heap[k]=heap[c];scores[k]=scores[c];k=c
      }
      heap[k]=v;scores[k]=s;return id
    }
    function route(a,b){
      const p1=ports(a,b),p2=ports(b,a);
      best.fill(1e8);goal.fill(-1);closed.fill(0);len=0;
      const tx=b.x/4,ty=b.y/4;
      const heuristic=j=>(Math.abs(j%nx-tx)+Math.abs(Math.floor(j/nx)-ty))*10;
      for(let i=0;i<p1.length;i++){
        const p=p1[i],key=p.j+L*(p.i%2);
        best[key]=p.c|0;prev[key]=-(i+1);push(key,best[key]+heuristic(p.j))
      }
      p2.forEach((p,i)=>goal[p.j]=i);
      let end=-1,min=Infinity;
      while(len){
        if(scores[1]>min+(b.w+b.h)*1.25)break;
        const key=pop(),dir=key>=L?1:0,j=key-dir*L;
        if(closed[key])continue;
        closed[key]=1;
        const cost=best[key];
        if(goal[j]!==-1){
          const p=p2[goal[j]],total=cost+p.c+(dir===p.i%2?0:27);
          if(total<min){end=key;min=total}
        }
        for(let i=0;i<4;i++){
          const nd=i%2,k=j+dirs[i],nkey=k+nd*L;
          if(free[k]||closed[nkey])continue;
          const o=used[k],share=o&(nd+1),side=nd?1:nx;
          const nc=cost+10+(dir!==nd?35:0)+(share?70:o?36:0)+((used[k+side]|used[k-side])&(nd+1)?5:0);
          if(nc>=best[nkey])continue;
          best[nkey]=nc;prev[nkey]=key;push(nkey,nc+heuristic(k))
        }
      }
      if(end<0)return null;
      const bPort=p2[goal[end%L]],raw=[];
      while(end>=0){const j=end%L;raw.push([j%nx*4,Math.floor(j/nx)*4]);used[j]|=end>=L?2:1;end=prev[end]}
      const aPort=p1[-end-1];
      for(const p of [aPort,bPort]){pinned[p.pos]++;for(let i=1;i<=3;i++)used[p.pos+dirs[p.i]*i]|=1+(p.i%2)}
      raw.reverse();raw.unshift([aPort.x,aPort.y]);raw.push([bPort.x,bPort.y]);
      return raw.filter((v,i)=>!i||i===raw.length-1||(raw[i-1][0]!==raw[i+1][0]&&raw[i-1][1]!==raw[i+1][1]))
    }
    return records.map(e=>{
      const a=positions.get(e.from),b=positions.get(e.to);
      const line=route(a,b);
      if(line)return {e,line};
      const s=b.y>a.y?1:-1,ay=a.y+a.h*s/2,by=b.y-b.h*s/2,my=(ay+by)/2;
      return {e,line:[[a.x,ay],[a.x,my],[b.x,my],[b.x,by]],fallback:true}
    })
  }
  function bend(pts,rad=8){
    let d='M'+pts[0];
    for(let i=1;i<pts.length-1;i++){
      const a=pts[i-1],p=pts[i],b=pts[i+1];
      const r=Math.min(rad,Math.max(Math.abs(p[0]-a[0]),Math.abs(p[1]-a[1]))*.4,Math.max(Math.abs(p[0]-b[0]),Math.abs(p[1]-b[1]))*.4);
      const point=q=>[p[0]+Math.sign(q[0]-p[0])*r,p[1]+Math.sign(q[1]-p[1])*r];
      d+='L'+point(a)+' '+point(b)
    }
    return d+'L'+pts.at(-1)
  }
  function wire(plane,e,d,from,active,alpha=1,fallback=false){
    const g=ink(svg(plane,'g',{'data-rid':e.id,opacity:alpha}),e.kind);
    const width=state.edge===e.id?3:active?2.25:1.35;
    svg(g,'path',{d,stroke:'var(--i-pane)','stroke-width':width+3.3,fill:'none','stroke-linejoin':'round'});
    svg(g,'path',{d,class:'ix-wire','stroke-width':width,'stroke-dasharray':pattern(e),'marker-end':'url(#ix-arr-'+e.kind+')'});
    svg(g,'circle',{cx:from[0],cy:from[1],r:active?3.2:2.4,fill:'var(--i-card)',stroke:color(e.kind),'stroke-width':active?1.9:1.35});
    if(fallback)g.setAttribute('data-unrouted','true');
    const hit=svg(g,'path',{d,stroke:'transparent','stroke-width':11,fill:'none','pointer-events':'stroke',class:'cursor-interaction','data-op':'edge:'+e.id,'data-tooltip':caption(e)});
    return g
  }
  function collide(a,b,pad=0){return Math.abs(a.x-b.x)<(a.w+b.w)/2+pad&&Math.abs(a.y-b.y)<(a.h+b.h)/2+pad}
  function labelWires(plane,routes,items,h,mode){
    const track=[...items];
    const allowed=routes.filter(({e})=>!sel.highlight||sel.hot.has(e.id));
    allowed.sort(({e:a},{e:b})=>Number(sel.hot.has(b.id))-Number(sel.hot.has(a.id)));
    for(const {line,e} of allowed){
      const t=compactLabel(e);
      let best=null,rate=-1e9;
      for(let i=1;i<line.length;i++){
        const a=line[i-1],b=line[i],dist=Math.hypot(a[0]-b[0],a[1]-b[1]);
        for(const f of [.5,.34,.66,.2,.8]){
          const box={x:a[0]+f*(b[0]-a[0]),y:a[1]+f*(b[1]-a[1]),w:Math.max(32,Array.from(t).reduce((n,x)=>n+(x.charCodeAt(0)>127?12:8),0)+7),h:18};
          if(box.x-box.w/2<2||box.y<11||box.x+box.w/2>W-2||box.y>h-11||track.some(q=>collide(q,box,4)))continue;
          let score=Math.min(50,dist*Math.min(f,1-f));
          for(const r of routes)if(r.e!==e)for(let j=1;j<r.line.length;j++){
            const p=r.line[j],q=r.line[j-1];
            if(collide(box,{x:(p[0]+q[0])/2,y:(p[1]+q[1])/2,w:Math.abs(q[0]-p[0]),h:Math.abs(q[1]-p[1])},2))score-=sel.hot.has(r.e.id)?150:15
          }
          if(score>rate){best=box;rate=score}
        }
      }
      if(!best||rate< -100&&routes.length>14)continue;
      track.push(best);
      const g=ink(svg(plane,'g',{class:'cursor-interaction','pointer-events':'all','data-op':'edge:'+e.id,'data-tooltip':caption(e),'data-stamp':e.id}),e.kind);
      svg(g,'rect',{x:best.x-best.w/2,y:best.y-9,width:best.w,height:18,rx:4,fill:'var(--i-pane)'});
      svg(g,'text',{x:best.x,y:best.y+.5,'font-size':12,'font-weight':600,fill:'var(--kind)','text-anchor':'middle','dominant-baseline':'central'}).textContent=t
    }
  }
