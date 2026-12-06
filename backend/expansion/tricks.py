from .core import *
from ..standard_scoring import spades_score
class TrickGame(Game):
    def setup(self):self.table=[];self.last=[];self.tricks=[0]*self.n;self.trump=None;self.live=list(range(self.n));self.mode='high'
    def suit(self,c):
        if getattr(self,'bowers',False) and self.trump and c[0]=='J' and red(c)==(self.trump in 'HD'):return self.trump
        return c[1]
    def strength(self,c,led):
        s=self.suit(c);v=rank(c)
        if getattr(self,'bowers',False) and s==self.trump and c[0]=='J':v=100+int(c[1]==self.trump)
        if self.mode=='low':v=-v
        return (2 if s==self.trump else 1 if s==led else 0,v)
    def playable(self,i):
        h=self.hands[i];led=self.suit(self.table[0][1]) if self.table else None
        return [c for c in h if self.suit(c)==led] or h if led else h
    def actions(self,i):return [action('play',cardtext(c),card=c) for c in self.playable(i)]
    def next_live(self,i):return next((i+k)%self.n for k in range(1,self.n+1) if (i+k)%self.n in self.live)
    def apply(self,i,a):
        c=a['card'];self.hands[i].remove(c);self.table.append([i,c]);self.note(f'Seat {i+1} played {cardtext(c)}.')
        if len(self.table)<len(self.live):self.turn=self.next_live(i);return
        led=self.suit(self.table[0][1]);w=max(self.table,key=lambda x:self.strength(x[1],led))[0];self.tricks[w]+=1;self.last=self.table[:];self.table=[];self.turn=w;self.note(f'Seat {w+1} won the trick.');self.won_trick(w)
    def won_trick(self,w):
        if not any(self.hands[i] for i in self.live):self.finish_round()
    def public(self):return {'Trump':self.trump or 'None','Tricks':self.tricks,'Last trick':self.last,'Hierarchy':self.mode}
class Spades(TrickGame):
    def start(self):
        if not hasattr(self,'bags'):self.bags=[0]*self.n
        self.start_round();self.setup();d=deck();remainder=len(d)%self.n
        for c in ['2C','2D','2H','3C','3D','3H'][:remainder]:d.remove(c)
        self.deal(len(d)//self.n,d);self.trump='S';self.bids=[None]*self.n;self.broken=False;self.phase='bid'
    def actions(self,i):
        if self.phase=='bid':return [action('bid','Nil (0)' if x==0 else f'Bid {x}',value=x) for x in range(len(self.hands[i])+1)]
        return super().actions(i)
    def playable(self,i):
        h=super().playable(i)
        return ([c for c in h if c[1]!='S'] or h) if not self.table and not self.broken else h
    def apply(self,i,a):
        if a['type']=='bid':
            self.bids[i]=a['value'];self.advance()
            if all(x is not None for x in self.bids):self.phase='play'
        else:
            if a['card'][1]=='S':self.broken=True
            super().apply(i,a)
    def finish_round(self):
        teams=[(0,2),(1,3)] if self.n==4 else [(i,) for i in range(self.n)]
        for team in teams:
            score,bag=spades_score([self.bids[i] for i in team],[self.tricks[i] for i in team],self.bags[team[0]])
            for i in team:self.points[i]+=score;self.bags[i]=bag
        if max(self.points)>=500 and len(self.best(self.points))==len(teams[0]):self.end(self.best(self.points))
        else:self.start()
    def bot(self,i):
        if self.phase=='bid':
            h=self.hands[i];v=max(1,sum(c[0] in 'AK' or (c[1]=='S' and c[0] in 'TJQ') for c in h));return self.legal(i)[min(v,len(h))]
        return super().bot(i)
    def public(self):return dict(super().public(),Bids=self.bids,Bags=self.bags,Target=500)
class Hearts(TrickGame):
    def start(self):
        self.start_round();self.setup();d=deck()
        if self.n==3:d.remove('2D')
        if self.n==5:d.remove('2C');d.remove('2D') # 50 cards, keeps all 26 penalty points
        self.deal(len(d)//self.n,d);self.penalty=[0]*self.n;self.broken=False;self.open='2C' if '2C' in d else '3C';self.passes=[None]*self.n;self.phase='pass';self.offset=(self.round%4 if self.n==4 else (self.round-1)%(self.n-1)+1)
        if self.n==4:self.offset={1:1,2:3,3:2,0:0}[self.offset]
        if not self.offset:self.begin_play()
    def begin_play(self):self.phase='play';self.turn=next(i for i,h in enumerate(self.hands) if self.open in h)
    def actions(self,i):
        if self.phase=='pass':return [action('pass_cards','Pass '+', '.join(map(cardtext,cs)),cards=list(cs)) for cs in combinations(self.hands[i],3)]
        return super().actions(i)
    def playable(self,i):
        h=super().playable(i);first=sum(self.tricks)==0
        if first and not self.table:return [self.open]
        if first and self.table:return [c for c in h if c[1]!='H' and c!='QS'] or h
        if not self.table and not self.broken:return [c for c in h if c[1]!='H'] or h
        return h
    def apply(self,i,a):
        if self.phase=='pass':
            self.passes[i]=a['cards'];self.advance()
            if all(x is not None for x in self.passes):
                for j,cs in enumerate(self.passes):
                    for c in cs:self.hands[j].remove(c)
                for j,cs in enumerate(self.passes):self.hands[(j+self.offset)%self.n]+=cs
                self.begin_play()
            return
        if a['card'][1]=='H':self.broken=True
        super().apply(i,a)
    def won_trick(self,w):
        self.penalty[w]+=sum(int(c[1]=='H')+13*int(c=='QS') for _,c in self.last);super().won_trick(w)
    def finish_round(self):
        for i,v in enumerate(self.penalty):self.points[i]+= (0 if v==26 else 26) if 26 in self.penalty else v
        if max(self.points)>=100:self.end(self.best(self.points,True))
        else:self.start()
class Euchre(TrickGame):
    bowers=True
    def start(self):
        self.start_round();self.setup();self.deal(5,[c for c in deck() if c[0] in '9TJQKA']);self.up=self.stock.pop();self.phase='order';self.passes=0;self.maker=None;self.alone=False
    def actions(self,i):
        if self.phase in ('order','call'):
            suits=[self.up[1]] if self.phase=='order' else [s for s in SUITS if s!=self.up[1]]
            return [action('call',f'Call {s}'+(' alone' if solo else ''),suit=s,alone=solo) for s in suits for solo in ([False,True] if self.n==4 else [False])]+[action('pass','Pass')]
        if self.phase=='discard':return [action('discard','Discard '+cardtext(c),card=c) for c in self.hands[i]]
        return super().actions(i)
    def begin_play(self):
        self.phase='play';self.live=[i for i in range(self.n) if not(self.alone and i==(self.maker+2)%self.n)];self.turn=self.next_live(self.dealer)
    def apply(self,i,a):
        if self.phase in ('order','call'):
            if a['type']=='pass':
                self.passes+=1;self.advance()
                if self.passes==self.n:
                    if self.phase=='order':self.phase='call';self.passes=0
                    else:self.start()
                return
            self.maker=i;self.trump=a['suit'];self.alone=a['alone']
            if self.phase=='order':self.hands[self.dealer].append(self.up);self.phase='discard';self.turn=self.dealer
            else:self.begin_play()
        elif self.phase=='discard':self.hands[i].remove(a['card']);self.begin_play()
        else:super().apply(i,a)
    def finish_round(self):
        team=[self.maker] if self.n==2 else [self.maker,(self.maker+2)%4];other=[i for i in range(self.n) if i not in team];count=sum(self.tricks[i] for i in team)
        for i in (team if count>=3 else other):self.points[i]+= (4 if self.alone else 2) if count==5 else 1 if count>=3 else 2
        if max(self.points)>=10:self.end(self.best(self.points))
        else:self.start()
    def bot(self,i):
        if self.phase in ('order','call'):
            a=self.legal(i);calls=[x for x in a if x['type']=='call' and not x['alone']];best=max(calls,key=lambda x:sum(c[1]==x['suit'] or c[0]=='J' and red(c)==(x['suit'] in 'HD') for c in self.hands[i]));return best if sum(c[1]==best['suit'] for c in self.hands[i])>=2 else a[-1]
        return super().bot(i)
    def public(self):return dict(super().public(),Upcard=self.up,Maker=self.maker+1 if self.maker is not None else None,Alone=self.alone)
class GermanWhist(TrickGame):
    def start(self):self.start_round();self.setup();self.deal(13);self.trump=self.stock[-1][1];self.phase='build';self.count=0
    def won_trick(self,w):
        self.count+=1
        if self.stock:
            self.hands[w].append(self.stock.pop());self.hands[1-w].append(self.stock.pop())
            if not self.stock:self.phase='score';self.tricks=[0,0]
        elif not self.hands[w]:self.points=self.tricks[:];self.end(self.best(self.points))
    def public(self):return dict(super().public(),**{'Visible stock':self.stock[-1] if self.stock else None,'Stage':self.phase})
class Rat(TrickGame):
    def start(self):self.survivors=list(range(self.n));self.size=7;self.start_round();self.deal_rat(None)
    def deal_rat(self,chooser):
        self.setup();self.live=self.survivors[:];self.stock=self.shuffled();self.hands=[[] for _ in range(self.n)]
        for i in self.live:self.hands[i]=[self.stock.pop() for _ in range(self.size)]
        if self.size==4:
            rain=[i for i in self.live if len(set(c[1] for c in self.hands[i]))==4]
            if rain:self.note('Rainbow hand!');self.size-=1;self.round+=1;self.deal_rat(self.rng.choice(rain));return
        self.phase='choose' if chooser is not None else 'play';self.turn=chooser if chooser is not None else self.live[0];self.trump=self.stock[-1][1] if chooser is None else None
    def actions(self,i):return [action('trump','Choose '+s,suit=s) for s in SUITS] if self.phase=='choose' else super().actions(i)
    def apply(self,i,a):
        if a['type']=='trump':self.trump=a['suit'];self.phase='play'
        else:super().apply(i,a)
    def finish_round(self):
        self.survivors=[i for i in self.live if self.tricks[i]>0];self.points=[int(i in self.survivors) for i in range(self.n)]
        if len(self.survivors)==1:self.end(self.survivors);return
        best=max(self.tricks[i] for i in self.survivors);tied=[i for i in self.survivors if self.tricks[i]==best];cut=self.shuffled()
        while len(tied)>1:
            vals={i:rank(cut.pop()) for i in tied};tied=[i for i in tied if vals[i]==max(vals.values())]
            if len(cut)<len(tied):cut=self.shuffled()
        self.size-=1;self.round+=1;self.deal_rat(tied[0])
    def public(self):return dict(super().public(),Survivors=[i+1 for i in self.survivors],**{'Cards per round':self.size})
class HogPig(TrickGame):
    bowers=True
    def start(self):
        self.start_round();self.setup();self.deal(6,[c for c in deck() if c[0] in '9TJQKA']);self.phase='bid';self.bid=0;self.maker=None;self.special='';self.bidding=0;self.player_bids=[None]*self.n
    def actions(self,i):
        if self.phase=='bid':
            out=[action('bid',f'{m} {x if x<7 else "Pig It" if x==7 else "Hog It"}',level=x,mode=m) for x in range(self.bid+1,9) for m in ['high','low',*SUITS]]
            if not(self.bidding==3 and self.bid==0):out.append(action('pass','Pass'))
            return out
        if self.phase=='give':return [action('give','Give '+cardtext(c),card=c) for c in self.hands[i]]
        if self.phase=='discard':return [action('discard','Discard '+cardtext(c),card=c) for c in self.hands[i]]
        return super().actions(i)
    def begin_play(self):self.phase='play';self.turn=self.maker;self.live=[i for i in range(4) if not(self.bid>=7 and i==(self.maker+2)%4)]
    def apply(self,i,a):
        if self.phase=='bid':
            if a['type']=='bid':self.bid=a['level'];self.maker=i;self.mode=a['mode'] if a['mode'] in ('high','low') else 'high';self.trump=a['mode'] if a['mode'] in SUITS else None
            if a['type']=='bid':
                self.player_bids[i]={'level':a['level'],'mode':a['mode']}
                self.note(f"Seat {i+1} bid {a['label']}.")
            else:
                self.player_bids[i]={'pass':True}
                self.note(f'Seat {i+1} passed.')
            self.bidding+=1;self.advance()
            if self.bidding==4:
                if self.bid==7:self.phase='give';self.turn=(self.maker+2)%4
                else:self.begin_play()
        elif self.phase=='give':self.hands[i].remove(a['card']);self.hands[self.maker].append(a['card']);self.phase='discard';self.turn=self.maker
        elif self.phase=='discard':self.hands[i].remove(a['card']);self.begin_play()
        else:super().apply(i,a)
    def finish_round(self):
        team=[self.maker,(self.maker+2)%4];n=sum(self.tricks[i] for i in team);target=min(self.bid,6)
        if self.bid>=7:sc=(12 if self.bid==7 else 24)*(1 if n==6 else -1)
        else:sc=n if n>=target else -5
        for i in range(4):self.points[i]+=sc if i in team else 6-n
        if max(self.points)>=50:self.end(self.best(self.points))
        else:self.start()
    def bot(self,i):
        if self.phase=='bid':
            a=self.legal(i);normal=[x for x in a if x['type']=='bid' and x['level']<=3];return self.rng.choice(normal) if normal else a[-1]
        return super().bot(i)
    def public(self):return dict(super().public(),Bid=self.bid,Maker=self.maker+1 if self.maker is not None else None,**{'Player bids':[dict(b) if b is not None else None for b in self.player_bids]})
