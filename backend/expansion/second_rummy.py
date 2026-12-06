"""Rummy-family engines. Meld validation and score calculation are server side."""
from .core import *
from functools import lru_cache

def value(c):return min(low(c),10)
def melds(h,ace_high=False):
    h=tuple(h);out=set()
    for r in RANKS:
        cards=[c for c in h if c[0]==r]
        for k in (3,4):
            out.update(tuple(sorted(cs)) for cs in combinations(cards,k))
    for suit in SUITS:
        cards=[c for c in h if c[1]==suit]
        for ordering in ([low,rank] if ace_high else [low]):
            cards.sort(key=ordering)
            for i in range(len(cards)):
                for j in range(i+3,len(cards)+1):
                    cs=cards[i:j]
                    if ordering(cs[-1])-ordering(cs[0])!=len(cs)-1:break
                    out.add(tuple(sorted(cs)))
    return sorted(out)
def valid(cs,ace_high=False):
    if len(cs)<3:return False
    if len(set(c[0] for c in cs))==1:return len(cs)<=4
    if len(set(c[1] for c in cs))!=1:return False
    v=sorted(low(c) for c in cs);hi=sorted(rank(c) for c in cs)
    return len(set(v))==len(v) and (v[-1]-v[0]==len(v)-1 or ace_high and hi[-1]-hi[0]==len(hi)-1)
def gin_best(hand,lay=()):
    h=tuple(sorted(hand))
    @lru_cache(None)
    def best(cs):
        if not cs:return (0,())
        c=cs[0];rest=cs[1:];cost,parts=best(rest);answer=(cost+value(c),parts)
        for k in range(2,len(rest)+1):
            for others in combinations(rest,k):
                group=(c,)+others
                if valid(group):
                    left=list(rest)
                    for d in others:left.remove(d)
                    v,ps=best(tuple(left))
                    if v<answer[0]:answer=(v,(group,)+ps)
        if lay and any(valid(tuple(m)+(c,)) for m in lay):
            v,ps=best(rest)
            if v<answer[0]:answer=(v,ps)
        return answer
    return best(h)

class Gin(Game):
    def start(self):
        if not hasattr(self,'roundwins'):self.roundwins=[0,0]
        self.start_round();self.deal(10);self.discard=[self.stock.pop()];self.phase='offer';self.passes=0;self.taken=None
    def actions(self,i):
        if self.phase=='offer':return [action('take','Take upcard'),action('pass','Pass')]
        if self.phase=='draw':return [action('draw','Draw stock')]+([action('take','Take discard')] if self.discard else [])
        return [action('discard','Discard '+cardtext(c),card=c) for c in self.hands[i] if c!=self.taken]+[action('knock','Knock / gin, discard '+cardtext(c),card=c) for c in self.hands[i] if c!=self.taken and gin_best([x for x in self.hands[i] if x!=c])[0]<=10]
    def apply(self,i,a):
        t=a['type']
        if t=='pass':
            self.passes+=1;self.advance()
            if self.passes==2:self.phase='draw'
            return
        if t in ('draw','take'):
            self.taken=self.discard.pop() if t=='take' else None;self.hands[i].append(self.taken or self.stock.pop());self.phase='discard';return
        self.discard_card(i,a['card']);self.taken=None
        if t=='knock':
            d,parts=gin_best(self.hands[i]);other=gin_best(self.hands[1-i],parts)[0]
            winner=i if d==0 or d<other else 1-i
            self.points[winner]+=(20+other if d==0 else other-d if winner==i else 10+d-other);self.roundwins[winner]+=1
            if max(self.points)>=100:
                self.points[winner]+=100
                for j in range(2):self.points[j]+=20*self.roundwins[j]
                if not self.roundwins[1-winner]:self.points[winner]+=100
                self.end(self.best(self.points))
            else:self.start();self.dealer=winner;self.turn=1-winner
        elif len(self.stock)<=2:self.start()
        else:self.phase='draw';self.advance()
    def bot(self,i):
        a=self.legal(i)
        if self.phase=='discard':
            k=next((x for x in a if x['type']=='knock'),None)
            return k or min(a,key=lambda x:gin_best([c for c in self.hands[i] if c!=x['card']])[0])
        if self.phase=='offer':return a[-1]
        return a[0]

class Rum(Game):
    five=False
    def start(self):
        self.start_round();self.deal((13 if self.n==2 else 7) if self.five else 10 if self.n==2 else 7 if self.n<=4 else 6);self.discard=[self.stock.pop()];self.meld=[];self.credited=[[] for _ in range(self.n)];self.taken=None;self.must=None;self.phase='draw'
    def choices(self,i,h):
        out=[action('meld','Meld '+', '.join(map(cardtext,cs)),cards=list(cs)) for cs in melds(h,self.five)]
        out += [action('layoff',f'Lay off {cardtext(c)} on meld {j+1}',card=c,meld=j) for c in h for j,m in enumerate(self.meld) if valid(m+[c],self.five)]
        return out
    def actions(self,i):
        if self.phase=='draw':
            out=[action('draw','Draw stock')] if self.stock or len(self.discard)>1 else []
            if self.discard:
                if not self.five:out.append(action('take','Take discard'))
                else:
                    for j,c in enumerate(self.discard):
                        h=self.hands[i]+self.discard[j:]
                        if any(c in a.get('cards',[a.get('card')]) for a in self.choices(i,h)):out.append(action('take',f'Take from {cardtext(c)}',slot=j))
            return out or [action('end','End exhausted hand')]
        out=self.choices(i,self.hands[i])
        if self.must:return [a for a in out if self.must in a.get('cards',[a.get('card')])]
        return out+[action('discard','Discard '+cardtext(c),card=c) for c in self.hands[i] if c!=self.taken or len(self.hands[i])==1]
    def finish(self,i):
        if self.five:
            for j in range(self.n):self.points[j]+=sum(15 if c[0]=='A' else 10 if rank(c)>=10 else 5 for c in self.credited[j])-sum(15 if c[0]=='A' else 10 if rank(c)>=10 else 5 for c in self.hands[j])
            if max(self.points)>=500:self.end(self.best(self.points))
            else:self.start()
        else:
            self.points[i]=sum(value(c) for j,h in enumerate(self.hands) if j!=i for c in h)*(2 if not self.had_meld else 1);self.end([i])
    def apply(self,i,a):
        t=a['type']
        if t=='end':self.end(self.best([-sum(map(value,h)) for h in self.hands]));return
        if t in ('draw','take'):
            self.had_meld=bool(self.credited[i]);self.taken=None;self.must=None
            if t=='draw':
                if not self.stock:self.stock=list(reversed(self.discard));self.discard=[]
                self.hands[i].append(self.stock.pop())
            elif self.five:
                j=a['slot'];self.must=self.discard[j];self.hands[i]+=self.discard[j:];self.discard=self.discard[:j]
            else:self.taken=self.discard.pop();self.hands[i].append(self.taken)
            self.phase='meld';return
        if t=='meld':
            cs=a['cards'];self.meld.append(cs[:])
        elif t=='layoff':cs=[a['card']];self.meld[a['meld']]+=cs
        else:cs=[a['card']];self.discard+=cs
        for c in cs:self.hands[i].remove(c)
        if t!='discard':self.credited[i]+=cs
        self.must=None
        if not self.hands[i]:self.finish(i);return
        if t=='discard':self.advance();self.phase='draw';self.taken=None
    def bot(self,i):
        a=self.legal(i)
        if not a:return None
        m=[x for x in a if x['type'] in ('meld','layoff')]
        if m:return max(m,key=lambda x:len(x.get('cards',[x.get('card')])))
        if self.phase=='draw':return a[0]
        return max(a,key=lambda x:value(x['card']))
    def public(self):return {'Melds':self.meld,'Discard pile':self.discard if self.five else self.discard[-1:]}
class FiveHundred(Rum):five=True
