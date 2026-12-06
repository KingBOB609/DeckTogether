"""Focused v1.6.6 checks: unique robot names and private, bounded log narration."""
from types import SimpleNamespace
from backend.robot_names import robot_name, ROBOT_NAMES
from backend.expansion import api, create, REGISTRY
from backend import main
from fastapi import HTTPException
import pytest

def test_robot_names_do_not_repeat_and_avoid_human_name():
    players=[SimpleNamespace(name='c-3po')]
    for _ in range(10):
        name=robot_name(players)
        assert name in ROBOT_NAMES
        assert name.casefold() not in {p.name.casefold() for p in players}
        players.append(SimpleNamespace(name=name))

def test_expansion_log_ids_survive_rolling_window_and_hide_selected_cards():
    g=create('hearts',4,15)
    g.act(g.turn,g.legal(g.turn)[0])
    assert g.event_total>=1
    assert 'pass cards' in g.events[-1].lower()
    assert not any(c in g.events[-1] for c in g.hands[0])
    for i in range(125):g.note('Event '+str(i))
    assert len(g.events)==120
    assert api.log_text(g,g.event_total-1,g.event_total)=='Event 123\nEvent 124'
    with pytest.raises(HTTPException):api.log_text(g,1,g.event_total)
    with pytest.raises(HTTPException):api.log_text(g,g.event_total,g.event_total+1)

def test_scat_not_playable():
    assert 'scat' not in REGISTRY and 'scat' not in api.RULES
    assert 'thirty-one' in REGISTRY and 'thirty-one' in api.RULES
