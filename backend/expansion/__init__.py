"""Game registry for the supplied v1.6.0 rules; independent from legacy rated games."""
from .tricks import Spades, Hearts, Euchre, HogPig, Rat, GermanWhist
from .shedding import CrazyEights, President, Cheat, KingsCorner
from .family import GoFish, OldMaid, ScrewNeighbor, War, Speed, Golf
from .memory import Copa
from .casino import ThirtyOne, Blackjack, Holdem, RideBus
from .phase10 import Phase10
from .solitaire import Solitaire
from .second_family import MemoryMatch, Trash, NinetyNine, AcesUp, Spoons, Palace
from .second_rummy import Gin, Rum, FiveHundred
from .second_tricks import Whist, OhHell, Pitch
from .reactions import Beggar, Slapjack, EgyptianRatScrew, Durak
from .combinations import BigTwo, Scopa
from .omaha import Omaha
from .cribbage_nerts import Cribbage, Nerts
from .contract import Piquet, Bridge
from .pinochle import Pinochle
from .canasta import Canasta
from .tichu import Tichu
from .scat import Scat
REGISTRY={
 'spades':(Spades,(2,3,4,5,6)), 'hearts':(Hearts,(3,4,5)), 'euchre':(Euchre,(2,4)),
 'hog-it-pig-it':(HogPig,(4,)), 'copa':(Copa,tuple(range(2,9))), 'rat':(Rat,tuple(range(2,8))),
 'screw-your-neighbor':(ScrewNeighbor,tuple(range(2,9))), 'german-whist':(GermanWhist,(2,)),
 'ride-the-bus':(RideBus,(1,)), 'texas-holdem':(Holdem,tuple(range(2,7))), 'crazy-eights':(CrazyEights,tuple(range(2,7))),
 'golf':(Golf,(2,3,4)), 'president':(President,tuple(range(2,9))), 'blackjack':(Blackjack,(2,3,4)),
 'cheat':(Cheat,tuple(range(2,11))), 'go-fish':(GoFish,tuple(range(2,7))), 'war':(War,(2,)), 'speed':(Speed,(2,)),
 'kings-corner':(KingsCorner,(2,3,4)), 'thirty-one':(ThirtyOne,tuple(range(2,9))), 'phase-10':(Phase10,tuple(range(2,7))),
 'old-maid':(OldMaid,tuple(range(2,9))), 'solitaire':(Solitaire,(1,)),
 'spoons':(Spoons,tuple(range(2,9))), 'nertz':(Nerts,tuple(range(2,5))), 'gin-rummy':(Gin,(2,)),
 'canasta':(Canasta,(4,)), 'pitch':(Pitch,(2,3,4)), 'durak':(Durak,tuple(range(2,7))),
 'egyptian-rat-slap':(EgyptianRatScrew,tuple(range(2,7))), 'memory':(MemoryMatch,tuple(range(2,7))),
 'slap-jack':(Slapjack,tuple(range(2,7))), 'beggar-my-neighbor':(Beggar,(2,3,4)), 'bridge':(Bridge,(4,)),
 'omaha':(Omaha,tuple(range(2,7))), 'rummy':(Rum,tuple(range(2,7))), 'pinochle':(Pinochle,(2,)),
 '500':(FiveHundred,tuple(range(2,7))), 'cribbage':(Cribbage,(2,)), 'oh-hell':(OhHell,tuple(range(3,8))),
 'piquet':(Piquet,(2,)), 'whist':(Whist,(4,)), 'tichu':(Tichu,(4,)), 'big-two':(BigTwo,(4,)),
 'ninety-nine':(NinetyNine,(3,4)), 'aces-up':(AcesUp,(1,)), 'scopa':(Scopa,(2,3,4,6)),
 'palace':(Palace,(2,3,4,5)), 'trash':(Trash,tuple(range(2,7))), 'scat':(Scat,tuple(range(2,10))),
}
def create(kind,n,seed=None):
    if kind not in REGISTRY or n not in REGISTRY[kind][1]:raise ValueError('Unsupported game or player count')
    return REGISTRY[kind][0](n,seed)
