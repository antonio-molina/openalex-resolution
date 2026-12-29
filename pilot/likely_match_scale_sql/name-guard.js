const row = JSON.parse(payload);
const left = (row.a || []).map(tokenized);
const right = (row.b || []).map(tokenized);
if (left.length === 0 || right.length === 0) return 'unknown';
let supported = false;
for (const a of left) {
  for (const b of right) {
    const verdict = compareName(a, b);
    if (verdict === 'conflict') return 'conflict';
    if (compatible(verdict)) supported = true;
  }
}
return supported ? 'compatible' : 'unknown';
