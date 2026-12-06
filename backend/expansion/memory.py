from .core import *
class Copa(Game):
    def start(self):
        self.start_round();self.deal(4,deck()+['X1','X2']);self.discard=[self.stock.pop()];self.phase='peek';self.drawn=None;self.caller=None;self.final=[];self.match_from=None;self.pending=[];self.ability=None;self.private=[[] for _ in range(self.n)]
    def val(self,c):return 0 if c[0]=='X' else -1 if c[0]=='K' and red(c) else low(c)
    def get(self):self.replenish();return self.stock.pop() if self.stock else None
    def legal(self,i):
        if self.finished:return []
        if self.phase=='match':
            if i not in self.pending:return []
            return [action('pass_match','Pass matching opportunity')]+[action('match',f'Match seat {j+1}, slot {k+1}',target=j,slot=k) for j,h in enumerate(self.hands) for k,c in enumerate(h) if c is not None]
        return super().legal(i)
    def actions(self,i):
        p=self.phase
        if p=='peek':return [action('peek','Look at your two nearest cards')]
        if p=='draw':return [action('draw','Draw stock')]*bool(self.stock or len(self.discard)>1)+[action('take','Take discard')]*bool(self.discard)
        if p=='swap':return [action('swap',f'Swap into slot {k+1}',slot=k) for k,c in enumerate(self.hands[i]) if c is not None]+([action('discard','Discard drawn card')] if self.from_stock else [])
        if p=='ability':
            a=self.ability;out=[]
            if a in '56':out=[action('peek_stock','Peek at stock')]
            elif a in '78':out=[action('peek_card',f'Peek your slot {k+1}',target=i,slot=k) for k,c in enumerate(self.hands[i]) if c is not None]
            elif a in '9T':out=[action('peek_card',f'Peek seat {j+1} slot {k+1}',target=j,slot=k) for j,h in enumerate(self.hands) if j!=i for k,c in enumerate(h) if c is not None]
            else:
                loc=[(j,k) for j,h in enumerate(self.hands) for k,c in enumerate(h) if c is not None];out=[action('exchange',f'Swap {j+1}:{k+1} and {m+1}:{n+1}',first=[j,k],second=[m,n]) for (j,k),(m,n) in combinations(loc,2)]
            return out+[action('skip','Skip ability')]
        if p=='end':return [action('end','End turn')]+([action('copa','Call COPA!')] if self.caller is None else [])
        return []
    def after_discard(self,i,c):
        self.discard.append(c);self.ability=c[0] if c[0] in '56789TJQ' else None;self.phase='ability' if self.ability else 'end';self.match_from=i;self.pending=[j for j in range(self.n) if j!=i];self.resume_phase=self.phase;self.phase='match'
    def apply(self,i,a):
        t=a['type'];self.private[i]=[]
        if t=='peek':
            self.private[i]=[f'Slot {k+1}: {cardtext(self.hands[i][k])}' for k in (2,3)];self.advance()
            if self.turn==self.next(self.dealer):self.phase='draw'
        elif t in ('draw','take'):
            self.from_stock=t=='draw';self.drawn=self.get() if self.from_stock else self.discard.pop();self.phase='swap'
        elif t in ('swap','discard'):
            if t=='swap':k=a['slot'];c=self.hands[i][k];self.hands[i][k]=self.drawn
            else:c=self.drawn
            self.drawn=None;self.after_discard(i,c)
        elif self.phase=='match':
            self.pending.remove(i)
            if t=='match':
                j,k=a['target'],a['slot'];c=self.hands[j][k]
                if c[0]==self.discard[-1][0]:
                    self.hands[j][k]=None;self.discard.append(c);self.note(f'Seat {i+1} matched a card.')
                    if j!=i:
                        self.hands[j][k]=self.get();penalty=self.get()
                        if penalty:self.hands[j].append(penalty)
                    # New top card, same rank; remaining opponents can still respond.
                else:
                    self.private[i]=[f'Incorrect match: {cardtext(c)}'];penalty=self.get()
                    if penalty:self.hands[i].append(penalty)
            if not self.pending:self.phase=self.resume_phase
        elif self.phase=='ability':
            if t=='peek_stock':self.private[i]=[f'Stock: {cardtext(self.stock[-1])}'] if self.stock else ['Stock empty']
            elif t=='peek_card':self.private[i]=[f'Seat {a["target"]+1}, slot {a["slot"]+1}: {cardtext(self.hands[a["target"]][a["slot"]])}']
            elif t=='exchange':
                j,k=a['first'];m,n=a['second'];self.hands[j][k],self.hands[m][n]=self.hands[m][n],self.hands[j][k]
            self.phase='end'
        elif t in ('end','copa'):
            if t=='copa':self.caller=i;self.final=[j for j in range(self.n) if j!=i]
            elif self.caller is not None:
                self.final.remove(i)
                if not self.final:self.finish_round();return
            self.advance();self.phase='draw'
            if not any(self.hands[self.turn]):self.phase='end'
    def finish_round(self):
        vals=[sum(self.val(c) for c in h if c) for h in self.hands];scores=[0]*self.n
        if vals[self.caller]>min(vals):scores[self.caller]=vals[self.caller]
        else:scores=[v if j!=self.caller else 0 for j,v in enumerate(vals)]
        self.points=[a+b for a,b in zip(self.points,scores)];self.note('Revealed boards: '+str([[cardtext(c) if c else 'empty' for c in h] for h in self.hands]));self.note('Revealed hand values: '+str(vals)+'; awarded '+str(scores))
        if max(self.points)>=100:self.end(self.best(self.points,True));return
        starter=max(range(self.n),key=lambda j:(scores[j],self.points[j]));self.dealer=(starter-2)%self.n;self.start()
    def bot(self,i):
        a=self.legal(i)
        if self.phase=='match':return a[0]
        if self.phase=='end' and self.caller is None and (self.rng.random()<.2 or sum(c is not None for c in self.hands[i])<=1):return a[-1]
        return self.rng.choice(a)
    def view(self,i):
        v=super().view(i);v['hand']=[];v['counts']=[sum(c is not None for c in h) for h in self.hands];v['extra']={'Board':[[('empty' if c is None else cardtext(c) if self.finished else '?') for c in h] for h in self.hands],'Private peek':self.private[i],'Drawn card':self.drawn if self.turn==i else None,'Copa caller':None if self.caller is None else self.caller+1};return v
