import random
import pytest
from backend.games import Game,deck

@pytest.mark.parametrize('kind',['spades','hearts','euchre','cheat'])
@pytest.mark.parametrize('difficulty',['easy','medium','hard'])
def test_full_game(kind,difficulty):
    for seed in range(20):
        g=Game(kind,random.Random(seed))
        for _ in range(2000):
            if g.finished:break
            g.act(g.turn,g.bot_action(g.turn,difficulty))
        assert g.finished
        assert g.winners
        if kind!='cheat':
            assert g.hand_number>1
        assert not g.legal_actions(g.turn)
        if kind!='cheat': assert sum(g.tricks)==(5 if kind=='euchre' else 13)

def test_deck_and_privacy():
    assert len(set(deck()))==52
    assert len(set(deck(True)))==24
    g=Game('spades',random.Random(2))
    assert len({c for hand in g.hands for c in hand})==52
    v=g.view(0)
    assert 'hands' not in v and v['hand']==g.hands[0]
    assert v['actions'] and not g.view(1)['actions']
    with pytest.raises(ValueError):g.act(1,{'type':'bid','value':4})

def test_euchre_bowers():
    g=Game('euchre');g.trump='H'
    assert g.effective_suit('JD')=='H'
    assert g.strength('JH','H')>g.strength('JD','H')>g.strength('AH','H')

def test_hearts_first_play():
    g=Game('hearts')
    assert g.legal_actions(g.turn)==[{'type':'play','card':'2C'}]

def test_cheat_does_not_reveal_claim():
    g=Game('cheat',random.Random(1));c=g.hands[0][0]
    g.act(0,{'type':'play','card':c})
    v=g.view(1)
    assert 'card' not in v['events'][-1]
    assert 'last_claim' not in v
    assert {'type':'challenge'} in v['actions']
    g.act(1,{'type':'challenge'})
    assert g.events[-1]['card']==c
