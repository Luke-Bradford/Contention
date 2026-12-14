"""Small visible differences on an otherwise shared structure."""
from variation import seed


def settings(lot):
    address=lot.house.address
    def unit(key):return seed(address,key)/2**32
    offset=[round(unit("plaster/"+axis),6) for axis in "uv"]
    if lot.house.canopy!="Tin":return dict(offset=offset,box=None)
    colour=(None,"Blue","Red","Green")[seed(address,"letter/colour")%4]
    box=None
    if colour:
        # Local Y increases away from the door. Keep below the canopy brackets.
        box=dict(colour=colour,y=round(.025+.46*unit("letter/side"),4),
                 z=round(.29*unit("letter/height")-.13,4))
    return dict(offset=offset,box=box)
