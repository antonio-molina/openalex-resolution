const foldOverrides = __CASEFOLD__;
const scriptData = __SCRIPTS__;
const kindData = __KINDS__;
const latin = __LATIN__;
const alphabet='0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_'
let scriptRanges=null, kindRanges=null

function decodeRanges(text) {
  const values=[], codes=[]
  let point=0, value=0, scale=1, field=0
  for(let i=0;i<text.length;i++) {
    const n=alphabet.indexOf(text[i])
    value+=(n&31)*scale
    if(n>=32) {scale*=32; continue}
    if(field===0) {point+=value; values.push(point)}
    else codes.push(value)
    field=1-field
    value=0; scale=1
  }
  return [values,codes]
}

function codeAt(point,ranges) {
  const offsets=ranges[0], codes=ranges[1]
  let low=0,high=offsets.length-1
  while(low<=high) {
    const mid=(low+high)>>1
    if(offsets[mid]<=point) low=mid+1
    else high=mid-1
  }
  return high<0?0:codes[high]
}

function kindOf(char) {
  const p=char.codePointAt(0)
  if(p<128) return /[A-Za-z]/.test(char)?1:/[0-9]/.test(char)?3:0
  if(!kindRanges) kindRanges=decodeRanges(kindData)
  return codeAt(p,kindRanges)
}

function scriptOf(char) {
  const p=char.codePointAt(0)
  if(p<128) return latin
  if(!scriptRanges) scriptRanges=decodeRanges(scriptData)
  return codeAt(p,scriptRanges)
}

function norm(raw) {
  const source=raw||''
  const folded=/^[\x00-\x7f]*$/.test(source)?source.toLowerCase():
    Array.from(source.normalize('NFKC'), c=>foldOverrides[c]||c.toLowerCase()).join('')
  return folded.replace(/[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+/g,' ')
    .replace(/^ | $/g,'')
}

function full(token) { return Array.from(token).length>=2 }

function words(text,decimal) {
  if(/^[\x00-\x7f]*$/.test(text)) return text.match(decimal?/[a-z0-9]+/g:/[a-z]+/g)||[]
  const out=[]
  let token=''
  for(const char of text) {
    const code=kindOf(char)
    if(code===1||code===4||(decimal&&code===3)) token+=char
    else if(token) {out.push(token); token=''}
  }
  if(token) out.push(token)
  return out
}

function parsedNative(raw) {
  if(typeof raw!=='string'||raw[0]!=='[') return null
  try {
    const candidate=JSON.parse(raw)
    if(Array.isArray(candidate)&&candidate.length===3&&candidate.every(x=>typeof x==='string')) return candidate
  } catch(error) {}
  return null
}

function original(raw) {
  const value=parsedNative(raw)
  return value?value[0]:raw
}

function tokenized(raw) {
  const native=parsedNative(raw)
  const clean=native?native[1]:norm(raw)
  const text=clean.replace(/[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+/g,' ')
    .replace(/^ | $/g,'')
  const exact=words(text,false)
  const isAscii=/^[\x00-\x7f]*$/.test(text)
  const decomposed=isAscii?text:native?native[2]:text.normalize('NFD')
  const folded=isAscii?exact:words(Array.from(decomposed).filter(c=>kindOf(c)!==2).join(''),false)
  const scripts=new Set()
  for(const token of folded) for(const char of token) if(kindOf(char)===1) scripts.add(scriptOf(char))
  return {text,exact,folded,sorted:folded.slice().sort(),scripts:Array.from(scripts).sort(),
          exactFull:exact.filter(full).length,foldedFull:folded.filter(full).length}
}

function equal(a,b) { return a.length===b.length && a.every((x,i)=>x===b[i]) }

function removed(a,b) {
  const right=b.slice(), left=[], shared=[]
  for (const token of a) {
    const i=right.indexOf(token)
    if(i<0) left.push(token)
    else { right.splice(i,1); shared.push(token) }
  }
  return [left,right,shared]
}

function initialFits(left,right,shared) {
  if(shared.filter(full).length<2) return false
  const rest=right.slice()
  for (const token of left) {
    if(full(token)) return false
    const i=rest.findIndex(p=>full(p)&&p.startsWith(token))
    if(i<0) return false
    rest.splice(i,1)
  }
  return true
}

function compareName(a,b) {
  if(!a.exact.length||!b.exact.length) return 'unknown'
  if(a.exactFull>=2&&equal(a.exact,b.exact)) return a.text===b.text?'normalized_name':'punctuation'
  if(a.foldedFull>=2&&equal(a.folded,b.folded)) return 'diacritics'
  if(a.foldedFull>=2&&equal(a.sorted,b.sorted)) return 'token_order'
  const [unA,unB,shared]=removed(a.folded,b.folded)
  if(initialFits(unA,unB,shared)||initialFits(unB,unA,shared)) return 'initials_or_omitted_tokens'
  // The edit-distance branch in compatible_names.py returns unknown, as does this fallback.
  if(!shared.length&&a.folded.length>=2&&b.folded.length>=2&&
     a.foldedFull===a.folded.length&&b.foldedFull===b.folded.length&&equal(a.scripts,b.scripts)) return 'conflict'
  return 'unknown'
}

function compatible(result) { return result!=='unknown'&&result!=='conflict' }
