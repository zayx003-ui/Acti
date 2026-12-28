"""Patterns + verdict. Regle ecrite AVANT le resultat : on regarde si le prix est alle dans le sens annonce 8 bougies plus tard (15 min),
sur les 60 premiers % puis sur la fin. Utile seulement si plus de 53 % des deux cotes. Aucun reglage n'est cherche."""
import statistics as st
NOMS=["","Double creux","Double sommet","Chasse aux stops","Fausse cassure","Cassure du plafond","Cassure du plancher","Etoile du matin","Etoile du soir","Trois soldats","Trois corbeaux","Trois interieures (hausse)","Trois interieures (baisse)","Avalement haussier","Avalement baissier","Ligne penetrante","Nuage noir","Pince basse","Pince haute","Harami haussier","Harami baissier","Marteau","Etoile filante","Marteau inverse","Pendu","Marubozu vert","Marubozu rouge"]
def detecter(b,atr,ph,pl):
    n=len(b);R=[0]*n;O=[x[1] for x in b];H=[x[2] for x in b];L=[x[3] for x in b];C=[x[4] for x in b]
    B=[abs(C[i]-O[i]) for i in range(n)];H1=L1=L2=H2=None;hb=lb=lb2=hb2=-1;som=[0]
    for x in B: som.append(som[-1]+x)
    har=[0]*n
    for i in range(30,n):
        nh=nl=False
        if ph[i] is not None: H2,hb2,H1,hb=H1,hb,ph[i],i-5
        if pl[i] is not None: L2,lb2,L1,lb=L1,lb,pl[i],i-5
        moy=(som[i]-som[i-14])/14; rg=H[i]-L[i]; a=atr[i]; u=H[i]-max(O[i],C[i]); d=min(O[i],C[i])-L[i]
        v=C[i]>O[i]; r=C[i]<O[i]; v1=C[i-1]>O[i-1]; r1=C[i-1]<O[i-1]; v2=C[i-2]>O[i-2]; r2=C[i-2]<O[i-2]
        g1=B[i-1]>1.3*moy; g2=B[i-2]>1.3*moy
        ba1,ha1=C[i-1]<C[i-6],C[i-1]>C[i-6]; ba2,ha2=C[i-2]<C[i-7],C[i-2]>C[i-7]; ba3,ha3=C[i-3]<C[i-8],C[i-3]>C[i-8]
        cu=H1 is not None and C[i]>H1 and C[i-1]<=H1; cd=L1 is not None and C[i]<L1 and C[i-1]>=L1
        hh=g1 and r1 and v and C[i]<O[i-1] and O[i]>C[i-1] and B[i]<.6*B[i-1] and ba2
        hx=g1 and v1 and r and C[i]>O[i-1] and O[i]<C[i-1] and B[i]<.6*B[i-1] and ha2
        har[i]=1 if hh else -1 if hx else 0
        T=[0,
         cu and L2 is not None and lb2<hb<lb and abs(L1-L2)<=.6*a, cd and H2 is not None and hb2<lb<hb and abs(H1-H2)<=.6*a,
         L1 is not None and L[i]<L1 and C[i]>L1 and v and d>=.5*rg, H1 is not None and H[i]>H1 and C[i]<H1 and r and u>=.5*rg,
         cu and v, cd and r,
         g2 and r2 and B[i-1]<.6*moy and v and C[i]>(O[i-2]+C[i-2])/2 and ba3, g2 and v2 and B[i-1]<.6*moy and r and C[i]<(O[i-2]+C[i-2])/2 and ha3,
         v and v1 and v2 and C[i]>C[i-1]>C[i-2] and min(B[i],B[i-1],B[i-2])>.7*moy, r and r1 and r2 and C[i]<C[i-1]<C[i-2] and min(B[i],B[i-1],B[i-2])>.7*moy,
         har[i-1]==1 and v and C[i]>O[i-2], har[i-1]==-1 and r and C[i]<O[i-2],
         r1 and v and C[i]>=O[i-1] and O[i]<=C[i-1] and B[i]>moy and ba2, v1 and r and C[i]<=O[i-1] and O[i]>=C[i-1] and B[i]>moy and ha2,
         g1 and r1 and v and O[i]<=C[i-1] and C[i]>(O[i-1]+C[i-1])/2 and C[i]<O[i-1] and ba2, g1 and v1 and r and O[i]>=C[i-1] and C[i]<(O[i-1]+C[i-1])/2 and C[i]>O[i-1] and ha2,
         r1 and v and abs(L[i]-L[i-1])<=.05*a and ba2, v1 and r and abs(H[i]-H[i-1])<=.05*a and ha2, hh, hx,
         ba1 and d>=.6*rg and u<=.15*rg and rg>.5*a, ha1 and u>=.6*rg and d<=.15*rg and rg>.5*a, ba1 and u>=.6*rg and d<=.15*rg and rg>.5*a, ha1 and d>=.6*rg and u<=.15*rg and rg>.5*a,
         v and B[i]>=.95*rg and B[i]>1.5*moy, r and B[i]>=.95*rg and B[i]>1.5*moy]
        for k in range(1,27):
            if T[k]: R[i]=k;break
    return R
def zone(b):
    from collections import deque
    n=len(b);Z=[0]*n
    for i in range(49,n):
        w=b[i-49:i+1];hi=max(x[2] for x in w);lo=min(x[3] for x in w)
        dh=next(j for j in range(50) if w[49-j][2]==hi);dl=next(j for j in range(50) if w[49-j][3]==lo);g=hi-lo;c=b[i][4]
        if dl>dh and b[i][3]<=hi-.5*g and c>hi-.786*g: Z[i]=1
        if dh>dl and b[i][2]>=lo+.5*g and c<lo+.786*g: Z[i]=-1
    return Z
def verdict(k,t,z):
    if not k: return 0
    s=1 if k%2 else -1
    return s if s+t+z>=2 or s+t+z<=-2 and s<0 else 0
if __name__=='__main__':
    import fvg as F
    from concurrent.futures import ProcessPoolExecutor
    def un(c): return None
    noms=('PAXG','EUR','BTC','ETH'); tout=[]
    for c in noms:
        b=F.dl(c); b,atr,ph,pl,t,_=F.prepare(b,F.TF['15min/1h'][0],F.TF['15min/1h'][1]); R=detecter(b,atr,ph,pl);Z=zone(b);k=int(len(b)*.6);X=[]
        for i in range(200,len(b)-16):
            if not R[i]: continue
            s=1 if R[i]%2 else -1; X.append((i>=k,R[i],verdict(R[i],t[i],Z[i])!=0,*(s*(b[i+m][4]-b[i][4])/atr[i] for m in (4,8,16)),s,b[i][4]/atr[i]))
        tout+=[(c,*x) for x in X]; m=[(b[i+8][4]>b[i][4]) for i in range(200,len(b)-8)]
        print('RES',c,len(b),'bougies, monte tout seul',f'{100*st.fmean(m):.1f}%')
        for v in (False,True):
            for z in (False,True):
                y=[x for x in X if x[0]==z and (x[2] or not v)]
                if y: print('RES  ','VERDICT' if v else 'pattern',('debut','fin')[z],len(y),*(f'{100*sum(q[j]>0 for q in y)/max(1,sum(q[j]!=0 for q in y)):.1f}%' for j in (3,4,5)),f'gain moyen {st.fmean(q[4] for q in y):+.3f} ATR, frais 0,2% = {st.fmean(.002*q[7] for q in y):.2f} ATR')
    for z in (False,True):
        y=[x for x in tout if x[1]==z and x[3]]; print('RES TOUT VERDICT',('debut','fin')[z],len(y),f'{100*sum(q[5]>0 for q in y)/sum(q[5]!=0 for q in y):.1f}%')
    for k in range(1,27):
        l=[]
        for z in (False,True):
            y=[x for x in tout if x[1]==z and x[2]==k]; l.append(f'{len(y):6d} {100*sum(q[5]>0 for q in y)/max(1,sum(q[5]!=0 for q in y)):.1f}%')
        print('RES P',NOMS[k],*l)
