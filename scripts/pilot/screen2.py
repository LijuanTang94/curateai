"""Pilot only: locate gold lifespan numbers in the pilot papers, allowing rounding. Run from data/."""
import json,os,re,itertools
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'screen.py')).read().split('res=[]')[0])
NUM=re.compile(r'(?<![\w.])-?\d+(?:\.\d+)?(?![\w.])')
def locate(ps,gold,cmpd):
    g=float(gold);tol=0.06 if '.' in gold else 0.51
    out=set()
    for loc,t in ps:
        nums=[float(x) for x in NUM.findall(t)]
        # verbatim number (with or without %)
        if any(abs(abs(n)-abs(g))<1e-9 for n in nums) and re.search(r'lifespan|life span|survival|life expectancy|longevity',t,re.I):
            out.add(loc+':number')
        # ratio form 1+g/100
        r=1+g/100
        if any(abs(n-r)<0.006 for n in nums if 0<n<5 and '.' in str(n)):out.add(loc+':ratio')
        # computed from two means in same passage
        if re.search(r'lifespan|life span|survival|days|life expectancy',t,re.I):
            big=[n for n in nums if n>=3][:60]
            for a,b in itertools.permutations(big,2):
                if abs((b-a)/a*100-g)<=tol:out.add(loc+':computed');break
    return sorted(out)
res=[]
for r in json.load(open('pilot10.json')):
    ps=load(r['pmcid']);row=[r['pubmed_id'],r['compound_name'][:22]]
    for f in('avg','max'):
        v=r[f+'_lifespan_change_percent'].strip()
        row.append(f+'='+(v or '-')+' '+(str(locate(ps,v,r['compound_name'])) if v else 'gold empty'))
    print(' | '.join(row))
