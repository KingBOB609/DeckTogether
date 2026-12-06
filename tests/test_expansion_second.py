"""Second-half game checks and German Whist prize visibility."""
import json
from pathlib import Path
import pytest
from backend.expansion import create,REGISTRY
from backend.expansion.core import action
from backend.expansion.combinations import big_value,captures
from backend.expansion.cribbage_nerts import crib_score
from backend.expansion.omaha import omaha_value
from backend.expansion.casino import poker5
from backend.expansion.second_rummy import gin_best,valid
from backend.expansion.tichu import combo

SECOND=json.loads((Path(__file__).resolve().parents[1]/'backend/expansion/second_rules.json').read_text(encoding='utf-8'))

def test_metadata_registry():
    assert len(SECOND)==26
    for kind,r in SECOND.items():
        assert tuple(r['counts'])==REGISTRY[kind][1]
        assert r['rules'] and r['implementation']
        for n in r['counts']:
            g=create(kind,n,42)
            for i in range(n):
                view=g.view(i)
                assert len(view['counts'])==n
                assert len(view['points'])==n
                assert view['actions']==g.legal(i)
                with pytest.raises(ValueError):g.act(i,{'type':'forged','score':9999})

def test_german_whist_visible_and_hidden_awards():
    g=create('german-whist',2,74)
    prize,hidden=g.stock[-1],g.stock[-2]
    for i in (0,1):
        v=g.view(i)
        assert v['extra']['Visible stock']==prize
        assert hidden not in json.dumps(v)
    for _ in range(2):
        i=g.turn;g.act(i,g.legal(i)[0])
    winner=g.turn
    assert prize in g.hands[winner]
    assert hidden in g.hands[1-winner]
    assert hidden not in json.dumps(g.view(winner))
    assert prize not in json.dumps(g.view(1-winner))
    assert g.view(0)['extra']['Visible stock']==g.stock[-1]

def test_memory_hidden_and_extra_turn():
    g=create('memory',2,42)
    assert g.view(0)['extra']['Memory grid']==['?']*52
    i=g.turn;pair=[j for j,c in enumerate(g.layout) if c==g.layout[0]]
    for j in pair:g.act(i,next(a for a in g.legal(i) if a['slot']==j))
    assert g.turn==i and g.points[i]==1

def test_cribbage_perfect_29():
    assert crib_score(['5S','5H','5D','JC'],'5C')==29

def test_omaha_exact_two():
    h=['AS','KD','2D','3H'];board=['TS','JS','QS','KS','9S']
    assert omaha_value(h,board)<poker5(['TS','JS','QS','KS','AS'])

def test_big_two_document_order():
    straight=['3D','4C','5H','6S','7D']
    quad=['3D','3C','3H','3S','4D']
    flush=['3H','5H','7H','9H','JH']
    house=['3D','3C','3H','4S','4D']
    straightflush=['3S','4S','5S','6S','7S']
    assert big_value(straight)<big_value(quad)<big_value(flush)<big_value(house)<big_value(straightflush)

def test_scopa_single_priority():
    assert captures(['AS','4D','5H'],5)==[(2,)]
    assert (0,1) in captures(['AS','4D'],5)

def test_gin_and_ace_sequences():
    assert gin_best(['AS','2S','3S','4S','5S','KC','KH','KD','6H','7H'])[0]==13
    assert not valid(['KS','AS','2S'],True)

def test_tichu_combo():
    assert ('bomb',4,7) in combo(('7C','7D','7H','7S'))
    assert all(c[0]!='bomb' for c in combo(('7C','7D','7H','P')))
    assert ('straight',5,5) in combo(('2C','3D','4H','5S','M'))

def test_durak_hidden_and_trump():
    g=create('durak',2,5)
    assert g.beats('6'+g.trump,'A'+next(s for s in 'SHDC' if s!=g.trump))
    assert not g.beats('6'+g.trump,'A'+g.trump)

def test_trash_layout_masks():
    g=create('trash',2,7)
    assert g.view(0)['extra']['Layouts']==[['?']*10,['?']*10]
    assert g.view(0)['hand']==[]
