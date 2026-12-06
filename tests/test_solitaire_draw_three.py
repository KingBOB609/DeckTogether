from backend.expansion import create

def test_solitaire_draw_three_and_only_top_waste_playable():
    g=create('solitaire',1,19)
    before=g.stock[-3:][::-1]
    g.act(0,next(a for a in g.legal(0) if a['type']=='draw'))
    assert len(g.stock)==21
    assert g.view(0)['extra']['Waste']==before
    assert g.view(0)['extra']['Waste size']==3
    assert all(a['slot']==2 for a in g.legal(0) if a.get('source')==-1)
    # Final short draw and recycle conserve the full deck.
    while g.stock:g.act(0,next(a for a in g.legal(0) if a['type']=='draw'))
    assert len(g.waste)==24
    g.act(0,next(a for a in g.legal(0) if a['type']=='recycle'))
    assert len(g.stock)==24 and not g.waste
