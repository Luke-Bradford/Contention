"""Reproducible art settings for a placed building. No game or simulation random streams."""
from dataclasses import dataclass
from hashlib import blake2s
from random import Random


def seed(address,channel):
    """A fixed map ID and placement ID survive reordering, damage and camera changes."""
    return int.from_bytes(blake2s((address+"\0"+channel).encode("utf8"),digest_size=4).digest(),"little")


@dataclass(frozen=True)
class Address:
    key: str
    palette: str
    tint: tuple
    roof: str
    balcony: int
    enclosed: tuple
    patch: tuple
    condenser: tuple
    aerial: bool
    cycle: bool
    paint: str
    wear: float
    mirror: bool

    def windows(self,row,col):
        return Random(seed(self.key,f"opening/{row}/{col}"))


PALETTE={
    "Oat":(.96,.765,.527),
    "Verdigris":(.431,.598,.534),
    "Clay":(.756,.399,.274),
    "Lime":(.884,.885,.809),
    "Ash":(.527,.537,.522),
    "Fawn":(.738,.591,.487),
}


def address(key):
    def roll(group):
        return Random(seed(key,group))
    colour=roll("paint")
    palette=colour.choice(list(PALETTE))
    factor=colour.uniform(.84,1.13)
    tint=tuple(round(channel*factor*colour.uniform(.948,1.052),4) for channel in PALETTE[palette])
    rooms=roll("rooms")
    balconies=rooms.choice((1,4,-1))
    sites=[(row,col) for row in range(4) for col in range(6) if col not in (3,balconies)]
    return Address(key,palette,tint,roll("roof").choice(("Seam","Tile","Flat")),
                   balconies,tuple(i for i in (1,2,3) if rooms.random()<.47),
                   tuple(roll("patch").sample(sites,rooms.randint(1,3))),
                   tuple(roll("ac").sample(sites,rooms.randrange(4))),
                   roll("aerial").random()<.54,roll("cycle").random()<.36,
                   colour.choice(("Petrol","Oxide","OldWood","Iron","Faded")),
                   round(roll("wear").uniform(.8,1.25),3),bool(seed(key,"handedness")%2))


def street(keys):
    """Choose a stable alternative for near-identical neighbours in a row of plots."""
    previous=None
    for key in keys:
        for j in range(32):
            model=address(key if j==0 else key+f"/{j}")
            if previous is None or (model.palette!=previous.palette and
                model.roof!=previous.roof and model.balcony!=previous.balcony):
                break
        yield model
        previous=model
