"""Budgeted gate solver. Cache route products and index affected routes by column."""
def solve(i,b,allow):
    cs=i['controls']; routes=i['routes']; m=len(routes); inc=[[] for _ in cs]
    for t,row in enumerate(routes):
        for j in row: inc[j].append(t)
    q=spent=neutral=0; rr=1.; residual=[1.]*m; hits=[0]*m
    while True:
        order=sorted(range(m),key=residual.__getitem__,reverse=True); best=None
        for j,c in enumerate(cs):
            d=c['cost']; bit=1<<j
            if q&bit or spent+d>b: continue
            touched=set(inc[j]); outside=next((residual[t] for t in order if t not in touched),0.)
            f=1-c['bounds'][0]; nr=max(outside,max((residual[t]*f for t in touched),default=0.)); new=sum(not hits[t] for t in touched); gain=rr-nr
            if gain>1e-12 or (allow and new):
                key=(-round(gain/d,12),-new/d,d,j,nr)
                if best is None or key<best: best=key
        if best is None: break
        _,_,d,j,nr=best; neutral+=int(rr-nr<=1e-12); rr=nr; q|=1<<j; spent+=d
        for t in inc[j]: residual[t]*=1-cs[j]['bounds'][0]; hits[t]+=1
    covered=sum(bool(h) for h in hits)
    return dict(mask=q,risk=rr,cost=spent,covered=covered,full=int(covered==m),neutral_steps=neutral)
