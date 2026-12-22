  const {meta} = data;
  const layers=meta.layers, K=meta.types.map((_,i)=>'k'+i);
  const types=Object.fromEntries(K.map((k,i)=>[k,meta.types[i].label]));
  const tones=['cap','job','dev','pub','biz','dist'];
  const color=k=>'var(--i-'+tones[K.indexOf(k)%tones.length]+')';
  const iconPaths=[
    '<circle cx="10" cy="6" r="3.5"/><path d="M3.5 17c.3-4 3-6 6.5-6s6.2 2 6.5 6Z"/>',
    '<path d="m2 7 8-5 8 5ZM3 16h14M1.5 18h17M5 9v5m5-5v5m5-5v5"/>',
    '<path d="M2 18h16M4 18V3h8v15M12 8h5v10M7 6h2M7 9h2m-2 3h2m-2 3h2"/>',
    '<path d="m10 2 8 4-8 4-8-4Zm8 4v8l-8 4-8-4V6m8 4v8M6 4l8 4"/>',
    '<rect x="3" y="3" width="14" height="11" rx="1.5"/><path d="M6 17h8M10 14v3m-3-7 3-3 3 3"/>'
  ];
  function set(el,attrs){for(const [k,v] of Object.entries(attrs))el.setAttribute(k,String(v));return el}
  function make(parent,tag,cls='',text='',attrs={}){
    const el=document.createElement(tag);if(cls)el.className=cls;if(text!==''&&text!=null)el.textContent=text;
    set(el,attrs);parent.append(el);return el
  }
  function btn(parent,label,attrs,cls=''){return make(parent,'button',cls+' cursor-interaction',label,{type:'button',...attrs})}
  function svg(p,tag,attrs){const el=document.createElementNS('http://www.w3.org/2000/svg',tag);p.append(el);return set(el,attrs)}
  function ink(el,k){el.style.setProperty('--kind',color(k));return el}
  const mapBy=arr=>new Map(arr.map(v=>[v.id,v]));
  const nodes=data.entities.map((n,order)=>({...n,order}));
  const N=mapBy(nodes),name=id=>N.get(id).name, S=mapBy(data.sources);
  const edges=data.relationships.map(e=>({...e,pair:JSON.stringify([e.from,e.to].sort())}));
  const E=mapBy(edges),incident=(e,id)=>e.from===id||e.to===id,other=(e,id)=>e.from===id?e.to:e.from;
  const unique=a=>Array.from(new Set(a));
  const family=id=>S.get(id).family;
  const supports=(e,id)=>e.evidence.some(row=>family(row.source)===family(id));
  const sourceFor=(e,id)=>e.evidence.find(r=>r.source===id)?.source||e.evidence.find(r=>family(r.source)===family(id))?.source;
  const disclosure=()=>state.mode==='disclosed_at';
  const isPlan=e=>e.planned;
  const validEdge=e=>!isPlan(e)&&!e.blocked&&e.lo&&(e.status!=='historical'||e.hi);
  const hasPeriod=edges.some(validEdge);
  const dayOf=e=>disclosure()?e.disclosed||e.known:e.validFrom;
  const reported=edges.every(e=>e.disclosed||e.evidence.every(v=>v.issued));
  const dateTitle=()=>disclosure()?(reported?'披露截至日':'资料截至日'):'有效日';
  const dayLabel=()=>disclosure()?(reported?'披露':'记录'):'有效期';
  const defaults=()=>({
    a:meta.root_id,b:meta.target_id,view:data.view,hop:99,date:meta.as_of,mode:meta.date_mode,
    period:'current',dir:'both',kinds:[...K],omit:[],node:null,edge:null,source:null,
    rank:0,ledger:false,page:0,open:false,cut:false,layer:null,spread:1,focus:null,
    route:false,unfold:[],tree:false,frame:0,branches:0,pathsShown:48,confirmed:false
  });
  let state=defaults(),graph;
  const stack=[];
  function stats(records){
    const docs=unique(records.flatMap(e=>e.evidence.map(s=>s.source)));
    return {nodes:unique(records.flatMap(e=>[e.from,e.to])).length,
      pairs:unique(records.map(e=>e.pair)).length,sources:docs.length,
      families:unique(docs.map(family)).length,edges:records.length}
  }
  function adjacency(pool,forward=false){
    const map=new Map(nodes.map(n=>[n.id,[]]));
    for(const e of pool){map.get(e.from).push([e.to,e]);if(!forward)map.get(e.to).push([e.from,e])}
    return map
  }
  function bfs(adj,starts){
    const dist=new Map(starts.map(id=>[id,0])),queue=[...starts];
    for(let i=0;i<queue.length;i++){
      const here=queue[i];
      for(const [id] of adj.get(here))if(!dist.has(id)){dist.set(id,dist.get(here)+1);queue.push(id)}
    }
    return dist
  }
  // At a historical cut a path is valid iff its periods have a nonempty intersection.
  // Search the interval starts, then walk shortest-path DAGs only until the next page.
  function shortest(pool,s){
    if(!s.b)return [];
    pool=pool.filter(e=>!e.blocked);
    const publicTime=s.mode==='disclosed_at',forward=s.dir==='forward';
    const dates=publicTime||s.period==='current'?[s.date]:unique(pool.map(e=>e.lo)).sort().reverse();
    const at=d=>publicTime?pool:pool.filter(e=>e.lo<=d&&(!e.hi||e.hi>=d));
    let length=Infinity,days=[];
    for(const d of dates){
      const n=bfs(adjacency(at(d),forward),[s.a]).get(s.b);
      if(n==null||n>length)continue;
      if(n<length){days=[];length=n}
      days.push(d)
    }
    const paths=[];
    for(const d of days){
      const live=at(d),adj=adjacency(live,forward),dist=bfs(adj,[s.a]);
      const back=adjacency(live),usable=new Set([s.b]),queue=[s.b];
      for(let j=0;j<queue.length;j++){
        const cur=queue[j];
        for(const [prev,e] of back.get(cur)){
          if(forward&&e.to!==cur||usable.has(prev)||dist.get(prev)!==dist.get(cur)-1)continue;
          usable.add(prev);queue.push(prev)
        }
      }
      // Only start dates actually used by a path produce a record, preventing
      // duplicate temporal paths without collapsing parallel facts into one.
      const exactDay=!publicTime&&s.period!=='current';
      const suffix=new Set(),next=new Map();
      for(const cur of queue){
        const options=adj.get(cur).filter(([id])=>usable.has(id)&&dist.get(id)===dist.get(cur)+1);
        if(options.some(([id,e])=>e.lo===d||suffix.has(id)))suffix.add(cur);
        next.set(cur,options)
      }
      const todo=[{id:s.a,index:0,hit:!exactDay}];
      while(todo.length){
        const top=todo.at(-1);
        if(top.id===s.b){
          const es=todo.slice(1).map(item=>item.e);
          paths.push({ids:todo.map(item=>item.id),edges:es,
            from:es.map(e=>publicTime?e.known:e.lo).sort().at(-1),
            to:publicTime?s.date:[...es.map(e=>e.hi||s.date),s.date].sort()[0]});
          if(paths.length>s.pathsShown){paths.pop();paths.more=true;return paths}
          todo.pop();continue
        }
        const option=next.get(top.id)[top.index++];
        if(!option){todo.pop();continue}
        const [id,e]=option,hit=top.hit||e.lo===d;
        if(hit||suffix.has(id))todo.push({id,e,index:0,hit})
      }
    }
    return paths
  }
  function query(s){
    const timed=edges.filter(e=>{
      // Effective-date exploration can cite later research about an earlier period.
      // Disclosure exploration must hide later documents, even on a surviving edge.
      e.evidence=ERefs.get(e.id).filter(v=>v.known<=(disclosure()?s.date:meta.as_of));
      if(!e.evidence.some(v=>!v.context)||e.known>(disclosure()?s.date:meta.as_of))return false;
      if(disclosure())return true;
      return validEdge(e)&&e.lo<=s.date&&(s.period==='all'||
        (s.period==='historical'?e.hi&&e.hi<s.date:!e.hi||e.hi>=s.date))
    });
    const pool=timed.filter(e=>s.kinds.includes(e.kind)&&!s.omit.includes(e.from)&&!s.omit.includes(e.to)&&
      (!s.confirmed||(!e.blocked&&!isPlan(e)&&e.status!=='historical'&&!e.attribution)));
    const paths=shortest(pool,s),starts=[s.a,s.b].filter(Boolean);
    const kept=s.cut&&paths.length?[paths[s.rank]||paths[0]]:paths;
    const pathIDs=new Set(kept.flatMap(p=>p.edges.map(e=>e.id)));
    const visible=new Set([...starts,...kept.flatMap(p=>p.ids)]);
    if(s.hop===99){
      for(const n of nodes)if(!s.omit.includes(n.id))visible.add(n.id)
    }else if(s.hop>0){
      for(const [id,d] of bfs(adjacency(pool),starts))if(d<=s.hop)visible.add(id)
    }
    const links=pool.filter(e=>s.hop===0?pathIDs.has(e.id):visible.has(e.from)&&visible.has(e.to));
    const active=nodes.filter(n=>visible.has(n.id));
    return {pool,paths,pathIDs,visible,links,active}
  }
  const ERefs=new Map(edges.map(e=>[e.id,e.evidence]));
  function path(){return graph.paths[state.rank]||null}
