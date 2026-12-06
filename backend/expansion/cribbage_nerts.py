"""Cribbage and Nerts: scoring and private stock handled on server."""
from .core import *
def pip(c):return min(low(c),10)
def crib_score(h,starter,crib=False):
    cs=h+[starter];score=sum(2 for k in range(2,6) for a in combinations(cs,k) if sum(map(pip,a))==15)
    score+=sum(2 for a,b in combinations(cs,2) if a[0]==b[0])
    for k in range(5,2,-1):
        count=sum(len(set(map(low,a)))==k and max(map(low,a))-min(map(low,a))==k-1 for a in combinations(cs,k))
        if count:score+=k*count;break
    if len({c[1] for c in cs})==1:score+=5
    elif not crib and len({c[1] for c in h})==1:score+=4
    return score+int(any(c[0]=='J' and c[1]==starter[1] for c in h))
class Cribbage(Game):
    def start(self):
        self.start_round();self.deal(6);self.crib=[];self.kept=[];self.starter=None;self.total=0;self.seq=[];self.go=set();self.last=None;self.phase='crib'
    def add(self,i,v):
        self.points[i]+=v
        if self.points[i]>=121:self.end([i]);return True
        return False
    def actions(self,i):
        if self.phase=='crib':return [action('crib','Crib '+', '.join(map(cardtext,cs)),cards=list(cs)) for cs in combinations(self.hands[i],2)]
        return [action('play',f'{cardtext(c)} → {self.total+pip(c)}',card=c) for c in self.hands[i] if self.total+pip(c)<=31] or [action('go','Go')]
    def finish_hand(self):
        for i in (1-self.dealer,self.dealer):
            if self.add(i,crib_score(self.kept[i],self.starter)):return
        if not self.add(self.dealer,crib_score(self.crib,self.starter,True)):self.start()
    def reset(self,i):
        self.total=0;self.seq=[];self.go=set();self.last=None;self.turn=1-i if self.hands[1-i] else i
    def apply(self,i,a):
        if a['type']=='crib':
            for c in a['cards']:self.hands[i].remove(c);self.crib.append(c)
            self.advance()
            if len(self.crib)==4:
                self.kept=[h[:] for h in self.hands];self.starter=self.stock.pop();self.phase='peg';self.turn=1-self.dealer
                if self.starter[0]=='J':self.add(self.dealer,2)
            return
        if a['type']=='go':
            self.go.add(i)
            if 1-i in self.go or not self.hands[1-i]:
                if self.last is not None and self.add(self.last,1):return
                if not any(self.hands):self.finish_hand()
                else:self.reset(self.last if self.last is not None else i)
            else:self.advance()
            return
        c=a['card'];self.hands[i].remove(c);self.seq.append(c);self.total+=pip(c);self.last=i
        score=2 if self.total in (15,31) else 0
        k=0
        for d in reversed(self.seq):
            if d[0]!=c[0]:break
            k+=1
        score+=k*(k-1)
        for n in range(len(self.seq),2,-1):
            v=list(map(low,self.seq[-n:]))
            if len(set(v))==n and max(v)-min(v)==n-1:score+=n;break
        if self.add(i,score):return
        if not any(self.hands):
            if self.total!=31 and self.add(i,1):return
            self.finish_hand();return
        if self.total==31:self.reset(i)
        elif 1-i not in self.go:self.advance()
    def public(self):return {'Starter':self.starter,'Running total':self.total,'Pegging sequence':self.seq,'Crib size':len(self.crib),'Dealer':self.dealer+1,'Target':121}
class Nerts(Game):
    def start(self):
        self.start_round();self.nerts=[];self.work=[];self.stocks=[];self.waste=[[] for _ in range(self.n)];self.found=[];self.earned=[0]*self.n;self.wait=set();self.phase='race';self.cycles=0;self.stock=[]
        for _ in range(self.n):
            d=self.shuffled();self.nerts.append(d[:13]);self.work.append([[c] for c in d[13:17]]);self.stocks.append(d[17:])
    def sources(self,i):
        return [('nerts',0,self.nerts[i][-1:]),('waste',0,self.waste[i][-1:])]+[('work',j,p[-1:]) for j,p in enumerate(self.work[i])]
    def legal(self,i):
        if self.finished:return []
        out=[]
        for typ,j,cs in self.sources(i):
            if not cs:continue
            c=cs[0]
            if low(c)==1:out.append(action('foundation',f'{cardtext(c)} → new foundation',source=typ,index=j,target=-1))
            for k,p in enumerate(self.found):
                if p[-1][1]==c[1] and low(c)==low(p[-1])+1:out.append(action('foundation',f'{cardtext(c)} → foundation {k+1}',source=typ,index=j,target=k))
            for k,p in enumerate(self.work[i]):
                if typ=='work' and j==k:continue
                pool=self.work[i][j] if typ=='work' else cs
                for n in range(1,len(pool)+1):
                    move=pool[-n:]
                    if not p or low(move[0])==low(p[-1])-1 and red(move[0])!=red(p[-1]):
                        out.append(action('work',f'{cardtext(move[0])} ({n}) → work {k+1}',source=typ,index=j,target=k,count=n))
        if self.stocks[i] or self.waste[i]:out.append(action('cycle','Turn stock / recycle waste'))
        if not self.nerts[i]:out.append(action('call','Nerts!'))
        out.append(action('wait','Declare stuck / wait'))
        return out
    def finish(self):
        for i in range(self.n):self.points[i]+=self.earned[i]-2*len(self.nerts[i])
        if max(self.points)>=100:self.end(self.best(self.points))
        else:self.start()
    def apply(self,i,a):
        t=a['type']
        if t=='call':self.finish();return
        if t=='wait':
            self.wait.add(i)
            if len(self.wait)==self.n:
                self.cycles+=1
                for j in range(self.n):
                    self.stocks[j]=list(reversed(self.waste[j]))+self.stocks[j];self.waste[j]=[]
                    if self.stocks[j]:self.stocks[j].insert(0,self.stocks[j].pop())
                self.wait.clear()
                if self.cycles>=3:self.finish()
            return
        self.wait.discard(i)
        if t=='cycle':
            if not self.stocks[i]:self.stocks[i]=list(reversed(self.waste[i]));self.waste[i]=[]
            else:
                for _ in range(min(3,len(self.stocks[i]))):self.waste[i].append(self.stocks[i].pop())
            return
        self.cycles=0;self.wait.clear();p=self.nerts[i] if a['source']=='nerts' else self.waste[i] if a['source']=='waste' else self.work[i][a['index']]
        n=a.get('count',1);cs=p[-n:];del p[-n:]
        if t=='foundation':
            if a['target']==-1:self.found.append(cs)
            else:self.found[a['target']]+=cs
            self.earned[i]+=1
        else:self.work[i][a['target']]+=cs
    def bot(self,i):
        a=self.legal(i)
        for t in ('call','foundation'):
            hit=next((x for x in a if x['type']==t),None)
            if hit:return hit
        good=next((x for x in a if x['type']=='work' and x['source']!='work'),None)
        if good:return good
        return a[-1] if self.rng.random()<.2 else next((x for x in a if x['type']=='cycle'),a[-1])
    def view(self,i):
        v=super().view(i);v['turn']=None;return v
    def public(self):return {'Nerts tops':[h[-1:] for h in self.nerts],'Nerts counts':list(map(len,self.nerts)),'Work piles':self.work,'Waste tops':[h[-1:] for h in self.waste],'Stock counts':list(map(len,self.stocks)),'Foundations':[p[-1] for p in self.found],'Foundation points':self.earned}
