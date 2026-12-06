import random
from types import SimpleNamespace
from backend.games import Game
from backend.standard_scoring import spades_score
from backend.expansion import create
from backend.expansion.scat import scat_value
from backend import archive,coach_history
import pytest

def test_spades_nil_and_bags():
    assert spades_score([0,4],[0,4],0)==(140,0)
    assert spades_score([0,4],[2,3],0)==(-138,2)
    assert spades_score([3,4],[4,5],9)==(-28,1)
    assert {'type':'bid','value':0} in Game('spades',standard=True).legal_actions(0)

def test_euchre_order_and_lonely_sweep():
    g=Game('euchre',random.Random(3),standard=True,match_format='quick')
    up=g.upcard;seat=g.turn
    g.act(seat,{'type':'call','suit':up[1],'alone':True})
    assert g.phase=='discard' and g.turn==g.dealer and up in g.hands[g.dealer]
    g.act(g.turn,g.legal_actions(g.turn)[0])
    assert g.phase=='play' and (seat+2)%4 not in g.live
    while not g.finished:g.act(g.turn,g.legal_actions(g.turn)[0])
    assert len(g.hand_summaries)==1 and sum(g.tricks)==5

def test_euchre_second_round_redeal():
    g=Game('euchre',random.Random(4),standard=True)
    up=g.upcard
    for _ in range(4):g.act(g.turn,{'type':'pass'})
    assert g.phase=='call' and all(a.get('suit')!=up[1] for a in g.legal_actions(g.turn))
    for _ in range(4):g.act(g.turn,{'type':'pass'})
    assert g.phase=='order' and not g.hand_summaries

def test_hearts_pass_private():
    g=Game('hearts',random.Random(5),standard=True)
    cards=sorted(c for h in g.hands for c in h);chosen={}
    for _ in range(4):
        i=g.turn;a=g.legal_actions(i)[0];chosen[i]=a['cards'];g.act(i,a)
    assert g.phase=='play' and '2C' in g.hands[g.turn]
    for i,cs in chosen.items():assert all(c in g.hands[(i+1)%4] for c in cs)
    assert sorted(c for h in g.hands for c in h)==cards
    assert all('cards' not in e for e in g.events if e['kind']=='pass_cards')

@pytest.mark.parametrize('kind',['spades','hearts','euchre'])
def test_standard_bot_quick_matches(kind):
    for seed in range(10):
        g=Game(kind,random.Random(seed),match_format='quick',standard=True)
        for _ in range(200):
            if g.finished:break
            g.act(g.turn,g.bot_action(g.turn,'medium'))
        assert g.finished

def test_scat_draw_discard_and_complete():
    assert scat_value(['AS','KS','QS'])==31
    assert scat_value(['AC','6S','4S'])==11
    for n in (2,9):
        g=create('scat',n,31)
        for _ in range(3000):
            if g.finished:break
            g.act(g.turn,g.bot(g.turn))
        assert g.finished and len(g.winners)==1

def test_public_frame_no_hidden_hand():
    g=Game('hearts',standard=True)
    f=archive.frame(g,'hearts')
    assert not {'hand','hands','actions','passed','events'} & f.keys()
    assert f['counts']==[13]*4
    assert not archive.watchable(SimpleNamespace(public=True,game=g,ranked=True))

def test_archive_owner_storage(tmp_path,monkeypatch):
    monkeypatch.delenv('DATABASE_URL',raising=False)
    monkeypatch.setattr(coach_history,'ROOT',tmp_path)
    roster=[SimpleNamespace(account_id='a',bot=False),SimpleNamespace(account_id=None,bot=True)]
    with coach_history.database() as (db,p):
        archive.write(db,p,'match','scat',roster,{'frames':[{'phase':'draw'}]})
        archive.write(db,p,'match','scat',roster,{'frames':[]})
        assert db.execute('SELECT COUNT(*) FROM jack_replays').fetchone()[0]==1
        assert db.execute('SELECT account_id FROM jack_replay_owners').fetchall()==[('a',)]
