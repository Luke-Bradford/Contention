"""Opaque window treatment for the Brodek test only. UV2 is constant across an opening."""
import unreal as ue
import import_court as court


def glass(destination):
    grime=ue.load_asset("/Game/Bench/Court/Proof/T_PaintedPlaster017_Roughness")
    if not grime:
        raise FileNotFoundError("Import the street proof surfaces before Brodek.")
    def finish(name,maps,g,colour,rough):
        uv=g.n(ue.MaterialExpressionTextureCoordinate),""
        ids=g.n(ue.MaterialExpressionTextureCoordinate,coordinate_index=2),""
        u,v=g.mask(uv,"r"),g.mask(uv,"g")
        # These draws depend only on the baked household and window seed.
        seed=g.add(g.mask(ids,"g"),g.scalar("Household",0.0))
        def draw(n):
            return g._unary(ue.MaterialExpressionFrac,g.mul(seed,n))
        def step(x,start,sharp):
            return g.sat(g.mul(g.add(x,-start),sharp))
        def cloth(x):
            return g._unary(ue.MaterialExpressionCosine,x)
        # Unequal drapes with a small gather. Some rooms have a rolled blind.
        left=g.add(g.mul(draw(13),.36),.044)
        right=g.add(g.mul(draw(23),.51),.054)
        bend=g.mul(g.mul(v,g.add(1,g.mul(v,-1))),.132)
        gap=g.add(g.add(u,bend),g.mul(left,-1))
        side=g.add(g.add(u,right),g.mul(bend,-1))
        curtains=g.sat(g.add(g.add(1,g.mul(step(gap,0,93),-1)),step(side,1,93)))
        folds=g.add(.69,g.add(g.mul(cloth(g.add(g.mul(u,14),bend)),.17),
                              g.mul(cloth(g.add(g.mul(u,8),draw(7))),.12)))
        cover=g.mul(g.mul(curtains,folds),step(draw(17),.25,9))
        drop=g.add(g.mul(draw(9),.58),.122)
        blind=g.mul(step(g.add(drop,g.mul(v,-1)),0,109),step(draw(5),.76,60))
        cloth_colour=g.lerp(g.vec("Linen",(.115,.099,.078,1)),g.vec("Sage",(.054,.061,.056,1)),draw(31))
        room=g.mul(colour,g.add(.32,g.mul(draw(11),.68)))
        room=g.lerp(room,cloth_colour,cover)
        room=g.lerp(room,g.vec("Blind",(.091,.083,.064,1)),blind)
        # Faint sky at grazing angles and a dusty film at the foot of each opening.
        fresnel=g.n(ue.MaterialExpressionFresnel,exponent=3.6,base_reflect_fraction=.019),""
        sky=g.vec("Sky",(.133,.162,.189,1))
        room=g.lerp(room,sky,g.add(fresnel,g.mul(.053,g.add(1,g.mul(v,-1)))))
        layer=g.tex("Residue",court.ST.SAMPLERTYPE_MASKS,grime,uv),"R"
        dirt=g.mul(step(v,.73,4),layer)
        return g.lerp(room,cloth_colour,g.mul(dirt,.18)),g.add(rough,g.add(g.mul(layer,.064),g.mul(dirt,.18)))

    root=court.ROOT
    try:
        court.ROOT=destination
        court.block.SURFACES["WindowGlass"]=(None,1,(.029,.038,.047),.192,0)
        return court.material("WindowGlass",{},finish)
    finally:
        court.ROOT=root
        del court.block.SURFACES["WindowGlass"]


def instance(destination,base,key,offset):
    name="MI_Court_"+key
    path=destination+"/"+name
    if court.LIB.does_asset_exist(path):
        mi=ue.load_asset(path)
    else:
        mi=court.TOOLS.create_asset(name,destination,ue.MaterialInstanceConstant,
                                    ue.MaterialInstanceConstantFactoryNew())
    court.MEL.set_material_instance_parent(mi,base)
    # The UE 5.8 setter returns false even after assigning a value. Read it back.
    court.MEL.set_material_instance_scalar_parameter_value(mi,"Household",offset)
    court.MEL.update_material_instance(mi)
    actual=court.MEL.get_material_instance_scalar_parameter_value(mi,"Household")
    if abs(actual-offset)>1e-6:
        raise ValueError(f"{key} household variation {actual} vs {offset}")
    ue.log(f"Brodek household {key} {actual}")
    if not court.LIB.save_loaded_asset(mi,False):
        raise ValueError("Could not save "+name)
    return mi
