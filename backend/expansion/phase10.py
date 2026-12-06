"""Phase 10: independently validated sets/runs/colors and phase progression."""
from .core import *
PHASES=[(('set',3),('set',3)),(('set',3),('run',4)),(('set',4),('run',4)),(('run',7),),(('run',8),),(('run',9),),(('set',4),('set',4)),(('color',7),),(('set',5),('set',2)),(('set',5),('set',3))]
def number(c):return int(c[1:3])
def show(c):return 'Wild' if c[0]=='W' else 'Skip' if c[0]=='X' else c[0]+str(number(c))
def options(cs,kind):
    if any(c[0]=='X' for c in cs):return []
    natural=[c for c in cs if c[0]!='W'];wild=len(cs)-len(natural)
    if not natural:return []
    ns=[number(c) for c in natural]
    if kind=='set':return [str(ns[0])] if len(set(ns))==1 else []
    if kind=='color':return [natural[0][0]] if len({c[0] for c in natural})==1 else []
    if len(set(ns))!=len(ns):return []
    return [str(a) for a in range(1,14-len(cs)) if all(a<=v<a+len(cs) for v in ns)]
def valid_group(cs,kind,value):return value in options(cs,kind)
def layouts(h,requirements):
    # Enumerate all valid complete combinations, including extensions, without permitting unrelated groups.
    if not requirements:
        yield [];return
    k,min_size=requirements[0];remaining_min=sum(m for _,m in requirements[1:])
    for size in range(min_size,len(h)-remaining_min+1):
        for cs in combinations(h,size):
            for v in options(cs,k):
                for rest in layouts([x for x in h if x not in cs],requirements[1:]):yield [dict(kind=k,value=v,cards=list(cs))]+rest
class Phase10(Game):
    def start(self):
        if not hasattr(self,'levels'):self.levels=[1]*self.n;self.tiebreak=None
        self.start_round();d=[f'{s}{v:02}{j}' for s in 'RBYG' for v in range(1,13) for j in range(2)]+[f'W{i}' for i in range(8)]+[f'X{i}' for i in range(4)];self.deal(10,d);self.discard=[self.stock.pop()];self.groups=[[] for _ in range(self.n)];self.skips=set();self.last_skip={};self.turns=0;self.phase='draw'
        if self.discard[-1][0]=='X':self.advance()
    def actions(self,i):
        if self.phase=='draw':return [action('draw','Draw stock')]*bool(self.stock or len(self.discard)>1)+[action('take','Take discard')]*bool(self.discard and self.discard[-1][0]!='X')
        h=self.hands[i];out=[]
        if not self.groups[i]:
            # Same logical phase layouts may have different wildcard assignment. Keep choices explicit.
            seen=set()
            for g in layouts(h,PHASES[self.levels[i]-1]):
                key=tuple((x['kind'],x['value'],tuple(sorted(x['cards']))) for x in g)
                if key in seen:continue
                seen.add(key);out.append(action('lay','Lay '+ ' / '.join(' '.join(map(show,x['cards'])) for x in g),groups=g))
        else:
            for c in h:
                if c[0]=='X':continue
                for j,gs in enumerate(self.groups):
                    for k,g in enumerate(gs):
                        for v in options(g['cards']+[c],g['kind']):
                            if g['kind']=='run':
                                if int(v) not in (int(g['value']),int(g['value'])-1):continue
                                # Existing wild assignments remain fixed: natural new card must extend an end.
                                if c[0]!='W' and number(c)!=(int(g['value'])-1 if int(v)<int(g['value']) else int(g['value'])+len(g['cards'])):continue
                            elif v!=g['value']:continue
                            out.append(action('hit',f'Hit {show(c)} on seat {j+1} group {k+1}',card=c,target=j,group=k,value=v))
        for c in h:
            if c[0]=='X':out.extend(action('skip',f'Skip seat {j+1}',card=c,target=j) for j in range(self.n) if j!=i and j not in self.skips and self.turns-self.last_skip.get(j,-self.n)>=self.n)
            else:out.append(action('discard','Discard '+show(c),card=c))
        return out
    def next_turn(self):
        self.advance();self.turns+=1
        while self.turn in self.skips:self.skips.remove(self.turn);self.advance();self.turns+=1
        self.phase='draw'
    def apply(self,i,a):
        t=a['type'];h=self.hands[i]
        if t in ('draw','take'):
            self.replenish();h.append((self.stock if t=='draw' else self.discard).pop());self.phase='lay';return
        if t=='lay':
            self.groups[i]=a['groups']
            for g in a['groups']:
                for c in g['cards']:h.remove(c)
        elif t=='hit':
            c=a['card'];h.remove(c);g=self.groups[a['target']][a['group']];g['cards'].append(c);g['value']=a['value']
        else:
            c=a['card'];h.remove(c);self.discard.append(c)
            if t=='skip':self.skips.add(a['target']);self.last_skip[a['target']]=self.turns
        if not h:self.finish_round(i);return
        if t in ('skip','discard'):self.next_turn()
    def finish_round(self,i):
        for j,h in enumerate(self.hands):self.points[j]+=sum(25 if c[0]=='W' else 15 if c[0]=='X' else 5 if number(c)<10 else 10 for c in h)
        if self.tiebreak is not None:
            if i in self.tiebreak:self.end([i]);return
            self.start();return
        completed=[j for j in range(self.n) if self.levels[j]==10 and self.groups[j]]
        if completed:
            best=min(self.points[j] for j in completed);w=[j for j in completed if self.points[j]==best]
            if len(w)==1:self.end(w);return
            self.tiebreak=w;self.start();return
        self.levels=[min(10,p+int(bool(self.groups[j]))) for j,p in enumerate(self.levels)];self.start()
    def bot(self,i):
        a=self.legal(i)
        if not a:return None
        for kind in ('lay','hit'):
            good=[x for x in a if x['type']==kind]
            if good:return max(good,key=lambda x:sum(len(g['cards']) for g in x['groups']) if kind=='lay' else 1)
        if self.phase=='draw':return a[-1] if len(a)>1 and self.rng.random()<.35 else a[0]
        discards=[x for x in a if x['type'] in ('discard','skip') and x['card'][0]!='W'];return self.rng.choice(discards or a)
    def public(self):return {'Phases':self.levels,'Laid groups':self.groups,'Skipped seats':[i+1 for i in self.skips]}
