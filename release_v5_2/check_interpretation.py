"""Reproduce the descriptive checks in Sections 6.2, 7 and 15.5."""
import csv, json, math
from pathlib import Path
import numpy as np
from scipy.stats import binom, hypergeom
from engine_v2 import mi_plugin_and_mm
root = Path(__file__).resolve().parent / "source_inputs"
def walk(obj):
    if isinstance(obj,dict):
        if 'b_min_bpm' in obj:
            yield obj
        for v in obj.values():
            yield from walk(v)
subjects=json.loads((root/'bci/bci_real_application_v4.json').read_text())['subjects']
for decoder,target in [('primary',.99245538),('fbcsp',.98472214)]:
    pairs=[]
    for sid,record in subjects.items():
        path=root/'bci/predictions'/f"{record['subject']}_{decoder}_predictions.csv"
        with path.open() as f:
            rows=list(csv.DictReader(f))
        labels=sorted({r['true_class'] for r in rows})
        cm=np.zeros((4,4),dtype=int)
        for row in rows:
            cm[labels.index(row['true_class']),labels.index(row['predicted_class'])]+=1
        acc=cm.trace()/cm.sum()
        mi=mi_plugin_and_mm(cm)[1]
        matches=[r for r in walk(record) if abs(r['accuracy']-acc)<1e-10 and abs(r['b_min_bpm']-mi*60/8.043)<.001]
        assert len(matches)==1
        pairs.append((acc,matches[0]['b_min_bpm']))
    r=np.corrcoef(np.array(pairs).T)[0,1]
    print(decoder,len(pairs),r,r*r)
    assert abs(r-target)<1e-7
sim=root/'simulation'
p=.85
truth=math.log2(12)+p*math.log2(p)+(1-p)*math.log2((1-p)/11)
core=json.loads((sim/'table1.json').read_text())
for agent in ['memorizer','compositional']:
    mean=core[agent]['mi']['mean']
    print(agent,truth,mean,mean-truth)
    assert round(mean-truth,3)==.116
repair=json.loads((sim/'power_r.json').read_text())['cells']['0.2']
print('Repair',[(n,repair[n]['power']) for n in ['40','100']])
# Under the default Compositional policy, difficulty is shared by two
# conditionally independent Bernoulli decisions (error and abstention).
pe=.30*.25+.70*.05
a=(.30*.25*.60+.70*.05*.10)/pe
b=(.30*.75*.60+.70*.95*.10)/(1-pe)
N=150
power=0.
for n in range(1,N):
    weight=binom.pmf(n,N,pe)
    if weight<1e-16:
        continue
    # Rows index abstentions on errors, columns abstentions on correct trials.
    k=np.arange(n+1)[:,None]
    l=np.arange(N-n+1)
    h=hypergeom.pmf(k,N,k+l,n)
    # Condition on both margins. Each anti-diagonal has fixed total t.
    pv=np.empty_like(h)
    for t in range(N+1):
        i=np.arange(max(0,t-N+n),min(n,t)+1)
        q=h[i,t-i]
        assert abs(q.sum()-1)<1e-12
        pv[i,t-i]=(q[None,:]*(q[None,:]<=q[:,None]*(1+1e-12))).sum(axis=1)
    assert np.all((pv>=0)&(pv<=1+1e-12))
    pv=np.minimum(pv,1.)
    power+=weight*np.sum((pv<.05)*binom.pmf(k,n,a)*binom.pmf(l,N-n,b))
print('Error fraction, conditional abstention rates, U, two-sided Fisher power',pe,a,b,a-b,power)
assert abs(power-.414)<.0005
