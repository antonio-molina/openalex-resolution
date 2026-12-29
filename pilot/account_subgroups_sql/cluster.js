const block = JSON.parse(payload);
const profiles = block.profiles;
const decline = (reason) => JSON.stringify({reason, clusters: []});
const byName = new Map(), nameCache = new Map();
const proofs = new Map();

function parsed(name) {
  if (!byName.has(name)) byName.set(name, tokenized(name));
  return byName.get(name);
}

function verdict(a, b) {
  const key = JSON.stringify(a < b ? [a, b] : [b, a]);
  if (!nameCache.has(key)) nameCache.set(key, compareName(parsed(a), parsed(b)));
  return nameCache.get(key);
}

function validDoi(value) {
  return typeof value === 'string' && value.length <= 300 && /^10\.\d{4,9}\/\S+$/.test(value) ? value : null;
}

function position(row) {
  return {w: row.w, k: row.k, ts: row.ts, name: row.name, doi: validDoi(row.doi)};
}

function overlap(left, right) {
  for (const key of left) if (right.has(key)) return true;
  return false;
}

function direct(a, b) {
  const key = a.ref + '|' + b.ref;
  if (proofs.has(key)) return proofs.get(key);
  let result = null;
  let best = '';
  if (!overlap(a.worksSet,b.worksSet) && !overlap(a.dois,b.dois)) {
    for (const x of a.rows) for (const y of b.rows) {
      const operation=verdict(x.name,y.name);
      if (!compatible(operation)) continue;
      const rank=[Number(Boolean(validDoi(x.doi)&&validDoi(y.doi))),x.published||'',y.published||''].join('|');
      if (!result || rank>best) {
        best=rank;
        result={left:position(x),right:position(y),operation};
      }
    }
  }
  proofs.set(key,result);
  return result;
}

const postingWorks = new Set(), allNames = new Set();
let postingCount=0;
for (const p of profiles) {
  if (p.n!==p.members.length) return decline('incomplete_profile_history');
  p.rows=p.members.filter(r=>r.account===block.account);
  if (p.rows.length!==p.postings) return decline('incomplete_account_postings');
  p.worksSet=new Set(p.members.map(r=>r.w));
  p.dois=new Set(p.members.map(r=>validDoi(r.doi)).filter(Boolean));
  for (const r of p.members) if (r.name) allNames.add(r.name);
  for (const r of p.rows) {
    if (postingWorks.has(r.w)) return decline('account_repeated_on_work');
    postingWorks.add(r.w);
    postingCount++;
  }
}
if (postingCount!==block.postings || profiles.length!==block.refs) return decline('incomplete_account_postings');
if (allNames.size>512) return decline('distinct_name_bound');
const names=Array.from(allNames);
for (let i=0;i<names.length;i++) {
  for (let j=i+1;j<names.length;j++) {
    if (verdict(names[i],names[j])==='conflict') return decline('account_has_clear_name_conflict');
  }
}

const usable=profiles.filter(p=>p.worksSet.size===p.n);
const provisional=usable.filter(p=>p.state==='provisional');
const established=usable.filter(p=>p.state==='grouped');
const bySignature=new Map();
const groups=[];
let collisionProfiles=0;

// Exact folded tokens are a complete-link certificate when every selected
// witness is on a distinct paper and complete profiles have no shared key.
for (const p of provisional) {
  const signatures=new Map();
  for (const r of p.rows) {
    const n=parsed(r.name);
    if (n.foldedFull<2) continue;
    const key=JSON.stringify(n.sorted);
    if (!signatures.has(key)) signatures.set(key,r);
  }
  if (signatures.size!==1) {
    groups.push([p]);
    continue;
  }
  const [signature,witness]=signatures.entries().next().value;
  p.witness=witness;
  if (!bySignature.has(signature)) bySignature.set(signature,[]);
  bySignature.get(signature).push(p);
}
for (const bucket of bySignature.values()) {
  const keys=new Map(), collisions=new Set();
  for (const p of bucket) {
    const items=[...Array.from(p.worksSet,w=>'w:'+w),...Array.from(p.dois,d=>'d:'+d)];
    for (const item of items) {
      if (keys.has(item)) {
        collisions.add(p.ref);
        collisions.add(keys.get(item));
      } else keys.set(item,p.ref);
    }
  }
  collisionProfiles+=collisions.size;
  const core=bucket.filter(p=>!collisions.has(p.ref));
  if (core.length) groups.push(core);
  for (const p of bucket) if (collisions.has(p.ref)) groups.push([p]);
}

let components=groups;
let ambiguousBridges=0;
if (block.cohort==='bridge_pilot' && provisional.length<=128) {
  // A mutually unique, fully supported join can recover compatible
  // spelling variants. Ambiguous bridging profiles stay out of the core.
  for (let pass=0;pass<2;pass++) {
    const neighbors=components.map(()=>[]);
    for (let i=0;i<components.length;i++) for (let j=i+1;j<components.length;j++) {
      if (components[i].every(a=>components[j].every(b=>direct(a,b)))) {
        neighbors[i].push(j);
        neighbors[j].push(i);
      }
    }
    const next=[], seen=new Set();
    ambiguousBridges=neighbors.filter(x=>x.length>1).length;
    for (let i=0;i<components.length;i++) {
      if (seen.has(i)) continue;
      const j=neighbors[i][0];
      if (neighbors[i].length===1 && neighbors[j].length===1) {
        next.push(components[i].concat(components[j]));
        seen.add(j);
      } else next.push(components[i]);
    }
    if (next.length===components.length) break;
    components=next;
  }
}

const attachmentBound=established.length*provisional.length>32768;
const choices=[], targetCounts=new Map();
let competing=0;
for (const component of components) {
  component.sort((a,b)=>b.n-a.n||(a.ref<b.ref?-1:1));
  const options=[];
  let partial=false;
  if (!attachmentBound) for (const t of established) {
    let count=0;
    for (const p of component) if (direct(p,t)) count++;
    if (count===component.length) options.push(t);
    else if (count) partial=true;
  }
  const target=options.length===1 && !partial ? options[0] : null;
  if (options.length>1 || partial) competing++;
  if (target) targetCounts.set(target.ref,(targetCounts.get(target.ref)||0)+1);
  choices.push({component,target});
}
const clusters=[];
for (const c of choices) {
  const target=c.target && targetCounts.get(c.target.ref)===1 ? c.target : c.component[0];
  if (c.target && c.target!==target) competing++;
  const routes=c.component.filter(p=>p.ref!==target.ref).map(p=>({source:p.ref,n:p.n,proof:direct(p,target)}));
  if (routes.some(r=>!r.proof)) return decline('missing_direct_route_proof');
  if (routes.length) clusters.push({target:target.ref,target_n:target.n,state:target.state,routes});
}
return JSON.stringify({reason:clusters.length?'proposed':attachmentBound?'established_search_bound':
  ambiguousBridges?'ambiguous_subgroup_bridge':competing?'competing_established_targets':
  collisionProfiles?'duplicate_evidence_between_fragments':'no_supported_subgroup',
  clusters,competing,ambiguous_bridges:ambiguousBridges,collision_profiles:collisionProfiles,
  attachment_bound:attachmentBound});
