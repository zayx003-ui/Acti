import sys, json, time, urllib.request, numpy as np, concurrent.futures as cf
from numba import njit
C="BTC ETH SOL XRP BNB DOGE ADA TRX LINK AVAX SUI XLM LTC HBAR DOT SHIB PEPE UNI AAVE NEAR ICP APT ETC ARB ATOM ENA BONK FLOKI WIF TRUMP RENDER FET INJ TIA".split()
FRAIS=.0018
def prendre(c,m,n):
    pas=m*60000; fin=int(time.time()*1000)//pas*pas; deb=fin-n*pas; out=[]
    nom={1:'1m',5:'5m',15:'15m'}[m]
    t=deb
    while t<fin:
        u=f"https://data-api.binance.vision/api/v3/klines?symbol={c}USDT&interval={nom}&limit=1000&startTime={t}"
        for e in range(6):
            try: r=json.load(urllib.request.urlopen(u,timeout=20)); break
            except Exception as x:
                if e==5: raise
                time.sleep(2+3*e)
        if not r: break
        out+= [[float(z) for z in x[:6]] for x in r]
        t=int(r[-1][0])+pas
    a=np.array(out); return a[a[:,0]<fin]
def faux(c,m,n):
    g=np.random.default_rng(abs(hash(c))%9999+m); s=g.normal(0,.0006,(n,6)); p=100*np.exp(np.cumsum(s.ravel())).reshape(n,6)
    o=np.r_[100,p[:-1,-1]]; return np.c_[1.7e12//3.6e6*3.6e6+np.arange(n)*m*60000.,o,np.maximum(o,p.max(1)),np.minimum(o,p.min(1)),p[:,-1],g.lognormal(0,1,n)]
@njit(cache=True)
def ema(x,n,a=0.0):
    k=a if a>0 else 2/(n+1); r=np.empty(len(x)); e=x[0]
    for i in range(len(x)):
        e=x[i] if i==0 else e+k*(x[i]-e); r[i]=e
    return r
@njit(cache=True)
def roul(x,n,mode):
    r=np.empty(len(x))
    for i in range(len(x)):
        a=max(0,i-n+1); w=x[a:i+1]; r[i]=w.max() if mode==0 else w.min() if mode==1 else w.mean() if mode==2 else w.std()
    return r
@njit(cache=True)
def supert(h,l,c,atr,f):
    n=len(c); d=np.ones(n); u=0.;b=0.
    for i in range(n):
        m=(h[i]+l[i])/2; nu=m+f*atr[i]; nb=m-f*atr[i]
        if i: 
            nu=nu if (nu<u or c[i-1]>u) else u; nb=nb if (nb>b or c[i-1]<b) else b
            d[i]=1 if c[i]>u else -1 if c[i]<b else d[i-1]
        u=nu;b=nb
    return d
@njit(cache=True)
def fvgote(o,h,l,c,atr,NB):
    """par bougie : sens (prix dans un trou de l'OTE, bougie de la bonne couleur), stop, but"""
    n=len(c); S=np.zeros(n); ST=np.zeros(n); BU=np.zeros(n); U=np.full((6,3),np.nan); D=np.full((6,3),np.nan)
    for i in range(2,n):
        for k in range(6):
            if l[i]<=U[k,1]: U[k,0]=np.nan
            if h[i]>=D[k,0]: D[k,0]=np.nan
        g=l[i]-h[i-2]
        if .15*atr[i]<g<3*atr[i]:
            for k in range(5,0,-1): U[k]=U[k-1]
            U[0,0]=l[i];U[0,1]=h[i-2];U[0,2]=i
        g=l[i-2]-h[i]
        if .15*atr[i]<g<3*atr[i]:
            for k in range(5,0,-1): D[k]=D[k-1]
            D[0,0]=l[i-2];D[0,1]=h[i];D[0,2]=i
        if i<NB: continue
        hi=-1.;lo=1e18;dh=0;dl=0
        for j in range(NB):
            if h[i-j]>hi: hi=h[i-j];dh=j
            if l[i-j]<lo: lo=l[i-j];dl=j
        if dh==dl: continue
        up=dl>dh; r=hi-lo; zh=hi-.5*r if up else lo+.786*r; zb=hi-.786*r if up else lo+.5*r
        for k in range(6):
            a=U[k] if up else D[k]
            if a[0]==a[0] and a[2]>=i-max(dh,dl) and a[0]>zb and a[1]<zh:
                p=min(a[0],zh) if up else max(a[1],zb); st=zb-.25*atr[i] if up else zh+.25*atr[i]
                if (l[i]<=p and c[i]>o[i] and c[i]>st) if up else (h[i]>=p and c[i]<o[i] and c[i]<st):
                    S[i]=1 if up else -1; ST[i]=st; BU[i]=hi if up else lo
                break
    return S,ST,BU
@njit(cache=True)
def issue(o,h,l,c,i,s,st,bu,maxi):
    """entrée à l'ouverture suivante ; rend (gain brut en fraction, gagné, bougie de sortie)"""
    n=len(c); e=o[i+1]
    if s*(e-st)<=0 or s*(bu-e)<=0: return 0.,-1,i
    for j in range(i+1,min(n,i+1+maxi)):
        if (l[j]<=st if s>0 else h[j]>=st): return s*(st/e-1),0,j
        if (h[j]>=bu if s>0 else l[j]<=bu): return s*(bu/e-1),1,j
    j=min(n,i+1+maxi)-1; g=s*(c[j]/e-1); return g,1 if g>0 else 0,j
def sup(x,t,H):  # valeur connue à la fin de la dernière période H finie avant celle en cours
    k=(t//H).astype(np.int64); fin=np.r_[np.nonzero(np.diff(k))[0],len(k)-1]; v=x[fin]; kk=k[fin]; return kk,v
def tend(c,t,H,n=50):
    kk,v=sup(c,t,H); e=ema(v,n); d=np.sign(v-e); d[:n]=0
    k=(t//H).astype(np.int64); i=np.searchsorted(kk,k)-1; return np.where(i>=0,d[np.maximum(i,0)],0)
NOMS=[]
def traits(b,btc,m):
    t,o,h,l,c,v=b.T; pc=np.r_[c[0],c[:-1]]; tr=np.maximum(h-l,np.maximum(abs(h-pc),abs(l-pc))); atr=ema(tr,14,1/14)+c*1e-9
    d=np.r_[0,np.diff(c)]; g=ema(np.maximum(d,0),14,1/14); p=ema(np.maximum(-d,0),14,1/14); rsi=100*g/(g+p+1e-12)
    mac=ema(c,12)-ema(c,26); hist=mac-ema(mac,9)
    up=np.r_[0,np.diff(h)]; dn=np.r_[0,-np.diff(l)]; pd=ema(np.where((up>dn)&(up>0),up,0.),14,1/14)/atr; md=ema(np.where((dn>up)&(dn>0),dn,0.),14,1/14)/atr
    adx=ema(abs(pd-md)/(pd+md+1e-9),14,1/14)
    m20=roul(c,20,2); s20=roul(c,20,3)+1e-12; h14=roul(h,14,0); l14=roul(l,14,1)
    hh=roul(h,20,0); ll=roul(l,20,1); h26=(roul(h,26,0)+roul(l,26,1))/2; h9=(roul(h,9,0)+roul(l,9,1))/2; h52=(roul(h,52,0)+roul(l,52,1))/2
    dec=lambda x,k: np.r_[np.full(k,x[0]),x[:-k]]
    nh=dec((h9+h26)/2,26); ns=dec(h52,26)
    e20=ema(c,20);e50=ema(c,50);e200=ema(c,200)
    J=(t//86400000).astype(np.int64); deb=np.r_[True,np.diff(J)!=0]; x=(h+l+c)/3; cs=np.cumsum(x*v); cv=np.cumsum(v); i0=np.maximum.accumulate(np.where(deb,np.arange(len(t)),0)); vw=(cs-np.where(i0>0,cs[i0-1],0))/(cv-np.where(i0>0,cv[i0-1],0)+1e-9)
    vr=v/(roul(v,20,2)+1e-9); cor=c-o; am=h-l+1e-12
    bi=np.clip(np.searchsorted(btc[:,0],t),0,len(btc)-1); bc=btc[bi,4]; ba=ema(btc[:,2]-btc[:,3],14,1/14)[bi]+1e-9
    F={'tendance 1 h':tend(c,t,3.6e6),'tendance 4 h':tend(c,t,14.4e6),'moyenne 200':np.clip((c-e200)/atr,-8,8)/8,'moyennes 20/50':np.clip((e20-e50)/atr,-3,3)/3,'RSI':(rsi-50)/50,'MACD':np.clip(hist/atr,-1,1),
     'ADX sens':(pd-md)*np.minimum(adx*3,1),'Bollinger':np.clip((c-m20)/s20/2,-1.5,1.5),'stochastique':2*(c-l14)/(h14-l14+1e-12)-1,'Supertrend':supert(h,l,c,atr,3.),
     'volume':np.sign(cor)*np.clip(vr-1,-1,3)/3,'pression volume':(ema(np.sign(cor)*v,20)/(ema(v,20)+1e-9)),'force bougie':cor/am,'mèche rejet':(np.minimum(o,c)-l-(h-np.maximum(o,c)))/am,
     'avalement':np.where((cor>0)&(dec(cor,1)<0)&(c>dec(o,1)),1.,0)-np.where((cor<0)&(dec(cor,1)>0)&(c<dec(o,1)),1.,0),
     'chasse aux stops':np.where((l<dec(ll,1))&(c>dec(ll,1)),1.,0)-np.where((h>dec(hh,1))&(c<dec(hh,1)),1.,0),'cassure 20':np.where(c>dec(hh,1),1.,0)-np.where(c<dec(ll,1),1.,0),
     'VWAP du jour':np.clip((c-vw)/atr,-6,6)/6,'Ichimoku':np.where(c>np.maximum(nh,ns),1.,0)-np.where(c<np.minimum(nh,ns),1.,0),'élan 3':np.clip((c-dec(c,3))/atr,-4,4)/4,'élan 12':np.clip((c-dec(c,12))/atr,-6,6)/6,
     'BTC tendance 1 h':tend(btc[:,4],btc[:,0],3.6e6)[bi],'BTC élan 3':np.clip((bc-btc[np.maximum(bi-3,0),4])/ba,-4,4)/4}
    global NOMS; NOMS=list(F)
    return np.array(list(F.values())).T,atr,adx
@njit(cache=True)
def suite(o,h,l,c,idx,S,ST,BU,maxi):
    """un seul trade à la fois"""
    R=np.zeros((len(idx),4)); k=0; fin=-1
    for q in range(len(idx)):
        i=idx[q]
        if i<=fin or i+1>=len(c): continue
        g,w,j=issue(o,h,l,c,i,S[q],ST[q],BU[q],maxi)
        if w<0: continue
        R[k,0]=i;R[k,1]=g;R[k,2]=w;R[k,3]=q;k+=1;fin=j
    return R[:k]
def note(R):
    if not len(R): return 'aucun'
    g=R[:,1]; gg=g[g>0].mean() if (g>0).any() else 0; pp=-g[g<=0].mean() if (g<=0).any() else 1e-9
    return f"{len(R):6d} trades, gagnés {100*R[:,2].mean():5.1f} % (il faut {100*pp/(gg+pp):4.1f} avant frais, {100*(pp+FRAIS)/(gg+pp):4.1f} après), brut {100*g.mean():+.3f} %, après frais {100*(g.mean()-FRAIS):+.3f} %"
def main(m,n,essai):
    f=faux if essai else prendre; T0=time.time()
    with cf.ThreadPoolExecutor(1 if essai else 10) as p: D=dict(zip(C,p.map(lambda c:f(c,m,n),C[:4] if essai else C)))
    btc=D['BTC']; fin=btc[-1,0]; deb=fin-n*m*60000; coupe=deb+.6*(fin-deb)
    print(f"##### {m} min, {n*m/1440:.0f} jours, {len(D)} cryptos, réglage puis vérification à 60 % ; chargé en {time.time()-T0:.0f} s",flush=True)
    P={}
    for c,b in D.items():
        if len(b)<2000: continue
        X,atr,adx=traits(b,btc,m); P[c]=(b,X,atr,adx,*fvgote(*b[:,1:5].T,atr,50))
    def ev(choix,cout=None):
        r=[[],[]]
        for c,(b,X,atr,adx,S,ST,BU) in P.items():
            idx,s,st,bu=choix(b,X,atr,adx,S,ST,BU); ok=idx>400; idx,s,st,bu=idx[ok],s[ok],st[ok],bu[ok]
            for k in (0,1):
                z=(b[idx,0]<coupe) if k==0 else (b[idx,0]>=coupe)
                r[k].append(suite(*b[:,1:5].T,idx[z],s[z],st[z],bu[z],400))
        return [np.concatenate(x) for x in r]
    # 1. l'indicateur actuel, plus un filtre
    def base(filtre=None,mult=None,ratio=True,trend=True):
        def ch(b,X,atr,adx,S,ST,BU):
            c=b[:,4]; q=S!=0
            if ratio: q&=abs(BU-c)>=2*abs(c-ST)
            if trend: q&=X[:,0]==S
            q&=~np.r_[False,q[:-1]]
            if filtre is not None: q&=filtre(X,S,adx)
            i=np.nonzero(q)[0]; bu=BU[i] if mult is None else c[i]+S[i]*mult*abs(c[i]-ST[i]); return i,S[i],ST[i],bu
        return ch
    def dire(nom,R): print(f"{nom:34s} | R {note(R[0])}\n{'':34s} | V {note(R[1])}",flush=True)
    dire('ACTUEL',ev(base())); dire('sans tendance ni ratio',ev(base(ratio=False,trend=False)))
    for k in (.5,1,1.5,2): dire(f'actuel, but = {k} x stop',ev(base(mult=k)))
    for k in (1,2): dire(f'sans ratio, avec tendance, but {k}',ev(base(mult=k,ratio=False)))
    res=[]
    for j,nm in enumerate(NOMS):
        for sg,tx in ((1,'pour'),(-1,'contre')):
            R=ev(base(lambda X,S,a,j=j,sg=sg:X[:,j]*S*sg>.0,mult=1.5,ratio=False,trend=False)); res.append((R[0][:,1].mean() if len(R[0])>150 else -1,nm+' '+tx,R))
    res.sort(key=lambda x:-x[0])
    print('--- filtres un par un sur FVG+OTE, but 1,5 x stop'); [dire(a[1],a[2]) for a in res[:8]]
    # 2. tous les indicateurs ensemble : régression logistique, sur toutes les bougies
    for am in (1.5,3.):
        for rr in (1.,2.):
            Xs,Ys=[],[]
            for c,(b,X,atr,*_) in P.items():
                i=np.arange(400,np.searchsorted(b[:,0],coupe)-400,3 if m>1 else 4)
                if len(i)<200: continue
                for s in (1.,-1.):
                    y=etiq(*b[:,1:5].T,i,s,atr,am,rr); z=y>=0; Xs.append(quad(X[i[z]]*s,atr[i[z]]/b[i[z],4])); Ys.append(y[z])
            A=np.concatenate(Xs);Y=np.concatenate(Ys).astype(float); w=logit(A,Y)
            pr={c:[1/(1+np.exp(-quad(X*s,atr/b[:,4])@w)) for s in (1,-1)] for c,(b,X,atr,*_) in P.items()}
            tous=np.concatenate([np.maximum(*pr[c])[400:np.searchsorted(P[c][0][:,0],coupe)] for c in P])
            print(f'--- TOUS ENSEMBLE stop {am} ATR, but {rr} x ; base {Y.mean():.3f}; poids '+', '.join(f'{a} {q:+.2f}' for a,q in sorted(zip(['cst']+NOMS+['x2 '+z for z in ('RSI','Bollinger','élan 3')]+['volat'],w),key=lambda z:-abs(z[1]))[:12]))
            for q in (.9,.98,.995,.999):
                s0=np.quantile(tous,q)
                def ch(b,X,atr,adx,S,ST,BU,s0=s0):
                    c=nom[id(b)]; pl,ps=pr[c]; mx=np.maximum(pl,ps); i=np.nonzero(mx>=s0)[0]; s=np.where(pl[i]>=ps[i],1.,-1.); r=am*atr[i]; return i,s,b[i,4]-s*r,b[i,4]+s*r*rr
                nom={id(P[c][0]):c for c in P}; dire(f'  meilleurs {100*(1-q):.1f} % (proba>{s0:.3f})',ev(ch))
    print('fini en',round(time.time()-T0),'s',flush=True)
def quad(X,v):
    g=lambda n:X[:,NOMS.index(n)]
    return np.c_[np.ones(len(X)),X,g('RSI')*abs(g('RSI')),g('Bollinger')*abs(g('Bollinger')),g('élan 3')*abs(g('élan 3')),np.clip(v*100,0,3)]
@njit(cache=True)
def etiq(o,h,l,c,I,s,atr,am,rr):
    r=np.empty(len(I))
    for k in range(len(I)):
        i=I[k]; d=am*atr[i]; g,w,j=issue(o,h,l,c,i,s,c[i]-s*d,c[i]+s*d*rr,400); r[k]=w
    return r
def logit(A,Y,L=50.):
    w=np.zeros(A.shape[1])
    for _ in range(12):
        p=1/(1+np.exp(-A@w)); g=A.T@(Y-p)-L*w; H=(A*(p*(1-p))[:,None]).T@A+L*np.eye(len(w)); w+=np.linalg.solve(H,g)
    return w
if __name__=='__main__':
    main(int(sys.argv[1]),int(sys.argv[2]),len(sys.argv)>3)
