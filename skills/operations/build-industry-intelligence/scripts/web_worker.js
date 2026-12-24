// In functions.exec load only this installed file. Page data is always inert JSON.
(async function webWorker({root, db, worker, kind="inventory", engine="system2", batch=1,
                           article, domains=[], maxWindows=4, acceptPublicQueries=false}) {
  const web = "mcp__codex_apps__search_service_web_run";
  const names = ALL_TOOLS.map(x=>x.name);
  if (kind==="inventory") return {
    web: names.includes(web),
    possibleAdapters: names.filter(n=>/(_search$|search_query|_list_files|_get_document|_get_file$|capture_status|_open$)/.test(n)),
    next: "核当前工具说明、来源授权、原语与时间范围。仅执行允许公开的 query。其他入口按 handoff 回执提交。"
  };
  if (!names.includes(web) || typeof tools[web]!=="function" || !names.includes("exec_command"))
    throw Error("Need web_run and exec_command; lease via a supported connector instead.");
  if (acceptPublicQueries!==true || !["search","fetch"].includes(kind) ||
      !["system1","system2"].includes(engine) || !Number.isInteger(batch) || batch<1 || batch>20 ||
      !Number.isInteger(maxWindows) || maxWindows<1 || maxWindows>20 ||
      !worker || !root?.startsWith("/") || !db?.startsWith("/") ||
      (kind==="fetch" && (!domains.length || !domains.every(x=>/^[a-z0-9.-]+$/.test(x)))))
    throw Error("Set absolute paths, public-query approval, worker, engine, batch 1–20. For fetch supply approved host names and optionally an article.");
  const sh = s => "'" + String(s).replaceAll("'", "'\"'\"'") + "'";
  async function shell(cmd) {
    const ret = await tools.exec_command({cmd,max_output_tokens:100000,yield_time_ms:30000});
    if (ret.exit_code!==0) throw Error("worker command failed: "+ret.output.slice(0,600));
    return ret.output.trim();
  }
  const py = "python3 -B "+sh(root+"/scripts/search_pipeline.py")+" ";
  const lease = await shell(py+"lease "+sh(db)+" --kind "+kind+" --worker "+sh(worker)+
                            " --entry web --ttl 1800 --batch "+batch+(article?" --article "+sh(article):"")+
                            (kind==="fetch"?domains.map(x=>" --host "+sh(x)).join(""):""));
  if(!lease) return {jobs:[],next:"status DB --out STATUS.json"};
  const jobs = lease.split("\n").map(line=>JSON.parse(line));
  const request = async payload => {
    const r = await tools[web](payload);
    if (r.isError) return "";
    return (r.content||[]).filter(x=>x.type==="text").map(x=>x.text).join("\n");
  };
  const failed = detail => ({outcome:"failed",reason:"unparsed",detail});
  const denied = (detail,reason="permission") => ({outcome:"blocked",reason,detail});
  const host = s => /^https?:\/\/([a-z\d.-]+)(?:[/?#]|$)/i.exec(s)?.[1]?.toLowerCase();
  const clean = s => host(s) && !/[\s\\]|[?&](?:api[_-]?key|access_token|token|signature|auth|secret|password|x-amz-signature)=/i.test(s);
  async function search(job) {
    if (job.cursor_ref) return failed("Web search has no page cursor. Use the actual paginated connector or a new query.");
    const raw = await request({[engine+"_search_query"]:[{q:job.query.query}],response_length:"long"});
    const hits=[];
    for (const m of raw.matchAll(/^([^\n]+?) \((https?:\/\/[^\s]+)\)\s*\n【(turn[\w-]+)】/gm)) {
      if (clean(m[2])) hits.push({url:m[2],title:m[1].slice(0,450),ref:m[3]});
    }
    if (!hits.length) return failed("No parseable public result headers. Verify manually before recording an explicit zero.");
    return {outcome:"results",hits,stop_reason:"web_run returned one result set without a page cursor; test alternate queries"};
  }
  async function fetchPage(job) {
    const u=job.candidate.url;
    if(!u || !clean(u) || !domains.includes(host(u))) return denied("Host outside this worker's approved public scope","policy");
    const lines=new Map();
    let total, title, ref, at=0;
    for(let w=0;w<maxWindows;w++) {
      const raw=await request({open:[{ref_id:u,...(w?{lineno:at}:{})}],response_length:"long"});
      if (/captcha|access denied|checking your browser|verify you are human|403 forbidden|blocked by robots|log in to continue|subscribe to continue/i.test(raw.slice(0,850)))
        return denied("Access restriction on original. Review authorization before a new attempt.");
      const head=/^([^\n]+?) \((https?:\/\/[^\s]+)\)\s*\n【(turn[\w-]+)】[^\n]*?Total lines:\s*(\d+)/m.exec(raw);
      if (!head || head[2]!==u) return failed("Original URL changed or no numbered, auditable text returned. Verify the original directly.");
      if (w && total!==Number(head[4])) return failed("Page changed between windows. Reopen with a single version.");
      [title,ref,total]=[head[1],head[3],Number(head[4])];
      if (!total || total>1000000) return failed("Inspect page length manually.");
      const before=lines.size;
      for(const m of raw.matchAll(/^L(\d+): ?(.*)$/gm)) {
        const n=Number(m[1]);
        if(n>=total || lines.has(n) && lines.get(n)!==m[2]) return failed("Inconsistent line mapping across windows.");
        lines.set(n,m[2]);
      }
      if(!lines.size) return failed("No original lines; check the access state.");
      while(lines.has(at)) at++;
      if(at===total || before===lines.size) break;
    }
    const ordered=[...lines].sort(([a],[b])=>a-b);
    const full=at===total;
    const body=ordered.map(([n,v])=>full?v:("L"+n+": "+v)).join("\n");
    if (!body.trim() || body.length>1500000) return failed("Empty or oversized page. Use a document adapter.");
    return {outcome:"text",title,body,format:full?"lines":"fragment",complete:full,
            locator:ref+" ("+ordered.length+"/"+total+" lines). Verify main text and attachments."};
  }
  const out=[];
  for (const job of jobs) {
    let data;
    if (job.demo) data=denied("Use a separate live run for web material","policy");
    else {
      try { data=await (kind==="search"?search(job):fetchPage(job)); }
      catch { data=failed("Tool unavailable. Check access or quota before reopening."); }
    }
    const row={job_id:job.job_id,lease:job.lease,observed_at:new Date().toISOString(),
               tool:kind==="search"?"web_run/"+engine:"web_run/open",...data};
    // Transfer via quoted chunks; never execute strings from a page. Retain interrupted files for replay.
    const file=await shell("umask 077; mktemp "+sh(db+".batch.XXXXXXXX"));
    const json=JSON.stringify(row)+"\n";
    for(let i=0;i<json.length;) {
      let end=Math.min(json.length,i+18000);
      if (end<json.length && /[\uD800-\uDBFF]/.test(json[end-1])) end--;
      await shell("printf '%s' "+sh(json.slice(i,end))+" >> "+sh(file));
      i=end;
    }
    const applied=await shell(py+"ingest "+sh(db)+" "+sh(file));
    await shell("rm -f -- "+sh(file));
    out.push({job_id:job.job_id,query_id:job.query.query_id,article_id:job.article_id,
              outcome:row.outcome,hits:row.hits?.length,complete:row.complete,detail:row.detail,applied:JSON.parse(applied)});
  }
  return {jobs:out,next:kind==="search"?"status DB --trace TRACE.jsonl, inspect candidate hosts before fetch":"lease DB --kind read --worker NAME, show DB ARTICLE, then sign only after review"};
})
