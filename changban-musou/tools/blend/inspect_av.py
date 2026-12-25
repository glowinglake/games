import bpy,sys
from mathutils import Vector
p=sys.argv[sys.argv.index("--")+1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=p)
for o in bpy.data.objects:
    print("OBJ",o.type,o.name,tuple(round(v,3) for v in o.scale),tuple(round(v,2) for v in o.rotation_euler),tuple(round(v,3) for v in o.dimensions))
    if o.type=="MESH":
        print("  verts",len(o.data.vertices),"tris",sum(len(f.vertices)-2 for f in o.data.polygons),"mats",[m.name for m in o.data.materials],"uv",[u.name for u in o.data.uv_layers],"vg",len(o.vertex_groups))
        for i,m in enumerate(o.data.materials):
            print("   mat",m.name,sum(1 for f in o.data.polygons if f.material_index==i),[n.image.name for n in m.node_tree.nodes if n.type=="TEX_IMAGE" and n.image] if m.node_tree else None)
    if o.type=="ARMATURE":
        for b in o.data.bones:
            w=o.matrix_world@b.head_local; t=o.matrix_world@b.tail_local
            print("  B",b.name,"<",b.parent.name if b.parent else None,tuple(round(v,3) for v in w),tuple(round(v,3) for v in t))
