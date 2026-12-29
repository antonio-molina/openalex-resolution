const a=left_names.map(tokenized), b=right_names.map(tokenized)
let compatibleComparison=false, uncertain=false
for (const x of a) for (const y of b) {
  const verdict=compareName(x,y)
  if (verdict==='conflict') return 'conflict'
  if (compatible(verdict)) compatibleComparison=true
  else uncertain=true
}
if (!compatibleComparison) return 'unknown'
return require_all && uncertain?'unknown':'compatible'
