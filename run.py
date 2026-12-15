"""Run the analysis and write numerical exhibits. No network access or third-party packages."""
import argparse
from collections import Counter
import csv
from pathlib import Path
from statistics import median
from model import BASE, accounts, annuity, basic, clean, continuity, exposed, matched, measure, read, usable
from paths import coupled, path

def write(p,rows):
    assert rows,p
    with p.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        for r in rows:
            w.writerow({k:format(v,'.6f') if isinstance(v,float) else v for k,v in r.items()})

def total(rows,key):
    return sum(t[key] for t in rows if t[key] is not None)

def annual(panel):
    outcomes,summary,counts,controls=[],[],[],[]
    for year in (2023,2024):
        group=[(g[year-1],g[year]) for g in panel.values() if year-1 in g and year in g]
        stages=[('adjacent',lambda p,r:True),('regular',lambda p,r:p.regular and r.regular),
                ('continuous',continuity),('reconciled',lambda p,r:accounts(r)),
                ('clean_H',clean),('users',lambda p,r:r.O>0),('switch',exposed)]
        sample=group
        for desc,fn in stages:
            sample=[(p,r) for p,r in sample if fn(p,r)]
            counts.append(dict(year=year,stage=desc,n=len(sample),elected=sum(r.O for _,r in sample)))
        for label,select in [
            ('users',lambda p,r:r.O>0 and clean(p,r)),
            ('exposed',lambda p,r:exposed(p,r) and clean(p,r)),
            ('other',lambda p,r:r.O>0 and not exposed(p,r) and clean(p,r)),
            ('broad',exposed)]:
            h=[measure(p,r) for p,r in group if usable(p,r) and select(p,r)]
            if label=='users':
                outcomes.extend(h)
            summary.append(dict(year=year,group=label,n=len(h),
                               **{name:total(h,name) for name in ['people','target','elected','over','effective','delta',
                                  'relief','after_carry','actual_floor','no_use']},
                               charge_up=sum(t['delta']>0 for t in h),
                               charge_down=sum(t['delta']<0 for t in h),
                               negative_release=sum(t['relief']<0 for t in h),
                               positive_delta=sum(max(t['delta'],0) for t in h),
                               negative_delta=sum(min(t['delta'],0) for t in h)))
        for label,select in [
                ('all',lambda p,r:r.x==0),
                ('explicit',lambda p,r:r.x==0 and r.has('x')),
                ('zero total',lambda p,r:r.O==0),
                ('explicit zero total',lambda p,r:r.O==0 and r.has('x'))]:
            v=[(p,r) for p,r in group if clean(p,r) and usable(p,r) and r.switch and
               r.eligible>=8000 and select(p,r)]
            bad=[(p,r) for p,r in v if abs(p.S-r.S)>1]
            controls.append(dict(year=year,group=label,n=len(v),deviations=len(bad),
                total_S=sum(r.S for p,r in v),sum_abs_change=sum(abs(r.S-p.S) for p,r in v),
                dev_PV_match=sum(abs(r.V-r.short)<=3 for p,r in bad),
                target=sum(r.T for p,r in v),dev_target=sum(r.T for p,r in bad)))
    return outcomes,summary,counts,controls

def paired(panel,curves):
    counts=[]
    full=[(g[2022],g[2023],g[2024]) for g in panel.values() if len(g)==3]
    for name,keep in [
            ('all_three',lambda p,a,b:True),
            ('regular',lambda p,a,b:p.regular and a.regular and b.regular),
            ('stocks',lambda p,a,b:continuity(p,a) and continuity(a,b)),
            ('accounts',lambda p,a,b:accounts(a) and accounts(b)),
            ('users',lambda p,a,b:a.x>0 and b.x>0),
            ('switch',lambda p,a,b:a.switch and b.switch),
            ('reset',lambda p,a,b:p.reset),
            ('rates',lambda p,a,b:annuity(a,curves) is not None and annuity(b,curves) is not None)]:
        full=[t for t in full if keep(*t)]
        counts.append(dict(stage=name,n=len(full)))
    broad=[matched(*g,curves) for g in full]
    core=[q for q in broad if q['clean']]
    counts.extend([dict(stage='three_H',n=sum(t['h3'] for t in broad)),
                   dict(stage='no_term',n=sum(t['h3'] and all(h.term==2 for h in g) for t,g in zip(broad,full))),
                   dict(stage='no_transfers',n=len(core))])
    support=[(*g,t) for g,t in zip(full,broad) if coupled(*g,t)]
    counts.append(dict(stage='two_year_scenarios',n=len(support)))
    return core,broad,counts,support

def group_summary(name,h):
    return dict(group=name,n=len(h),sponsors=len(set(t['sponsor'] for t in h)),
            **{k:total(h,k) for k in [
                'elected23','elected24','effective23','effective24','delta23','delta24',
                'relief23','relief24','over23','over24','target23','target24','people23','people24',
                'actual_floor23','actual_floor24','no_use23','no_use24','after_carry23','after_carry24',
                'pred23','pred24','pred_delta24','fixed_payment23','fixed_payment24','paid23','paid24']},
            predicted_down=sum(t['pred_delta24']<0 for t in h),
            down=sum(t['delta24']<0 for t in h),
            agree=sum(t['signed_match'] for t in h),over100=sum(t['maxerr']>100 for t in h),
            delta24_neg=sum(min(t['delta24'],0) for t in h),
            delta24_pos=sum(max(t['delta24'],0) for t in h),
            median_maxerr=median(t['maxerr'] for t in h),
            abs_error_d24=sum(abs(t['delta24']-t['pred_delta24']) for t in h))

def groups(core,broad):
    for name,grp in [('all_reset',broad),('three_H',[t for t in broad if t['h3']]),
                      ('primary',core)]:
        yield group_summary(name,grp)
    for label,keep in [('reported_H',lambda t:t['reported_h']),
                        ('no_carry',lambda t:t['no_carry']),('pv_match',lambda t:t['pv_match']),
                        ('prior_offset_link',lambda t:t['recurring']),
                        ('segment_both',lambda t:t['rates']==0),('curve_either',lambda t:t['rates']==1),
                        ('asset_market',lambda t:t['market23']>=t['target23'] and t['market24']>=t['target24']),
                        ('no_over',lambda t:not (t['over23'] or t['over24'])),
                        ('large',lambda t:min(t['people23'],t['people24'])>100),
                        ('stable',lambda t:.75<=t['people24']/max(1,t['people23'])<=1.25 and
                                             .75<=t['target24']/t['target23']<=1.25),
                        ('reported_payments',lambda t:t['line37']),('zero_payments',lambda t:t['zero_paid']),
                        ('error_2',lambda t:t['maxerr']<=2),('error_10',lambda t:t['maxerr']<=10),
                        ('error_100',lambda t:t['maxerr']<=100),('error_1000',lambda t:t['maxerr']<=1000),
                        ('positive24',lambda t:t['delta24']>0),('negative24',lambda t:t['delta24']<0)]:
        yield group_summary(label,[t for t in core if keep(t)])
    for label,criterion in [('face',lambda t:t['elected24']),('change',lambda t:abs(t['delta24']))]:
        sums=Counter()
        for t in core:
            sums[t['sponsor']]+=criterion(t)
        for n in (1,5,10):
            omit={s for s,_ in sums.most_common(n)}
            yield group_summary(f'omit_{n}_{label}',[t for t in core if t['sponsor'] not in omit])

def leave_one(rows):
    keys=('elected23','elected24','relief23','relief24','delta23','delta24')
    allsum={k:total(rows,k) for k in keys}
    for sponsor in sorted(set(t['sponsor'] for t in rows)):
        h=[t for t in rows if t['sponsor']==sponsor]
        yield dict(omitted=sponsor,**{k:allsum[k]-total(h,k) for k in keys})

def scenario(support):
    for spread in (-.1,0,.05,.1,.2,.4):
        h=[path(*t,spread=spread) for t in support]
        tags=['s','release1','benefit01','benefit11','benefit11_report','j','j_report',
              'joint','separate','pvjoint','pvseparate','charge_error']
        yield dict(spread=spread,n=len(h),retained=total(h,'switch_retained'),
                   positive=sum(t['j']>0 for t in h),positive_report=sum(t['j_report']>0 for t in h),
                   lower_if_equal=total(h,'bound_lo') if spread==0 else None,
                   upper_if_equal=total(h,'bound_hi') if spread==0 else None,
                   **{k:total(h,k) for k in tags})

def main(data,out):
    panel,curves=read(data)
    out.mkdir(parents=True,exist_ok=True)
    yearly,summary,flow,controls=annual(panel)
    core,broad,n,support=paired(panel,curves)
    for q in broad:
        for year in (23,24):
            r=panel[q['plan']][year+2000]
            q['market'+str(year)]=r.market
            q['gap'+str(year)]=r.short
            q['cuts'+str(year)]=r.redB+r.redC
            q['elig'+str(year)]=r.eligible
            q['r1_'+str(year)]=r.r1
            q['r2_'+str(year)]=r.r2
            q['month'+str(year)]=r.month
            q['curve'+str(year)]=r.curve
            q['group'+str(year)]=int(r.A>=r.T and r.A-r.B<r.T)
            q['actual_38b_'+str(year)]=r.extra if r.has('extra') else None
    tables=list(groups(core,broad))
    cases=[path(*t) for t in support]
    scenarios=list(scenario(support))
    attribution=[dict(component=z[5:],dollars=total(core,z),max_abs=max(abs(q[z]) for q in core))
                 for z in core[0] if z.startswith('part_')]
    leave=list(leave_one(core))
    shocks=[]
    for endpoint in ('effective','elected'):
        ordered=sorted(core, key=lambda q:q['delta24'])
        diff=total(core,'relief24')-total(core,endpoint+'24')
        shocks.append(dict(benchmark=endpoint,k=0,advantage=diff))
        for i,q in enumerate(ordered,1):
            if q['delta24']>=0:
                break
            diff+=q['delta24']
            shocks.append(dict(benchmark=endpoint,k=i,advantage=diff))
    diagnostics=[]
    for y in (23,24):
        ratios=[t[f'relief{y}']/t[f'elected{y}'] for t in core]
        diagnostics.append(dict(year=2000+y,median_ratio=median(ratios),
             dollar_ratio=total(core,f'relief{y}')/total(core,f'elected{y}'),
             negative=sum(x<0 for x in ratios),over_face=sum(x>1 for x in ratios),
             min_threshold=min(t['break_even'] for t in core),
             max_threshold=max(t['break_even'] for t in core),
             raw_gap_agreement=sum((q['gap24']<q['gap23'])==(q['delta24']<0) for q in core),
             increased_relief=sum(q['relief24']>q['relief23'] for q in core),
             rate_test_count=sum(q[f'curve{y}']==0 for q in core),
             rate_errors=sum(q[f'curve{y}']==0 and
                   (q[f'r1_{y}']!=475 or q[f'r2_{y}']!=(500 if y==23 else 496 if q[f'month{y}']==0 else 487))
                   for q in core)))
    for label,q in [('annual',yearly),('annual_totals',summary),('annual_flow',flow),
                    ('nonusers',controls),('paired',broad),('paired_flow',n),('groups',tables),
                    ('decomposition',attribution),('omissions',leave),
                    ('paths',cases),('scenarios',scenarios),('stress',shocks),('diagnostics',diagnostics)]:
        write(out/(label+'.csv'),q)
    print('Annual exposed:', [s['n'] for s in summary if s['group']=='exposed'])
    print('Paired:',len(core),'sign matches:',total(core,'signed_match'),'scenarios:',len(cases))
    print('Face:',total(core,'elected23'),total(core,'elected24'),
          'annual floor reductions:',total(core,'relief23'),total(core,'relief24'))
    print('Joint:',total(cases,'joint'),'sum of separate comparisons:',total(cases,'separate'))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--data',type=Path,default=BASE/'data')
    p.add_argument('--out',type=Path,default=BASE/'results')
    args=p.parse_args()
    main(args.data,args.out)

