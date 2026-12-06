"""Piquet and rubber Bridge, with public declarations/dummy cards."""
from .core import *
from .tricks import TrickGame

class Piquet(TrickGame):
    def start(self):
        self.start_round();self.setup();self.deal(12,[c for c in deck() if rank(c)>=7]);self.phase='exchange';self.exchanges=0;self.declarations=[]
        for i,h in enumerate(self.hands):
            if not any(c[0] in 'JQK' for c in h):self.points[i]+=10;self.note(f'Seat {i+1} has carte blanche.')
    def actions(self,i):
        if self.phase=='exchange':
            limit=min(5 if self.exchanges==0 else len(self.stock),len(self.stock))
            return [action('exchange','Exchange '+(', '.join(map(cardtext,cs)) or 'none'),cards=list(cs)) for k in range(limit+1) for cs in combinations(self.hands[i],k)]
        return super().actions(i)
    def declare(self):
        suit=[];seq=[];sets=[]
        for h in self.hands:
            suit.append(max((len(cards),sum(11 if c[0]=='A' else min(rank(c),10) for c in cards)) for s in SUITS for cards in [[c for c in h if c[1]==s]]))
            runs=[]
            for s in SUITS:
                vals=sorted(rank(c) for c in h if c[1]==s);r=[]
                for v in vals:
                    if r and v!=r[-1]+1:
                        if len(r)>=3:runs.append((len(r),r[-1]))
                        r=[]
                    r.append(v)
                if len(r)>=3:runs.append((len(r),r[-1]))
            seq.append(max(runs,default=(0,0)));cnt=Counter(c[0] for c in h);sets.append(max(((v,rank(r+'S')) for r,v in cnt.items() if v>=3),default=(0,0)))
        for label,vs,score in [('Point',suit,lambda v:v[0]),('Sequence',seq,lambda v:v[0]+10*(v[0]>=5)),('Set',sets,lambda v:14 if v[0]==4 else 3 if v[0]==3 else 0)]:
            best=self.best(vs)
            if len(best)==1:self.points[best[0]]+=score(vs[best[0]])
            self.declarations.append([label,vs])
        self.phase='play';self.turn=1-self.dealer
    def apply(self,i,a):
        if a['type']=='exchange':
            for c in a['cards']:self.hands[i].remove(c);self.hands[i].append(self.stock.pop())
            self.exchanges+=1;self.advance()
            if self.exchanges==2:self.declare()
            return
        if not self.table:self.points[i]+=1
        super().apply(i,a)
    def won_trick(self,w):
        if self.last[0][0]!=w:self.points[w]+=1
        if not any(self.hands):
            self.points[w]+=1;best=self.best(self.tricks)
            if len(best)==1:self.points[best[0]]+=40 if self.tricks[best[0]]==12 else 10
            if self.round>=6:self.end(self.best(self.points))
            else:self.start()
    def public(self):return dict(super().public(),Declarations=self.declarations)

DENOMS='CDHSN'
class Bridge(TrickGame):
    def start(self):
        if not hasattr(self,'below'):self.below=[0,0];self.games=[0,0];self.totals=[0,0]
        self.start_round();self.setup();self.deal(13);self.turn=self.dealer;self.phase='auction';self.contract=None;self.bidder=None;self.double=1;self.passes=0;self.first={};self.auction=[];self.declarer=None;self.dummy=None;self.revealed=False;self.honor=[0,0]
    def actions(self,i):
        if self.phase=='auction':
            out=[action('pass','Pass')]
            current=-1 if self.contract is None else self.contract
            out += [action('bid',f'{v//5+1} '+('NT' if DENOMS[v%5]=='N' else DENOMS[v%5]),value=v) for v in range(current+1,35)]
            if self.bidder is not None:
                if i%2!=self.bidder%2 and self.double==1:out.append(action('double','Double'))
                if i%2==self.bidder%2 and self.double==2:out.append(action('redouble','Redouble'))
            return out
        return [action('play',cardtext(c)+(f' from dummy' if i==self.dummy else ''),card=c,seat=i) for c in self.playable(i)]
    def legal(self,i):
        if self.finished:return []
        controller=self.declarer if self.turn==self.dummy and self.phase=='play' else self.turn
        return self.actions(self.turn) if i==controller else []
    def apply(self,i,a):
        t=a['type']
        if self.phase=='auction':
            self.auction.append([i+1,a['label']])
            if t=='pass':self.passes+=1
            else:
                self.passes=0
                if t=='bid':
                    self.contract=a['value'];self.bidder=i;self.double=1;self.first.setdefault((i%2,self.contract%5),i)
                elif t=='double':self.double=2
                else:self.double=4
            if self.contract is None and self.passes==4:self.start();return
            if self.contract is not None and self.passes==3:
                self.declarer=self.first[self.bidder%2,self.contract%5];self.dummy=(self.declarer+2)%4;d=DENOMS[self.contract%5];self.trump=None if d=='N' else d;self.turn=(self.declarer+1)%4;self.phase='play'
                for j,h in enumerate(self.hands):
                    n=sum(c[0] in 'AKQJT' and c[1]==self.trump for c in h) if self.trump else sum(c[0]=='A' for c in h)
                    self.honor[j%2]+=150 if (self.trump and n==5 or not self.trump and n==4) else 100 if self.trump and n==4 else 0
                return
            self.advance();return
        self.revealed=True;super().apply(a['seat'],a)
    def finish_round(self):
        team=self.declarer%2;opp=1-team;level=self.contract//5+1;den=DENOMS[self.contract%5];vul=bool(self.games[team]);need=6+level;won=self.tricks[team]+self.tricks[team+2];d=self.double
        for t in range(2):self.totals[t]+=self.honor[t]
        if won>=need:
            contract=(40+30*(level-1) if den=='N' else level*(20 if den in 'CD' else 30))*d
            self.below[team]+=contract;self.totals[team]+=contract
            over=won-need;self.totals[team]+=over*((20 if den in 'CD' else 30) if d==1 else (200 if vul else 100)*(d//2))
            self.totals[team]+={1:0,2:50,4:100}[d]
            if level==6:self.totals[team]+=750 if vul else 500
            if level==7:self.totals[team]+=1500 if vul else 1000
            if self.below[team]>=100:
                self.games[team]+=1;self.below=[0,0]
                if self.games[team]==2:
                    self.totals[team]+=500 if self.games[opp] else 700
                    self.points=[self.totals[i%2] for i in range(4)];self.end(self.best(self.points));return
        else:
            down=need-won
            penalty=down*(100 if vul else 50) if d==1 else ((200+300*(down-1)) if vul else (100+200*min(2,down-1)+300*max(0,down-3)))*(d//2)
            self.totals[opp]+=penalty
        self.points=[self.totals[i%2] for i in range(4)];self.start()
    def view(self,i):
        v=super().view(i)
        if self.phase=='play' and self.turn==self.dummy:v['turn']=self.declarer
        return v
    def bot(self,i):
        a=self.legal(i)
        if self.phase=='auction':
            if self.contract is None:
                hcp=sum({'A':4,'K':3,'Q':2,'J':1}.get(c[0],0) for c in self.hands[i])
                if hcp>=12:
                    s=max(SUITS,key=lambda x:sum(c[1]==x for c in self.hands[i]));return next(x for x in a if x.get('value')==DENOMS.index(s))
            return a[0]
        return self.rng.choice(a)
    def public(self):return dict(super().public(),Auction=self.auction,Contract=None if self.contract is None else str(self.contract//5+1)+DENOMS[self.contract%5],Declarer=None if self.declarer is None else self.declarer+1,Dummy=self.hands[self.dummy] if self.revealed and self.dummy is not None else [],**{'Below line':self.below,'Games won':self.games,'Multiplier':self.double})
