const block = JSON.parse(payload);
const profiles = block.profiles;
const decline = (reason) => JSON.stringify({reason, clusters: []});
const byName = new Map();
const comparisonCache = new Map();

function nameVerdict(a, b) {
  const key = JSON.stringify(a < b ? [a, b] : [b, a]);
  if (!comparisonCache.has(key)) {
    if (!byName.has(a)) byName.set(a, tokenized(a));
    if (!byName.has(b)) byName.set(b, tokenized(b));
    comparisonCache.set(key, compareName(byName.get(a), byName.get(b)));
  }
  return comparisonCache.get(key);
}

function conflict(names) {
  for (let i = 0; i < names.length; i++) {
    for (let j = i + 1; j < names.length; j++) {
      if (nameVerdict(names[i], names[j]) === 'conflict') return true;
    }
  }
  return false;
}

function cleanDoi(value) {
  return typeof value === 'string' && value.length <= 300 && /^10\.\d{4,9}\/\S+$/.test(value) ? value : null;
}

function position(row) {
  return {w: row.w, k: row.k, ts: row.ts, name: row.name, doi: cleanDoi(row.doi)};
}

function overlap(left, right) {
  return left.some(value => right.has(value));
}

const postingWorks = new Set();
const accountNames = new Set();
let postingCount = 0;
for (const p of profiles) {
  if (p.n !== p.members.length) return decline('incomplete_profile_history');
  p.accountRows = p.members.filter(r => r.account === block.account);
  p.names = Array.from(new Set(p.members.map(r => r.name).filter(Boolean)));
  p.workSet = new Set(p.members.map(r => r.w));
  p.doiSet = new Set(p.members.map(r => cleanDoi(r.doi)).filter(Boolean));
  if (p.accountRows.length !== p.postings) return decline('incomplete_account_postings');
  if (conflict(p.names)) return decline('account_touches_conflicting_profile');
  for (const row of p.accountRows) {
    if (postingWorks.has(row.w)) return decline('account_repeated_on_work');
    postingWorks.add(row.w);
    if (row.name) accountNames.add(row.name);
    postingCount++;
  }
}
if (postingCount !== block.postings || profiles.length !== block.refs) return decline('incomplete_account_postings');
if (conflict(Array.from(accountNames))) return decline('account_has_clear_name_conflict');
if (profiles.some(p => p.repeated)) return decline('account_has_held_or_repeated_history');

const eligible = profiles.filter(p => p.workSet.size === p.n);
const provisional = eligible.filter(p => p.state === 'provisional');
const established = eligible.filter(p => p.state === 'grouped');
const cache = new Map();

function direct(left, right) {
  const key = left.ref + '|' + right.ref;
  if (cache.has(key)) return cache.get(key);
  let result = null;
  if (!overlap(Array.from(left.workSet), right.workSet) && !overlap(Array.from(left.doiSet), right.doiSet) &&
      !left.names.some(a => right.names.some(b => nameVerdict(a, b) === 'conflict'))) {
    let best = '';
    for (const a of left.accountRows) {
      for (const b of right.accountRows) {
        const operation = nameVerdict(a.name, b.name);
        if (!compatible(operation)) continue;
        const key = [Number(Boolean(cleanDoi(a.doi) && cleanDoi(b.doi))), a.published || '', b.published || ''].join('|');
        if (result === null || key > best) {
          best = key;
          result = {left: position(a), right: position(b), operation};
        }
      }
    }
  }
  cache.set(key, result);
  return result;
}

const neighbors = new Map(provisional.map(p => [p.ref, []]));
for (let i = 0; i < provisional.length; i++) {
  for (let j = i + 1; j < provisional.length; j++) {
    const a = provisional[i];
    const b = provisional[j];
    if (direct(a, b)) {
      neighbors.get(a.ref).push(b);
      neighbors.get(b.ref).push(a);
    }
  }
}

const components = [];
const seen = new Set();
let bridges = 0;
for (const start of provisional) {
  if (seen.has(start.ref)) continue;
  const component = [start];
  seen.add(start.ref);
  for (let i = 0; i < component.length; i++) {
    for (const p of neighbors.get(component[i].ref)) {
      if (!seen.has(p.ref)) {
        seen.add(p.ref);
        component.push(p);
      }
    }
  }
  if (component.some(p => neighbors.get(p.ref).length !== component.length - 1)) {
    bridges++;
    continue;
  }
  component.sort((a, b) => b.n - a.n || (a.ref < b.ref ? -1 : 1));
  const options = [];
  let partial = false;
  for (const target of established) {
    let hits = 0;
    for (const p of component) if (direct(p, target)) hits++;
    if (hits === component.length) options.push(target);
    else if (hits) partial = true;
  }
  components.push({members: component, target: options.length === 1 && !partial ? options[0] : null,
                   competing: options.length > 1 || partial});
}

const targetCounts = new Map();
for (const c of components) {
  if (c.target) targetCounts.set(c.target.ref, (targetCounts.get(c.target.ref) || 0) + 1);
}
const clusters = [];
let competing = 0;
for (const c of components) {
  const establishedTarget = c.target && targetCounts.get(c.target.ref) === 1;
  if (c.competing || (c.target && !establishedTarget)) competing++;
  const target = establishedTarget ? c.target : c.members[0];
  const routes = c.members.filter(p => p.ref !== target.ref)
    .map(p => ({source: p.ref, n: p.n, proof: direct(p, target)}));
  if (routes.some(r => !r.proof)) return decline('missing_direct_route_proof');
  if (routes.length) clusters.push({target: target.ref, target_n: target.n,
     state: target.state, routes});
}
const reason = clusters.length ? 'proposed' : bridges ? 'provisional_component_has_an_unsupported_bridge' :
  competing ? 'competing_established_targets' : 'no_supported_component';
return JSON.stringify({reason, clusters, bridges, competing});
