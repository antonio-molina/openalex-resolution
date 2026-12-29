function oneEdit(a,b) {
  const [left,right,shared] = removed(a.folded,b.folded);
  if(left.length!==1||right.length!==1||!shared.some(full)) return false;
  const x = Array.from(left[0]), y = Array.from(right[0]);
  if(Math.min(x.length,y.length)<5||Math.abs(x.length-y.length)>1) return false;
  if(x.length===y.length) return x.filter((ch,i)=>ch!==y[i]).length===1;
  const shorter=x.length<y.length?x:y, longer=x.length<y.length?y:x;
  let i=0, j=0;
  while(i<shorter.length&&j<longer.length) {
    if(shorter[i]===longer[j]) i++;
    else if(j!==i) return false;
    j++;
  }
  return i===shorter.length;
}

function team(row,name) {
  return row.coauthors.slice().sort().filter(block=>{
    const alias=tokenized(JSON.stringify([block,block,block]));
    return alias.exactFull>=2&&!compatible(compareName(name,alias))&&!oneEdit(name,alias);
  });
}

function compareRow(target, history) {
  const focal=tokenized(target.name), aff=new Set(target.institutions), collab=new Set(team(target,focal));
  const affGroups=new Map(), teamGroups=new Map();
  let topical=0, temporal=0, duplicate=false, conflict=false;
  const witnesses=[];

  function record(map,key,position) {
    if(!map.has(key)) map.set(key,[]);
    const rows=map.get(key);
    if(rows.length<2&&!rows.some(x=>x.group===position.group)) rows.push(position);
  }

  for(const [group,peers] of history.entries()) {
    if(peers.some(p=>p.w===target.w || (target.doi&&p.doi===target.doi))) {
      if(peers.some(p=>p.w===target.w&&p.k!==target.k)) duplicate=true;
      continue;
    }
    let linked=false;
    for(const peer of peers) {
      const pname=tokenized(peer.name), operation=compareName(focal,pname);
      if(operation==='conflict'&&!oneEdit(focal,pname)) conflict=true;
      if(!compatible(operation)) continue;
      const institutions=peer.institutions.filter(key=>aff.has(key)).sort();
      const coauthors=team(peer,pname).filter(key=>collab.has(key));
      if(!institutions.length&&!coauthors.length) continue;
      linked=true;
      const proof={w:peer.w,k:peer.k,group,name_rule:operation,institutions,coauthors};
      for(const key of institutions) record(affGroups,key,proof);
      for(const key of coauthors) record(teamGroups,key,proof);
      if(target.topic&&target.topic===peer.topic) topical=2;
      else if(target.topic_family&&target.topic_family===peer.topic_family) topical=Math.max(topical,1);
      if(target.year&&peer.year) {
        const gap=Math.abs(target.year-peer.year);
        temporal=Math.max(temporal,gap<=2?2:gap<=5?1:0);
      }
    }
    if(linked) witnesses.push(group);
  }

  const recurringTeam=Array.from(teamGroups).filter(pair=>pair[1].length>=2).sort();
  const recurringAff=Array.from(affGroups).filter(pair=>pair[1].length>=2).sort();
  let crossed=null;
  for(const teamProof of teamGroups.values()) {
    for(const affProof of affGroups.values()) {
      for(const a of teamProof) for(const b of affProof) {
        if(a.group!==b.group&&!crossed) crossed=[a,b];
      }
      if(crossed) break;
    }
    if(crossed) break;
  }
  const recurring=recurringTeam[0]||recurringAff[0];
  const proof=recurring?recurring[1]:crossed;
  const kind=recurringTeam.length?'recurring_distinctive_coauthor':
    recurringAff.length?'corroborating_institution_history':crossed?'coauthor_and_institution_on_separate_papers':null;
  const components={papers:3*Math.min(witnesses.length,2), recurring_coauthor:recurringTeam.length?4:0,
    institution_history:recurringAff.length?3:0,separate_signals:crossed?2:0,topic:topical,date:temporal};
  return {points:Object.values(components).reduce((a,b)=>a+b,0),components,publications:witnesses.length,
    duplicate,conflict,kind,proof};
}
return JSON.stringify(compareRow(JSON.parse(target),JSON.parse(history)));
