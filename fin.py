import sys; import etude as E, numpy as np, time, json, concurrent.futures as cf
from numba import njit
@njit(cache=True)
def suite2(o,h,l,c,idx,S,am,atr,ret,maxi):
    R=np.zeros((len(idx),5));k=0;fin=-1;n=len(c)
    for q in range(len(idx)):
        i=idx[q]
        if i<=fin or i+1+ret>=n: continue
        s=S[q];r=am*atr[i];st=c[i]-s*r;bu=c[i]+s*r;e=o[i+1+ret]
        if s*(e-st)<=0 or s*(bu-e)<=0: continue
        g=0.;w=0;j=i+1+ret;fini=False
        while j<min(n,i+1+maxi):
            if (l[j]<=st if s>0 else h[j]>=st): g=s*(st/e-1);w=0;fini=True;break
            if (h[j]>=bu if s>0 else l[j]<=bu): g=s*(bu/e-1);w=1;fini=True;break
            j+=1
        if not fini: j=min(n,i+1+maxi)-1;g=s*(c[j]/e-1);w=1 if g>0 else 0
        R[k,0]=i;R[k,1]=g;R[k,2]=w;R[k,3]=r/c[i];k+=1;fin=j
    return R[:k]
def quad(X,v): return np.c_[E.quad(X[:,:-1],v),X[:,-1]]
def main(m,n,fx=False):
    f=E.faux if fx else E.prendre; L=E.C[:4] if fx else E.C
    with cf.ThreadPoolExecutor(1 if fx else 10) as p: D=dict(zip(L,p.map(lambda c:f(c,m,n),L)))
    btc=D['BTC'];fin=btc[-1,0];coupe=fin-.4*n*m*60000;P={}
    for c,b in D.items():
        X,atr,adx=E.traits(b,btc,m); S,_,_=E.fvgote(*b[:,1:5].T,atr,50); P[c]=(b,np.c_[X,S],atr)
    N=['cst']+E.NOMS+['x2 RSI','x2 Bollinger','x2 élan 3','volat','FVG+OTE']
    for am in (1.5,):
        Xs,Ys=[],[]
        for c,(b,X,atr) in P.items():
            i=np.arange(400,np.searchsorted(b[:,0],coupe)-400,3)
            for s in (1.,-1.):
                y=E.etiq(*b[:,1:5].T,i,s,atr,am,1.);z=y>=0;Xs.append(quad(X[i[z]]*s,atr[i[z]]/b[i[z],4]));Ys.append(y[z])
        w=E.logit(np.concatenate(Xs),np.concatenate(Ys).astype(float)); print('POIDS',m,json.dumps([round(float(x),4) for x in w])); print('NOMS',json.dumps(N,ensure_ascii=False))
        pr={c:[1/(1+np.exp(-quad(X*s,atr/b[:,4])@w)) for s in (1,-1)] for c,(b,X,atr) in P.items()}
        for s0 in (.55,.56,.58,.6,.62,.64):
            for ret in (0,1):
                R={}
                for c,(b,X,atr) in P.items():
                    pl,ps=pr[c];d=np.searchsorted(b[:,0],coupe);mx=np.maximum(pl,ps);i=np.nonzero(mx>=s0)[0];i=i[i>=max(d,400)];R[c]=suite2(*b[:,1:5].T,i,np.where(pl[i]>=ps[i],1.,-1.),am,atr,ret,400)
                A=np.concatenate(list(R.values()));
                if not len(A): continue
                gr=lambda l:np.concatenate([R[c] for c in l if c in R]); G=gr(['BTC','ETH','SOL','XRP','BNB'])
                j=.4*n*m/1440; print(f"V {m}m seuil {s0} retard {ret} : {len(A)} trades ({len(A)/j:.0f}/jour) gagnés {100*A[:,2].mean():.1f} % distance {100*A[:,3].mean():.3f} % brut {100*A[:,1].mean():+.4f} % | 5 grosses : {len(G)} gagnés {100*G[:,2].mean() if len(G) else 0:.1f} % brut {100*G[:,1].mean() if len(G) else 0:+.4f} %",flush=True)
                if s0 in(.58,.62) and ret==0: print('   par crypto',' '.join(f"{c}:{100*r[:,2].mean():.0f}%/{len(r)}" for c,r in R.items() if len(r)>4))
if __name__=='__main__': main(int(sys.argv[1]),int(sys.argv[2]),len(sys.argv)>3)
