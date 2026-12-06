"""Regression tests for public Hog It Pig It auction state."""
import pytest
from backend.expansion.tricks import HogPig, Spades
from backend.expansion.shedding import KingsCorner

def bid(game,level,mode):
    return next(a for a in game.legal(game.turn) if a['type']=='bid' and a['level']==level and a['mode']==mode)

def passed(game):
    return next(a for a in game.legal(game.turn) if a['type']=='pass')

def test_hog_bid_history_and_reset():
    game=HogPig(4,123)
    order=[]
    assert game.view(0)['extra']['Player bids']==[None]*4
    for level,mode in [(2,'S'),(None,None),(4,'low'),(None,None)]:
        seat=game.turn
        order.append(seat)
        game.act(seat,passed(game) if level is None else bid(game,level,mode))
    public=game.view(0)['extra']
    assert public['Player bids'][order[0]]=={'level':2,'mode':'S'}
    assert public['Player bids'][order[1]]=={'pass':True}
    assert public['Player bids'][order[2]]=={'level':4,'mode':'low'}
    assert public['Player bids'][order[3]]=={'pass':True}
    assert public['Bid']==4 and public['Maker']==order[2]+1
    assert public['Hierarchy']=='low' and game.phase=='play'
    for i in range(4):
        assert game.view(i)['extra']['Player bids']==public['Player bids']
    public['Player bids'][order[0]]['level']=99
    assert game.public()['Player bids'][order[0]]['level']==2
    assert any('bid' in e for e in game.events) and any('passed' in e for e in game.events)
    # Complete this hand using legal actions, then verify the new auction is clean.
    round_before=game.round
    for _ in range(40):
        if game.round!=round_before or game.finished:break
        game.act(game.turn,game.legal(game.turn)[0])
    assert game.round==round_before+1
    assert game.public()['Player bids']==[None]*4

@pytest.mark.parametrize('level,phase',[(7,'give'),(8,'play')])
def test_hog_special_bids_remain_legal(level,phase):
    game=HogPig(4,321)
    seat=game.turn
    game.act(seat,bid(game,level,'H'))
    for _ in range(3):
        game.act(game.turn,passed(game))
    assert game.phase==phase
    assert game.public()['Player bids'][seat]=={'level':level,'mode':'H'}
    if level==7:
        game.act(game.turn,game.legal(game.turn)[0])
        assert game.phase=='discard'
        game.act(game.turn,game.legal(game.turn)[0])
    assert game.phase=='play'
    assert (seat+2)%4 not in game.live

def test_hog_last_bidder_cannot_pass_all_pass_auction():
    game=HogPig(4,456)
    for _ in range(3):
        game.act(game.turn,passed(game))
    assert not any(a['type']=='pass' for a in game.legal(game.turn))
    seat=game.turn
    game.act(seat,bid(game,1,'high'))
    assert game.phase=='play'
    assert game.public()['Player bids'][seat]=={'level':1,'mode':'high'}

def test_spades_and_kings_keep_server_legal_moves():
    spades=Spades(4,123)
    for _ in range(4):
        seat=spades.turn
        spades.act(seat,next(a for a in spades.legal(seat) if a['value']==2))
    assert spades.public()['Bids']==[2,2,2,2]
    assert spades.phase=='play'
    seat=spades.turn
    actions=spades.legal(seat)
    assert actions and all(a['card'] in spades.hands[seat] for a in actions)
    kings=KingsCorner(4,123)
    seat=kings.turn
    kings.act(seat,kings.legal(seat)[0])
    assert kings.phase=='play'
    assert any(a['type']=='end' for a in kings.legal(seat))
    assert all(a['card'] in kings.hands[seat] for a in kings.legal(seat) if a['type']=='play')
