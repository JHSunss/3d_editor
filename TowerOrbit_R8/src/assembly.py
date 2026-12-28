"""Semantic scope for a physical equipment item. Use real end caps regardless of BIM grouping.
The observed geometry, its placement and all global seven-region labels remain unchanged."""
import numpy as np
def item_faces(m,i):
    pieces=[i]
    if m["ref"] and m["id"]=="5406" and m["ids"][i].startswith(("ANT-","AUX-")):
        cap="CAP-"+m["ids"][i].split("-",1)[1]
        j=m["ids"].index(cap)
        assert m["zones"][j]==m["zones"][i]==3
        pieces.append(j)
    return np.concatenate([np.arange(m["fo"][k],m["fo"][k+1],dtype="i4") for k in pieces])
def item_bounds(m,indices,center,axes):
    # No bbox clipping to a single solid. Use all physical shell elements in the declared assembly.
    # Fittings, cable loops and antenna mounting hardware remain occluders only for the size diagnostic.
    uv=(m["V"][m["F"][indices]].reshape(-1,3)-center)@axes.T
    return uv.min(0),uv.max(0)
