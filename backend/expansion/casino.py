from .core import *
class ThirtyOne(Game):
    def start(self):self.start_round();self.deal(3);self.widow=[self.stock.pop() for _ in range(3)];self.phase='exchange';self.knocker=None;self.final=[];self.exchanges=0
    def value(self,h):
        return max((sum(11 if c[0]=='A' else min(10,rank(c)) for c in h if c[1]==s),tuple(sorted((rank(c) for c in h if c[1]==s),reverse=True))) for s in SUITS)
    def actions(self,i):return [action('swap',f'{cardtext(c)} ↔ {cardtext(w)}',card=c,slot=k) for c in self.hands[i] for k,w in enumerate(self.widow)]+([action('knock','Knock')] if self.knocker is None or self.value(self.hands[i])[0]==31 else [])
    def apply(self,i,a):
        if a['type']=='knock':
            if self.value(self.hands[i])[0]==31:self.points=[self.value(h)[0] for h in self.hands];self.end([i]);return
            if not self.exchanges:self.finish();return
            self.knocker=i;self.final=[j for j in range(self.n) if j!=i];self.advance();return
        k=a['slot'];c=a['card'];j=self.hands[i].index(c);self.hands[i][j],self.widow[k]=self.widow[k],c;self.exchanges+=1
        if self.value(self.hands[i])[0]==31:self.finish();return
        if self.knocker is not None:
            self.final.remove(i)
            if not self.final:self.finish();return
        self.advance()
    def finish(self):self.points=[self.value(h)[0] for h in self.hands];self.end(self.best([self.value(h) for h in self.hands]))
    def bot(self,i):
        acts=self.legal(i);old=self.value(self.hands[i]);opts=[]
        for a in acts:
            if a['type']=='swap':h=self.hands[i][:];h.remove(a['card']);h.append(self.widow[a['slot']]);opts.append((self.value(h),a))
        best=max(opts,key=lambda x:x[0]);knock=next((a for a in acts if a['type']=='knock'),None)
        return knock if knock and (old[0]>=27 or self.exchanges>=12 and best[0]<=old) else best[1]
    def public(self):return {'Widow':self.widow,'Knocker':None if self.knocker is None else self.knocker+1}
def bjvalue(h):
    x=sum(1 if c[0]=='A' else min(10,rank(c)) for c in h);return x+10 if any(c[0]=='A' for c in h) and x+10<=21 else x
class Blackjack(Game):
    def start(self):
        self.start_round();self.deal(2);self.house=[self.stock.pop(),self.stock.pop()];self.split=[ [h[:]] for h in self.hands];self.bets=[[10] for _ in self.hands];self.index=[0]*self.n;self.insured=[False]*self.n;self.phase='insurance' if self.house[0][0]=='A' else 'play';self.resolved=False;self.turn=0
        if self.house[0][0]!='A' and bjvalue(self.house)==21:self.resolve()
    def actions(self,i):
        if self.phase=='insurance':return [action('insurance','Insurance (5 virtual chips)'),action('decline','Decline insurance')]
        h=self.split[i][self.index[i]];out=[action('stand','Stand')]
        if bjvalue(h)<21 and self.stock:out.append(action('hit','Hit'))
        if len(h)==2 and bjvalue(h)<21 and self.stock:out.append(action('double','Double down'))
        if len(h)==2 and h[0][0]==h[1][0] and len(self.split[i])==1 and len(self.stock)>=2:out.append(action('split','Split pair'))
        return out
    def next_hand(self,i):
        if self.index[i]+1<len(self.split[i]):self.index[i]+=1;return
        self.advance()
        if self.turn==0:self.resolve()
    def resolve(self):
        while bjvalue(self.house)<17 and self.stock:self.house.append(self.stock.pop())
        house=bjvalue(self.house);natural=len(self.house)==2 and house==21
        for i,hs in enumerate(self.split):
            score=(10 if natural else -5) if self.insured[i] else 0
            for h,b in zip(hs,self.bets[i]):
                v=bjvalue(h);blackjack=len(h)==2 and len(hs)==1 and v==21
                score+= -b if v>21 else (0 if blackjack else -b) if natural else b*1.5 if blackjack else b if house>21 or v>house else 0 if v==house else -b
            self.points[i]=score
        self.resolved=True;self.end([i for i,v in enumerate(self.points) if v>0])
    def apply(self,i,a):
        t=a['type']
        if self.phase=='insurance':
            self.insured[i]=t=='insurance';self.advance()
            if self.turn==0:
                if bjvalue(self.house)==21:self.resolve()
                else:self.phase='play'
            return
        h=self.split[i][self.index[i]]
        if t=='split':a,b=h;self.split[i]=[[a,self.stock.pop()],[b,self.stock.pop()]];self.bets[i]=[10,10];return
        if t in ('hit','double'):
            h.append(self.stock.pop())
            if t=='double':self.bets[i][self.index[i]]*=2
            elif bjvalue(h)<21:return
        self.next_hand(i)
    def bot(self,i):
        a=self.legal(i)
        if self.phase=='insurance':return a[-1]
        h=self.split[i][self.index[i]];return next((x for x in a if x['type']=='hit'),a[0]) if bjvalue(h)<17 else a[0]
    def view(self,i):
        v=super().view(i);v['hand']=self.split[i][self.index[i]][:];v['counts']=[sum(map(len,h)) for h in self.split];v['extra']={'Dealer':self.house if self.resolved else self.house[:1]+['?'],'Player face-up hands':self.split,'Your split hands':self.split[i],'Your values':[bjvalue(h) for h in self.split[i]],'Virtual stakes':self.bets[i]};return v

def poker5(cs):
    vals=sorted([rank(c) for c in cs],reverse=True);cnt=Counter(vals);groups=sorted(((n,r) for r,n in cnt.items()),reverse=True);flush=len({c[1] for c in cs})==1;u=sorted(cnt);straight=5 if u==[2,3,4,5,14] else max(u) if len(u)==5 and max(u)-min(u)==4 else 0
    if flush and straight:return (8,straight)
    if groups[0][0]==4:return (7,groups[0][1],groups[1][1])
    if groups[0][0]==3 and groups[1][0]==2:return (6,groups[0][1],groups[1][1])
    if flush:return (5,*vals)
    if straight:return (4,straight)
    if groups[0][0]==3:return (3,groups[0][1],*sorted((r for r in cnt if cnt[r]==1),reverse=True))
    if groups[0][0]==2 and groups[1][0]==2:return (2,max(groups[0][1],groups[1][1]),min(groups[0][1],groups[1][1]),groups[2][1])
    if groups[0][0]==2:return (1,groups[0][1],*sorted((r for r in cnt if cnt[r]==1),reverse=True))
    return (0,*vals)
def poker7(cs):return max(poker5(list(c)) for c in combinations(cs,5))
class Holdem(Game):
    # Fixed-limit virtual chips, one hand. No all-in/side-pot variant; unlimited bookkeeping chips.
    def start(self):
        self.start_round();self.deal(2);self.board=[];self.folded=set();self.street=0;self.commit=[0]*self.n;self.invested=[0]*self.n;self.bet=2;self.raises=0;self.phase='preflop';sb=self.dealer if self.n==2 else self.next(self.dealer);bb=self.next(sb);self.pay(sb,1);self.pay(bb,2);self.turn=self.next(bb);self.pending=set(range(self.n));self.points=[0]*self.n
    def pay(self,i,n):self.commit[i]+=n;self.invested[i]+=n
    def active(self):return set(range(self.n))-self.folded
    def actions(self,i):
        due=self.bet-self.commit[i];out=[action('fold','Fold'),action('call',f'Call {due} chips') if due else action('check','Check')]
        if self.raises<4:out.append(action('raise',f'{"Raise" if self.bet else "Bet"} {self.bet+(2 if self.street<2 else 4)} total'))
        return out
    def apply(self,i,a):
        t=a['type'];self.pending.discard(i)
        if t=='fold':self.folded.add(i)
        elif t=='raise':self.bet+=2 if self.street<2 else 4;self.raises+=1;self.pay(i,self.bet-self.commit[i]);self.pending=self.active()-{i}
        elif t=='call':self.pay(i,self.bet-self.commit[i])
        if len(self.active())==1:self.finish(list(self.active()));return
        if not self.pending:
            if self.street==3:
                values={j:poker7(self.hands[j]+self.board) for j in self.active()};best=max(values.values());self.finish([j for j,v in values.items() if v==best]);return
            self.street+=1;self.stock.pop();self.board.extend(self.stock.pop() for _ in range(3 if self.street==1 else 1));self.phase=['preflop','flop','turn','river'][self.street];self.commit=[0]*self.n;self.bet=0;self.raises=0;self.pending=self.active();i=self.dealer
        self.turn=next((i+k)%self.n for k in range(1,self.n+1) if (i+k)%self.n in self.pending)
    def finish(self,winners):
        pot=sum(self.invested);self.points=[-v+(pot/len(winners) if i in winners else 0) for i,v in enumerate(self.invested)];self.end(winners)
    def bot(self,i):
        a=self.legal(i);return a[1] if self.rng.random()<.9 else a[-1]
    def public(self):return {'Community cards':self.board,'Pot (virtual chips)':sum(self.invested),'Contributions':self.invested,'Folded seats':[i+1 for i in self.folded],'Showdown':{i+1:self.hands[i] for i in self.active()} if self.finished and len(self.active())>1 else {}}
class RideBus(Game):
    # Solo heading governs; virtual penalty points in place of drinks. Solo four-prediction bus challenge.
    def start(self):self.start_round();self.stock=self.shuffled();self.hands=[[]];self.phase='guess';self.points=[0]
    def actions(self,i):
        stage=len(self.hands[0]);choices=[['red','black'],['higher','lower'],['inside','outside'],list(SUITS)][stage];return [action('guess',x,value=x) for x in choices]
    def apply(self,i,a):
        h=self.hands[0];stage=len(h);v=a['value'];c=self.stock.pop();r=rank(c);correct=(v==('red' if red(c) else 'black')) if stage==0 else (r>rank(h[0]) if v=='higher' else r<rank(h[0])) if stage==1 else (min(map(rank,h))<r<max(map(rank,h)) if v=='inside' else r<min(map(rank,h)) or r>max(map(rank,h))) if stage==2 else v==c[1];self.note(f'{cardtext(c)}: '+('correct' if correct else 'incorrect'))
        if correct:
            h.append(c)
            if len(h)==4:self.end([0])
        else:self.points[0]+=1;h.clear();self.stock=self.shuffled()
