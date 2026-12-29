"""Generate temporary SQL UDFs from the shared Unicode data and reviewed JS."""
from functools import lru_cache
import json
from pathlib import Path
import unicodedata

DIR=Path(__file__).parent


def packed_integers(values):
    alphabet='0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_'
    output=[]
    for value in values:
        while value>=32:
            output.append(alphabet[32+(value&31)])
            value >>= 5
        output.append(alphabet[value])
    return ''.join(output)


@lru_cache(maxsize=1)
def name_source():
    fold={}
    scripts=[]
    kinds=[]
    last_kind=-1
    script_ids={}
    for point in range(0x110000):
        char=chr(point)
        if char.casefold()!=char.lower():
            fold[char]=char.casefold()
        code=unicodedata.category(char)
        kind=(1 if code.startswith('L') else 2 if code.startswith('M') else
              3 if code=='Nd' else 4 if code.startswith('N') else 0)
        if kind!=last_kind:
            kinds.append((point,kind))
            last_kind=kind
        if kind==1:
            group=unicodedata.name(char,'').split(' ',1)[0]
            script=script_ids.setdefault(group,len(script_ids)+1)
            if not scripts or scripts[-1][1]!=script:
                scripts.append((point,script))

    def encode(entries):
        previous=0
        values=[]
        for point,code in entries:
            values.extend((point-previous,code))
            previous=point
        return packed_integers(values)

    return ((DIR/'provisional_seed_scale_name.js').read_text()
            .replace('__CASEFOLD__',json.dumps(fold,ensure_ascii=True,separators=(',',':')))
            .replace('__SCRIPTS__',json.dumps(encode(scripts)))
            .replace('__KINDS__',json.dumps(encode(kinds)))
            .replace('__LATIN__',str(script_ids['LATIN'])))


def udfs():
    name=name_source()
    scoring=(DIR/'provisional_seed_scale_score.js').read_text()
    guard="""const parsed = names.map(tokenized)
return wanted.filter(i=>parsed.some((name,j)=>i!==j&&compatible(compareName(parsed[i],name))))
"""
    input_row=("STRUCT<w FLOAT64,k FLOAT64,y FLOAT64,ref STRING,size FLOAT64,account STRING,\n"
               "name STRING,doi STRING,guard BOOL,affiliations ARRAY<STRING>,\n"
               "team ARRAY<STRUCT<name STRING,block STRING,account STRING,frequency FLOAT64>>>")
    result=("STRUCT<redirects ARRAY<STRUCT<old_ref STRING,survivor STRING,lw FLOAT64,lk FLOAT64,"
            "rw FLOAT64,rk FLOAT64,aff STRING,team STRING,aff_left FLOAT64,aff_right FLOAT64,coauthor STRING,op STRING>>,\n"
            "rejected ARRAY<STRUCT<reason STRING,n FLOAT64>>,examples ARRAY<STRUCT<why STRING,ref_a STRING,ref_b STRING>>,\n"
            "cluster_count FLOAT64,participants FLOAT64,moved FLOAT64,profile_count FLOAT64>")
    quotes="'''"
    return {
        '17name_guard_native_udf':f"CREATE TEMP FUNCTION name_guard_native(names ARRAY<STRING>,wanted ARRAY<FLOAT64>)\n"
                            f"RETURNS ARRAY<FLOAT64> LANGUAGE js AS r{quotes}\n{name}\n{guard}{quotes}\n",
        '21score_native_udf':f"CREATE TEMP FUNCTION seed_score_native(payload ARRAY<{input_row}>,keepRejections BOOL)\n"
                      f"RETURNS {result} LANGUAGE js AS r{quotes}\n{name}\n{scoring}\n"
                      f"return score(payload,keepRejections)\n{quotes}\n",
    }
