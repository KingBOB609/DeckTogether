"""Server-authoritative game rules. All moves must be in legal_actions(seat)."""
import random, time
from itertools import combinations
from .standard_scoring import spades_score
from collections import Counter

SUITS = 'SHDC'
RANKS = '23456789TJQKA'
GAMES = {'spades': 'Spades', 'hearts': 'Hearts', 'euchre': 'Euchre', 'cheat': 'Cheat'}
TARGET = {'spades': 500, 'hearts': 100, 'euchre': 10}
LESSONS = {'spades': 'Teamwork and planning', 'hearts': 'Risk awareness and adaptability',
           'euchre': 'Cooperation and calculated risk', 'cheat': 'Evaluating claims and communication'}

def deck(euchre=False):
    return [r+s for s in SUITS for r in ('9TJQKA' if euchre else RANKS)]

def value(card): return RANKS.index(card[0])
def color(suit): return 'red' if suit in 'HD' else 'black'

class Game:
    def __init__(self, kind, rng=None, match_format="full", standard=False):
        if kind not in GAMES: raise ValueError('Unknown game')
        self.kind = kind
        self.standard=standard
        self.bags=[0]*4
        self.rng = rng or random.Random()
        if match_format not in ('full','quick'): raise ValueError('Invalid match format')
        self.match_format = match_format
        self.hand_summaries = []
        self.total_tricks = [0]*4
        self.draw = False
        self.points = [0]*4
        self.hand_number = 0
        self.events = []
        self.winners = []
        self.finished = False
        self.metrics = [dict(plays=0, partner_already_winning=0, overtakes_partner=0, challenges=0, successful_challenges=0, truthful_plays=0, bluffs=0, avoidable_overtake_opportunities=0, avoidable_overtakes=0) for _ in range(4)]
        self.note('Game started.', 'start')
        self.deal()

    def deal(self):
        kind = self.kind
        self.hand_number += 1
        self.hands = [[], [], [], []]
        cards = deck(kind == 'euchre'); self.rng.shuffle(cards)
        n = 5 if kind == 'euchre' else 13
        for i in range(4): self.hands[i] = sorted(cards[i*n:(i+1)*n], key=lambda c:(SUITS.index(c[1]),value(c)))
        self.turn = (self.hand_number-1)%4; self.phase = 'bid' if kind == 'spades' else 'trump' if kind == 'euchre' else 'play'
        self.trump = 'S' if kind == 'spades' else None
        self.bids = [None]*4; self.tricks = [0]*4; self.hand_points = [0]*4
        self.table = []; self.last_trick = []
        self.broken = False; self.pile = []; self.claim_index = 0; self.last_claim = None; self.maker = None
        self.dealer=(self.hand_number-2)%4;self.upcard=None;self.alone=False;self.live=list(range(4));self.passes=0;self.passed=[None]*4;self.pass_offset=0
        if kind=='euchre' and self.standard:
            self.upcard=cards[20];self.phase='order';self.turn=(self.dealer+1)%4
        if kind=='hearts':
            self.turn=next(i for i,h in enumerate(self.hands) if '2C' in h)
            if self.standard:
                self.pass_offset=(1,3,2,0)[(self.hand_number-1)%4]
                if self.pass_offset:self.phase='pass_cards';self.turn=(self.dealer+1)%4
        if self.hand_number>1:
            self.note(f'Hand {self.hand_number} dealt.', 'deal')

    def note(self, text, kind='event', **data):
        self.events.append(dict(seq=len(self.events)+1, text=text, kind=kind, timestamp=time.time(), hand=self.hand_number or 1, **data))

    def effective_suit(self, c):
        if self.kind == 'euchre' and self.trump and c[0]=='J' and color(c[1])==color(self.trump): return self.trump
        return c[1]

    def strength(self, c, led):
        s = self.effective_suit(c)
        if self.kind == 'euchre' and s == self.trump and c[0]=='J': return 100 + (c[1]==self.trump)
        return (60 if self.trump and s == self.trump else 30 if s==led else 0)+value(c)

    def trick_winner(self, table=None):
        table = self.table if table is None else table
        led = self.effective_suit(table[0][1])
        return max(table, key=lambda p:self.strength(p[1],led))[0]

    def legal_actions(self, seat):
        if self.finished or seat!=self.turn: return []
        h = self.hands[seat]
        if self.phase == 'bid': return [{'type':'bid','value':n} for n in range(0 if self.standard else 1,14)]
        if self.phase=='pass_cards':return [{'type':'pass_cards','cards':list(cs)} for cs in combinations(h,3)]
        if self.phase in ('order','call'):
            suits=[self.upcard[1]] if self.phase=='order' else [s for s in SUITS if s!=self.upcard[1]]
            return [{'type':'call','suit':s,'alone':alone} for s in suits for alone in (False,True)]+[{'type':'pass'}]
        if self.phase=='discard':return [{'type':'discard','card':c} for c in h]
        if self.phase == 'trump': return [{'type':'trump','suit':s} for s in SUITS]
        if self.kind == 'cheat':
            actions = [{'type':'challenge'}] if self.last_claim else []
            if self.last_claim and not self.hands[self.last_claim['seat']]: return actions + [{'type':'accept'}]
            return actions + [{'type':'play','card':c} for c in h]
        allowed = h[:]
        if self.table:
            led = self.effective_suit(self.table[0][1]); follow = [c for c in h if self.effective_suit(c)==led]
            if follow: allowed = follow
        elif self.kind == 'spades' and not self.broken:
            allowed = [c for c in h if c[1]!='S'] or h[:]
        elif self.kind == 'hearts':
            if not sum(self.tricks): return [{'type':'play','card':'2C'}]
            if not self.broken: allowed = [c for c in h if c[1]!='H'] or h[:]
        if self.kind=='hearts' and not sum(self.tricks):
            allowed = [c for c in allowed if c[1]!='H' and c!='QS'] or allowed
        return [{'type':'play','card':c} for c in allowed]

    def act(self, seat, action):
        if action not in self.legal_actions(seat): raise ValueError('That move is not legal right now.')
        typ=action['type']; who=f'Seat {seat+1}'
        if typ=='bid':
            self.bids[seat]=action['value']; self.note(f'{who} bids {action["value"]}.','bid',seat=seat,bid=action['value'])
            self.turn=(seat+1)%4
            if all(b is not None for b in self.bids): self.phase='play'
            return
        if typ=='pass_cards':
            self.passed[seat]=action['cards'][:];self.turn=(seat+1)%4
            self.note(f'{who} selected three cards to pass.','pass_cards',seat=seat)
            if all(x is not None for x in self.passed):
                for i,cs in enumerate(self.passed):
                    for c in cs:self.hands[i].remove(c)
                for i,cs in enumerate(self.passed):self.hands[(i+self.pass_offset)%4].extend(cs)
                self.phase='play';self.turn=next(i for i,h in enumerate(self.hands) if '2C' in h)
            return
        if typ=='pass':
            self.passes+=1;self.turn=(seat+1)%4;self.note(f'{who} passes.','pass',seat=seat)
            if self.passes==4:
                if self.phase=='order':self.phase='call';self.passes=0
                else:self.deal()
            return
        if typ=='call':
            self.trump=action['suit'];self.maker=seat;self.alone=action['alone']
            self.note(f'{who} calls {self.trump}'+(' alone.' if self.alone else '.'),'trump',seat=seat,suit=self.trump,alone=self.alone)
            if self.phase=='order':
                self.hands[self.dealer].append(self.upcard);self.phase='discard';self.turn=self.dealer
            else:self.begin_euchre()
            return
        if typ=='discard':
            self.hands[seat].remove(action['card']);self.note('Dealer discards one card.','discard',seat=seat);self.begin_euchre();return
        if typ=='trump':
            self.trump=action['suit']; self.maker=seat; self.phase='play'
            self.note(f'{who} calls {self.trump} as trump.','trump',seat=seat,suit=self.trump); return
        if self.kind=='cheat': return self.cheat_act(seat,action)
        c=action['card']
        if self.kind in ('spades','euchre') and self.table and self.trick_winner()==(seat+2)%4:
            if any(self.trick_winner(self.table+[(seat,a['card'])])!=seat for a in self.legal_actions(seat)):
                self.metrics[seat]['avoidable_overtake_opportunities']+=1
                self.metrics[seat]['avoidable_overtakes']+=int(self.trick_winner(self.table+[(seat,c)])==seat)
        self.hands[seat].remove(c); self.metrics[seat]['plays']+=1
        if self.kind in ('spades','euchre') and self.table and self.trick_winner()==(seat+2)%4:
            self.metrics[seat]['partner_already_winning']+=1
            if self.trick_winner(self.table+[(seat,c)])==seat: self.metrics[seat]['overtakes_partner']+=1
        self.table.append((seat,c)); self.note(f'{who} plays {c}.','play',seat=seat,card=c)
        if self.kind=='spades' and c[1]=='S' or self.kind=='hearts' and c[1]=='H': self.broken=True
        self.turn=next((seat+k)%4 for k in range(1,5) if (seat+k)%4 in self.live)
        if len(self.table)==len(self.live):
            winner=self.trick_winner(); self.tricks[winner]+=1; self.total_tricks[winner]+=1; self.turn=winner
            if self.kind=='hearts': self.hand_points[winner]+=sum((c[1]=='H')+13*(c=='QS') for _,c in self.table)
            self.last_trick=self.table[:]; self.table=[]
            self.note(f'Seat {winner+1} wins the trick.','trick',seat=winner)
            if not any(self.hands[i] for i in self.live): self.finish()

    def begin_euchre(self):
        self.live=[i for i in range(4) if not(self.alone and i==(self.maker+2)%4)]
        self.phase='play';self.turn=next((self.dealer+k)%4 for k in range(1,5) if (self.dealer+k)%4 in self.live)

    def cheat_act(self, seat, a):
        if a['type']=='challenge':
            claim=self.last_claim; target=claim['seat']; truth=claim['truth']; loser=seat if truth else target
            self.metrics[seat]['challenges']+=1; self.metrics[seat]['successful_challenges']+=int(not truth)
            self.hands[loser].extend(self.pile); self.pile=[]; self.last_claim=None
            self.note(f'Seat {seat+1} challenges. Seat {target+1} played {claim["card"]}; seat {loser+1} takes the pile.','challenge',seat=seat,target=target,success=not truth,card=claim['card'])
            if truth and not self.hands[target]: self.finish([target]); return
            self.turn=seat; return
        if a['type']=='accept': self.finish([self.last_claim['seat']]); return
        c=a['card']; rank=RANKS[self.claim_index]; truth=c[0]==rank
        self.hands[seat].remove(c); self.pile.append(c); self.last_claim=dict(seat=seat,card=c,rank=rank,truth=truth)
        self.metrics[seat]['plays']+=1; self.metrics[seat]['truthful_plays' if truth else 'bluffs']+=1
        self.note(f'Seat {seat+1} claims one {rank}.','claim',seat=seat,rank=rank)
        self.claim_index=(self.claim_index+1)%13; self.turn=(seat+1)%4

    def finish(self, winners=None):
        if self.kind=='spades':
            for a,b in [(0,2),(1,3)]:
                bid=self.bids[a]+self.bids[b]; won=self.tricks[a]+self.tricks[b]
                score = -10*bid
                if won >= bid:
                    score = 10*bid+won-bid
                if self.standard:
                    score,bag=spades_score([self.bids[a],self.bids[b]],[self.tricks[a],self.tricks[b]],self.bags[a]);self.bags[a]=self.bags[b]=bag
                self.hand_points[a]=self.hand_points[b]=score
        elif self.kind=='euchre':
            a=self.maker; b=(a+2)%4; n=self.tricks[a]+self.tricks[b]
            self.hand_points[a]=self.hand_points[b]=(4 if self.alone else 2) if n==5 else 1 if n>=3 else 0
            self.hand_points[(a+1)%4]=self.hand_points[(a+3)%4]=2 if n<3 else 0
        elif self.kind=='hearts' and 26 in self.hand_points:
            self.hand_points=[0 if p==26 else 26 for p in self.hand_points]
        if winners is None:
            self.points = [total+delta for total,delta in zip(self.points,self.hand_points)]
            best=(min if self.kind=='hearts' else max)(self.points); winners=[i for i,p in enumerate(self.points) if p==best]
            reached = max(self.points)>=TARGET[self.kind]
            tied = len(winners)>(1 if self.kind=='hearts' else 2)
            self.note(f'Hand {self.hand_number} complete. Scores: '+', '.join(map(str,self.points)), 'hand_score')
            self.hand_summaries.append(dict(hand=self.hand_number, points=self.hand_points[:], tricks=self.tricks[:], bids=self.bids[:], trump=self.trump, maker=self.maker))
            if self.match_format=='quick':
                self.draw=tied
                if tied: winners=[]
            elif not reached or tied:
                self.deal()
                return
        elif self.kind=='cheat':
            self.hand_summaries.append(dict(hand=self.hand_number, points=self.hand_points[:], tricks=self.tricks[:], bids=self.bids[:], trump=None, maker=None))
        self.winners=winners; self.finished=True; self.phase='finished'
        self.note('Game finished. '+('Draw.' if self.draw else 'Winner: '+', '.join(f'Seat {i+1}' for i in winners)), 'finish')

    def bot_action(self, seat, difficulty):
        actions=self.legal_actions(seat)
        if not actions: return None
        if difficulty=='easy':
            if self.phase=='bid':
                return {'type':'bid','value':self.rng.randint(1,4)}
            return self.rng.choice(actions)
        h=self.hands[seat]
        if self.phase=='bid':
            est=sum(c[1]=='S' and value(c)>=7 or value(c)>=11 for c in h)
            return {'type':'bid','value':max(1,min(7,est))}
        if self.phase=='pass_cards':
            return max(actions,key=lambda a:sum(30*(c=='QS')+10*(c[1]=='H')+value(c) for c in a['cards']))
        if self.phase=='discard':return min(actions,key=lambda a:self.strength(a['card'],None))
        if self.phase in ('order','call'):
            calls=[a for a in actions if a['type']=='call' and not a['alone']]
            best=max(calls,key=lambda a:sum(1+value(c)/10 for c in h if c[1]==a['suit'] or c[0]=='J' and color(c[1])==color(a['suit'])))
            return best if sum(c[1]==best['suit'] or c[0]=='J' and color(c[1])==color(best['suit']) for c in h)>=2 else actions[-1]
        if self.phase=='trump':
            return max(actions,key=lambda a:sum(1+value(c)/10 for c in h if c[1]==a['suit']))
        if self.kind=='cheat':
            claim=self.last_claim
            if claim and {'type':'challenge'} in actions:
                count=sum(c[0]==claim['rank'] for c in h)
                if count==4 or self.rng.random() < (0.18 if difficulty=='hard' else 0.08): return {'type':'challenge'}
            truthful=[a for a in actions if a['type']=='play' and a['card'][0]==RANKS[self.claim_index]]
            return self.rng.choice(truthful or [a for a in actions if a['type']!='challenge'] or actions)
        led=self.effective_suit(self.table[0][1]) if self.table else None
        if self.kind=='hearts':
            if self.table:
                safe=[a for a in actions if self.trick_winner(self.table+[(seat,a['card'])])!=seat]
                if safe: return max(safe,key=lambda a:(a['card']=='QS',a['card'][1]=='H',value(a['card'])))
            return min(actions,key=lambda a:value(a['card']))
        if difficulty=='hard' and self.table and self.trick_winner()==(seat+2)%4:
            safe=[a for a in actions if self.trick_winner(self.table+[(seat,a['card'])])!=seat]
            if safe:return min(safe,key=lambda a:self.strength(a['card'],led))
        if self.table:
            winning=[a for a in actions if self.trick_winner(self.table+[(seat,a['card'])])==seat]
            if winning:return min(winning,key=lambda a:self.strength(a['card'],led))
        return min(actions,key=lambda a:self.strength(a['card'],led)) if self.table else max(actions,key=lambda a:value(a['card']))

    def view(self, seat):
        return dict(kind=self.kind, phase=self.phase, turn=self.turn, hand=self.hands[seat][:], counts=[len(h) for h in self.hands],
                    table=self.table, last_trick=self.last_trick, bids=self.bids, tricks=self.tricks, points=self.points, hand_number=self.hand_number, match_format=self.match_format, hands_completed=len(self.hand_summaries), total_tricks=self.total_tricks, draw=self.draw,
                    trump=self.trump, standard=self.standard,bags=self.bags[:],upcard=self.upcard if self.phase in ('order','call','discard') else None,alone=self.alone,maker=self.maker,pass_offset=self.pass_offset,dealer=self.dealer,finished=self.finished,winners=self.winners,actions=self.legal_actions(seat),
                    claim_rank=RANKS[self.claim_index],pile_count=len(self.pile),
                    events=self.events[-400:], metrics=self.metrics[seat] if self.finished else None)
