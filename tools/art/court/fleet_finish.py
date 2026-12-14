"""Outdoor close-camera materials. Noise follows the object as it turns."""
def field_coat(mat,slot):
    tree=mat.node_tree
    new,link=tree.nodes.new,tree.links.new
    bs=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    tex=new('ShaderNodeTexCoord')
    coord=tex.outputs['Object']
    geo=new('ShaderNodeNewGeometry')
    def wire(n,i,a):
        if isinstance(a,tuple):n.inputs[i].default_value=(*a,1)
        elif isinstance(a,(int,float)):n.inputs[i].default_value=a
        else:link(a,n.inputs[i])
    def mix(f,a,b,op='MIX'):
        n=new('ShaderNodeMixRGB')
        n.blend_type=op
        for i,v in enumerate((f,a,b)):wire(n,i,v)
        return n.outputs[0]
    def calc(op,a,b):
        n=new('ShaderNodeMath')
        n.operation=op
        wire(n,0,a);wire(n,1,b)
        return n.outputs[0]
    def noise(scale,detail=3,vec=coord):
        n=new('ShaderNodeTexNoise')
        wire(n,0,vec)
        wire(n,'Scale',scale)
        wire(n,'Detail',detail)
        wire(n,'Roughness',.675)
        return n.outputs[0]
    def ramp(a,left,right,lo,hi):
        n=new('ShaderNodeMapRange')
        for i,v in enumerate((a,left,right,lo,hi)):wire(n,i,v)
        return n.outputs[0]
    flakes=noise(152,2)
    pits=noise(39,5)
    chips=calc('ADD',flakes,calc('MULTIPLY',.49,pits))
    xyz=new('ShaderNodeSeparateXYZ')
    wire(xyz,0,geo.outputs['Position'])
    ground=calc('SUBTRACT',xyz.outputs[2],calc('MULTIPLY',noise(3.1,5),1.08))
    near=ramp(ground,-.49,1.17,.498,0)
    glass=slot==7
    cloth=slot in (3,4,11,12,13,14)
    source=bs.inputs[0]
    base=source.links[0].from_socket if source.is_linked else tuple(source.default_value[:3])
    if glass:
        base=mix(.34,base,(.039,.047,.061))
        base=mix(ramp(chips,.87,1.01,.02,.235),base,(.167,.136,.11))
        wire(bs,'Roughness',ramp(pits,.38,.65,.229,.321))
        wire(bs,'Metallic',.268)
        wire(bs,'Specular IOR Level',.174)
        wire(bs,'Coat Weight',.046)
        thin=new('ShaderNodeBsdfTransparent')
        wire(thin,0,(.74,.818,.86))
        mixglass=new('ShaderNodeMixShader')
        wire(mixglass,0,.405)
        wire(mixglass,1,bs.outputs[0])
        wire(mixglass,2,thin.outputs[0])
        wire(next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL'),0,mixglass.outputs[0])
    else:
        streak=new('ShaderNodeVectorMath')
        streak.operation='MULTIPLY'
        wire(streak,0,coord)
        streak.inputs[1].default_value=(1,1,.114)
        runs=noise(14,5,streak.outputs[0])
        grain=calc('ADD',pits,calc('MULTIPLY',runs,.54))
        dirt=ramp(grain,.585,.97,.44,1.455)
        base=mix(.745,base,dirt,'MULTIPLY')
        base=mix(ramp(chips,.837,.912,0,.733),base,(.033,.025,.019))
        if not cloth:
            base=mix(ramp(chips,.568,.502,0,.71),base,(.431,.363,.259))
        patina=mix(ramp(grain,.611,.925,0,1),(.048,.03,.019),(.288,.206,.139))
        spray=calc('MULTIPLY',near,ramp(chips,.648,.892,.164,1.36))
        base=mix(spray,base,patina)
        rough=bs.inputs['Roughness'].default_value
        wire(bs,'Roughness',ramp(grain,.54,.919,max(.27,rough-.219),min(.93,rough+.204)))
        bump=new('ShaderNodeBump')
        wire(bump,'Strength',.38 if cloth else .52)
        wire(bump,'Distance',.0031)
        wire(bump,'Height',chips)
        if bs.inputs['Normal'].is_linked:wire(bump,'Normal',bs.inputs['Normal'].links[0].from_socket)
        wire(bs,'Normal',bump.outputs[0])
    wire(bs,0,base)
    # Give the editable material graph a left-to-right reading order.
    depth={}
    def visit(node,k):
        if depth.get(node,-1)>=k:return
        depth[node]=k
        for sock in node.inputs:
            for l in sock.links:visit(l.from_node,k+1)
    visit(next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL'),0)
    levels={}
    for node,k in depth.items():
        node.location=(-k*307,levels.get(k,0))
        levels[k]=node.location.y-(970 if node==bs else 497)
