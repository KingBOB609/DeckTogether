"""Bounded community game interpreter adapted from the uploaded custom maker."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .expansion.core import Game, deck, rank, action, cardtext

Rank=Literal['2','3','4','5','6','7','8','9','T','J','Q','K','A']
Suit=Literal['S','H','D','C']

class Spec(BaseModel):
    model_config=ConfigDict(extra='forbid')
    name:str=Field(min_length=2,max_length=60)
    description:str=Field(min_length=4,max_length=240)
    players:int=Field(ge=2,le=6)
    archetype:Literal['trick_taking','shedding']
    min_rank:Rank='2'
    suits:list[Suit]=Field(default_factory=lambda:list('SHDC'),min_length=2,max_length=4)
    hand_size:int=Field(ge=1,le=13)
    rounds:int=Field(default=1,ge=1,le=5)
    trump_mode:Literal['none','S','H','D','C','caller_chooses']='none'
    follow_suit:bool=True
    must_break_trump:bool=False
    teams:bool=False
    points_per_trick:int=Field(default=1,ge=-20,le=50)
    point_cards:dict[str,int]=Field(default_factory=dict,max_length=56)
    lowest_score_wins:bool=False
    match_rule:Literal['suit_or_rank','higher_or_equal_rank','same_suit_only']='suit_or_rank'
    wild_ranks:list[Rank]=Field(default_factory=list,max_length=4)
    skip_ranks:list[Rank]=Field(default_factory=list,max_length=4)
    reverse_ranks:list[Rank]=Field(default_factory=list,max_length=4)
    draw_two_ranks:list[Rank]=Field(default_factory=list,max_length=4)
    draw_penalty:int=Field(default=1,ge=1,le=5)
    @model_validator(mode='after')
    def consistency(self):
        cards=self.cards()
        if len(set(self.suits))!=len(self.suits):raise ValueError('Duplicate suits')
        if self.players*self.hand_size+(2 if self.archetype=='shedding' else 0)>len(cards):raise ValueError('Not enough cards for the deal')
        if self.teams and (self.players!=4 or self.archetype!='trick_taking'):raise ValueError('Partnerships require four trick-taking players')
        if self.trump_mode not in ('none','caller_chooses') and self.trump_mode not in self.suits:raise ValueError('Trump suit absent from deck')
        if self.must_break_trump and self.trump_mode=='none':raise ValueError('Breaking trump requires trump')
        if any((k not in cards and k not in self.suits) or not -50<=v<=50 for k,v in self.point_cards.items()):raise ValueError('Invalid point cards')
        if self.archetype=='shedding' and self.rounds!=1:raise ValueError('Shedding uses one round')
        return self
    def cards(self):
        return [c for c in deck() if rank(c)>=rank(self.min_rank+'S') and c[1] in self.suits]

def rules(s):
    start=f'{s.players} players; {s.hand_size} cards each. Deck: ranks {s.min_rank} through A, suits '+', '.join(s.suits)+'. '
    if s.archetype=='trick_taking':
        return start+f'Play {s.rounds} hand(s). Trump: {s.trump_mode}. '+('Follow suit when possible. ' if s.follow_suit else 'Any card may be played. ')+('Do not lead trump until broken unless you have only trump. ' if s.must_break_trump else '')+'Highest trump or highest led-suit card wins and leads next. '+f'Each trick scores {s.points_per_trick}, plus card and suit bonuses {s.point_cards}. '+('Opposite seats share scores. ' if s.teams else '')+('Lowest' if s.lowest_score_wins else 'Highest')+' total wins; ties share victory.'
    return start+'Match '+s.match_rule.replace('_',' ')+'. '+f'Wild ranks: {", ".join(s.wild_ranks) or "none"} (choose suit); skip: {", ".join(s.skip_ranks) or "none"}; reverse: {", ".join(s.reverse_ranks) or "none"}; draw two: {", ".join(s.draw_two_ranks) or "none"}. Draw {s.draw_penalty} if desired, then turn passes. Recycle discards when needed. Draw-two penalty affects next seat, then skips it; reverse changes direction. First empty hand wins. Stalled or 500-action match ends in a draw.'

class CommunityGame(Game):
    def __init__(self,spec,seed=None):
        self.spec=Spec.model_validate(spec);self.steps=0;self.stalls=0
        super().__init__(self.spec.players,seed)
    def start(self):
        s=self.spec;self.start_round();self.deal(s.hand_size,s.cards())
        self.table=[];self.last=[];self.discard=[];self.direction=1;self.broken=False
        self.trump=None if s.trump_mode in ('none','caller_chooses') else s.trump_mode
        self.phase='trump' if s.archetype=='trick_taking' and s.trump_mode=='caller_chooses' else 'play'
        self.tricks=[0]*self.n
        if s.archetype=='shedding':
            self.discard=[self.stock.pop()];self.active_suit=self.discard[-1][1]
        else:self.stock=[]
        self.note('Hand '+str(self.round)+' begins.')
    def actions(self,i):
        s=self.spec;h=self.hands[i]
        if self.phase=='trump':return [action('trump','Call '+t,suit=t) for t in s.suits]
        if s.archetype=='trick_taking':
            allowed=h[:]
            if self.table and s.follow_suit:allowed=[c for c in h if c[1]==self.table[0][1][1]] or h[:]
            if not self.table and s.must_break_trump and not self.broken:allowed=[c for c in h if c[1]!=self.trump] or h[:]
            return [action('play','Play '+cardtext(c),card=c) for c in allowed]
        out=[];top=self.discard[-1]
        for c in h:
            if c[0] in s.wild_ranks:
                out.extend(action('play','Play '+cardtext(c)+'; choose '+t,card=c,suit=t) for t in s.suits)
            elif (s.match_rule=='suit_or_rank' and (c[1]==self.active_suit or c[0]==top[0]) or s.match_rule=='same_suit_only' and c[1]==self.active_suit or s.match_rule=='higher_or_equal_rank' and rank(c)>=rank(top)):
                out.append(action('play','Play '+cardtext(c),card=c))
        if self.stock or len(self.discard)>1:out.append(action('draw','Draw and pass'))
        elif not out:out.append(action('pass','Pass'))
        return out
    def draw_cards(self,i,n):
        count=0
        for _ in range(n):
            self.replenish()
            if not self.stock:break
            self.hands[i].append(self.stock.pop());count+=1
        return count
    def apply(self,i,a):
        s=self.spec;self.steps+=1;t=a['type']
        if t=='trump':
            self.trump=a['suit'];self.phase='play';self.note('Seat '+str(i+1)+' calls '+self.trump+'.')
        elif s.archetype=='trick_taking':
            c=a['card'];self.hands[i].remove(c);self.table.append((i,c));self.broken|=c[1]==self.trump
            self.note('Seat '+str(i+1)+' plays '+cardtext(c)+'.')
            self.advance()
            if len(self.table)==self.n:
                led=self.table[0][1][1]
                winner=max(self.table,key=lambda p:(2 if p[1][1]==self.trump else 1 if p[1][1]==led else 0,rank(p[1])))[0]
                score=s.points_per_trick+sum(s.point_cards.get(c,0)+s.point_cards.get(c[1],0) for _,c in self.table)
                self.points[winner]+=score
                if s.teams:self.points[(winner+2)%4]+=score
                self.tricks[winner]+=1;self.last=self.table[:];self.table=[];self.turn=winner
                self.note('Seat '+str(winner+1)+' won the trick.')
                if not any(self.hands):
                    if self.round>=s.rounds:self.end(self.best(self.points,s.lowest_score_wins))
                    else:self.start()
        else:
            step=1
            if t=='draw':self.stalls=0 if self.draw_cards(i,s.draw_penalty) else self.stalls+1
            elif t=='pass':self.stalls+=1
            else:
                self.stalls=0;c=a['card'];self.discard_card(i,c);self.active_suit=a.get('suit',c[1])
                self.note('Seat '+str(i+1)+' plays '+cardtext(c)+'.')
                if not self.hands[i]:self.points[i]=1;self.end([i]);return
                if c[0] in s.reverse_ranks:self.direction*=-1
                if c[0] in s.draw_two_ranks:self.draw_cards((i+self.direction)%self.n,2);step=2
                elif c[0] in s.skip_ranks:step=2
            self.turn=(i+step*self.direction)%self.n
        if not self.finished and (self.steps>=500 or self.stalls>=self.n):self.end([])
    def bot(self,i):
        moves=self.legal(i);plays=[a for a in moves if a['type']=='play']
        return self.rng.choice(plays or moves) if moves else None
    def public(self):
        if self.spec.archetype=='trick_taking':return {'Trump':self.trump,'Last trick':self.last,'Tricks':self.tricks[:]}
        return {'Active suit':self.active_suit,'Direction':'Clockwise' if self.direction==1 else 'Counterclockwise'}
def simulate(spec):
    results=[]
    for seed in range(5):
        g=CommunityGame(spec,seed)
        while not g.finished:
            a=g.bot(g.turn)
            if a is None:raise ValueError('Game has no legal move')
            g.act(g.turn,a)
        results.append(g.steps)
    return {'games_tested':5,'max_actions':max(results)}
