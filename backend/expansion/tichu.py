"""Tichu partnership race. Special cards use M (Mah Jong), G (Dog), P (Phoenix), Z (Dragon)."""
from .core import *
from functools import lru_cache

def label(c):return {'M':'Mah Jong','G':'Dog','P':'Phoenix','Z':'Dragon'}.get(c) or cardtext(c)
def rv(c):return 1 if c=='M' else rank(c)
@lru_cache(maxsize=8192)
def combo(cs):
    n=len(cs)
    if n==1:
        c=cs[0]
        return (('dog',1,0),) if c=='G' else (('single',1,100 if c=='Z' else 0 if c=='P' else rv(c)),)
    if 'G' in cs or 'Z' in cs:return ()
    normal=[c for c in cs if c!='P'];base=[rv(c) for c in normal];out=set()
    for w in range(2,15) if 'P' in cs else [None]:
        vals=base+([w] if w else []);cnt=Counter(vals);keys=sorted(cnt)
        if n==2 and len(cnt)==1:out.add(('pair',n,keys[0]))
        if n==3 and len(cnt)==1:out.add(('triple',n,keys[0]))
        if n==4 and len(cnt)==1 and not w:out.add(('bomb',n,keys[0]))
        if n==5 and sorted(cnt.values())==[2,3]:out.add(('house',n,next(v for v,k in cnt.items() if k==3)))
        if n>=5 and len(keys)==n and keys[-1]-keys[0]==n-1:
            if not w and 'M' not in cs and len({c[1] for c in cs})==1:out.add(('bomb',n,keys[-1]))
            else:out.add(('straight',n,keys[-1]))
        if n>=4 and n%2==0 and len(keys)==n//2 and all(k==2 for k in cnt.values()) and keys[-1]-keys[0]==len(keys)-1:out.add(('pairs',n,keys[-1]))
    return tuple(sorted(out))
class Tichu(Game):
    def start(self):
        self.start_round();d=self.shuffled(deck()+['M','G','P','Z']);self.hands=[d[i*8:i*8+8] for i in range(4)];self.rest=[d[32+i*6:38+i*6] for i in range(4)];self.stock=[];self.calls=[0]*4;self.exchanged=[[] for _ in range(4)];self.phase='grand';self.done=set();self.out=[];self.captured=[[] for _ in range(4)];self.wish=None;self.high=None;self.last=None;self.passes=0;self.table=[];self.played=set();self.dragon_winner=None
    def next_live(self,i):return next(((i-k)%4 for k in range(1,5) if self.hands[(i-k)%4]),i)
    def beats(self,v):
        typ,n,r=v
        if self.high is None:return True
        a,b,c=self.high
        return (a!='bomb' or (n,r)>(b,c)) if typ=='bomb' else typ==a and n==b and r>c
    def options(self,i,bombs=False):
        h=tuple(sorted(self.hands[i]));out=[]
        sizes=range(4,len(h)+1) if bombs else range(1,len(h)+1) if self.high is None else sorted({self.high[1],4,*range(5,len(h)+1)})
        for n in sizes:
            if n>len(h):continue
            for cs in combinations(h,n):
                for v in combo(cs):
                    typ,k,r=v
                    if bombs and typ!='bomb':continue
                    if typ=='dog' and self.high is not None:continue
                    if cs==('P',):v=('single',1,1.5 if self.high is None else self.high[2]+.5)
                    if cs==('P',) and v[2]>=100:continue
                    if not self.beats(v):continue
                    wishes=[None,*RANKS] if 'M' in cs else [None]
                    for w in wishes:
                        out.append(action('play','Play '+', '.join(map(label,cs))+(f' (wish {w})' if w else '')+f' [{v[0]} {v[2]:g}]',cards=list(cs),kind=v[0],height=v[2],wish=w))
        return out
    def legal(self,i):
        if self.finished:return []
        if self.phase=='grand':return [action('grand','Grand Tichu'),action('decline','No Grand Tichu')] if i not in self.done else []
        if self.phase=='exchange':
            if i in self.done:return []
            from itertools import permutations
            return [action('exchange',f'Right: {label(cs[0])}; partner: {label(cs[1])}; left: {label(cs[2])}',cards=list(cs)) for cs in permutations(self.hands[i],3)]
        if self.phase=='dragon':return [action('give','Give trick to seat '+str(j+1),seat=j) for j in range(4) if j%2!=i%2] if i==self.dragon_winner else []
        if not self.hands[i]:return []
        if i!=self.turn:return self.options(i,True) if self.high is not None else []
        out=self.options(i)
        if self.wish:
            must=[a for a in out if any(len(c)==2 and c[0]==self.wish for c in a['cards'])]
            if must:return must
        if self.high is not None:out.append(action('pass','Pass'))
        if i not in self.played and not self.calls[i]:out.append(action('tichu','Call Tichu'))
        return out
    def collect(self,i,target=None):
        self.captured[i if target is None else target]+=self.table;self.table=[];self.high=None;self.last=None;self.passes=0;self.turn=i if self.hands[i] else self.next_live(i)
    def finish_round(self,double=False):
        score=[0,0]
        if double:score[self.out[0]%2]=200
        else:
            last=next(i for i,h in enumerate(self.hands) if h)
            self.captured[self.out[0]]+=self.captured[last];self.captured[last]=[]
            other=(last+1)%4;self.captured[other]+=self.hands[last]
            for i,h in enumerate(self.captured):
                score[i%2]+=sum(-25 if c=='P' else 25 if c=='Z' else 5 if len(c)==2 and c[0]=='5' else 10 if len(c)==2 and c[0] in 'TK' else 0 for c in h)
        for i,v in enumerate(self.calls):
            if v:score[i%2]+=v if self.out[0]==i else -v
        for i in range(4):self.points[i]+=score[i%2]
        if max(self.points)>=1000 and self.points[0]!=self.points[1]:self.end(self.best(self.points))
        else:self.start()
    def after_collect(self,i):
        if len(self.out)==3:self.finish_round()
    def finish_trick(self):
        w=self.last
        if self.high[0]=='single' and self.high[2]==100:self.phase='dragon';self.dragon_winner=w;self.turn=w
        else:self.collect(w);self.after_collect(w)
    def apply(self,i,a):
        t=a['type']
        if self.phase=='grand':
            self.calls[i]=200 if t=='grand' else 0;self.done.add(i);self.hands[i]+=self.rest[i];self.rest[i]=[]
            if len(self.done)==4:self.phase='exchange';self.done=set()
            return
        if self.phase=='exchange':
            self.exchanged[i]=a['cards'];self.done.add(i)
            if len(self.done)==4:
                for j,cs in enumerate(self.exchanged):
                    for c in cs:self.hands[j].remove(c)
                for j,cs in enumerate(self.exchanged):
                    for k,c in enumerate(cs,1):self.hands[(j-k)%4].append(c)
                self.turn=next(j for j,h in enumerate(self.hands) if 'M' in h);self.phase='play'
            return
        if t=='give':
            self.collect(i,a['seat']);self.phase='play';self.after_collect(i);return
        if t=='tichu':self.calls[i]=100;return
        if t=='pass':
            self.passes+=1
            if self.passes>=sum(bool(h) for h in self.hands)-int(bool(self.hands[self.last])):self.finish_trick()
            else:self.turn=self.next_live(i)
            return
        cs=a['cards'];self.played.add(i)
        for c in cs:self.hands[i].remove(c)
        if not self.hands[i]:self.out.append(i)
        if len(self.out)==2 and self.out[0]%2==self.out[1]%2:self.finish_round(True);return
        if self.wish and any(len(c)==2 and c[0]==self.wish for c in cs):self.wish=None
        if a.get('wish'):self.wish=a['wish']
        if a['kind']=='dog':
            self.turn=(i+2)%4 if self.hands[(i+2)%4] else self.next_live((i+2)%4)
            if len(self.out)==3:self.finish_round()
            return
        self.table+=cs;self.high=(a['kind'],len(cs),a['height']);self.last=i;self.passes=0;self.turn=self.next_live(i)
        if len(self.out)==3:self.finish_trick()
    def bot(self,i):
        a=self.legal(i)
        if self.phase=='grand':return a[-1]
        if self.phase=='exchange':return a[0]
        if self.phase=='dragon':return a[0]
        plays=[x for x in a if x['type']=='play']
        return min(plays,key=lambda x:(-len(x['cards']),x['height'])) if plays else next((x for x in a if x['type']=='pass'),None)
    def public(self):return {'Current combination':self.high,'Wish':self.wish,'Tichu calls':self.calls,'Finished seats':[i+1 for i in self.out],'Exchange ready':len(self.done) if self.phase in ('grand','exchange') else None,'Target':1000}
