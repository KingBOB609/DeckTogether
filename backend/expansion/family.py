from .core import *
class GoFish(Game):
    def start(self):
        self.start_round();self.deal(7 if self.n<=3 else 5);self.books=[[] for _ in range(self.n)];self.phase='ask'
        for i in range(self.n):self.book(i)
        if any(not h for h in self.hands):self.end(self.best(self.points))
    def book(self,i):
        for r,count in Counter(c[0] for c in self.hands[i]).items():
            if count==4:self.hands[i]=[c for c in self.hands[i] if c[0]!=r];self.books[i].append(r);self.points[i]+=1
    def actions(self,i):return [action('ask',f'Ask seat {j+1} for {r}',target=j,rank=r) for r in sorted(set(c[0] for c in self.hands[i])) for j in range(self.n) if j!=i and self.hands[j]]
    def apply(self,i,a):
        j,r=a['target'],a['rank'];cards=[c for c in self.hands[j] if c[0]==r];self.note(f'Seat {i+1} asked seat {j+1} for {r}.')
        if cards:self.hands[j]=[c for c in self.hands[j] if c[0]!=r];self.hands[i]+=cards;self.note(f'Received {len(cards)} cards.')
        else:
            if self.stock:self.hands[i].append(self.stock.pop())
            self.note('Go fish!');self.advance()
        self.book(i)
        if any(not h for h in self.hands) or not self.stock:self.end(self.best(self.points))
    def public(self):return {'Books':self.books}
class OldMaid(Game):
    def start(self):
        self.start_round();d=deck();d.remove('QC');d=self.shuffled(d);self.hands=[d[i::self.n] for i in range(self.n)];self.phase='draw'
        for i in range(self.n):self.pair(i)
        if sum(map(len,self.hands))==1:self.finish()
        else:self.turn=next(i for i in range(self.n) if self.hands[i])
    def pair(self,i):
        h=self.hands[i]
        for r,n in Counter(c[0] for c in h).items():
            for c in [x for x in h if x[0]==r][:n//2*2]:h.remove(c)
        self.rng.shuffle(h)
    def source(self,i):return next((i-k)%self.n for k in range(1,self.n) if self.hands[(i-k)%self.n])
    def actions(self,i):return [action('take',f'Draw face-down card {k+1} from seat {self.source(i)+1}',slot=k) for k in range(len(self.hands[self.source(i)]))]
    def finish(self):self.end([i for i,h in enumerate(self.hands) if not h])
    def apply(self,i,a):
        self.hands[i].append(self.hands[self.source(i)].pop(a['slot']));self.pair(i)
        if sum(map(len,self.hands))==1:self.finish();return
        self.turn=next((i+k)%self.n for k in range(1,self.n+1) if self.hands[(i+k)%self.n])
class ScrewNeighbor(Game):
    def start(self):self.points=[3]*self.n;self.active=list(range(self.n));self.new_round()
    def new_round(self):
        self.start_round();self.dealer=next((self.dealer+k)%self.n for k in range(self.n) if (self.dealer+k)%self.n in self.active);self.stock=self.shuffled();self.hands=[[self.stock.pop()] if i in self.active else [] for i in range(self.n)];self.order=[(self.dealer+k)%self.n for k in range(1,self.n+1) if (self.dealer+k)%self.n in self.active];self.turn=self.order[0];self.phase='trade';self.protected={i for i in self.active if self.hands[i][0][0]=='K'}
    def actions(self,i):return [action('keep','Keep card'),action('trade','Trade with stock' if i==self.dealer else 'Trade with next player')]
    def apply(self,i,a):
        if a['type']=='trade' and i not in self.protected:
            if i==self.dealer:self.hands[i]=[self.stock.pop()]
            else:
                j=self.order[self.order.index(i)+1]
                if j not in self.protected:self.hands[i],self.hands[j]=self.hands[j],self.hands[i]
                else:self.note('King blocks trade.')
            self.protected.update(j for j in self.active if self.hands[j][0][0]=='K')
        if i!=self.dealer:self.turn=self.order[self.order.index(i)+1];return
        vals={j:(11.5 if self.hands[j][0][0]=='A' else rank(self.hands[j][0])) for j in self.active if j not in self.protected};self.note('Revealed: '+', '.join(f'{j+1}: {cardtext(self.hands[j][0])}' for j in self.active))
        for j,v in vals.items():
            if v==max(vals.values()):self.points[j]-=1
        alive=[j for j in self.active if self.points[j]>0]
        if len(alive)<=1:self.end(alive);return
        self.active=alive;self.new_round()
    def bot(self,i):return self.legal(i)[int(rank(self.hands[i][0])>=10 and i not in self.protected)]
    def public(self):return {'Lives':self.points,'Revealed kings':sorted(i+1 for i in self.protected)}
class War(Game):
    def start(self):
        self.start_round();d=self.shuffled();self.hands=[d[:26],d[26:]];self.phase='flip';self.seen=set();self.points=[26,26]
    def legal(self,i):return [] if self.finished else [action('flip','Flip / resolve war')] if i==self.turn else []
    def apply(self,i,a):
        pile=[];self.table=[]
        while True:
            if not all(self.hands):self.end([j for j,h in enumerate(self.hands) if h]);return
            cs=[h.pop(0) for h in self.hands];pile+=cs;self.table=cs[:];v=[rank(c) for c in cs]
            if v[0]!=v[1]:
                w=int(v[1]>v[0]);self.hands[w]+=pile;break
            self.note('War!')
            if min(map(len,self.hands))<2:
                w=[j for j,h in enumerate(self.hands) if len(h)>=2];self.points=[52 if j in w else 0 for j in range(2)];self.end(w);return
            pile += [h.pop(0) for h in self.hands]
        self.points=list(map(len,self.hands));key=tuple(tuple(h) for h in self.hands)
        if key in self.seen:self.note('Repeated exact state; draw.');self.end([])
        else:self.seen.add(key);self.advance()
    def view(self,i):v=super().view(i);v['hand']=[];return v
class Speed(Game):
    def start(self):
        self.start_round();d=self.shuffled();self.hands=[d[:5],d[26:31]];self.draws=[d[5:20],d[31:46]];self.sides=[d[20:25],d[46:51]];self.piles=[[d[25]],[d[51]]];self.phase='race';self.turn=None;self.unstick()
    def available(self,i):return [action('play',f'{cardtext(c)} → pile {j+1}',card=c,pile=j) for c in self.hands[i] for j,p in enumerate(self.piles) if (rank(c)-rank(p[-1]))%13 in (1,12)]
    def legal(self,i):
        if self.finished:return []
        if not self.hands[i] and not self.draws[i]:return [action('speed','Speed!')]
        return self.available(i)
    def unstick(self):
        if any(not h for h in self.hands):return
        for _ in range(100):
            if any(self.available(i) for i in range(2)):return
            if not all(self.sides):
                d=self.shuffled(sum(self.piles,[])+sum(self.sides,[]));self.sides=[d[::2],d[1::2]];self.piles=[[],[]]
            for j in range(2):self.piles[j].append(self.sides[j].pop())
        self.note('Repeated blocked positions; draw.');self.end([])
    def apply(self,i,a):
        if a['type']=='speed':self.end([i]);return
        c=a['card'];self.hands[i].remove(c);self.piles[a['pile']].append(c)
        if self.draws[i]:self.hands[i].append(self.draws[i].pop())
        self.points=[len(h)+len(d) for h,d in zip(self.hands,self.draws)];self.unstick()
    def public(self):return {'Active piles':[p[-1] for p in self.piles],'Draw counts':list(map(len,self.draws))}
class Golf(Game):
    def start(self):
        self.start_round();self.deal(6);self.discard=[self.stock.pop()];self.visible=[set() for _ in range(self.n)];self.phase='reveal';self.drawn=None
    def actions(self,i):
        if self.phase=='reveal':return [action('reveal',f'Reveal slots {a+1} and {b+1}',slots=[a,b]) for a,b in combinations(range(6),2)]
        if self.phase=='draw':return [action('draw','Draw stock')] * bool(self.stock or len(self.discard)>1)+[action('take','Take discard')]
        return [action('swap',f'Swap into slot {k+1}',slot=k) for k in range(6)]+([action('discard','Discard drawn card')] if self.from_stock else [])
    def hole(self,i):
        h=self.hands[i];value=lambda c: -2 if c[0]=='2' else 0 if c[0]=='K' else min(10,low(c));return sum(0 if h[k][0]==h[k+3][0] else value(h[k])+value(h[k+3]) for k in range(3))
    def apply(self,i,a):
        t=a['type']
        if t=='reveal':
            self.visible[i]=set(a['slots']);self.advance()
            if all(self.visible):self.phase='draw'
        elif t in ('draw','take'):
            self.replenish();self.from_stock=t=='draw';self.drawn=(self.stock if self.from_stock else self.discard).pop();self.phase='swap'
        else:
            if t=='swap':k=a['slot'];self.discard.append(self.hands[i][k]);self.hands[i][k]=self.drawn;self.visible[i].add(k)
            else:self.discard.append(self.drawn)
            self.drawn=None
            if len(self.visible[i])==6:
                scores=[self.hole(j) for j in range(self.n)];self.points=[a+b for a,b in zip(self.points,scores)];self.note('Revealed grids: '+str(self.hands));self.note('Hole scores: '+str(scores))
                if self.round==9:self.end(self.best(self.points,True))
                else:self.start()
            else:self.advance();self.phase='draw'
    def bot(self,i):
        acts=self.legal(i)
        if self.phase=='swap':
            hidden=[a for a in acts if a['type']=='swap' and a['slot'] not in self.visible[i]]
            if hidden:return self.rng.choice(hidden)
        return self.rng.choice(acts)
    def view(self,i):
        v=super().view(i);v['hand']=[];v['extra']['Grid']=[[c if k in self.visible[j] or self.finished else '?' for k,c in enumerate(h)] for j,h in enumerate(self.hands)];v['extra']['Drawn card']=self.drawn if i==self.turn else None;return v
