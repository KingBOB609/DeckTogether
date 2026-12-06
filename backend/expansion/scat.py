"""American Scat (draw/discard 31), not the exchange-table game or German Skat."""
from .core import *

def scat_value(h):
    return max(sum(11 if c[0]=='A' else min(10,rank(c)) for c in h if c[1]==s) for s in SUITS)

class Scat(Game):
    def start(self):
        if not hasattr(self,'lives'):self.lives=[3]*self.n
        while True:
            self.start_round();self.live=[i for i,v in enumerate(self.lives) if v>=0]
            self.stock=self.shuffled();self.hands=[[self.stock.pop() for _ in range(3)] if i in self.live else [] for i in range(self.n)]
            self.discard=[self.stock.pop()];self.knocker=None;self.final=[];self.taken=None;self.phase='draw';self.table=[]
            if self.turn not in self.live:self.turn=self.next_live(self.turn)
            winners=[i for i in self.live if scat_value(self.hands[i])==31]
            if not winners:return
            if self.penalize({i:1 for i in self.live if i not in winners}):return
    def next_live(self,i):return next((i+k)%self.n for k in range(1,self.n+1) if (i+k)%self.n in self.live)
    def actions(self,i):
        if self.phase=='discard':return [action('discard','Discard '+cardtext(c),card=c) for c in self.hands[i] if c!=self.taken]
        out=[action('draw','Draw stock')] if self.stock else [action('score','End exhausted hand')]
        if self.discard:out.append(action('take','Take discard'))
        if self.knocker is None:out.append(action('knock','Knock'))
        return out
    def penalize(self,losses):
        old=self.lives[:]
        for i,v in losses.items():self.lives[i]-=v
        live=[i for i,v in enumerate(self.lives) if v>=0]
        if not live:self.lives=old;return False
        self.points=[max(-1,x) for x in self.lives]
        if len(live)==1:self.end(live);return True
        return False
    def score(self,blitz=None):
        values={i:scat_value(self.hands[i]) for i in self.live}
        if blitz is not None:losses={i:1 for i in self.live if i!=blitz}
        else:
            low=min(values.values());losers=[i for i,v in values.items() if v==low]
            if self.knocker in losers and len(losers)>1:losers.remove(self.knocker)
            losses={i:2 if i==self.knocker else 1 for i in losers}
        self.note('Hand totals: '+', '.join(f'Seat {i+1}: {v}' for i,v in values.items()))
        if not self.penalize(losses):self.start()
    def apply(self,i,a):
        t=a['type']
        if t=='score':self.score();return
        if t=='knock':
            self.knocker=i;self.final=[j for j in self.live if j!=i];self.turn=self.next_live(i);self.note(f'Seat {i+1} knocks.');return
        if t in ('draw','take'):
            self.taken=self.discard.pop() if t=='take' else None;self.hands[i].append(self.taken or self.stock.pop());self.phase='discard';return
        self.discard_card(i,a['card']);self.taken=None
        if scat_value(self.hands[i])==31:self.score(i);return
        if self.knocker is not None:
            self.final.remove(i)
            if not self.final:self.score();return
        self.phase='draw';self.turn=self.next_live(i)
    def bot(self,i):
        a=self.legal(i);h=self.hands[i]
        if self.phase=='discard':return max(a,key=lambda x:scat_value([c for c in h if c!=x['card']]))
        if self.knocker is None and scat_value(h)>=26:return next(x for x in a if x['type']=='knock')
        if self.discard and max(scat_value(cs) for cs in combinations(h+[self.discard[-1]],3))>scat_value(h):return next(x for x in a if x['type']=='take')
        return a[0]
    def public(self):return {'Lives':self.lives[:],'Knocker':None if self.knocker is None else self.knocker+1,'Final turns':len(self.final)}
