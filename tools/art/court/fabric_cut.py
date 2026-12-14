"""Cohort of three. Keep dye lots and garment wear stable when the lineup changes."""
from variation import seed

# The viewer sees the same walk, garment, pack and rig in every comparison.
STAGE=(("adc/0",519.66,502.16,-95,.08),("adc/1",520.05,501.10,-77,.41),("adc/2",519.61,500.02,-97,.79))

def cut(person):
    # Rest-space print phase, colour of the pack and sun exposure are independent.
    def pick(k):
        return seed(person,"bolt/"+k)/(2**32)
    return (round(8+64*pick("offset"),4),round(pick("canvas"),4),round(pick("bleach"),4))
