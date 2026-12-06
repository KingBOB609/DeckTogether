"""Face-down reveal games and beating games. Hidden stock never leaves the server."""
from .core import *

class Reveal(Game):
    mode='beggar'
    def start(self):
        self.start_round();d=self.shuffled();self.hands=[d[i::self.n] for i in range(self.n)];self.stock=[];self.table=[];self.phase='play';self.challenge=None;self.due=0;self.last=None;self.eliminated=set();self.steps=0
    def slappable(self):
        v=[c[0] for c in self.table]
        if not v:return False
        if self.mode=='slap':return v[-1]=='J'
        if self.mode!='rat':return False
        if len(v)>=2 and (v[-1]==v[-2] or v[-1]==v[0] or set(v[-2:])=={'K','Q'} or low(self.table[-1])+low(self.table[-2])==10):return True
        if len(v)>=3 and (v[-1]==v[-3] or v[-2] in 'JQKA' and low(self.table[-1])+low(self.table[-3])==10):return True
        if len(v)>=4:
            order='A23456789TJQK';d=[order.index(c) for c in v[-4:]]
            if all((b-a)%13==1 for a,b in zip(d,d[1:])) or all((a-b)%13==1 for a,b in zip(d,d[1:])):return True
        return False
    def legal(self,i):
        if self.finished or i in self.eliminated:return []
        out=[]
        if self.mode!='beggar' and self.table and (self.hands[i] or self.slappable()):out.append(action('slap','Slap pile'))
        if i==self.turn:
            if self.phase=='reaction':out.append(action('continue','Continue without slap'))
            elif self.hands[i]:out.append(action('reveal','Reveal top card'))
            else:out.append(action('empty','No cards remaining'))
        return out
    def next_live(self,i):
        return next(((i+k)%self.n for k in range(1,self.n+1) if (i+k)%self.n not in self.eliminated and (self.hands[(i+k)%self.n] or self.mode=='rat')),i)
    def collect(self,i):
        self.hands[i]=self.table+self.hands[i];self.table=[];self.challenge=None;self.due=0;self.turn=i;self.phase='play'
        if self.mode=='slap':
            self.rng.shuffle(self.hands[i])
            self.eliminated.update(j for j,h in enumerate(self.hands) if not h and j!=i)
    def after(self):
        self.points=list(map(len,self.hands))
        if max(self.points)==52:self.end(self.best(self.points))
        elif self.steps>=6000:self.note('Digital time limit reached; most cards wins.');self.end(self.best(self.points))
    def apply(self,i,a):
        self.steps+=1;t=a['type']
        if t=='slap':
            if self.slappable():self.collect(i)
            elif self.hands[i]:
                c=self.hands[i].pop()
                if self.mode=='slap' and self.last is not None:self.hands[self.last].insert(0,c)
                else:self.table.insert(0,c)
            self.after();return
        if t=='continue':
            self.phase='play'
            if self.mode=='slap':self.eliminated.update(j for j,h in enumerate(self.hands) if not h)
            if self.due==0 and self.challenge is not None:self.collect(self.challenge)
            elif self.turn in self.eliminated:self.turn=self.next_live(self.turn)
            if len([h for h in self.hands if h])==1 and self.mode!='rat':self.collect(next(j for j,h in enumerate(self.hands) if h))
            self.after();return
        if t=='empty':
            if self.mode=='beggar':self.eliminated.add(i)
            if self.challenge is not None:self.collect(self.challenge)
            else:
                self.turn=self.next_live(i)
                if self.turn==i or not any(self.hands[j] for j in range(self.n) if j!=i):
                    if self.table and any(self.hands):self.collect(next(j for j,h in enumerate(self.hands) if h))
            self.after();return
        c=self.hands[i].pop();self.table.append(c);self.last=i;self.note(f'Seat {i+1} revealed {cardtext(c)}.')
        if self.mode!='slap' and c[0] in 'JQKA':
            self.challenge=i;self.due='JQKA'.index(c[0])+1;self.turn=self.next_live(i)
        elif self.due:
            self.due-=1
            if not self.due and not self.slappable():self.collect(self.challenge)
        else:self.turn=self.next_live(i)
        if self.slappable():self.phase='reaction'
        if not any(self.hands):self.collect(self.challenge if self.challenge is not None else i)
        elif self.mode=='beggar' and sum(bool(h) for h in self.hands)==1:self.collect(next(j for j,h in enumerate(self.hands) if h))
        self.after()
    def bot(self,i):
        opts=self.legal(i)
        if self.slappable() and any(a['type']=='slap' for a in opts):return next(a for a in opts if a['type']=='slap')
        return next((a for a in opts if a['type']!='slap'),None)
    def view(self,i):
        v=super().view(i);v['hand']=['?']*len(self.hands[i]);v['table']=self.table[-8:];return v
    def public(self):return {'Honor payment remaining':self.due,'Challenger':None if self.challenge is None else self.challenge+1,'Slap window':self.phase=='reaction','Pile size':len(self.table)}
class Beggar(Reveal):pass
class Slapjack(Reveal):mode='slap'
class EgyptianRatScrew(Reveal):mode='rat'

class Durak(Game):
    def start(self):
        self.start_round();self.deal(6,[c for c in deck() if rank(c)>=6]);self.trumpcard=self.stock[-1] if self.stock else self.hands[self.dealer][-1]
        if self.stock:self.stock.insert(0,self.stock.pop())
        self.trump=self.trumpcard[1];self.live=list(range(self.n));tr=[(rank(c),i) for i,h in enumerate(self.hands) for c in h if c[1]==self.trump];self.bout(min(tr)[1] if tr else self.turn)
    def next_live(self,i):return next((i+k)%self.n for k in range(1,self.n+1) if (i+k)%self.n in self.live)
    def bout(self,i):
        self.attacker=i;self.defender=self.next_live(i);self.limit=min(6,len(self.hands[self.defender]));self.table=[];self.turn=i;self.phase='attack';self.passed=0
    def beats(self,c,d):return c[1]==d[1] and rank(c)>rank(d) or c[1]==self.trump and d[1]!=self.trump
    def actions(self,i):
        if self.phase=='defend':
            c=self.table[-1][0]
            return [action('defend','Beat with '+cardtext(d),card=d) for d in self.hands[i] if self.beats(d,c)]+[action('take','Pick up bout')]
        ranks={c[0] for pair in self.table for c in pair if c}
        return [action('attack','Attack '+cardtext(c),card=c) for c in self.hands[i] if not self.table or c[0] in ranks]+([action('pass','Pass attack')] if self.table else [])
    def resolve(self,take):
        defender=self.defender;after=self.next_live(defender)
        if take:self.hands[defender]+=[c for pair in self.table for c in pair if c]
        order=[(self.attacker+k)%self.n for k in range(self.n) if (self.attacker+k)%self.n in self.live and (self.attacker+k)%self.n!=defender]+[defender]
        for i in order:
            while len(self.hands[i])<6 and self.stock:self.hands[i].append(self.stock.pop())
        if not self.stock:self.live=[i for i in self.live if self.hands[i]]
        self.points=[int(i not in self.live) for i in range(self.n)]
        if len(self.live)<=1:self.end([i for i in range(self.n) if i not in self.live]);return
        first=after if take else defender
        if first not in self.live:first=self.next_live(first)
        self.bout(first)
    def apply(self,i,a):
        t=a['type']
        if t=='take':self.resolve(True);return
        if t=='attack':
            c=a['card'];self.hands[i].remove(c);self.table.append([c,None]);self.phase='defend';self.turn=self.defender;self.passed=0;return
        if t=='defend':
            c=a['card'];self.hands[i].remove(c);self.table[-1][1]=c
            if len(self.table)>=self.limit or not self.hands[i]:self.resolve(False);return
            self.turn=self.attacker;self.phase='attack';return
        self.passed+=1
        if self.passed>=len(self.live)-1:self.resolve(False);return
        self.turn=self.next_live(i)
        if self.turn==self.defender:self.turn=self.next_live(self.turn)
    def bot(self,i):
        opts=self.legal(i);return min(opts,key=lambda a:(a['type'] in ('take','pass'),rank(a['card']) if 'card' in a else 99))
    def public(self):return {'Trump':self.trump,'Talon bottom':self.trumpcard if self.stock else None,'Attacker':self.attacker+1,'Defender':self.defender+1}
