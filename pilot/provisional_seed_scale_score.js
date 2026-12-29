const institutionWords=new Set('university universite universidad universitat universidade universität institute institut instituto hospital clinique college academy laboratory institutet'.split(' '))
const stop=new Set([...institutionWords,...'university medical center centre department faculty research school of the and for de la los del et des at in science sciences'.split(' ')])

function intersects(a,b) {
  if(a.size>b.size) [a,b]=[b,a]
  for(const x of a) if(b.has(x)) return true
  return false
}

function affiliationFeatures(raw) {
  const tokens=words(norm(raw.replace(/\[email redacted\]/g,'')),true)
  if(tokens.filter(x=>Array.from(x).some(c=>kindOf(c)===1)).length<4) return null
  const phrases=new Set()
  for(let i=0;i+5<=tokens.length;i++){
    const snippet=tokens.slice(i,i+5)
    if(snippet.some(x=>institutionWords.has(x)) &&
       new Set(snippet.filter(x=>!stop.has(x)&&Array.from(x).every(c=>kindOf(c)===1))).size>=2) phrases.add(snippet.join(' '))
  }
  return {key:tokens.join(' '), phrases}
}

function sharedAff(a,b) {
  for(const x of a.aff) for(const y of b.aff) {
    if(x.key===y.key) return {kind:'normalized_raw_affiliation',a:x.offset,b:y.offset}
    if(intersects(x.phrases,y.phrases)) return {kind:'specific_shared_institution_phrase',a:x.offset,b:y.offset}
  }
  return null
}

function sharedCoauthor(a,b,comp) {
  for(const x of a.col) for(const y of b.col) {
    const sameAccount=x.account&&x.account===y.account
    const sameRareName=x.block===y.block&&Math.max(x.frequency,y.frequency)<=64
    if((sameAccount||sameRareName)&&compatible(comp(x.name,y.name))) {
      return {kind:sameAccount?'shared_valid_coauthor_orcid':'shared_rare_coauthor_name',name:original(x.name)}
    }
  }
  return null
}

function attributes(rows,comp) {
  const d=new Set(), w=new Set(), names=new Set(), accounts=new Set(), features=new Set()
  let collision=false,guarded=false
  for(const r of rows) {
    if(w.has(r.w)||(r.doi&&d.has(r.doi))) collision=true
    w.add(r.w)
    if(r.doi) d.add(r.doi)
    if(r.account) accounts.add(r.account)
    if(r.guard) guarded=true
    names.add(r.name)
    r.aff=(r.affiliations||[]).map((text,offset)=>{
      const feature=affiliationFeatures(text)
      if(feature) feature.offset=offset
      return feature
    }).filter(Boolean)
    r.col=(r.team||[]).filter(col=>!compatible(comp(r.name,col.name)))
    for(const a of r.aff) {
      features.add('e:'+a.key)
      for(const p of a.phrases) features.add('p:'+p)
    }
    for(const c of r.col) {
      if(c.account) features.add('o:'+c.account)
      if(c.frequency<=64) features.add('n:'+c.block)
    }
  }
  return {rows,d,w,names,accounts,features,collision,guarded,incomplete:rows.length!==rows[0].size}
}

function lexRank(a,b) {
  if(!b) return true
  for(let i=0;i<a.length;i++) if(a[i]!==b[i]) return a[i]>b[i]
  return false
}

function judge(a,b,comp) {
  if(a.incomplete||b.incomplete) return {why:'membership_extends_outside_sampled_seed'}
  if(a.collision||b.collision) return {why:'same_work_or_doi'}
  if(a.guarded||b.guarded) return {why:'held_or_repeated_byline'}
  if(new Set([...a.accounts,...b.accounts]).size>1) return {why:'conflicting_valid_orcids'}
  if(intersects(a.w,b.w)||intersects(a.d,b.d)) return {why:'same_work_or_doi'}
  let nameFits=false
  for(const x of a.names) for(const y of b.names) {
    const verdict=comp(x,y)
    if(verdict==='conflict') return {why:'incompatible_full_names'}
    nameFits=nameFits||compatible(verdict)
  }
  if(!nameFits) return {why:'name_alignment_insufficient'}
  if(!intersects(a.features,b.features)) return {why:'no_shared_affiliation_or_distinctive_coauthor'}
  let best=null, weight=null
  for(const x of a.rows) for(const y of b.rows) {
    const op=comp(x.name,y.name)
    if(!compatible(op)) continue
    const aff=sharedAff(x,y), team=sharedCoauthor(x,y,comp)
    if(!aff&&!team) continue
    const rank=[Number(Boolean(aff))+Number(Boolean(team)),Number(Boolean(team)),
                Number(op==='normalized_name'),x.y+y.y]
    if(lexRank(rank,weight)) {
      best={why:'supported',lw:x.w,lk:x.k,rw:y.w,rk:y.k,aff:aff?aff.kind:'',team:team?team.kind:'',
            aff_left:aff?aff.a:null,aff_right:aff?aff.b:null,coauthor:team?team.name:null,op}
      weight=rank
    }
  }
  return best||{why:'no_shared_affiliation_or_distinctive_coauthor'}
}

function largestCliques(refs,graph) {
  if(refs.length>64) return null
  let size=1, largest=[], visits=0
  function go(chosen,available,excluded) {
    if(++visits>50000) return
    if(chosen.length+available.size<size) return
    if(!available.size&&!excluded.size) {
      if(chosen.length>=2&&chosen.length>=size) {
        if(chosen.length>size) { largest=[]; size=chosen.length }
        largest.push(chosen.slice().sort((a,b)=>a-b))
      }
      return
    }
    let pivot=-1, degree=-1
    for(const n of [...available,...excluded].sort((a,b)=>a-b)) {
      let d=0
      for(const h of available) if(graph[n].has(h)) d++
      if(d>degree) { degree=d; pivot=n }
    }
    const branches=[...available].filter(i=>!graph[pivot].has(i)).sort((a,b)=>a-b)
    for(const v of branches) {
      if(visits>50000) break
      go([...chosen,v],new Set([...available].filter(x=>graph[v].has(x))),
         new Set([...excluded].filter(x=>graph[v].has(x))))
      available.delete(v)
      excluded.add(v)
    }
  }
  go([],new Set(refs),new Set())
  return visits>50000?null:largest
}

function score(rows,keepRejections) {
  const tokens=new Map(), comparisons=new Map()
  function comp(a,b) {
    if(!tokens.has(a)) tokens.set(a,tokenized(a))
    if(!tokens.has(b)) tokens.set(b,tokenized(b))
    const key=JSON.stringify(a<=b?[a,b]:[b,a])
    if(!comparisons.has(key)) comparisons.set(key,compareName(tokens.get(a),tokens.get(b)))
    return comparisons.get(key)
  }
  const bucket=new Map()
  for(const row of rows) {
    row.doi=norm(row.doi).replace(/^(https?:\/\/(?:dx\.)?doi\.org\/|doi:\s*)/,'')
    if(!bucket.has(row.ref)) bucket.set(row.ref,[])
    bucket.get(row.ref).push(row)
  }
  const refs=[...bucket.keys()].sort(), profiles=refs.map(ref=>attributes(bucket.get(ref),comp))
  const graph=profiles.map(()=>new Set()), edges=profiles.map(()=>[])
  for(let i=0;i<profiles.length;i++) for(let j=i+1;j<profiles.length;j++) {
    const e=judge(profiles[i],profiles[j],comp)
    edges[i][j]=e
    if(e.why==='supported') { graph[i].add(j); graph[j].add(i) }
  }
  const seen=new Set(), delayed=new Set(), winners=new Map(), grouped=[]
  for(let i=0;i<profiles.length;i++) {
    if(seen.has(i)||!graph[i].size) continue
    const component=[i]
    seen.add(i)
    for(let n=0;n<component.length;n++) for(const j of graph[component[n]]) if(!seen.has(j)) {
      seen.add(j); component.push(j)
    }
    let pending=component.sort((a,b)=>a-b)
    while(pending.length>=2) {
      const maximal=largestCliques(pending,graph)
      if(maximal===null) { for(const r of pending) delayed.add(r); break }
      if(!maximal.length) break
      const overlaps=new Map()
      for(const g of maximal) for(const q of g) overlaps.set(q,(overlaps.get(q)||0)+1)
      for(const g of maximal) if(g.every(r=>overlaps.get(r)===1)) grouped.push(g)
      pending=pending.filter(r=>!overlaps.has(r))
    }
  }
  const redirects=[]
  let participating=0,moved=0
  for(const group of grouped) {
    const keep=group.slice().sort((a,b)=>profiles[b].rows.length-profiles[a].rows.length||a-b)[0]
    for(const r of group) {
      winners.set(r,keep)
      participating+=profiles[r].rows.length
      if(r===keep) continue
      moved+=profiles[r].rows.length
      const e=edges[Math.min(r,keep)][Math.max(r,keep)]
      redirects.push({old_ref:refs[r],survivor:refs[keep],lw:e.lw,lk:e.lk,rw:e.rw,rk:e.rk,
                      aff:e.aff,team:e.team,aff_left:e.aff_left,aff_right:e.aff_right,coauthor:e.coauthor,op:e.op})
    }
  }
  const reasons=new Map(), examples=new Map()
  for(let i=0;i<profiles.length;i++) for(let j=i+1;j<profiles.length;j++) {
    if((winners.has(i)?winners.get(i):i)===(winners.has(j)?winners.get(j):j)) continue
    const why=edges[i][j].why==='supported'?
       (delayed.has(i)||delayed.has(j)?'component_search_limit':'tied_or_competing_supported_subsets'):edges[i][j].why
    reasons.set(why,(reasons.get(why)||0)+1)
    if(keepRejections&&!examples.has(why)) examples.set(why,{why,ref_a:refs[i],ref_b:refs[j]})
  }
  return {redirects,rejected:[...reasons].map(([reason,n])=>({reason,n})),examples:[...examples.values()],
          cluster_count:grouped.length,participants:participating,moved,profile_count:profiles.length}
}
