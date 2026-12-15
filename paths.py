"""Two-year cash requirements under four credit budgets."""
def coupled(p,a,b,q):
    # Require evidence of the 2023 payment at the statutory floor and a traceable 2024 roll.
    return (q['clean'] and a.C==b.C==0 and a.O<=a.M and a.N>=a.H
            and b.B8==a.x and b.add==0 and b.has('ret') and a.has('Y')
            and a.H==a.Y==a.contrib and b.B==a.B-b.B8+b.iB-b.redB
            and a.S>0 and b.ret>-10000 and b.eligible>=8000)

def path(p,a,b,q,spread=0.):
    """Anchor the first charge to line 32a and price 2024 from the state.
    'spread' is the extra gross factor on the added cash relative to retained credits."""
    assert coupled(p,a,b,q)
    s=a.S
    gB=1+b.ret/10000.
    gA=gB+spread
    relief1=a.N-a.H
    z=gB*a.x-gA*relief1
    ann=q['a24']
    w=ann-q['a24_14']
    d=b.short
    assert 0 < w < 1 and abs(a.x-relief1-s)<1e-6
    # 00, 01, 10, 11 denote first- and second-year budgets. The same normal cost
    # and the same second-year dollar cap apply to both inherited states.
    no_prior_change=max(0,-d-z)
    no_prior_0=max(b.N-no_prior_change,0)
    no_prior_1=max(0,no_prior_0 + max(0,d+z)/ann - b.x)
    with_prior_0=b.N+s
    modeled=(d+w*s)/ann
    with_prior_1=max(0,b.N+modeled-b.x)
    j=(with_prior_0-with_prior_1)-(no_prior_0-no_prior_1)
    j_actual=(with_prior_0-b.H)-(no_prior_0-no_prior_1)
    diff_bound=abs(modeled-b.S)
    assert abs(j_actual-j)<=diff_bound+.001
    if d+z>0:
        shift=(z-w*s)/ann
        assert s+min(0,shift)-.001<=j<=s+max(0,shift)+.001
    if spread==0:
        assert abs(z-s*gB)<.001
        assert gB>=w and j>=s-.001 and j<=s+(gB-w)*s/ann+.001
        assert no_prior_0==b.N
    # The joint comparison uses observed first- and second-year floors.
    joint=relief1+no_prior_0-b.H
    separate=relief1+with_prior_0-b.H
    if d+z>0:
        assert abs(separate-joint-s)<.001
    return dict(plan=a.plan,sponsor=a.sponsor,spread=spread,gB=gB,roll_effect=z,
                switch_retained=int(d+z>0),s=s,release1=relief1,
                floor23_off=a.N,floor23_on=a.H,floor24_00=no_prior_0,
                floor24_01=no_prior_1,floor24_10=with_prior_0,
                floor24_11=with_prior_1,reported24_11=b.H,
                benefit01=no_prior_0-no_prior_1,benefit11=with_prior_0-with_prior_1,
                benefit11_report=with_prior_0-b.H,j=j,j_report=j_actual,
                bound_lo=s,bound_hi=s+(gB-w)*s/ann,charge_error=diff_bound,
                joint=joint,separate=separate,
                pvjoint=relief1+(no_prior_0-b.H)/1.05,
                pvseparate=relief1+(with_prior_0-b.H)/1.05)

