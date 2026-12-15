"""Legal mapping and sample construction. All face amounts are integer valuation-date dollars."""
import csv
from collections import defaultdict
from decimal import Decimal
import gzip
from pathlib import Path

BASE=Path(__file__).resolve().parent
PCTS={'eligible','ftap','aftap','r1','r2','r3','ret'}
IDS={'plan','sponsor','ack'}

class Filing:
    def __init__(self, row):
        self.present={k for k,v in row.items() if v!=''}
        for name,value in row.items():
            if name in IDS:
                var=value
            elif name in PCTS:
                x=Decimal(value or 0)*100
                assert x==int(x)
                var=int(x)
            else:
                var=int(value or 0)
            setattr(self,name,var)
        self.short=self.T-self.A+self.B+self.C
        self.switch=self.A>=self.T>self.A-self.B
        self.regular=(self.risk==self.special==self.waiverpv==self.wi==self.waiver==0
                      and self.A>=self.B+self.C and min(self.B,self.C,self.S)>=0
                      and self.has('S','T','A'))
        self.hclean=(self.hasH==1 and self.term==2 and self.inflow==self.outflow==0)
        self.reset=(self.has('S','V','A','B','C') and self.S==self.V==0 and self.short<=0)

    def has(self,*fields):
        return all(k in self.present for k in fields)

def read(data=BASE/'data'):
    panel=defaultdict(dict)
    with gzip.open(data/'ledger.csv.gz','rt',encoding='ascii',newline='') as f:
        for row in csv.DictReader(f):
            r=Filing(row)
            assert r.year not in panel[r.plan]
            panel[r.plan][r.year]=r
    curves={}
    with (data/'yields.csv').open(encoding='utf-8') as f:
        for r in csv.DictReader(f):
            curves[int(r['valuation_year']),int(r['maturity_years'])]=int(Decimal(r['percent'])*100)
    return panel,curves

def continuity(p,r):
    # The two subtotal columns on line 7 copy last year's line 13.
    return (r.year==p.year+1 and r.plan==p.plan and r.B7==p.B and r.C7==p.C
            and r.early==p.early)

def basic(p,r):
    return p.regular and r.regular and continuity(p,r)

def accounts(r):
    # A missing line 36 is usable only if the reported line 34 and 35 imply zero.
    return (r.has('N','M','O','S') and r.N>=0 and r.S>=0 and r.M>=0
            and 0<=r.u<=r.C and 0<=r.x<=r.B and r.O==r.u+r.x
            and (r.x==0 or r.u==r.C) and (r.O==0 or r.eligible>=8000)
            and r.M==r.N-r.excess+r.S and r.excess==min(r.N,max(0,-r.short))
            and r.H==max(r.M-r.O,0))

def usable(p,r):
    return basic(p,r) and accounts(r)

def exposed(p,r):
    return usable(p,r) and r.x>0 and r.switch

def clean(p,r):
    return p.hclean and r.hclean

def annuity(r,curves):
    if r.curve==1:
        rates=[0]+[curves[r.year,j] for j in range(1,15)]
    elif min(r.r1,r.r2)>0:
        rates=[r.r1]*5+[r.r2]*10
    else:
        return None
    values=[0.]
    for j,x in enumerate(rates):
        values.append(values[-1]+(1+x/10000)**(-j))
    return values

def measure(p,r):
    # Actual relative to no line 35 election, holding line 13 and all valuation inputs fixed.
    delta=r.S-p.S if r.x>0 and r.switch else 0
    m0=r.M-delta
    cap=r.M-r.H
    relief=m0-r.H
    assert relief==cap-delta
    return dict(key=r.plan,sponsor=r.sponsor,year=r.year,ack=r.ack,prev=p.ack,
                people=r.people,target=r.T,assets=r.A,credit=r.B,carry=r.C,normal=r.N,
                elected=r.O,prefunding=r.x,over=r.O-cap,effective=cap,
                s_prior=p.S,s=r.S,delta=delta,base_required=r.M,actual_floor=r.H,
                no_use=m0,relief=relief,
                after_carry=max(m0-r.C,0)-r.H,
                contribution=r.Y if r.has('Y') else None,
                fixed_payment=max(m0-r.Y,0)-max(r.H-r.Y,0) if r.has('Y') else None,
                screened_out=int(not clean(p,r)),switch=int(r.switch and r.x>0))

def independent(a,b,curves):
    # No 32a amounts in either prediction. Start from a legally extinguished schedule.
    aa,ab=annuity(a,curves),annuity(b,curves)
    s=a.short/aa[15]
    old=s*ab[14]
    change=(b.short-old)/ab[15]
    return dict(pred23=s,pv24=old,pred24=s+change,pred_delta24=change,
                break_even=ab[14]/aa[15],a23=aa[15],a24=ab[15],a24_14=ab[14])

def matched(p,a,b,curves):
    assert p.reset and exposed(p,a) and exposed(a,b)
    pred=independent(a,b,curves)
    q=dict(plan=b.plan,sponsor=b.sponsor,ack22=p.ack,**pred)
    for r,m in ((a,measure(p,a)),(b,measure(a,b))):
        for name,x in m.items():
            if name not in ('key','sponsor','year','prev'):
                q[name+str(r.year-2000)]=x
    q['err23']=a.S-q['pred23']
    q['err24']=b.S-q['pred24']
    q['maxerr']=max(abs(q['err23']),abs(q['err24']))
    q['signed_match']=int(q['pred_delta24']*q['delta24']>0)
    q['h3']=int(p.hasH==a.hasH==b.hasH==1)
    q['clean']=int(clean(p,a) and clean(a,b))
    q['term']=int(any(r.term==1 for r in (p,a,b)))
    q['moves']=int(any(r.inflow or r.outflow for r in (p,a,b)))
    q['reported_h']=int(a.has('H') and b.has('H'))
    q['no_carry']=int(a.C==b.C==0)
    q['rates']=int(a.curve==1 or b.curve==1)
    q['recurring']=int(a.B8==p.x and b.B8==a.x and a.C8==p.u and b.C8==a.u)
    q['pv_match']=int(abs(a.V-a.short)<=3 and abs(b.V-b.short)<=3)
    q['line37']=int(a.has('Y') and b.has('Y') and a.Y==a.contrib and b.Y==b.contrib)
    q['zero_paid']=int(q['line37'] and a.Y==b.Y==0)
    q['paid23']=a.Y if a.has('Y') else 0
    q['paid24']=b.Y if b.has('Y') else 0
    # Rotation of the liability, asset, and credit stocks at the current annuity factor.
    comp=dict(liability=b.T-a.T,assets=a.A-b.A,prior_use=-b.B8-b.C8,
              returns=b.iB+b.iC,new_credits=b.add,retired=-b.redC-b.redB)
    comp['residual']=b.short-a.short-sum(comp.values())
    comp['roll']=a.short-q['pv24']
    q.update({'part_'+z:w/q['a24'] for z,w in comp.items()})
    assert abs(sum(q['part_'+z] for z in comp)-q['pred_delta24'])<.001
    return q

