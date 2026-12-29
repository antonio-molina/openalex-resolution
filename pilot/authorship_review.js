'use strict';

const $ = id => document.getElementById(id);
let data, active, dirty = false, saving = false, reviewerName = '';

function el(tag, text, props = {}) {
  const node = Object.assign(document.createElement(tag), props);
  if (text !== undefined) node.textContent = text;
  return node;
}

function safeLink(url, label) {
  try {
    const link = new URL(url);
    if (link.protocol === 'https:' || link.protocol === 'http:') {
      return el('a', label, {href: link.href, target: '_blank', rel: 'noopener noreferrer'});
    }
  } catch { /* Missing or malformed source link. */ }
  return el('span', label);
}

function workLink(work) {
  const doi = work.doi && (/^10\./.test(work.doi) ? 'https://doi.org/' + work.doi : work.doi);
  return safeLink(doi || work.work_id, work.title || work.work_id);
}

function details(rows) {
  const list = el('dl');
  for (const [label, value] of rows) list.append(el('dt', label), el('dd', value || 'Missing'));
  return list;
}

function listOf(items, ordered = false) {
  const list = el(ordered ? 'ol' : 'ul');
  for (const item of items) {
    const row = el('li');
    row.append(item);
    list.append(row);
  }
  return list;
}

function paperCard(item) {
  const section = el('section');
  const paper = item.paper;
  const title = el('h2');
  title.append(workLink(paper));
  section.append(title, details([
    ['Publication date', paper.date], ['Venue', paper.venue], ['DOI', paper.doi],
    ['Work ID', paper.work_id], ['Source version', item.source_updated_at],
    ['Byline position', String(item.author_offset + 1)],
  ]), el('h3', 'Raw author data'), details([
    ['Name', item.raw_author.name], ['ORCID', item.raw_author.orcid], ['OpenAlex author ID', item.raw_author.seed],
  ]), el('h3', 'Raw affiliation strings'));
  section.append(item.raw_affiliations.length ?
    listOf(item.raw_affiliations.map(value => value || 'Missing string')) : el('p', 'No raw affiliation recorded.'));
  if (item.review_flags?.length) {
    section.append(el('p', `Review flags · ${item.review_flags.map(x => x.replaceAll('_', ' ')).join(', ')}`, {className:'meta'}));
  }
  return section;
}

function affiliation(item) {
  const group = el('div');
  const label = item.name || item.institution_id || 'Unknown institution';
  const date = item.first_observed || item.last_observed ?
    `Observed ${item.first_observed || 'unknown'} to ${item.last_observed || 'unknown'}` :
    item.start || item.end ? `${item.start || 'Unknown start'} to ${item.end || 'unknown end'}` : '';
  group.append(safeLink(item.url || (item.institution_id && 'https://openalex.org/' + item.institution_id), label),
    el('div', [item.department, item.role, date, item.source].filter(Boolean).join(' · '), {className:'meta'}));
  return group;
}

function profileCard(profile, choose, available) {
  const card = el('article');
  card.append(el('h3', profile.name || 'Unnamed profile'),
    details([['ORCID', profile.orcid], ['Aliases', profile.aliases?.join(', ')],
      ['Profile reference', profile.profile_ref], ['State', profile.state?.replaceAll('_', ' ')],
      ['Candidate evidence', profile.reasons?.join(' · ')]]),
    el('h3', 'Recent works'));
  if (profile.dated_works < profile.works_count) {
    card.append(el('p', `Publication dates are known for ${profile.dated_works} of ${profile.works_count} assigned works. Recency is partial.`, {className:'meta'}));
  }
  card.append(profile.works.length ? listOf(profile.works.map(work => {
    const result = el('div');
    result.append(workLink(work), el('div', work.date || 'Publication date unavailable', {className:'meta'}));
    return result;
  }), true) : el('p', 'No assigned works in the batch.'));
  card.append(el('h3', 'Affiliations'), profile.affiliations.length ?
    listOf(profile.affiliations.map(affiliation)) : el('p', 'No affiliation evidence in the batch.'));
  if (available) {
    const button = el('button', 'Assign to this profile', {type:'button'});
    button.setAttribute('aria-pressed', 'false');
    button.onclick = () => choose(profile, button);
    card.append(button);
  }
  return card;
}

function queue() {
  const found = $('filter').value.toLowerCase();
  const matches = data.cases.filter(c => [c.raw_author.name, c.paper.title, c.paper.doi, c.paper.work_id]
    .some(field => field?.toLowerCase().includes(found)));
  $('progress').textContent = `${Object.keys(data.decisions).length} of ${data.cases.length} saved`;
  $('queue').replaceChildren(...matches.map(item => {
    const name = item.raw_author.name || 'Unnamed author';
    const button = el('button', `${name} · ${data.decisions[item.case_id] ? 'Saved' : item.paper.date || item.paper.work_id}`,
      {type:'button', disabled:saving});
    button.setAttribute('aria-current', item.case_id === active?.case_id);
    button.onclick = () => {
      if (!dirty || confirm('Discard unsaved changes for this authorship?')) show(item);
    };
    return button;
  }));
}

function show(item) {
  active = item;
  dirty = false;
  queue();
  const saved = data.decisions[item.case_id];
  const stale = data.stale[item.case_id];
  const available = !saved;
  const candidates = el('div', undefined, {id:'candidates'});
  const view = $('view');
  const provisional = item.automation_review;
  const paper = paperCard(item);
  if (provisional) paper.append(el('p', provisional.explanation));
  view.replaceChildren(paper, el('h2', 'Candidate profiles'), candidates);
  if (!item.candidates.length) candidates.append(el('p', 'No candidate profiles in this batch.'));
  let choice, choiceButton;
  const form = el('form');
  const separateAction = provisional ? 'Confirm the separate profile' : 'Create a new profile';
  const selection = el('p', provisional ? 'Select a candidate or confirm the separate profile.'
    : 'Select a candidate or create a new profile.');
  const newProfile = el('button', separateAction, {type:'button'});
  newProfile.setAttribute('aria-pressed', 'false');
  const reviewer = el('input', undefined, {id:'reviewer', value:reviewerName, maxLength:120, required:true});
  const rationale = el('textarea', undefined, {id:'rationale', maxLength:3000, required:true});
  const save = el('button', 'Save decision', {className:'primary', type:'submit', disabled:true});
  const status = el('p', undefined, {id:'status', role:'status'});
  function choose(profile, button) {
    if (saving) return;
    choiceButton?.setAttribute('aria-pressed', 'false');
    choiceButton = button;
    button.setAttribute('aria-pressed', 'true');
    choice = {action:profile ? 'assign_candidate' : 'create_profile', profile_ref:profile?.profile_ref ?? null};
    selection.textContent = profile ? `Selected profile · ${profile.name || profile.profile_ref}` : `Selected · ${separateAction}`;
    save.disabled = false;
    dirty = true;
  }
  for (const profile of item.candidates) candidates.append(profileCard(profile, choose, available));
  if (saved) {
    const section = el('section');
    const chosen = item.candidates.find(c => c.profile_ref === saved.profile_ref);
    section.append(el('h2', 'Saved decision'), details([
      ['Assignment', saved.action === 'create_profile' ? 'New profile' : chosen?.name || 'Existing profile'],
      ['Profile reference', saved.profile_ref], ['Reviewer', saved.reviewer],
      ['Saved time', saved.saved_at], ['Rationale', saved.rationale],
    ]));
    view.append(section);
    return;
  }
  if (stale) {
    view.append(el('p', `Evidence changed since the previous assignment to ${stale.profile_ref}. Previous rationale: ${stale.rationale}`, {className:'legend'}));
  }
  newProfile.onclick = () => choose(null, newProfile);
  form.append(el('h2', 'Assignment decision'), newProfile, selection,
    el('label', 'Reviewer', {htmlFor:'reviewer'}), reviewer,
    el('label', 'Rationale', {htmlFor:'rationale'}), rationale, save, status);
  view.append(form);
  form.oninput = () => {dirty = true;};
  form.onsubmit = async event => {
    event.preventDefault();
    if (!choice || saving) return;
    saving = true;
    save.disabled = true;
    reviewer.disabled = rationale.disabled = true;
    queue();
    try {
      const response = await fetch('/api/decision', {
        method:'POST', headers:{'Content-Type':'application/json', 'X-Review-Token':data.token},
        body:JSON.stringify({...choice, case_id:item.case_id, evidence_sha256:item.evidence_sha256,
          reviewer:reviewer.value, rationale:rationale.value, supersedes:stale?.decision_id ?? null}),
      });
      const result = await response.json();
      if (!response.ok) throw Error(result.error);
      reviewerName = reviewer.value;
      data.decisions[item.case_id] = result;
      saving = false;
      show(item);
    } catch (error) {
      status.textContent = error.message;
    } finally {
      saving = false;
      save.disabled = false;
      reviewer.disabled = rationale.disabled = false;
      queue();
    }
  };
}

$('filter').oninput = () => {if (data) queue();};
window.addEventListener('beforeunload', event => {if (dirty) event.preventDefault();});
fetch('/api/review').then(response => {
  if (!response.ok) throw Error('Could not load the review batch.');
  return response.json();
}).then(result => {
  data = result;
  $('batch').textContent = result.batch_id;
  if (result.cases.length) show(result.cases.find(c => !result.decisions[c.case_id]) || result.cases[0]);
  else {queue(); $('view').textContent = 'No ambiguous authorships in this batch.';}
}).catch(error => {$('view').textContent = error.message;});
