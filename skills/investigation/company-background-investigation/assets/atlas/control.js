  let fullGraph,folded=new Map();
  function save(){
    stack.push(JSON.parse(JSON.stringify(state)));
    if(stack.length>32)stack.shift()
  }
  function clearSelection(){
    Object.assign(state,{node:null,edge:null,source:null,ledger:false,page:0,frame:0,branches:0,relatedPage:null,open:false,address:null})
  }
  function resetChoice(){
    clearSelection();
    Object.assign(state,{rank:0,route:false,cut:false,focus:null,tree:false,layer:null,unfold:[],frame:0,pathsShown:48});
    if(!state.b&&state.hop===0)state.hop=1
  }
  function selectNode(id,fromSearch=false){
    if(state.node===id&&!fromSearch){extractSubject();return}
    save();clearSelection();
    if(fromSearch){state.focus=null;state.tree=false;state.cut=false;if(state.view==='trace'){state.view=styles.find(v=>v!=='trace')||'trace';if(state.view==='trace'){state.a=id;state.b=null}}state.omit=state.omit.filter(x=>x!==id)}
    state.node=id;state.route=false;
    if(state.view==='slice')state.layer=null;
    tell(name(id)+'，再次选择可抽离直接关系')
  }
  function extractSubject(){
    const key=state.node||state.focus;if(!key)return;
    save();clearSelection();
    Object.assign(state,{tree:true,focus:key,node:key,layer:null,route:false,cut:false});
    tell('抽离 '+name(key))
  }
  function selectEdge(id,doc=null){
    if(!graph.pool.some(e=>e.id===id))return;
    save();
    const idx=graph.paths.findIndex(p=>p.edges.some(e=>e.id===id));
    const onPath=path()?.edges.some(e=>e.id===id);
    if(!onPath&&idx>=0&&state.view==='trace'&&!state.tree)state.rank=idx;
    if(state.view==='trace'&&!state.tree&&!onPath&&idx<0){
      const e=E.get(id);
      if(state.b||!incident(e,state.a)||state.dir==='forward'&&e.from!==state.a){
        state.a=e.from;state.b=e.blocked?null:e.to;state.cut=false;
        state.rank=Math.max(0,shortest(graph.pool,state).findIndex(p=>p.edges.includes(e)))
      }
    }
    if(state.focus&&!incident(E.get(id),state.focus)){state.focus=null;state.tree=false}
    if(state.cut&&!onPath)state.cut=false;
    clearSelection();
    Object.assign(state,{edge:id,open:true,source:doc,layer:null});
    tell(caption(E.get(id)))
  }
  function selectSource(id){
    const matches=e=>e.evidence.some(s=>s.source===id);
    const candidates=[state.edge&&E.get(state.edge),...(path()?.edges||[]),...graph.links,...graph.pool].filter(Boolean);
    const edge=candidates.find(matches);if(!edge)return;
    selectEdge(edge.id,id);tell(S.get(id).title)
  }
  function chooseEndpoint(k,id){
    if(id&&(k==='a'?state.b:state.a)===id){
      if(!state.b){tell('起点和终点需不同');return}
      save();[state.a,state.b]=[state.b,state.a]
    }else {save();state[k]=id||null}
    state.omit=state.omit.filter(x=>x!==id);resetChoice()
  }
  function dispatch(raw){
    const split=raw.indexOf(':'),op=split<0?raw:raw.slice(0,split),value=split<0?'':raw.slice(split+1);
    const [id,arg]=op==='related'?JSON.parse(value):op==='endpoint'?[value[0],value.slice(2)]:[value];
    let nextFocus=raw;
    if(op==='close'){popClose(true);return}
    if(['search','filter','date','stats','pick'].includes(op)){
      if(pop&&opener===raw){popClose(true);return}
      present(op==='pick'?id:op,raw);return
    }
    if(op==='matchesnext'||op==='matchesprev'){matchpage+=op==='matchesnext'?1:-1;matches();el('matches').querySelector('button:not(:disabled)')?.focus();return}
    if(op==='setday'&&!el('day')?.reportValidity())return;
    const newDay=op==='setday'?el('day').value:null;
    popClose();
    if(op==='back'){
      if(stack.length)state=stack.pop();else state.view=styles.find(v=>v!=='trace')||styles[0];
      nextFocus=state.node?'node:'+state.node:'view:'+state.view;
    }else if(op==='reset'){state=defaults();stack.length=0}
    else if(op==='clear'){clearSelection();state.layer=null;state.route=false;if(!state.tree)state.focus=null}
    else if(op==='view'){
      if(state.view!==id||state.tree){
        if(id==='trace'||state.tree)save();
        state.view=id;state.tree=false;
        if(id==='trace'){
          state.focus=null;
          const i=graph.paths.findIndex(p=>p.edges.some(e=>e.id===state.edge)||state.node&&p.ids.includes(state.node));
          if(i>=0)state.rank=i;
          else if(state.edge){
            const e=E.get(state.edge);
            state.a=e.from;state.b=e.blocked?null:e.to;state.rank=Math.max(0,shortest(graph.pool,state).findIndex(p=>p.edges.includes(e)));state.cut=false
          }else if(state.node){
            if(state.node!==state.b)state.a=state.node;
            state.rank=0;state.cut=false
          }
          if(!state.b&&state.node)state.a=state.node
        }
      }
    }else if(op==='node'||op==='find'){selectNode(id,op==='find');nextFocus='node:'+id}
    else if(op==='extract'){extractSubject();nextFocus='back'}
    else if(op==='extract-path'){
      if(!path())return;save();Object.assign(state,{cut:true,route:true,hop:0,tree:false,focus:null});nextFocus='back'
    }else if(op==='edge'){selectEdge(id);nextFocus='details'}
    else if(op==='source'){selectSource(id);nextFocus='source:'+id}
    else if(op==='related'){selectEdge(arg,id);nextFocus=raw}
    else if(op==='relatedprev'||op==='relatednext')state.relatedPage+=op==='relatednext'?1:-1;
    else if(op==='address'){state.address=state.address===id?null:id}
    else if(op==='details'){state.open=!state.open;state.ledger=false}
    else if(op==='ledger'){state.ledger=!state.ledger;state.page=0;state.open=false;nextFocus=state.ledger?'ledger-close':'ledger'}
    else if(op==='ledger-close'){state.ledger=false;nextFocus='ledger'}
    else if(op==='frameprev'||op==='framenext')state.frame+=op==='framenext'?1:-1;
    else if(op==='branchesprev'||op==='branchesnext'){
      state.edge=null;state.source=null;state.open=false;
      state.branches+=op==='branchesnext'?1:-1
    }
    else if(op==='ledgerprev'||op==='ledgernext')state.page+=op==='ledgernext'?1:-1;
    else if(op==='layer'){state.layer=id==='all'||state.layer===+id?null:+id;if(state.layer!=null){clearSelection();state.route=false}}
    else if(op==='spacing')state.spread=clamp(state.spread+(id==='up'?1:-1),0,2);
    else if(op==='fold')state.unfold=state.unfold.includes(+id)?state.unfold.filter(k=>k!==+id):state.unfold.concat(+id);
    else if(op==='route'||op==='pathnext'||op==='pathprev'){
      const i=op==='route'?+id:state.rank+(op==='pathnext'?1:-1);
      save();clearSelection();state.route=true;
      if(i===graph.paths.length&&graph.paths.more){state.pathsShown+=48;state.rank=i}
      else state.rank=clamp(i,0,graph.paths.length-1);
      nextFocus='route:'+state.rank
    }else if(op==='swap'&&state.b){save();[state.a,state.b]=[state.b,state.a];resetChoice()}
    else if(op==='endpoint'){chooseEndpoint(id,arg);nextFocus='pick:'+id}
    else if(op==='use'){chooseEndpoint(id,state.node||state.focus);nextFocus='view:'+state.view}
    else if(op==='kind'||op==='only'||op==='alltypes'){
      save();
      state.kinds=op==='alltypes'?[...K]:op==='only'?[id]:state.kinds.includes(id)?state.kinds.filter(k=>k!==id):[...state.kinds,id];
      resetChoice()
    }else if(['dir','direction','period','hop','day','setday','omit','restore','mode','confidence'].includes(op)){
      save();
      if(op==='mode'){state.mode=id;state.period='current'}
      if(op==='confidence')state.confirmed=id==='fact';
      if(op==='hop')state.hop=+id;
      if(op==='direction'||op==='dir')state.dir=op==='dir'?id:state.dir==='both'?'forward':'both';
      if(op==='period')state.period=id;
      if(op==='day'||op==='setday')state.date=newDay||id;
      if(op==='omit'&&state.a!==id&&state.b!==id)state.omit=unique([...state.omit,id]);
      if(op==='restore')state.omit=state.omit.filter(x=>x!==id);
      resetChoice();nextFocus=['day','setday','period'].includes(op)?'date':'filter'
    }
    draw(['view','spacing','layer','extract','back'].includes(op));
    if(op==='mode'){present('date');return}
    if(['route','pathnext','pathprev'].includes(op)&&path())tell(pathTitle(path()));
    if(usingKeys){if(!goControl(nextFocus))goControl('view:'+state.view)}
    if(op==='address'&&state.address){el('url').focus({preventScroll:true});el('url').select()}
  }
  function subgraph(g,active,links){
    return {...g,links,active,statsV:stats(links),visible:new Set(active.map(n=>n.id))}
  }
  function project(){
    if(state.a===state.b)state.b=null;
    let g=query(state);
    if(state.rank>=g.paths.length)state.rank=0;
    let extras=new Set();
    if(state.node&&!g.visible.has(state.node))extras.add(state.node);
    if(state.edge){const e=E.get(state.edge);extras.add(e.from);extras.add(e.to)}
    if(state.source)g.pool.filter(e=>supports(e,state.source)).forEach(e=>{extras.add(e.from);extras.add(e.to)});
    if(state.focus){
      const links=g.pool.filter(e=>incident(e,state.focus));
      const ids=new Set([state.focus,...links.flatMap(e=>[e.from,e.to])]);
      g=subgraph(g,nodes.filter(n=>ids.has(n.id)),links)
    }else if(extras.size&&!state.cut){
      const ids=new Set([...g.visible,...extras]);
      if(state.node)g.pool.filter(e=>incident(e,state.node)).forEach(e=>ids.add(other(e,state.node)));
      const links=g.pool.filter(e=>ids.has(e.from)&&ids.has(e.to));
      g=subgraph(g,nodes.filter(n=>ids.has(n.id)),links)
    }
    fullGraph=g;folded.clear();
    frameCount=1;
    if(!state.tree&&state.view!=='trace'&&(g.active.length>30||g.links.length>40))g=pageGraph(g);
    if(W<570&&!state.tree&&!state.focus&&!state.cut&&state.view==='board'&&g.active.length>10){
      const selected=new Set([state.a,state.b,state.node].filter(Boolean));
      let relevant=state.edge?g.links.filter(e=>e.id===state.edge||state.source&&supports(e,state.source)):state.node?g.links.filter(e=>incident(e,state.node)):g.links.filter(e=>g.pathIDs.has(e.id));
      for(const e of relevant){selected.add(e.from);selected.add(e.to)}
      if(selected.size<=2&&g.links.length)for(const e of g.links.filter(e=>incident(e,state.a)).slice(0,3))selected.add(other(e,state.a));
      for(const i of layers.keys()){
        const group=g.active.filter(n=>n.layer===i&&!selected.has(n.id));
        if(group.length)folded.set(i,{count:group.length,open:state.unfold.includes(i)});
        if(state.unfold.includes(i))group.forEach(n=>selected.add(n.id))
      }
      g=subgraph(g,g.active.filter(n=>selected.has(n.id)),g.links.filter(e=>selected.has(e.from)&&selected.has(e.to)))
    }
    graph=g;sel=highlight()
  }
  // Dense maps use contiguous pages of original records. An isolated node is
  // still reachable, and every parallel edge has its own entry and hit area.
  let frameCount=1;
  function pageGraph(g){
    const core=new Set(meta.core_ids),ids=new Set(g.links.flatMap(e=>[e.from,e.to]));
    const pathOrder=new Map((g.paths[state.rank]?.edges||[]).map((e,i)=>[e.id,i]));
    const rank=e=>e.id===state.edge?-5:state.source&&supports(e,state.source)?-4:
      incident(e,state.node)?-3:pathOrder.has(e.id)?-2:incident(e,state.a)||incident(e,state.b)?-1:
      core.has(e.from)&&core.has(e.to)?0:1;
    const ordered=g.links.slice().sort((a,b)=>rank(a)-rank(b)||
      (pathOrder.get(a.id)??Infinity)-(pathOrder.get(b.id)??Infinity));
    const lone=g.active.filter(n=>!ids.has(n.id));
    const size=small?9:compact?12:18;
    frameCount=Math.ceil((ordered.length+lone.length)/size);
    state.frame=clamp(state.frame,0,frameCount-1);
    const lo=state.frame*size,hi=lo+size;
    const links=ordered.slice(lo,hi),show=new Set([state.a,state.b,state.node,...links.flatMap(e=>[e.from,e.to])]);
    for(const n of lone.slice(Math.max(0,lo-ordered.length),Math.max(0,hi-ordered.length)))show.add(n.id);
    return subgraph(g,g.active.filter(n=>show.has(n.id)),links)
  }
