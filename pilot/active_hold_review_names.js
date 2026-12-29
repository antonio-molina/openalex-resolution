const names=payload.map(tokenized)
let unclear=null
let variants={}
for(let i=0;i<names.length;i++){
  for(let j=i;j<names.length;j++){
    const verdict=compareName(names[i],names[j])
    if(verdict==='conflict') return {state:'incompatible',a:i,b:j,operations:[]}
    if(verdict==='unknown'&&unclear===null) unclear={state:'uncertain',a:i,b:j,operations:[]}
    if(i!==j&&compatible(verdict)) variants[verdict]=true
  }
}
return unclear||{state:'compatible',a:0,b:names.length>1?1:0,operations:Object.keys(variants).sort()}
