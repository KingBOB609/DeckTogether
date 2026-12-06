from .core import *
class CrazyEights(Game):
    def start(self):
        self.start_round();self.deal(7 if self.n==2 else 8,deck()*(2 if self.n>5 else 1));self.discard=[self.stock.pop()]
        while self.discard[-1][0]=='8':self.stock=self.shuffled(self.stock+self.discard);self.discard=[self.stock.pop()]
        self.suit=self.discard[-1][1];self.phase='play';self.drawn=None
    def valid(self,c):return c[0]=='8' or c[1]==self.suit or (self.discard[-1][0]!='8' and c[0]==self.discard[-1][0])
    def actions(self,i):
        h=[self.drawn] if self.drawn else self.hands[i];out=[]
        for c in dict.fromkeys(h):
            if not self.valid(c):continue
            if c[0]=='8':out.extend(action('play',f'{cardtext(c)} → {s}',card=c,suit=s) for s in SUITS)
            else:out.append(action('play',cardtext(c),card=c,suit=c[1]))
        return out or [action('draw','Draw until playable')]
    def score(self,h):return sum(50 if c[0]=='8' else min(10,low(c)) for c in h)
    def finish_round(self):
        vals=[self.score(h) for h in self.hands];wins=self.best(vals,True)
        for i in wins:self.points[i]+=sum(v-vals[i] for j,v in enumerate(vals) if j!=i)
        self.note('Round scores: '+str(vals))
        if max(self.points)>=50*self.n:self.end(self.best(self.points))
        else:self.start()
    def apply(self,i,a):
        if a['type']=='draw':
            while self.stock:
                c=self.stock.pop();self.hands[i].append(c)
                if self.valid(c):self.drawn=c;return
            self.finish_round();return
        c=a['card'];self.discard_card(i,c);self.suit=a['suit'];self.drawn=None;self.note(f'Seat {i+1} played {cardtext(c)}.')
        if not self.hands[i]:self.finish_round()
        else:self.advance()
    def public(self):return {'Required suit':self.suit,'Target':50*self.n}
class President(Game):
    def start(self):
        self.start_round();self.stock=self.shuffled();self.hands=[self.stock[i::self.n] for i in range(self.n)];self.stock=[];self.last=[];self.leader=None;self.passes=0;self.order=[];self.phase='play'
    def strength(self,c):return 15 if c[0]=='2' else rank(c)
    def live(self):return [i for i,h in enumerate(self.hands) if h]
    def following(self,i):return next((i+k)%self.n for k in range(1,self.n+1) if self.hands[(i+k)%self.n])
    def actions(self,i):
        groups={r:[c for c in self.hands[i] if c[0]==r] for r in RANKS};out=[]
        for cards in groups.values():
            if not cards or self.last and self.strength(cards[0])<=self.strength(self.last[0]):continue
            sizes=[len(self.last)] if self.last else range(1,len(cards)+1)
            for k in sizes:
                out.extend(action('play','Play '+', '.join(map(cardtext,cs)),cards=list(cs)) for cs in combinations(cards,k))
        if self.last:out.append(action('pass','Pass'))
        return out
    def apply(self,i,a):
        if a['type']=='play':
            for c in a['cards']:self.hands[i].remove(c)
            self.last=a['cards'];self.table=self.last[:];self.leader=i;self.passes=0
            if not self.hands[i]:self.order.append(i)
            if len(self.live())==1:self.order+=self.live();self.end(self.order[:1]);return
        else:
            self.passes+=1
            if self.passes>=len(self.live())-int(self.leader in self.live()):
                self.turn=self.leader if self.hands[self.leader] else self.following(self.leader);self.last=[];self.table=[];self.passes=0;return
        self.turn=self.following(i)
    def bot(self,i):return self.bot_pref(i,{'play':0,'pass':1})
    def public(self):return {'Finishing order':[i+1 for i in self.order],'Rank order':'3 low, 2 high'}
class Cheat(Game):
    def start(self):
        self.start_round();self.stock=self.shuffled();self.hands=[self.stock[i::self.n] for i in range(self.n)];self.stock=[];self.claim=0;self.sequence='A23456789TJQK';self.pile=[];self.last=None;self.pending=[];self.phase='play';self.revealed=[]
    def legal(self,i):
        if self.finished:return []
        if self.phase=='challenge':return [action('challenge','Call Cheat!'),action('accept','Accept claim')] if i in self.pending else []
        return super().legal(i)
    def actions(self,i):
        h=self.hands[i];return [action('claim','Claim 1 '+self.sequence[self.claim],cards=[c]) for c in h]
    def act(self,i,a):
        if self.phase=='play' and i==self.turn and not self.finished and isinstance(a,dict) and a.get('type')=='claim':
            cs=a.get('cards',[]);
            if isinstance(cs,list) and 1<=len(cs)<=4 and all(isinstance(c,str) for c in cs) and not (Counter(cs)-Counter(self.hands[i])):self.apply(i,a);return
            raise ValueError('Select one to four cards from your hand.')
        super().act(i,a)
    def resolve(self):
        claimant=self.last[0];self.pending=[];self.phase='play';self.turn=self.next(claimant);self.claim=(self.claim+1)%13
        if not self.hands[claimant]:self.end([claimant])
    def apply(self,i,a):
        if a['type']=='claim':
            self.revealed=[];cs=a['cards'];r=self.sequence[self.claim];self.last=(i,cs,r);self.pile+=cs
            for c in cs:self.hands[i].remove(c)
            self.pending=[j for j in range(self.n) if j!=i];self.phase='challenge';self.note(f'Seat {i+1} claims {len(cs)} {r}.');return
        if a['type']=='accept':
            self.pending.remove(i)
            if not self.pending:self.resolve()
            return
        claimant,cs,r=self.last;self.revealed=cs[:];truth=all(c[0]==r for c in cs);loser=i if truth else claimant;self.hands[loser]+=self.pile;self.pile=[];self.note(f'Challenge: seat {loser+1} takes the pile.');self.resolve()
    def bot(self,i):
        if self.phase=='challenge':return action('challenge','Call Cheat!') if self.rng.random()<.18 else action('accept','Accept claim')
        moves=self.legal(i);good=[c for c in self.hands[i] if c[0]==self.sequence[self.claim]];return dict(type='claim',cards=good[:4]) if good else self.rng.choice(moves)
    def public(self):return {'Required rank':self.sequence[self.claim],'Pile count':len(self.pile),'Challenge responses remaining':len(self.pending),'Revealed challenge':self.revealed}
class KingsCorner(Game):
    def start(self):
        self.start_round();self.deal(7);self.piles=[[self.stock.pop()] for _ in range(4)]+[[] for _ in range(4)];self.phase='draw';self.discard=[];self.empty_turns=0;self.moved=False
    def fits(self,c,j):
        p=self.piles[j];return (j<4 or c[0]=='K') if not p else low(c)==low(p[-1])-1 and red(c)!=red(p[-1])
    def actions(self,i):
        if self.phase=='draw':return [action('draw','Draw one card')]
        out=[action('play',f'{cardtext(c)} → pile {j+1}',card=c,pile=j) for c in self.hands[i] for j in range(8) if self.fits(c,j)]
        out.extend(action('merge',f'Move pile {k+1} onto {j+1}',source=k,pile=j) for k,p in enumerate(self.piles) if p for j in range(8) if j!=k and self.fits(p[0],j) and all(low(b)==low(a)-1 and red(a)!=red(b) for a,b in zip(p,p[1:])))
        return out+[action('end','End turn')]
    def apply(self,i,a):
        t=a['type']
        if t=='draw':
            if self.stock:self.hands[i].append(self.stock.pop())
            self.moved=False;self.phase='play'
        elif t=='play':
            self.hands[i].remove(a['card']);self.piles[a['pile']].append(a['card']);self.moved=True;self.empty_turns=0
            if not self.hands[i]:self.end([i])
        elif t=='merge':self.piles[a['pile']]+=self.piles[a['source']];self.piles[a['source']]=[]
        else:
            self.empty_turns=0 if self.moved or self.stock else self.empty_turns+1
            if self.empty_turns>=self.n:
                self.note('No card played for a full circuit after stock exhaustion; draw.');self.end([]);return
            self.advance();self.phase='draw'
    def bot(self,i):
        acts=self.legal(i);moves=[a for a in acts if a['type'] in ('draw','play')];
        if moves:return moves[0]
        merges=[a for a in acts if a['type']=='merge' and (self.piles[a['pile']] or a['source']<4 and a['pile']>=4)];return merges[0] if merges else acts[-1]
    def public(self):return {'Cross piles (1–4), corners (5–8)':self.piles}
