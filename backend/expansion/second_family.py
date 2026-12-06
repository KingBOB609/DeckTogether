"""Second-half family and counting games. All cards and outcomes remain authoritative."""
from .core import *

class MemoryMatch(Game):
    def start(self):
        self.start_round();self.stock=[];self.layout=self.shuffled(self.shuffled()[:26]);self.layout=[c for c in self.layout for _ in range(2)];self.rng.shuffle(self.layout)
        self.matched=set();self.open=[];self.seen={};self.phase='flip';self.points=[0]*self.n
    def actions(self,i):
        if self.phase=='resolve':return [action('continue','Continue')]
        return [action('flip',f'Flip card {j+1}',slot=j) for j in range(len(self.layout)) if j not in self.matched and j not in self.open]
    def apply(self,i,a):
        if a['type']=='continue':
            self.open=[];self.phase='flip';self.advance();return
        self.open.append(a['slot']);self.seen[a['slot']]=self.layout[a['slot']]
        if len(self.open)==2:
            x,y=self.open
            if self.layout[x]==self.layout[y]:
                self.matched.update(self.open);self.open=[];self.points[i]+=1
                if len(self.matched)==len(self.layout):self.end(self.best(self.points))
            else:self.phase='resolve'
    def bot(self,i):
        a=self.legal(i)
        if self.phase=='resolve':return a[0]
        available={x['slot']:x for x in a}
        if self.open:
            known=[j for j in available if j in self.seen and self.seen[j]==self.seen[self.open[0]]]
        else:
            counts=Counter(self.seen[j] for j in available if j in self.seen);known=[j for j in available if j in self.seen and counts[self.seen[j]]>1]
        if known:return available[known[0]]
        unknown=[x for j,x in available.items() if j not in self.seen]
        return self.rng.choice(unknown or a)
    def public(self):return {'Memory grid':[self.layout[j] if j in self.matched or j in self.open else '?' for j in range(len(self.layout))],'Matched pairs':len(self.matched)//2}

class Trash(Game):
    def start(self):
        if not hasattr(self,'sizes'):self.sizes=[10]*self.n
        self.start_round();self.stock=self.shuffled(deck()*((self.n+1)//2));self.layout=[[self.stock.pop() for _ in range(k)] for k in self.sizes];self.shown=[set() for _ in range(self.n)];self.discard=[];self.hands=[[] for _ in range(self.n)];self.phase='draw'
    def locations(self,i,c):
        if c[0]=='J':return [j for j in range(self.sizes[i]) if j not in self.shown[i]]
        v=low(c)
        if v>self.sizes[i]:return []
        j=v-1
        return [j] if j not in self.shown[i] or self.layout[i][j][0]=='J' else []
    def actions(self,i):
        if self.phase=='draw':return ([action('draw','Draw stock')] if self.stock or len(self.discard)>1 else [])+([action('take','Take discard')] if self.discard else [])
        c=self.hands[i][0];return [action('place',f'{cardtext(c)} → slot {j+1}',card=c,slot=j) for j in self.locations(i,c)] or [action('discard','Discard '+cardtext(c),card=c)]
    def apply(self,i,a):
        t=a['type']
        if t in ('draw','take'):
            self.replenish();self.hands[i]=[self.stock.pop() if t=='draw' else self.discard.pop()];self.phase='place';return
        c=self.hands[i].pop()
        if t=='discard':
            self.discard.append(c);self.advance();self.phase='draw';return
        j=a['slot'];old=self.layout[i][j];self.layout[i][j]=c;self.shown[i].add(j);self.hands[i]=[old]
        if len(self.shown[i])==self.sizes[i]:
            self.sizes[i]-=1;self.points[i]=10-self.sizes[i];self.note(f'Seat {i+1} completed a layout.')
            if self.sizes[i]==0:self.end([i])
            else:self.start();self.turn=i
    def public(self):return {'Layouts':[[c if j in self.shown[i] else '?' for j,c in enumerate(row)] for i,row in enumerate(self.layout)],'Remaining locations':self.sizes}

class NinetyNine(Game):
    def start(self):
        if not hasattr(self,'tokens'):self.tokens=[3]*self.n
        self.start_round();self.live=[i for i in range(self.n) if self.tokens[i]];self.stock=self.shuffled();self.hands=[[self.stock.pop() for _ in range(3)] if i in self.live else [] for i in range(self.n)];self.discard=[];self.total=0;self.direction=1;self.phase='play'
        if self.turn not in self.live:self.advance_live()
        self.points=self.tokens[:]
    def advance_live(self):self.turn=next((self.turn+self.direction*k)%self.n for k in range(1,self.n+1) if (self.turn+self.direction*k)%self.n in self.live)
    def options(self,c):
        return [1,11] if c[0]=='A' else [0] if c[0] in '49' else [-10] if c[0]=='T' else [99-self.total] if c[0]=='K' else [min(rank(c),10)]
    def actions(self,i):
        return [action('play',f'{cardtext(c)} → {self.total+d}',card=c,delta=d) for c in self.hands[i] for d in self.options(c) if self.total+d<=99] or [action('lose','Lose a token')]
    def apply(self,i,a):
        if a['type']=='lose':
            self.tokens[i]-=1;self.points=self.tokens[:]
            if sum(t>0 for t in self.tokens)==1:self.end([j for j,t in enumerate(self.tokens) if t]);return
            self.start();return
        c=a['card'];self.total+=a['delta'];self.discard_card(i,c)
        if c[0]=='4':self.direction*=-1
        self.replenish()
        if self.stock:self.hands[i].append(self.stock.pop())
        self.advance_live()
    def public(self):return {'Running total':self.total,'Tokens':self.tokens,'Direction':'clockwise' if self.direction==1 else 'counterclockwise'}

class AcesUp(Game):
    def start(self):
        self.start_round();self.stock=self.shuffled();self.columns=[[self.stock.pop()] for _ in range(4)];self.phase='play';self.removed=[]
    def actions(self,i):
        tops=[p[-1] if p else None for p in self.columns]
        out=[action('discard',f'Discard {cardtext(c)}',source=j) for j,c in enumerate(tops) if c and c[0]!='A' and any(d and d[1]==c[1] and rank(d)>rank(c) for d in tops)]
        out += [action('move',f'Move {cardtext(c)} to column {k+1}',source=j,target=k) for j,c in enumerate(tops) if c for k,d in enumerate(tops) if d is None]
        if self.stock:out.append(action('deal','Deal four cards'))
        else:out.append(action('finish','End this attempt with current score'))
        return out
    def apply(self,i,a):
        t=a['type']
        if t=='discard':self.removed.append(self.columns[a['source']].pop());self.points[0]=len(self.removed)
        elif t=='move':self.columns[a['target']].append(self.columns[a['source']].pop())
        elif t=='deal':
            for p in self.columns:p.append(self.stock.pop())
        else:self.end([]);return
        if len(self.removed)==48:self.end([0])
    def bot(self,i):return self.bot_pref(i,{'discard':0,'deal':1,'finish':2,'move':3})
    def public(self):return {'Columns':self.columns,'Removed':len(self.removed),'Last discarded':self.removed[-1] if self.removed else None}

class Spoons(Game):
    def start(self):
        if not hasattr(self,'letters'):self.letters=[0]*self.n
        self.start_round();self.live=[i for i,v in enumerate(self.letters) if v<5];self.stock=self.shuffled();self.hands=[[self.stock.pop() for _ in range(4)] if i in self.live else [] for i in range(self.n)];self.discard=[];self.spoons=[];self.phase='pass';self.dealer=self.live[(self.round-1)%len(self.live)];self.turn=self.dealer;self.draw()
    def next_live(self,i):return next((i+k)%self.n for k in range(1,self.n+1) if (i+k)%self.n in self.live)
    def draw(self):
        if not self.stock:self.stock=self.shuffled(self.discard);self.discard=[]
        if self.stock:self.hands[self.dealer].append(self.stock.pop())
    def four(self,i):return any(v>=4 for v in Counter(c[0] for c in self.hands[i]).values())
    def legal(self,i):
        if self.finished or i not in self.live:return []
        if self.phase=='grab':return [action('grab','Grab a spoon')] if i not in self.spoons else []
        return ([action('grab','Take first spoon')] if self.four(i) else [])+([action('pass',f'Pass {cardtext(c)}',card=c) for c in self.hands[i]] if i==self.turn and len(self.hands[i])==5 else [])
    def apply(self,i,a):
        if a['type']=='grab':
            self.phase='grab';self.spoons.append(i)
            if len(self.spoons)==len(self.live)-1:
                loser=next(j for j in self.live if j not in self.spoons);self.letters[loser]+=1;self.points=[5-v for v in self.letters];self.note(f'Seat {loser+1} gets a letter.')
                if sum(v<5 for v in self.letters)==1:self.end([j for j,v in enumerate(self.letters) if v<5])
                else:self.start()
            return
        c=a['card'];self.hands[i].remove(c);j=self.next_live(i)
        if j==self.dealer:self.discard.append(c);self.draw()
        else:self.hands[j].append(c)
        self.turn=j
    def bot(self,i):
        a=self.legal(i);grab=next((x for x in a if x['type']=='grab'),None)
        if grab:return grab
        counts=Counter(c[0] for c in self.hands[i]);return min(a,key=lambda x:counts[x['card'][0]]) if a else None
    def public(self):return {'Letters':['SPOON'[:v] for v in self.letters],'Spoons taken':[j+1 for j in self.spoons],'Spoons remaining':len(self.live)-1-len(self.spoons)}

class Palace(Game):
    def start(self):
        self.start_round();self.stock=self.shuffled(deck()*(1 if self.n==2 else 2));self.down=[[self.stock.pop() for _ in range(3)] for _ in range(self.n)];self.up=[[] for _ in range(self.n)];self.hands=[[self.stock.pop() for _ in range(6)] for _ in range(self.n)];self.discard=[];self.phase='setup';self.setups=0
    def fits(self,c):return not self.discard or c[0] in '2T' or self.discard[-1][0]=='2' or rank(c)>=rank(self.discard[-1])
    def actions(self,i):
        if self.phase=='setup':return [action('setup','Place '+', '.join(map(cardtext,cs)),cards=list(cs)) for cs in set(combinations(self.hands[i],3))]
        pool=self.hands[i] or self.up[i]
        if not pool:return [action('blind',f'Reveal face-down card {j+1}',slot=j) for j in range(len(self.down[i]))]
        out=[]
        for r in RANKS:
            same=[c for c in pool if c[0]==r and self.fits(c)]
            for k in range(1,len(same)+1):
                out.extend(action('play','Play '+', '.join(map(cardtext,cs)),cards=list(cs)) for cs in set(combinations(same,k)))
        return out or [action('pickup','Pick up discard pile')]
    def apply(self,i,a):
        t=a['type']
        if t=='setup':
            for c in a['cards']:self.hands[i].remove(c);self.up[i].append(c)
            self.setups+=1;self.advance()
            if self.setups==self.n:self.phase='play';self.discard.append(self.stock.pop())
            return
        if t=='pickup':self.hands[i]+=self.discard;self.discard=[];self.advance();return
        if t=='blind':
            c=self.down[i].pop(a['slot'])
            if not self.fits(c):self.hands[i]+=self.discard+[c];self.discard=[];self.advance();return
            cs=[c]
        else:
            pool=self.hands[i] or self.up[i];cs=a['cards']
            for c in cs:pool.remove(c)
        self.discard+=cs
        while self.stock and len(self.hands[i])<3:self.hands[i].append(self.stock.pop())
        if not (self.hands[i] or self.up[i] or self.down[i]):self.end([i]);return
        if cs[0][0]=='T' or len(self.discard)>=4 and len({c[0] for c in self.discard[-4:]})==1:self.discard=[]
        else:self.advance()
    def public(self):return {'Face-up palace':self.up,'Face-down palace':[['?']*len(p) for p in self.down]}
