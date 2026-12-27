import multiprocessing as mp, statistics as st
from concurrent.futures import ProcessPoolExecutor
import labo_grille as G, labo_idees as I
JOUR=G.JOUR
B={}
def un(a):
    c,zone,pas,f,js0=a; b=B[c]; v=V[c]
    ventes={}; 
    class X(G.Grille):
        pass
    orig=G.Grille
    g,r,jour,nb,op=orig(zone,pas,'stop',G.DEMI_ECART.get(c,G.DEMI_AUTRES)),{},None,{},set()
    for t,o,h,l,k in b:
        j=t//JOUR
        if j<js0: continue
        if j!=jour:
            jour,n=j,v.get(j-1,0); oui=f=='toujours' or n>=2
            if oui and not g.niv: g.ouvrir(o)
            elif not oui and g.niv: g.fermer(o)
            if g.niv: op.add(j)
        a0=g.ordres; g.bougie(o,h,l,k); nb[j]=nb.get(j,0)+g.ordres-a0; r[j]=g.valeur(k)
    return a,r,nb,op
if __name__=='__main__':
    for c in ('BTC','ETH','PEPE'): B[c]=G.telecharger(c)
    J={c:G.journees(b) for c,b in B.items()}; V={c:G.votes(j) for c,j in J.items()}
    d0=J['ETH'][G.CHAUFFE][0]//JOUR; dz=J['BTC'][-1][0]//JOUR; js=list(range(d0,dz+1)); coupe=int(len(js)*.6)
    R=[(.35,.04),(.35,.02),(.20,.02),(.20,.01),(.10,.01),(.10,.005),(.05,.005)]
    p0=J['PEPE'][5][0]//JOUR
    T=[(c,z,p,f,d0) for z,p in R for f in ('hausse','toujours') for c in ('BTC','ETH')]+[('PEPE',z,p,'toujours',p0) for z,p in R]
    with ProcessPoolExecutor(4, mp_context=mp.get_context('fork')) as ex: res={(a[0],a[1],a[2],a[3]):(r,nb,op) for a,r,nb,op in ex.map(un,T)}
    m=lambda x:I.mesures(x,365)
    for f in ('hausse','toujours'):
        for z,p in R:
            x=[res[(c,z,p,f)] for c in ('BTC','ETH')]; q=G.quotidien([y[0] for y in x],js); a,b,an=m(q[:coupe]),m(q[coupe:]),m(q[-365:])
            ouv=sum(len(y[2]) for y in x); tot=sum(sum(y[1].values()) for y in x); ouvj=set.union(*[y[2] for y in x]); parj=[sum(y[1].get(j,0) for y in x) for j in ouvj]
            print(f"{f} zone {100*z:.0f} pas {100*p:.1f} : début {a['rendement']:+.0f} % (baisse {a['baisse']:.0f}, ratio {a['ratio']:.2f}), fin {b['rendement']:+.0f} % (baisse {b['baisse']:.0f}, ratio {b['ratio']:.2f}), 365 derniers jours {an['rendement']:+.0f} %, ordres par jour ouvert {st.fmean(parj):.1f}, jours ouverts sans ordre {100*sum(k==0 for k in parj)/len(parj):.0f} %, somme mini {2*.103*2*round(z/p):.1f} €")
    jp=list(range(p0,dz+1))
    for z,p in R:
        r,nb,op=res[('PEPE',z,p,'toujours')]; q=G.quotidien([r],jp); a,an=m(q),m(q[-365:]); l=[nb.get(j,0) for j in jp[-365:]]
        print(f"PEPE zone {100*z:.0f} pas {100*p:.1f} : tout {a['rendement']:+.0f} % (baisse {a['baisse']:.0f}), 365 jours {an['rendement']:+.0f} %, ordres par jour (365 j) {st.fmean(l):.1f}, jours sans ordre {100*sum(k==0 for k in l)/len(l):.0f} %")
