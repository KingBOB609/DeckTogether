"""Four-player Canasta with team melds, wild cards and frozen discard pile."""
from .core import *
def cv(c):
    return 50 if c[0]=='X' else 20 if c[0] in '2A' else 10 if c[0] in '89TJQK' else 5
def wild(c):return c[0] in '2X'
def red3(c):return c[:2] in ('3H','3D')
def canasta(m):return len(m)>=7 and sum(not wild(c) for c in m)>=4
class Canasta(Game):
    def start(self):
        self.start_round();self.deal(11,[c+str(k) for k in range(2) for c in deck()]+['X'+str(k) for k in range(4)])
        self.meld=[{},{}];self.threes=[[],[]];self.discard=[];self.frozen=False;self.phase='draw'
        self.concealed=[True]*4;self.opened=[False,False]
        for i in range(4):self.replace_red(i)
        while self.stock:
            c=self.stock.pop();self.discard.append(c)
            if wild(c) or c[0]=='3':self.frozen=True
            else:break
    def replace_red(self,i):
        while any(red3(c) for c in self.hands[i]):
            c=next(c for c in self.hands[i] if red3(c));self.hands[i].remove(c);self.threes[i%2].append(c)
            if self.stock:self.hands[i].append(self.stock.pop())
    def minimum(self,t):
        s=self.points[t];return 15 if s<0 else 50 if s<1500 else 90 if s<3000 else 120
    def valid(self,m):
        natural=[c for c in m if not wild(c)]
        return len(m)>=3 and len(natural)>=2 and len({c[0] for c in natural})==1 and natural[0][0] not in '23X' and len(m)-len(natural)<=3 and len(m)-len(natural)<=len(natural)
    def canout(self,t,group=None,cs=()):
        return any(canasta(m+(list(cs) if r==group else [])) for r,m in self.meld[t].items()) or group not in self.meld[t] and canasta(cs)
    def groups(self,i):
        h=self.hands[i];t=i%2;w=[c for c in h if wild(c)]
        for r in '456789TJQKA':
            naturals=[c for c in h if c[0]==r];old=self.meld[t].get(r,[])
            for n in range(len(naturals)+1):
                for k in range(min(3,len(w))+1):
                    if not n+k:continue
                    cs=naturals[:n]+w[:k];new=old+cs
                    if not self.valid(new):continue
                    if not self.opened[t] and sum(map(cv,cs))<self.minimum(t):continue
                    if len(cs)==len(h) and not self.canout(t,r,cs):continue
                    yield action('meld',f'Meld {r}: '+', '.join(map(cardtext,cs)),cards=cs,group=r)
    def takes(self,i):
        if not self.discard:return []
        c=self.discard[-1];r=c[0];t=i%2;h=self.hands[i]
        if wild(c) or r=='3' or len(h)==1 and len(self.discard)==1:return []
        natural=[x for x in h if x[0]==r];w=[x for x in h if wild(x)];old=self.meld[t].get(r,[])
        choices=[natural[:2]] if len(natural)>=2 else []
        if not self.frozen and self.opened[t]:
            if old:choices.append([])
            if natural and w:choices.append([natural[0],w[0]])
        return [action('take','Take discard with '+(', '.join(map(cardtext,cs)) or 'existing meld'),cards=cs,group=r) for cs in choices if self.valid(old+cs+[c]) and (self.opened[t] or sum(map(cv,cs+[c]))>=self.minimum(t))]
    def actions(self,i):
        if self.phase=='draw':
            out=self.takes(i)
            if self.stock:out.append(action('draw','Draw stock'))
            return out or [action('end','End stock-exhausted hand')]
        out=list(self.groups(i))
        out += [action('discard','Discard '+cardtext(c),card=c) for c in self.hands[i] if len(self.hands[i])>1 or self.canout(i%2)]
        return out or [action('end','End hand: no legal discard')]
    def finish(self,who=None,concealed=False):
        scores=[]
        for t in range(2):
            melds=list(self.meld[t].values());n=len(self.threes[t])
            v=sum(sum(map(cv,m))+(500 if not any(map(wild,m)) else 300)*canasta(m) for m in melds)
            v+=(800 if n==4 else 100*n)*(1 if melds else -1)
            v-=sum(cv(c) for i,h in enumerate(self.hands) if i%2==t for c in h)
            if who is not None and who%2==t:v+=100+100*concealed
            scores.append(v)
        for i in range(4):self.points[i]+=scores[i%2]
        if max(self.points)>=5000 and self.points[0]!=self.points[1]:self.end(self.best(self.points))
        else:self.start()
    def apply(self,i,a):
        t=i%2;k=a['type']
        if k=='end':self.finish();return
        if k=='draw':
            self.hands[i].append(self.stock.pop());self.replace_red(i);self.phase='meld'
            if not self.hands[i]:self.finish()
            return
        if k=='take':
            c=self.discard.pop();cs=a['cards']
            for x in cs:self.hands[i].remove(x)
            self.meld[t].setdefault(a['group'],[]).extend(cs+[c]);self.opened[t]=True;self.hands[i]+=self.discard;self.discard=[];self.frozen=False
            for x in self.hands[i][:]:
                if red3(x):self.hands[i].remove(x);self.threes[t].append(x)
            self.phase='meld';self.concealed[i]=False
        elif k=='meld':
            for c in a['cards']:self.hands[i].remove(c)
            self.meld[t].setdefault(a['group'],[]).extend(a['cards']);self.opened[t]=True
        else:
            c=a['card'];self.discard_card(i,c)
            if wild(c) or c[0]=='3':self.frozen=True
            if self.hands[i]:self.advance();self.phase='draw';return
        if not self.hands[i]:self.finish(i,self.concealed[i] and k=='meld')
        else:self.concealed[i]=False
    def bot(self,i):
        a=self.legal(i)
        if self.phase=='draw':return a[0]
        m=[x for x in a if x['type']=='meld']
        return max(m,key=lambda x:len(x['cards'])) if m else max(a,key=lambda x:cv(x['card']))
    def public(self):return {'Team melds':self.meld,'Red threes':self.threes,'Frozen discard':self.frozen,'Initial minimum':[self.minimum(t) for t in range(2)],'Target':5000}
