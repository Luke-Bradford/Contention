"""Far court. Independent lots share a modest panel construction kit."""
import random
from variation import seed


# Wall finish, number of bays, depth, storeys, balcony stacks and service stair.
LOTS={
    "clinic":("Board",8,11.43,6,(1,6),3),
    "return":("Steps",11,12.36,5,(0,1,5,9),7),
    "square":("Precast",13,10.8,6,(2,3,8,9),5),
}


def backdrop(m,key,blockout=False):
    paint,bays,d,floors,stacks,stair=LOTS[key]
    pitch=3.1
    a,b=bays*pitch/2,d/2
    z=.48+floors*2.93
    m.group="Court"
    box=m.box
    box("Precast" if blockout else paint,-a,-b,-.24,a,b,z)
    if blockout:
        return
    box("Steps",-a-.04,-b-.04,-.25,a+.04,b+.04,.681)
    box("Coping",-a-.15,-b-.15,z,a+.15,b+.15,z+.211)
    box("Rain",-a+.19,-b+.19,z+.21,a-.19,b-.19,z+.271)
    for side in (0,2):
        m.frame(side,b)
        m.group=f"Elevation{side}"
        for j in range(bays):
            x=-a+pitch*(j+.5)
            deck=j in stacks and side==0
            box("Steps",x-1.55,-.028,.51,x-1.495,.011,z)
            if j==stair:
                box("Slate",x-1.31,-.456,.0,x+1.31,.01,z+1.15)
                box("Plank",x-.99,-.49,.25,x+.99,-.446,2.79)
                box("Coping",x-1.38,-1.63,2.74,x+1.38,-.14,2.89)
            for i in range(floors):
                rng=random.Random(seed("court/"+key,f"{side}/{i}/{j}"))
                level=.68+i*2.93
                h=level+(.32 if deck or j==stair else .77)
                depth=-.512 if j==stair else -.054
                w=.563 if j==stair else (.848 if j%3 else .721)
                if j!=stair or i:
                    box(rng.choice(("Sash","Ash","Coping")),x-w-.115,depth,h-.104,x+w+.115,.011,h+1.61)
                    box(rng.choice(("Clear","Cloud","Glass")),x-w,depth-.021,h,x+w,depth+.011,h+1.501)
                    box("Sash",x-.034,depth-.043,h,x+.034,depth,h+1.514)
                    if rng.random()<.48:
                        box("Screen",x-w,depth-.034,h+rng.uniform(.2,1.1),x-.012,depth,h+1.49)
                if deck and i:
                    box("Coping",x-1.36,-1.267,level-.14,x+1.36,.018,level)
                    box(rng.choice(("Board","Slate","Steps")),x-1.34,-1.193,level,x+1.34,-1.095,level+.997)
                    if rng.random()<.61:
                        box(rng.choice(("Glass","Cloud")),x-1.28,-1.142,level+.997,x+1.28,-1.083,level+2.79)
                        for offset in (-1.31,-.46,.46,1.31):
                            box("Ash",x+offset-.035,-1.156,level+.971,x+offset+.035,-1.067,level+2.79)
                        box("Steps",x-1.36,-1.237,level+2.72,x+1.36,.0,level+2.812)
        for i in range(1,floors):
            h=.68+i*2.93
            box("Steps",-a,-.032,h-.043,a,.012,h+.022)
    m.frame(0)
    m.group="Television"
    for k in range(1,bays,4):
        rng=random.Random(seed(key,"vent/"+str(k)))
        x=-a+k*pitch
        y=rng.uniform(-3,3)
        h=z+rng.uniform(.86,1.55)
        box("Slate",x-.822,y-.49,z,x+.822,y+.49,h)
        box("Pipe",x-.943,y-.57,h,x+.943,y+.57,h+.101)
        if k%3!=2:
            m.rod("Pipe",(x,y,z),(x,y,h+2.3),.043,5)
            m.rod("Pipe",(x-.817,y,h+2.09),(x+.817,y,h+2.09),.028,5)
