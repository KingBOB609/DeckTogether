"""Two-player Pinochle; card copies carry private identity suffixes."""
from .core import *

class Pinochle(Game):
    def start(self):
        self.start_round();self.deal(12,[r+s+str(k) for r in '9JQKTA' for s in SUITS for k in range(2)])
        self.up=self.stock.pop();self.stock.insert(0,self.up);self.trump=self.up[1];self.phase='play';self.captured=[[],[]];self.melded=[set(),set()];self.used=[{},{}];self.last=[];self.tricks=[0,0]
        if self.up[0]=='9':self.points[self.dealer]+=10
    def strength(self,c,led):
        return (2 if c[1]==self.trump else 1 if c[1]==led else 0,'9JQKTA'.index(c[0]))
    def playable(self,i):
        h=self.hands[i]
        if self.stock or not self.table:return h
        led=self.table[0][1][1];following=[c for c in h if c[1]==led]
        if following:
            if led==self.trump:return [c for c in following if self.strength(c,led)>self.strength(self.table[0][1],led)] or following
            return following
        return [c for c in h if c[1]==self.trump] or h
    def meld_actions(self,i):
        h=self.hands[i];patterns=[]
        patterns.append(('A',150,[r+self.trump for r in 'ATKQJ']))
        for s in SUITS:patterns.append(('A',40 if s==self.trump else 20,['K'+s,'Q'+s]))
        for r,v in [('A',100),('K',80),('Q',60),('J',40)]:patterns.append(('B',v,[r+s for s in SUITS]))
        patterns.extend([('C',40,['QS','JD']),('C',300,['QS','JD','QS','JD'])])
        from itertools import product
        out=[]
        for cls,score,pattern in patterns:
            pools=[[c for c in h if c[:2]==p] for p in pattern]
            for cs in product(*pools):
                if len(set(cs))!=len(cs) or all(c in self.melded[i] for c in cs):continue
                old=[self.used[i].get((cls,c),0) for c in cs]
                if any(v>=score for v in old):continue
                # A higher meld credits the difference from the prior same-class meld.
                gain=score-max(old,default=0)
                if gain>0:out.append(action('meld',f'Meld {", ".join(map(cardtext,cs))} (+{gain})',cards=list(cs),group=cls,score=score,gain=gain))
        for c in h:
            if c[:2]=='9'+self.trump and ('D',c) not in self.used[i]:
                out.append(action('dix','Show dix '+cardtext(c),card=c))
                if len(self.stock)>2 and self.up in self.stock:out.append(action('exchange','Exchange dix for trump upcard',card=c))
        return out+[action('draw','Finish meld and draw')]
    def actions(self,i):
        if self.phase in ('meld','dix'):return self.meld_actions(i) if self.phase=='meld' else [a for a in self.meld_actions(i) if a['type'] in ('dix','exchange','draw')]
        return [action('play','Play '+cardtext(c),card=c) for c in self.playable(i)]
    def apply(self,i,a):
        t=a['type']
        if t=='meld':
            self.points[i]+=a['gain']
            for c in a['cards']:self.melded[i].add(c);self.used[i][(a['group'],c)]=a['score']
            self.phase='dix';return
        if t in ('dix','exchange'):
            c=a['card'];self.points[i]+=10;self.used[i][('D',c)]=10
            if t=='exchange':self.hands[i].remove(c);self.hands[i].append(self.up);self.stock[0]=c;self.up=c;self.melded[i].discard(c)
            return
        if t=='draw':
            self.hands[i].append(self.stock.pop());self.hands[1-i].append(self.stock.pop());self.phase='play';return
        c=a['card'];self.hands[i].remove(c);self.melded[i].discard(c);self.table.append([i,c])
        if len(self.table)==1:self.turn=1-i;return
        led=self.table[0][1][1];w=max(self.table,key=lambda x:self.strength(x[1],led))[0]
        self.captured[w]+=[d for _,d in self.table];self.last=self.table[:];self.table=[];self.tricks[w]+=1;self.turn=w
        if self.stock:self.phase='meld'
        elif not any(self.hands):
            self.points[w]+=10
            for j,h in enumerate(self.captured):
                raw=sum({'A':11,'T':10,'K':4,'Q':3,'J':2}.get(c[0],0) for c in h)
                self.points[j]+=10*(raw//10+int(raw%10>=7))
            self.end(self.best(self.points))
    def bot(self,i):
        a=self.legal(i)
        if self.phase in ('meld','dix'):return max(a,key=lambda x:x.get('gain',10 if x['type']=='dix' else 0))
        return self.rng.choice(a)
    def public(self):return {'Trump':self.trump,'Visible stock':self.up if self.stock else None,'Last trick':self.last,'Tricks':self.tricks,'Melded cards':[sorted(s) for s in self.melded]}
