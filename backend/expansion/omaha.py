"""Omaha high-only pot-limit practice using virtual chips; no real-money stakes."""
from .core import *
from .casino import Holdem,poker5
def omaha_value(hand,board):
    return max(poker5(list(a+b)) for a in combinations(hand,2) for b in combinations(board,3))
class Omaha(Holdem):
    def start(self):
        super().start()
        for _ in range(2):
            for i in range(self.n):self.hands[i].append(self.stock.pop())
    def actions(self,i):
        due=self.bet-self.commit[i];out=[action('fold','Fold'),action('call',f'Call {due} chips') if due else action('check','Check')]
        maximum=sum(self.invested)+due
        if maximum>=getattr(self,'minraise',2) and self.raises<8:
            for amount in sorted({getattr(self,'minraise',2),maximum}):out.append(action('raise',f'Raise by {amount} virtual chips',amount=amount))
        return out
    def apply(self,i,a):
        t=a['type'];self.pending.discard(i)
        if t=='fold':self.folded.add(i)
        elif t=='raise':
            self.minraise=a['amount'];self.bet+=a['amount'];self.raises+=1;self.pay(i,self.bet-self.commit[i]);self.pending=self.active()-{i}
        elif t=='call':self.pay(i,self.bet-self.commit[i])
        if len(self.active())==1:self.finish(list(self.active()));return
        if not self.pending:
            if self.street==3:
                values={j:omaha_value(self.hands[j],self.board) for j in self.active()};best=max(values.values());self.finish([j for j,v in values.items() if v==best]);return
            self.street+=1;self.stock.pop();self.board.extend(self.stock.pop() for _ in range(3 if self.street==1 else 1));self.phase=['preflop','flop','turn','river'][self.street];self.commit=[0]*self.n;self.bet=0;self.raises=0;self.minraise=2;self.pending=self.active();i=self.dealer
        self.turn=next((i+k)%self.n for k in range(1,self.n+1) if (i+k)%self.n in self.pending)
