"""Règle écrite AVANT le résultat : la grille du bot (vote, ±35 %/4 %), ou un des autres réglages, doit gagner sur les 60 premiers % ET sur la fin,
pire baisse sous 50 %, et ajoutée pour un tiers à Bitcoin et Ether, faire mieux que Bitcoin et Ether seuls pour le risque pris, sur les deux parties."""
import json, sys, urllib.request
import labo_grille as G, labo_idees as I
E=json.load(open('ecarts.json'))
MEMES=("DOGE","PEPE","TRUMP","SPX","SHIB","FLOKI","BONK","WIF"); AUTRES=("SUI","HYPE","FET","ENA","INJ","NEAR","SOL","ONDO","RENDER","TIA")
REG=((.35,.04),(.35,.02),(.50,.05),(.70,.08),(.70,.04))
JV=lambda r:I.mesures(r,365)
f=lambda m:f"{m['rendement']:+.0f}% (baisse {m['baisse']:.0f})"
duo={c:G.telecharger(c) for c in G.DUO}; dv={c:G.votes(G.journees(b)) for c,b in duo.items()}
for c in MEMES+AUTRES:
    try: b=G.telecharger(c)
    except Exception as e: print(f"RES {c} absente de la source ({type(e).__name__})"); continue
    j=G.journees(b)
    if len(j)<G.CHAUFFE+150: print(f"RES {c} trop récente : {len(j)} jours"); continue
    v=G.votes(j); js=[x[0]//G.JOUR for x in j][G.CHAUFFE:]; k=int(len(js)*.6); demi=max(G.DEMI_AUTRES,E.get(c,0)/200)
    p={x[0]//G.JOUR:x[4] for x in j}; g=G.quotidien([p],js)
    print(f"RES == {c} {len(js)} jours, demi-écart {demi*100:.2f}% {'mesuré' if c in E else 'supposé'} | garder début {f(JV(g[:k]))} fin {f(JV(g[k:]))} tout {f(JV(g))}")
    base=[G.rejouer(duo[d],dv[d],.35,.04,'stop','hausse',G.DEMI_ECART[d],js[0])[0] for d in G.DUO]; rb=G.quotidien(base,js)
    print(f"RES    BTC+ETH mêmes dates : début {f(JV(rb[:k]))} r{JV(rb[:k])['ratio']:.2f} fin {f(JV(rb[k:]))} r{JV(rb[k:])['ratio']:.2f}")
    for fi in ('hausse','toujours'):
        for z,s in REG:
            x,n,_=G.rejouer(b,v,z,s,'stop',fi,demi,js[0]); r=G.quotidien([x],js); a,q,t=JV(r[:k]),JV(r[k:]),JV(r)
            m=G.quotidien(base+[x],js); ma,mq=JV(m[:k]),JV(m[k:])
            ok=a['rendement']>0 and q['rendement']>0 and max(a['baisse'],q['baisse'],t['baisse'])<50
            ok2=ma['ratio']>JV(rb[:k])['ratio'] and mq['ratio']>JV(rb[k:])['ratio']
            print(f"RES    {fi:8} ±{z*100:.0f}/{s*100:.0f} début {f(a)} fin {f(q)} tout {f(t)} {n/len(js):.1f} ordres/j | panier début {f(ma)} r{ma['ratio']:.2f} fin {f(mq)} r{mq['ratio']:.2f} {'SEULE-OK' if ok else ''} {'PANIER-OK' if ok2 else ''}")
