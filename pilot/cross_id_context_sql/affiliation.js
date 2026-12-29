const markers = new Set(__MARKERS__);
const stop = new Set(__STOP__);
const generic = new Set(__GENERIC__);

// BigQuery's JavaScript regex engine does not support Unicode property escapes.
function ranges(encoded) {
  let previous = -1;
  return encoded.split(',').map(pair => {
    const parts = pair.split(':');
    const start = previous + 1 + parseInt(parts[0], 16);
    previous = start + parseInt(parts[1], 16);
    return [start, previous];
  });
}
const letter = ranges(__LETTER_RANGES__);
const number = ranges(__NUMBER_RANGES__);

function contains(table, point) {
  let low = 0;
  let high = table.length - 1;
  while (low <= high) {
    const middle = Math.floor((low + high) / 2);
    const interval = table[middle];
    if (point < interval[0]) high = middle - 1;
    else if (point > interval[1]) low = middle + 1;
    else return true;
  }
  return false;
}

function words(value, includeNumbers) {
  const tokens = [];
  let token = '';
  for (const ch of value) {
    const point = ch.codePointAt(0);
    if (contains(letter, point) || (includeNumbers && contains(number, point))) {
      token += ch;
    } else if (token) {
      tokens.push(token);
      token = '';
    }
  }
  if (token) tokens.push(token);
  return tokens;
}

function distinctive(tokens, exclusions) {
  return new Set(tokens.filter(w => Array.from(w).every(ch => contains(letter, ch.codePointAt(0)))
    && !exclusions.has(w)));
}

const keys = new Set();
for (const affiliation of affiliations) {
  const tokens = words(affiliation.raw, true);
  if (tokens.filter(w => Array.from(w).some(ch => contains(letter, ch.codePointAt(0)))).length >= 4) {
    if (tokens.some(w => markers.has(w)) && distinctive(tokens, stop).size >= 2) {
      keys.add('raw:' + tokens.join(' '));
    }
    for (let i = 0; i + 5 <= tokens.length; i++) {
      const phrase = tokens.slice(i, i + 5);
      if (phrase.some(w => markers.has(w)) && distinctive(phrase, stop).size >= 2) {
        keys.add('phrase:' + phrase.join(' '));
      }
    }
  }
  for (const component of affiliation.components) {
    const parts = words(component, false);
    if (parts.length >= 2 && parts.length <= 8 && (markers.has(parts[0]) || markers.has(parts[parts.length - 1]))
        && parts.some(w => Array.from(w).length >= 3 && !generic.has(w))) {
      keys.add('component:' + parts.join(' '));
    }
  }
}
return Array.from(keys).sort();
