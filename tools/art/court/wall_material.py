"""Material graphs for the two Brodek exterior treatments in the private project."""
import unreal as ue
import import_court as c

# Pigments are in linear colour. Keep the lighting and exposure fixed across treatments.
PIGMENT={"Loft":(.528,.366,.222),"Granary":(.428,.446,.408)}
STONE={"Loft":(.99,1.01,1.058),"Granary":(1.21,1.075,.907)}


def plaster(ctx,key,slot,textures):
    name=f"{key}_{slot}"
    is_base=slot=="CastMineral"
    c.block.SURFACES[name]=(None,1,(STONE if is_base else PIGMENT)[key],.82,0)
    def build(_,maps,g,colour,rough):
        def vec(tag,values):
            return g.vec(tag,(*values,1))
        def scan(mat,channel,uv,component="RGB"):
            sampler={"Color":c.ST.SAMPLERTYPE_COLOR,"NormalDX":c.ST.SAMPLERTYPE_NORMAL,
                     "Roughness":c.ST.SAMPLERTYPE_MASKS}[channel]
            tex=ctx.checked(f"/Game/Bench/Court/Proof/T_{mat}_{channel}")
            return g.tex(mat+channel,sampler,tex,uv),component

        uv=g.n(ue.MaterialExpressionTextureCoordinate,coordinate_index=1),""
        chart=g.append2(g.mask(uv,"r"),g.mul(g.mask(uv,"g"),2))
        # Geometry already carries tangents from the metric UV. Use those for fine relief.
        detail=g.n(ue.MaterialExpressionTextureCoordinate),""
        rain,coat=[g.tex(tag,c.ST.SAMPLERTYPE_MASKS,textures[tag],chart) for tag in ("Rain","Coat")]
        # Use the continuous chart for the larger plaster grain. These directions
        # span 12 m horizontally and 9 m vertically on the principal elevation.
        paint=g.append2(g.mul(g.mask(uv,"r"),26.44),g.mul(g.mask(uv,"g"),13.08))
        raw=scan("Plaster007","Color",paint)
        grain=g.sat(g.add(g.mul(g.mask(raw,"r"),2.8),-.94))
        broken=g.sat(g.mul(g.add((coat,"G"),g.mul(g.add(.52,g.mul(grain,-1)),.36)),1.1))
        bare=g.sat(g.mul(g.add((coat,"B"),g.mul(g.add(.15,g.mul(grain,-1)),.26)),1.29))
        faded=g.sat(g.mul((coat,"R"),.6))
        if is_base:
            # Cast stone sills and the mud skirt use a common mineral aggregate.
            gray=scan("Concrete042A","Color",detail)
            normal=scan("Concrete042A","NormalDX",detail)
            shade=g.mul(colour,gray)
            # The plinth reaches 35 cm. The higher concrete is pale limestone.
            pos=g.n(ue.MaterialExpressionWorldPosition),""
            high=g.sat(g.mul(g.add(g.mask(pos,"b"),-50),.1))
            limestone=g.mul(scan("Plaster002","Color",detail),vec("Sills",(.69,.654,.531)))
            body=g.lerp(shade,limestone,high)
            body=g.lerp(body,g.mul(raw,.41),g.mul(faded,.48))
        else:
            colour=g.lerp(colour,vec("Lime trim",(.72,.683,.603)),(rain,"B"))
            fresh=g.mul(colour,scan("Plaster002","Color",detail))
            old=g.mul(colour,raw)
            body=g.lerp(fresh,old,g.sat(g.add(.31 if key=="Loft" else .62,g.mul(faded,.82))))
            body=g.lerp(body,g.mul(raw,.81),g.mul(faded,.43))
            # Expose a crumbly grey scratch coat before any brick comes through.
            cement=g.mul(scan("Concrete042A","Color",paint),vec("Scratch coat",(1.47,1.43,1.29)))
            body=g.lerp(body,cement,broken)
            # 16 courses per scan, approximately 78 mm per course on the long walls.
            courses=g.append2(g.mul(g.mask(uv,"r"),30.34),g.mul(g.mask(uv,"g"),30.05))
            brick=g.mul(scan("Bricks105","Color",courses),vec("Brick",(.697,.473,.394)))
            body=g.lerp(body,brick,bare)
            normal=g.lerp(scan("Plaster002","NormalDX",detail),scan("Bricks105","NormalDX",courses),bare)
        if not c.MEL.connect_material_property(*normal,c.MP.MP_NORMAL):
            raise RuntimeError("Normal "+slot)
        strength=1.27 if key=="Loft" else .78
        dirt=g.sat(g.mul((rain,"R"),g.add(strength,g.mul(.71,g.add(1,g.mul(grain,-1))))))
        growth=g.sat(g.mul((rain,"G"),g.add(.71,g.mul(grain,.54))))
        body=g.lerp(body,vec("Silt",(.056,.041,.029)),g.mul(dirt,.84))
        body=g.lerp(body,vec("Growth",(.046,.054,.029)),g.mul(growth,.79))
        rough=g.add(.49,g.mul(scan("Plaster002","Roughness",detail,"R"),.48))
        return body,g.lerp(rough,g.const(.62),g.sat(g.add(growth,g.mul(dirt,.31))))
    base=c.material(name,{},build)
    return ctx.new_instance("MI_"+name,base,textures)


def joinery(ctx,key,texture):
    # Keep the authored colour of each slat while protecting the wood from the wall's dirt map.
    name=key+"_Joinery"
    c.block.SURFACES[name]=(None,1,(1,1,1),.74,0)
    def build(_,maps,g,colour,rough):
        uv=g.n(ue.MaterialExpressionTextureCoordinate),""
        ageing=g.n(ue.MaterialExpressionTextureCoordinate,coordinate_index=1),""
        chart=g.append2(g.mask(ageing,"r"),g.mul(g.mask(ageing,"g"),2))
        rain=g.tex("Rain",c.ST.SAMPLERTYPE_MASKS,texture,chart),"R"
        vertex=g.n(ue.MaterialExpressionVertexColor),""
        raw=ctx.checked("/Game/Bench/Court/Proof/T_Wood098_Color")
        wood=g.tex("Wood",c.ST.SAMPLERTYPE_COLOR,raw,uv),"RGB"
        normal=ctx.checked("/Game/Bench/Court/Proof/T_Wood098_NormalDX")
        if not c.MEL.connect_material_property(g.tex("Relief",c.ST.SAMPLERTYPE_NORMAL,normal,uv),"RGB",c.MP.MP_NORMAL):
            raise RuntimeError("Joinery normal")
        if key=="Loft":
            # The lime-painted casements share this slot. Isolate the green leaves
            # using their authored pigment, so the windows keep a warm grey finish.
            green=g.sat(g.mul(g.add(g.mask(vertex,"g"),g.mul(g.mask(vertex,"r"),-1)),8))
            oil=g.lerp(g.vec("Chalk",(.68,.63,.53,1)),g.vec("Bottle",(.224,.215,.299,1)),green)
        else:
            ochre=g.sat(g.mul(g.add(g.mask(vertex,"r"),g.mul(g.mask(vertex,"b"),-1)),4.5))
            oil=g.lerp(g.vec("Putty",(.54,.535,.486,1)),g.vec("Umber",(.21,.26,.326,1)),ochre)
        binder=g.add(.27,g.mul(g.mask(wood,"r"),1.28))
        paint=g.mul(g.mul(vertex,oil),binder)
        edge=g.sat(g.add(g.mul(g.mask(wood,"r"),1.45),-.51))
        age=g.add(g.mul(.46,rain),g.mul(edge,.51 if key=="Granary" else .22))
        # Moisture and raised wood fibres expose timber at the wettest spots.
        local=g.sat(g.add(g.mul(rain,1.3),g.mul(edge,1.05)))
        grain=g.sat(g.add(g.mul(g.mask(wood,"r"),8),-2.68))
        age=g.sat(g.add(g.mul(age,.46),g.mul(g.mul(local,grain),.84)))
        return g.lerp(paint,g.mul(wood,.45),age),rough
    return ctx.new_instance("MI_"+name,c.material(name,{},build),{"Rain":texture})


def old_clay(ctx):
    """Frosted old pans. The continuous scan spans courses and individual replacements."""
    name="Loft_Pans"
    c.block.SURFACES[name]=(None,1,(.674,.721,.778),.78,0)
    def build(_,maps,g,colour,rough):
        vertex=g.n(ue.MaterialExpressionVertexColor),""
        uv=g.n(ue.MaterialExpressionTextureCoordinate),""
        def sample(channel,sampler):
            raw=ctx.checked("/Game/Bench/Court/Proof/T_Concrete042A_"+channel)
            return g.tex(channel,sampler,raw,uv)
        relief=sample("NormalDX",c.ST.SAMPLERTYPE_NORMAL)
        if not c.MEL.connect_material_property(relief,"RGB",c.MP.MP_NORMAL):
            raise RuntimeError("Tile normal")
        surface=sample("Color",c.ST.SAMPLERTYPE_COLOR)
        grain=g.sat(g.mul(g.add((surface,"R"),-.085),13))
        # World-space coordinates in centimetres. Joint stains travel down the slope.
        pos=g.n(ue.MaterialExpressionWorldPosition),""
        macro=g.append2(g.mul(g.mask(pos,"r"),.0031),g.mul(g.mask(pos,"b"),.0011))
        tex=ctx.checked("/Game/Bench/Court/Proof/T_Plaster007_Color")
        tide=g.tex("Wash",c.ST.SAMPLERTYPE_COLOR,tex,macro),"R"
        stain=g.sat(g.add(g.mul(tide,-5.7),2.89))
        fresh=g.sat(g.add(g.mul(g.mask(vertex,"r"),14),-2.86))
        dirt=g.mul(g.mul(stain,g.add(.92,g.mul(grain,-.47))),g.add(1,g.mul(fresh,-.76)))
        red=g.mul(g.mul(vertex,colour),g.add(.56,g.mul(.76,grain)))
        body=g.lerp(red,g.vec("Lichen",(.047,.035,.019,1)),g.mul(dirt,.84))
        return body,g.add(.61,g.mul(.31,dirt))
    return c.material(name,{},build)
