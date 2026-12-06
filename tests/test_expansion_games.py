"""Document-rule engine regressions; all inputs are deterministic and local."""
import pytest
from backend.expansion import create, REGISTRY
from backend.expansion.core import deck, action
from backend.expansion.casino import poker5,poker7,bjvalue
from backend.expansion.phase10 import options, layouts, PHASES

CASES=[(kind,n) for kind,(_,counts) in REGISTRY.items() if kind!='solitaire' for n in sorted({counts[0],counts[-1]})]
@pytest.mark.parametrize('kind,n',CASES)
def test_full_game(kind,n):
    g=create(kind,n,74)
    for _ in range(12000):
        if g.finished:break
        seats=[i for i in range(n) if g.legal(i)]
        assert seats, (kind,g.phase)
        i=g.rng.choice(seats);a=g.bot(i);assert a is not None;g.act(i,a)
    assert g.finished, (kind,g.phase)
    assert all(0<=i<n for i in g.winners)

@pytest.mark.parametrize('kind',list(REGISTRY))
def test_registry_views_and_invalid_actions(kind):
    n=REGISTRY[kind][1][0];g=create(kind,n,123)
    for i in range(n):
        v=g.view(i);assert len(v['counts'])==n and len(v['points'])==n
        assert v['actions']==g.legal(i)
        with pytest.raises(ValueError):g.act(i,{'type':'invented','score':99999})

def test_cheat_multi_claim_and_any_opponent():
    g=create('cheat',4,8);g.hands=[['AS','2C'],['3S'],['4S'],['5S']];g.turn=0
    g.act(0,dict(type='claim',cards=['AS','2C']))
    assert len(g.pending)==3 and g.legal(3) and g.view(2)['extra']['Revealed challenge']==[]
    assert g.view(2)['hand']==['4S'] and '2C' not in str(g.view(2))
    g.act(3,action('challenge','Call Cheat!'))
    assert sorted(g.hands[0])==['2C','AS'] and g.turn==1 and g.sequence[g.claim]=='2'
    with pytest.raises(ValueError):g.act(1,dict(type='claim',cards=['AS']))

def test_trump_bowers_and_follow_suit():
    g=create('euchre',4,12);g.trump='H';g.phase='play';g.turn=1;g.table=[[0,'AH']];g.hands[1]=['JD','2C','9D']
    assert [a['card'] for a in g.legal(1)]==['JD']
    assert g.strength('JH','H')>g.strength('JD','H')>g.strength('AH','H')

def test_hearts_unequal_deals_and_penalty_cards():
    for n in (3,4,5):
        g=create('hearts',n,2);assert len({len(h) for h in g.hands})==1
        assert sum(int(c[1]=='H')+13*int(c=='QS') for h in g.hands for c in h)==26

def test_german_whist_counts_second_stage_only():
    g=create('german-whist',2,1)
    for _ in range(26):i=g.turn;g.act(i,g.bot(i))
    assert not g.stock and g.tricks==[0,0] and list(map(len,g.hands))==[13,13]
    for _ in range(26):i=g.turn;g.act(i,g.bot(i))
    assert g.finished and sum(g.points)==13 and max(g.points)>=7

def test_copa_hidden_and_peek():
    g=create('copa',4,55);i=g.turn;g.act(i,g.legal(i)[0]);v=g.view(i)
    assert v['hand']==[] and len(v['extra']['Private peek'])==2
    assert g.view((i+1)%4)['extra']['Private peek']==[]
    assert all(c=='?' for h in v['extra']['Board'] for c in h)

def test_golf_pair_scores():
    g=create('golf',2,1);g.hands[0]=['2C','KH','AS','2D','KC','3H'];assert g.hole(0)==4

def test_poker_hand_order_and_wheel():
    assert poker5(['AS','2S','3S','4S','5S'])==(8,5)
    assert poker5(['AS','AH','AD','AC','2D'])>poker5(['KS','KH','KD','2C','2H'])
    assert poker7(['2C','3D','TS','JS','QS','KS','AS'])==(8,14)
    assert bjvalue(['AS','AH','9D'])==21 and bjvalue(['AS','KH','2D'])==13

def test_phase_wilds_and_runs():
    assert options(['R030','W0','B050','G060'],'run')==['3']
    assert not options(['R030','B030','W0'],'run')
    assert not options(['W0','W1','W2'],'set')
    cards=['R050','B050','Y050','R090','B090','Y090']
    assert list(layouts(cards,PHASES[0]))

def test_speed_simultaneous_actions_and_wrap():
    g=create('speed',2,7);g.hands=[['AS'],['2H']];g.piles=[['KC'],['AD']];g.draws=[[],[]]
    assert g.legal(0) and g.legal(1)
    a=next(x for x in g.legal(0) if x['pile']==0);g.act(0,a);g.act(0,g.legal(0)[0]);assert g.winners==[0]

def test_solitaire_setup_and_foundation():
    g=create('solitaire',1,6);assert [len(x) for x in g.columns]==list(range(1,8));assert len(g.stock)==24
    assert g.view(0)['extra']['Tableau'][6][0]=='?'
    g.columns=[['AS'],['2S'],[],[],[],[],[]];g.hidden=[0]*7;g.stock=[]
    a=next(a for a in g.legal(0) if a['type']=='foundation');g.act(0,a)
    a=next(a for a in g.legal(0) if a['type']=='foundation');g.act(0,a)
    assert g.found['S']==['AS','2S'] and g.points==[2]
