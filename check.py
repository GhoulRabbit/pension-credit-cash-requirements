"""Verify the archival extract, main estimates and counterfactuals without importing the model."""
import csv, gzip, sys
from decimal import Decimal as D, getcontext
from pathlib import Path
from random import Random
getcontext().prec=32
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent
def table(name):
    with (root/'results'/(name+'.csv')).open(encoding='utf-8') as f:return list(csv.DictReader(f))
with gzip.open(root/'data'/'ledger.csv.gz','rt',encoding='ascii') as f:
    raw={r['ack']:r for r in csv.DictReader(f)}
assert len(raw)==40983
with (root/'data'/'yields.csv').open() as f:
    curve={(r['valuation_year'],int(r['maturity_years'])):D(r['percent']) for r in csv.DictReader(f)}
def disc(r,j):
    if j==0:return D(1)
    rate=curve[r['year'],j] if r['curve']=='1' else D(r['r1' if j<=4 else 'r2'])
    return 1/(1+rate/100)**j
def i(r,k):return int(r[k] or 0)
def balance(r):return i(r,'T')-i(r,'A')+i(r,'B')+i(r,'C')
def price(r):return sum(disc(r,j) for j in range(15))
core=[t for t in table('paired') if t['clean']=='1']
assert len(core)==166 and len({t['plan'] for t in core})==166
hits=negative=0
totals=[0]*6
for t in core:
    p,a,b=(raw[t['ack'+j]] for j in ('22','23','24'))
    assert p['plan']==a['plan']==b['plan'] and balance(p)<=0 and i(p,'S')==0
    for prior,r in [(p,a),(a,b)]:
        assert r['term']=='2' and not i(r,'inflow') and not i(r,'outflow')
        assert i(r,'B7')==i(prior,'B') and i(r,'C7')==i(prior,'C')
        assert i(r,'A')>=i(r,'T')>i(r,'A')-i(r,'B') and i(r,'x')>0
        assert i(r,'S')+i(r,'N')==i(r,'M')
        assert max(0,i(r,'M')-i(r,'x')-i(r,'u'))==i(r,'H')
        y=r['year'][-2:]
        assert int(t['relief'+y])==i(prior,'S')+i(r,'N')-i(r,'H')
    # Direct PV of the 14 old payments, each discounted separately.
    first=D(balance(a))/price(a)
    pv=sum(first*disc(b,j) for j in range(14))
    change=(D(balance(b))-pv)/price(b)
    assert abs(D(t['pred_delta24'])-change)<D('.0001')
    hits+=change*(i(b,'S')-i(a,'S'))>0
    negative+=i(b,'S')<i(a,'S')
    flow=[i(r,'O') for r in (a,b)]+[i(a,'N')-i(a,'H'),i(b,'N')+i(a,'S')-i(b,'H'),i(a,'S'),i(b,'S')-i(a,'S')]
    totals=[x+y for x,y in zip(totals,flow)]
assert totals==[2964506732,3082353507,2091718923,3170068784,872617452,-91841597]
assert hits==165 and negative==116
matched={r['plan']:r for r in core}
count=joint=sep=0
for t in table('paths'):
    q=matched[t['plan']]
    a,b=[raw[q['ack'+j]] for j in ('23','24')]
    assert not i(a,'C') and not i(b,'C') and i(a,'Y')==i(a,'H') and i(a,'x')==i(b,'B8')
    # Construct the two balance sheets explicitly before recomputing the four floors.
    grow=1+D(b['ret'])/100
    A0=i(b,'A')+grow*(i(a,'N')-i(a,'H'))
    B0=i(b,'B')+grow*i(a,'x')
    assert B0>=i(b,'x') and A0>=i(b,'T')>A0-B0
    s=D(i(a,'S'))
    h00=D(i(b,'N'))
    h10=h00+s
    h01=max(D(0),h00+(i(b,'T')-A0+B0)/price(b)-i(b,'x'))
    h11=max(D(0),h10+(balance(b)-sum(s*disc(b,j) for j in range(14)))/price(b)-i(b,'x'))
    J=h10-h11-h00+h01
    assert J>=s and abs(J-D(t['j']))<D('.0001')
    sep+=i(a,'N')-i(a,'H')+i(b,'N')+i(a,'S')-i(b,'H')
    joint+=i(a,'N')-i(a,'H')+i(b,'N')-i(b,'H')
    count+=1
assert (count,sep,joint,sep-joint)==(136,4596516995,3822484226,774032769)
# Independent randomized checks of signed old schedules, the four cash floors and bound endpoints.
rng=Random(20261216)
for _ in range(5000):
    v=[rng.uniform(.5,1) for j in range(14)]
    a=1+sum(v)
    w=v[-1]
    s=rng.uniform(.01,100)
    d=rng.uniform(.01,300)
    z=rng.uniform(-d+.001,200)
    n=rng.uniform(.01,300)
    x=rng.uniform(.01,500)
    h=(z-w*s)/a
    cut=lambda y:max(y-x,0)
    j=(n+s-cut(n+s+(d-(a-w)*s)/a))-(n-cut(n+(d+z)/a))
    assert s+min(0,h)-1e-8<=j<=s+max(h,0)+1e-8
    old=[rng.randrange(-2000,3000) for j in range(5)]
    new=rng.randrange(-2000,3000)
    old_charge=max(0,sum(old))
    used_charge=max(0,sum(old+[new]))
    assert abs((n+old_charge-cut(n+used_charge))-(min(x,n+used_charge)-(used_charge-old_charge)))<1e-8
print('PASS | 40,983 financial rows | 166 pairs | 165 sign matches | 136 paths | 5,000 synthetic cases')
print('Separate',sep,'joint',joint,'overlap',sep-joint)

