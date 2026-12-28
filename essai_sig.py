"""Rejoue sur le vrai passé de PEPE (et BTC, ETH pour comparer) avec chaque levier. Aucun réglage n'est cherché."""
import signaux as S, sys, statistics as st
from datetime import datetime, timezone
import fvg as F
for c in ('PEPE','BTC','ETH'):
    b=[list(x) for x in F.dl(c)]; print('RES',c,len(b),datetime.fromtimestamp(b[0][0]/1000,timezone.utc).date())
    lu=S.analyser(b); print('RES signaux',sum(x['signal'] for x in lu),'par semaine',round(sum(x['signal'] for x in lu)/(len(b)/672),1))
    S.analyser=lambda _:lu
    for d in (0.0006 if c=='PEPE' else .0005,):
        for L in S.LEVIERS:
            e=S.neuf(100,0,L); e['vu']=0; M=[]; 
            # la courbe complete n'est pas gardee : on suit le cash
            T=[]; f=S.fermer
            def g(e2,*a): f(e2,*a); T.append((e2['trades'][-1],e2['cash']))
            S.fermer=g; S.avancer(e,b,d); S.fermer=f
            m=100;dd=0
            for _,v in T: m=max(m,v); dd=max(dd,1-v/m)
            k=int(len(T)*.6); w=[t['pnl']>0 for t,_ in T]
            print('RES  x',L,'trades',len(T),f"gagnants {100*st.fmean(w):.0f}% coupés {sum(t['raison'][0]=='C' for t,_ in T)} valeur {e['cash']:.1f} pire baisse {100*dd:.0f}% à 60% des trades {T[k][1]:.1f}")
