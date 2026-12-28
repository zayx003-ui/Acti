import sys, etude as E, numpy as np, concurrent.futures as cf
from numba import njit
@njit(cache=True)
def st(h,l,c,atr,f):
    n=len(c);d=np.ones(n);u=0.;b=0.;t=1.
    for i in range(n):
        m=(h[i]+l[i])/2;nb=m-f*atr[i];nu=m+f*atr[i];b1=b if i else nb;u1=u if i else nu
        if i and c[i-1]>b1: nb=max(nb,b1)
        if i and c[i-1]<u1: nu=min(nu,u1)
        if t<0 and c[i]>u1: t=1.
        elif t>0 and c[i]<b1: t=-1.
        d[i]=t;b=nb;u=nu
    return d
@njit(cache=True)
def ut(c,atr,k):
    n=len(c);d=np.ones(n);s=0.;t=1.
    for i in range(n):
        p=s;q=k*atr[i];a=c[i-1] if i else c[i]
        if c[i]>p and a>p: s=max(p,c[i]-q)
        elif c[i]<p and a<p: s=min(p,c[i]+q)
        elif c[i]>p: s=c[i]-q
        else: s=c[i]+q
        if a<=p and c[i]>s: t=1.
        elif a>=p and c[i]<s: t=-1.
        d[i]=t
    return d
def grouper(b,k):
    if k==1: return b
    g=(b[:,0]//k).astype(np.int64);i=np.r_[0,np.nonzero(np.diff(g))[0]+1];j=np.r_[i[1:],len(b)]-1
    return np.c_[b[i,0],b[i,1],np.maximum.reduceat(b[:,2],i),np.minimum.reduceat(b[:,3],i),b[j,4]][1:-1]
def main(m,n,fx=False):
    f=E.faux if fx else E.prendre;L=E.C[:4] if fx else E.C
    with cf.ThreadPoolExecutor(1 if fx else 10) as p:D=dict(zip(L,p.map(lambda c:f(c,m,n),L)))
    for nom,k in ([('5 min',1)] if m==5 else [('15 min',1),('1 h',3600000),('4 h',14400000)]):
        for ind in ('Supertrend','UT Bot'):
            for gr,LL in (('34',L),('5 grosses',['BTC','ETH','SOL','XRP','BNB'])):
                A=[];j=0
                for c in LL:
                    if c not in D: continue
                    b=grouper(D[c],k);o,h,l,cl=b[:,1:5].T;pc=np.r_[cl[0],cl[:-1]];atr=E.ema(np.maximum(h-l,np.maximum(abs(h-pc),abs(l-pc))),10,.1)
                    d=st(h,l,cl,atr,3.) if ind=='Supertrend' else ut(cl,atr,1.);i=np.nonzero(np.diff(d))[0]+1;i=i[(i>100)&(i+1<len(cl))]
                    e=o[i+1];g=d[i[:-1]]*(e[1:]/e[:-1]-1);A.append(np.c_[g,np.diff(i)]);j+=(b[-1,0]-b[0,0])/86400000
                A=np.concatenate(A);g=A[:,0]
                print(f"R {nom} {ind} {gr}: {len(g)} trades, {len(g)/j:.2f}/jour/crypto, gagnés {100*(g>0).mean():.1f} %, gain moyen {100*g[g>0].mean():.2f}, perte {100*g[g<=0].mean():.2f}, brut {100*g.mean():+.3f} %, net {100*(g.mean()-.0018):+.3f} %, net réussite {100*(g>.0018).mean():.1f} %",flush=True)
main(int(sys.argv[1]),int(sys.argv[2]),len(sys.argv)>3)
