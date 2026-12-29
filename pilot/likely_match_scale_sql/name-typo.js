const row = JSON.parse(payload);
const a = tokenized(row.a);
const b = tokenized(row.b);
const [left, right, shared] = removed(a.folded, b.folded);
if (left.length !== 1 || right.length !== 1 || !shared.some(full)) return 'unknown';
const x = Array.from(left[0]);
const y = Array.from(right[0]);
if (Math.min(x.length, y.length) < 5 || Math.abs(x.length - y.length) > 1) return 'unknown';
let i = 0, j = 0, edits = 0;
while (i < x.length && j < y.length) {
  if (x[i] === y[j]) { i++; j++; continue; }
  if (++edits > 1) return 'unknown';
  if (x.length >= y.length) i++;
  if (y.length >= x.length) j++;
}
return edits + (x.length-i) + (y.length-j) === 1 ? 'near' : 'unknown';
