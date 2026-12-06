"""Pilot only (PROJECT_LOG 2, PILOT_SCREEN.md): where each gold value appears in the BioC text. Run from data/."""
import json,re,sys
def load(pmcid):
    d=json.load(open('fulltext/%s.json'%pmcid));d=d[0] if isinstance(d,list) else d
    ps=[]
    for p in d['documents'][0]['passages']:
        t=p['infons'].get('type','');sec=p['infons'].get('section_type','')
        if sec in('REF','REFERENCES') or t=='ref':continue
        loc='table' if t.startswith('table') and 'caption' not in t else ('caption' if 'caption' in t else 'body')
        ps.append((loc,p.get('text','')))
    return ps
def variants(v):
    v=v.strip()
    if not v:return []
    x=float(v);out={v}
    for nd in(0,1,2):out.add(f'{abs(x):.{nd}f}')
    return sorted(out,key=len,reverse=True)
def find(ps,pats):
    hits=[]
    for loc,t in ps:
        for pat in pats:
            for m in re.finditer(pat,t,re.I):
                hits.append((loc,t[max(0,m.start()-60):m.end()+60].replace('\n',' ')));break
    return hits
res=[]
for r in json.load(open('pilot10.json')):
    ps=load(r['pmcid']);row={'pmid':r['pubmed_id'],'compound':r['compound_name']}
    row['compound_hit']=sorted({l for l,_ in find(ps,[re.escape(r['compound_name'])])})
    dnum=re.findall(r'[\d.]+\s*(?:[µu]M|mM|nM|ppm|mg/kg|mg/ml|%|g/l)',r['dosage'],re.I)
    row['dosage']=r['dosage'];row['dosage_hit']=sorted({l for l,_ in find(ps,[re.escape(d).replace(r'\ ',r'\s*') for d in dnum])}) if dnum else 'n/a'
    for f in('avg','max'):
        v=r[f+'_lifespan_change_percent'];row[f]=v
        if not v.strip():row[f+'_hit']='gold empty';continue
        pats=[r'(?<![\d.])'+re.escape(s)+r'\s*%' for s in variants(v)]
        h=find(ps,pats);row[f+'_hit']=sorted({l for l,_ in h}) or 'NOT FOUND'
        row[f+'_ctx']=h[:2]
    res.append(row)
json.dump(res,open('pilot10_screen.json','w'),indent=1,ensure_ascii=False)
for x in res:
    print(x['pmid'],x['compound'],'| cmpd',x['compound_hit'],'| dose',x['dosage'],x['dosage_hit'],'| avg',x['avg'],x['avg_hit'],'| max',x['max'],x['max_hit'])
