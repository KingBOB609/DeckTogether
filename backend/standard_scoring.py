"""Standard Spades nil and bag scoring shared by both engines."""
def spades_score(bids,tricks,bags):
    bid=sum(bids)
    won=sum(t for b,t in zip(bids,tricks) if b)
    failed_nil=sum(t for b,t in zip(bids,tricks) if not b)
    nil=sum(100 if t==0 else -100 for b,t in zip(bids,tricks) if not b)
    extra=max(0,won-bid)
    new_bags=bags+extra+failed_nil
    score=(10*bid+extra if won>=bid else -10*bid)+nil+failed_nil-100*(new_bags//10)
    return score,new_bags%10
