"""Keep each enamel parent tied to just one revision of the packed wear texture."""
from tractor_project import NAME,BUILD,digest


def mask_key():
    return digest(BUILD/(NAME+".png"))[:10]


def material_name(slot,chart):
    return "M_"+NAME+"_"+slot+("_"+chart if slot=="Enamel" else "")
