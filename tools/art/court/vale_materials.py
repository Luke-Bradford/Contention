"""Metre-scaled Vale materials shared by the trial and importer."""
import unreal as ue
from vale_surfaces import SETS,file_for

FOLDER='/Game/Bench/BrodekVale'
LIB=ue.EditorAssetLibrary
MEL=ue.MaterialEditingLibrary

TOOLS=ue.AssetToolsHelpers.get_asset_tools()

def sample(key,kind):
    label='T_'+SETS[key][0]+'_'+kind
    path=FOLDER+'/'+label
    if LIB.does_asset_exist(path):return LIB.load_asset(path)
    task=ue.AssetImportTask()
    for k,v in dict(filename=str(file_for(key,kind)),destination_name=label,destination_path=FOLDER,
                    automated=True,replace_existing=False,save=False).items():
        task.set_editor_property(k,v)
    TOOLS.import_asset_tasks([task])
    tex,=task.get_objects()
    if tex.get_name()!=label:raise ValueError(tex.get_name())
    mode=ue.TextureCompressionSettings
    if kind!='Color':
        tex.set_editor_property('srgb',False)
        tex.set_editor_property('compression_settings',mode.TC_NORMALMAP if kind=='NormalDX' else mode.TC_MASKS)
    if not LIB.save_loaded_asset(tex,False):raise ValueError(path)
    return tex

def finish(key):
    name='M_Vale_'+key
    path=FOLDER+'/'+name
    if LIB.does_asset_exist(path):return LIB.load_asset(path)
    mat=TOOLS.create_asset(name,FOLDER,ue.Material,ue.MaterialFactoryNew())
    mat.set_editor_property('two_sided',True)
    def node(t,x,y):return MEL.create_material_expression(mat,t,x,y)
    def output(n,prop,pin=''):
        if not MEL.connect_material_property(n,pin,prop):raise ValueError(prop)
    vc=node(ue.MaterialExpressionVertexColor,-760,-190)
    prop=ue.MaterialProperty
    if SETS[key][0]:
        typ=ue.MaterialSamplerType
        def source(kind,y,mode):
            tex=node(ue.MaterialExpressionTextureSample,-765,y)
            tex.set_editor_property('texture',sample(key,kind))
            tex.set_editor_property('sampler_type',mode)
            return tex
        tint=node(ue.MaterialExpressionMultiply,-284,-110)
        if not MEL.connect_material_expressions(vc,'',tint,'A'):raise ValueError(key)
        if not MEL.connect_material_expressions(source('Color',0,typ.SAMPLERTYPE_COLOR),'RGB',tint,'B'):raise ValueError(key)
        output(tint,prop.MP_BASE_COLOR)
        output(source('NormalDX',360,typ.SAMPLERTYPE_NORMAL),prop.MP_NORMAL,'RGB')
        output(source('Roughness',720,typ.SAMPLERTYPE_MASKS),prop.MP_ROUGHNESS,'R')
    else:
        output(vc,prop.MP_BASE_COLOR)
        rough=node(ue.MaterialExpressionConstant,-300,300)
        rough.set_editor_property('r',.21 if key=='LeadedGlass' else .761)
        output(rough,prop.MP_ROUGHNESS)
    MEL.recompile_material(mat)
    if not LIB.save_loaded_asset(mat,False):raise ValueError(path)
    return mat
