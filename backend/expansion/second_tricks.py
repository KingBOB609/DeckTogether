"""Additional trick-taking games."""
from .tricks import TrickGame
from .core import *

class Whist(TrickGame):
    def start(self):
        self.start_round();self.setup();self.deal(13);self.upcard=self.hands[self.dealer][-1];self.trump=self.upcard[1];self.phase='play'
    def finish_round(self):
        totals=[self.tricks[0]+self.tricks[2],self.tricks[1]+self.tricks[3]]
        self.points=[max(0,totals[i%2]-6) for i in range(4)];self.end(self.best(self.points))
    def public(self):return dict(super().public(),**{'Trump card':self.upcard,'Partnerships':'Seats 1 & 3 vs 2 & 4'})

class OhHell(TrickGame):
    def start(self):
        if not hasattr(self,'pattern'):
            m=min(10,51//self.n);self.pattern=list(range(1,m+1))+list(range(m-1,0,-1))
        self.start_round();self.setup();self.deal(self.pattern[self.round-1]);self.trump=self.stock[-1][1];self.bids=[None]*self.n;self.phase='bid'
    def actions(self,i):
        if self.phase=='bid':
            return [action('bid',f'Bid {v}',value=v) for v in range(len(self.hands[i])+1)]
        return super().actions(i)
    def apply(self,i,a):
        if a['type']=='bid':
            self.bids[i]=a['value'];self.advance()
            if None not in self.bids:self.phase='play'
        else:super().apply(i,a)
    def finish_round(self):
        for i,v in enumerate(self.tricks):self.points[i]+=v+10*(v==self.bids[i])
        if self.round==len(self.pattern):self.end(self.best(self.points))
        else:self.start()
    def public(self):return dict(super().public(),Bids=self.bids,**{'Deal pattern':self.pattern,'Trump card':self.stock[-1]})

class Pitch(TrickGame):
    def start(self):
        self.start_round();self.setup();self.deal(6);self.phase='bid';self.bids=0;self.bidder=None;self.called=0;self.captured=[[] for _ in range(self.n)];self.dealt=[c for h in self.hands for c in h]
    def actions(self,i):
        if self.phase=='bid':
            minimum=max(2,self.bids+(0 if i==self.dealer and self.bids<4 else 1))
            return [action('bid',f'Bid {v}',value=v) for v in range(minimum,5)]+[action('pass','Pass')]
        return super().actions(i)
    def playable(self,i):
        if not self.table:return self.hands[i]
        led=self.table[0][1][1];h=self.hands[i]
        return [c for c in h if c[1] in (led,self.trump)] or h
    def apply(self,i,a):
        if self.phase=='bid':
            if a['type']=='bid':self.bidder=i;self.bids=a['value']
            self.called+=1;self.advance()
            if self.called==self.n or self.bids==4:
                if self.bidder is None:self.start();return
                self.turn=self.bidder;self.phase='play'
            return
        if not self.trump:self.trump=a['card'][1]
        super().apply(i,a)
    def won_trick(self,w):
        self.captured[w]+=[c for _,c in self.last]
        if not any(self.hands):self.finish_round()
    def finish_round(self):
        tr=[c for c in self.dealt if c[1]==self.trump];high=max(tr,key=rank);lo=min(tr,key=rank)
        order=[]
        for c in (high,lo,'J'+self.trump):
            order.append(next((i for i,h in enumerate(self.captured) if c in h),None))
        values=[sum({'A':4,'K':3,'Q':2,'J':1,'T':10}.get(c[0],0) for c in h) for h in self.captured]
        game=self.best(values);order.append(game[0] if len(game)==1 else None)
        earned=[order.count(i) for i in range(self.n)];b=self.bidder
        smudge=self.bids==4 and earned[b]==4 and self.points[b]>=0
        for i,v in enumerate(earned):self.points[i]+=v if i!=b or v>=self.bids else -self.bids
        if smudge or self.points[b]>=7:self.end([b]);return
        winner=next((i for i in order if i is not None and self.points[i]>=7),None)
        if winner is not None:self.end([winner])
        else:self.start()
    def public(self):return dict(super().public(),**{'Bid':self.bids,'Pitcher':None if self.bidder is None else self.bidder+1,'Target':7})
