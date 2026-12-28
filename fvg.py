"""Indicateur FVG/OTE d'Indgel sur de vrais prix. Règle écrite AVANT le résultat :
choix de la variante sur les 60 premiers % (BTC+ETH, gain moyen net par trade, 100 trades au moins), puis elle doit rester
positive sur les 40 % restants (50 trades au moins), puis sur des cryptos et l'or (PAXG) jamais regardés. Frais : 0,1 % par côté."""
import json, sys, time, urllib.request, statistics as st
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
M=60000; H=60*M; J=24*H
def dl(c,iv='15m',pas=15*M,debut=int(datetime(2018,1,1,tzinfo=timezone.utc).timestamp()*1000)):
    b=[];t=debut
    while True:
        for k in range(5):
            try:
                with urllib.request.urlopen(f"https://data-api.binance.vision/api/v3/klines?symbol={c}USDT&interval={iv}&limit=1000&startTime={t}",timeout=30) as r: l=json.load(r)
                break
            except Exception:
                if k==4: raise
                time.sleep(3)
        b+=[(int(x[0]),*map(float,x[1:5])) for x in l]
        if len(l)<1000: return b[:-1]
        t=int(l[-1][0])+pas
def agr(b,p):
    r=[]
    for t,o,h,l,c in b:
        k=t//p*p
        if r and r[-1][0]==k: x=r[-1]; x[2]=max(x[2],h);x[3]=min(x[3],l);x[4]=c
        else: r.append([k,o,h,l,c])
    return r
def prepare(b,p,hp):
    n=len(b); hb=agr(b,hp); e=None; et={}; a=2/51
    prec=None
    for x in hb:
        e2=x[4] if e is None else e+a*(x[4]-e); et[x[0]]=(x[4],e2,e if e is not None else e2); e=e2
    cles=[x[0] for x in hb]; av=dict(zip(cles[1:],cles))
    jb=agr(b,J); vote={}
    cl=[x[4] for x in jb]
    for i,x in enumerate(jb):
        if i>=200: vote[x[0]]=sum(cl[i-1]>st.fmean(cl[i-m:i]) for m in (50,100,200))   # connu à la clôture de la veille
    atr=[0]*n; r=None
    ph=[None]*n; pl=[None]*n
    for i in range(n):
        t,o,h,l,c=b[i]; tr=h-l if i==0 else max(h-l,abs(h-b[i-1][4]),abs(l-b[i-1][4])); r=tr if r is None else r+(tr-r)/14; atr[i]=r
        if i>=10:
            w=b[i-10:i+1]; m=w[5]
            if all(m[2]>=x[2] for x in w[:5]) and all(m[2]>x[2] for x in w[6:]): ph[i]=m[2]
            if all(m[3]<=x[3] for x in w[:5]) and all(m[3]<x[3] for x in w[6:]): pl[i]=m[3]
    tend=[0]*n; vo=[None]*n
    for i in range(n):
        k=av.get(b[i][0]//hp*hp)
        if k is not None:
            hC,hE,hP=et[k]; tend[i]=1 if hC>hE>hP else -1 if hC<hE<hP else 0
        vo[i]=vote.get(b[i][0]//J*J)
    return b,atr,ph,pl,tend,vo
def jouer(P,filtre='aucun',rrmin=2.0,stopmin=0.0,frais=.001,force=False):
    b,atr,ph,pl,tend,vo=P
    sH=sL=None;sHb=sLb=-1;last=0;used=False;U=[];D=[];pos=0;res=[];jour=None;dc=dl_=0;t0=None
    for i in range(2,len(b)):
        t,o,h,l,c=b[i]
        if ph[i] is not None and (last!=1 or ph[i]>sH): sH=ph[i];sHb=i-5;last=1;used=False
        if pl[i] is not None and (last!=-1 or pl[i]<sL): sL=pl[i];sLb=i-5;last=-1;used=False
        up=last==1 and sL is not None and sLb<sHb; dn=last==-1 and sH is not None and sHb<sLb
        tU=tD=False
        if up:
            r=sH-sL;top=sH-.5*r;bot=sH-.786*r
            tU=any(min(x[0],top)>max(x[1],bot) and sLb<=x[2]<=sHb and l<=min(x[0],top) for x in U)
        elif dn:
            r=sH-sL;bot=sL+.5*r;top=sL+.786*r
            tD=any(min(x[0],top)>max(x[1],bot) and sHb<=x[2]<=sLb and h>=max(x[1],bot) for x in D)
        U=[x for x in U if not c<x[1]];D=[x for x in D if not c>x[0]]
        g=abs(b[i-1][4]-b[i-1][1])>.5*atr[i]
        if g and l>b[i-2][2]: U=[(l,b[i-2][2],i-1)]+U[:5]
        if g and h<b[i-2][3]: D=[(b[i-2][3],h,i-1)]+D[:5]
        dt=(t+H)//J
        if dt!=jour: jour=dt;dc=dl_=0
        if pos:
            hs=l<=s if pos==1 else h>=s; ht=not hs and (h>=tp if pos==1 else l<=tp)
            if hs or ht:
                R=abs(e-s); x=(-1 if hs else rr)-frais*(e+(s if hs else tp))/R
                res.append((t0,x,-1 if hs else rr,pos)); dl_=dl_+1 if hs else 0; pos=0
        ven=(dt+3)%7==4 and (t+H)%J//H>=16
        if pos or used or dc>=3 or dl_>=3 or ven: continue
        k=0
        if tend[i]==1 and tU and c>o:
            s2=bot-.25*atr[i]
            if c>s2 and (sH-c)/(c-s2)>=rrmin: k,tp2=1,sH
        elif tend[i]==-1 and tD and c<o:
            s2=top+.25*atr[i]
            if c<s2 and (c-sL)/(s2-c)>=rrmin: k,tp2=-1,sL
        if not k or abs(c-s2)/c<stopmin: continue
        v=vo[i]
        if filtre!='aucun' and v is None: continue
        if filtre=='jour' and not (v>=2 if k==1 else v<=1): continue
        if filtre=='achat' and not (k==1 and v>=2): continue
        pos,e,s,tp,rr,t0=k,c,s2,tp2,abs(tp2-c)/abs(c-s2),t; used=True;dc+=1
    return res
TF={'15min/1h':(15*M,H),'1h/4h':(H,4*H),'4h/1j':(4*H,J)}
VAR=[(tf,f,rr,sm) for tf in TF for f in ('aucun','jour','achat') for rr in (2.0,3.0) for sm in (0,.01)]
def m(r):
    if len(r)<2: return f"{len(r)} trades"
    x=[y[1] for y in r]; se=st.stdev(x)/len(x)**.5
    return f"{len(x):5d} trades, gagnants {100*sum(y[2]>0 for y in r)/len(r):.0f}%, sans frais {st.fmean(y[2] for y in r):+.3f}R, NET {st.fmean(x):+.3f}R (±{1.96*se:.3f})"
if __name__=='__main__':
    noms=('BTC','ETH','SOL','XRP','LINK','ADA','PAXG')
    with ThreadPoolExecutor(7) as ex: B=dict(zip(noms,ex.map(dl,noms)))
    print({c:len(b) for c,b in B.items()})
    P={(c,tf):prepare([tuple(x) for x in agr(B[c],a)],a,h) for c in noms for tf,(a,h) in TF.items()}
    fin=max(b[-1][0] for b in B.values()); deb=B['BTC'][0][0]; coupe=deb+int((fin-deb)*.6)
    print('RES coupe',datetime.fromtimestamp(coupe/1000,timezone.utc).date())
    R=[]
    for v in VAR:
        r=[y for c in ('BTC','ETH') for y in jouer(P[c,v[0]],*v[1:])]
        a=[y for y in r if y[0]<coupe]; z=[y for y in r if y[0]>=coupe]; R.append((v,a,z))
        print('RES',v,'\nRES    début',m(a),'\nRES    fin  ',m(z))
    ok=[x for x in R if len(x[1])>=100]; best=max(ok,key=lambda x:st.fmean(y[1] for y in x[1]))
    print('RES CHOISIE',best[0],'| début',m(best[1]),'| fin',m(best[2]))
    for v in (VAR[0],best[0]):
        for c in noms[2:]: print('RES ailleurs',v,c,m(jouer(P[c,v[0]],*v[1:])))
        print('RES ailleurs TOUT',m([y for c in noms[2:] for y in jouer(P[c,v[0]],*v[1:])]))
