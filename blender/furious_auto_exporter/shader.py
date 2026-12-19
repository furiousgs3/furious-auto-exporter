"""Node group "FAE Weapon" and per-material shader setup."""
import bpy

GROUP = "FAE Weapon"


def _socket(group, name, in_out, kind, default=None, lo=None, hi=None):
    s = group.interface.new_socket(name=name, in_out=in_out, socket_type=kind)
    if default is not None:
        s.default_value = default
    if lo is not None:
        s.min_value = lo
    if hi is not None:
        s.max_value = hi
    return s


def weapon_group():
    g = bpy.data.node_groups.get(GROUP)
    if g:
        return g
    g = bpy.data.node_groups.new(GROUP, "ShaderNodeTree")
    _socket(g, "Albedo", "INPUT", "NodeSocketColor", (0.2, 0.2, 0.2, 1))
    _socket(g, "Albedo Alpha", "INPUT", "NodeSocketFloat", 0.0, 0, 1)
    _socket(g, "NOG", "INPUT", "NodeSocketColor", (1, 0.5, 1, 1))
    _socket(g, "NOG Alpha", "INPUT", "NodeSocketFloat", 0.5, 0, 1)
    _socket(g, "Metal From Alpha", "INPUT", "NodeSocketFloat", 1.0, 0, 1)
    _socket(g, "Gloss Strength", "INPUT", "NodeSocketFloat", 1.0, 0, 2)
    _socket(g, "AO Strength", "INPUT", "NodeSocketFloat", 1.0, 0, 1)
    _socket(g, "Normal Strength", "INPUT", "NodeSocketFloat", 1.0, 0, 5)
    _socket(g, "Flip Normal Y", "INPUT", "NodeSocketFloat", 1.0, 0, 1)
    _socket(g, "BSDF", "OUTPUT", "NodeSocketShader")
    n, l = g.nodes, g.links

    gi = n.new("NodeGroupInput"); gi.location = (-1200, 0)
    go = n.new("NodeGroupOutput"); go.location = (600, 0)
    bsdf = n.new("ShaderNodeBsdfPrincipled"); bsdf.location = (300, 0)
    l.new(bsdf.outputs["BSDF"], go.inputs["BSDF"])

    def math(op, a=None, b=None, loc=(0, 0), clamp=False):
        m = n.new("ShaderNodeMath"); m.operation = op; m.location = loc; m.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                m.inputs[i].default_value = v
            else:
                l.new(v, m.inputs[i])
        return m.outputs[0]

    sep = n.new("ShaderNodeSeparateColor"); sep.location = (-1000, -200)
    l.new(gi.outputs["NOG"], sep.inputs["Color"])
    gloss, nx, ao = sep.outputs[0], sep.outputs[1], sep.outputs[2]

    # Base color x ambient occlusion
    ao_mix = math("MULTIPLY_ADD", ao, gi.outputs["AO Strength"], (-800, 300))  # ao*s + (1-s)
    one_minus_s = math("SUBTRACT", 1.0, gi.outputs["AO Strength"], (-1000, 400))
    l.new(one_minus_s, ao_mix.node.inputs[2])
    mul = n.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.location = (-600, 300)
    mul.inputs["Factor"].default_value = 1.0
    l.new(gi.outputs["Albedo"], mul.inputs["A"])
    l.new(ao_mix, mul.inputs["B"])
    l.new(mul.outputs["Result"], bsdf.inputs["Base Color"])

    # Metal from albedo alpha
    l.new(math("MULTIPLY", gi.outputs["Albedo Alpha"], gi.outputs["Metal From Alpha"], (-600, 100)), bsdf.inputs["Metallic"])

    # Roughness = 1 - gloss * strength
    l.new(math("SUBTRACT", 1.0, math("MULTIPLY", gloss, gi.outputs["Gloss Strength"], (-800, 0)), (-600, 0), True),
          bsdf.inputs["Roughness"])

    # Normal: X = G, Y = A (optionally flipped), Z rebuilt
    x = math("MULTIPLY_ADD", nx, 2.0, (-900, -300)); x.node.inputs[2].default_value = -1.0
    y0 = math("MULTIPLY_ADD", gi.outputs["NOG Alpha"], 2.0, (-900, -450)); y0.node.inputs[2].default_value = -1.0
    flip = math("MULTIPLY_ADD", gi.outputs["Flip Normal Y"], -2.0, (-900, -600)); flip.node.inputs[2].default_value = 1.0
    y = math("MULTIPLY", y0, flip, (-750, -450))
    z = math("SQRT", math("MAXIMUM", math("SUBTRACT", math("SUBTRACT", 1.0, math("POWER", x, 2.0, (-700, -300)), (-550, -300)),
                                          math("POWER", y, 2.0, (-600, -450)), (-400, -350)), 0.0, (-300, -350)), None, (-200, -350))
    comb = n.new("ShaderNodeCombineXYZ"); comb.location = (-100, -400)
    l.new(math("MULTIPLY_ADD", x, 0.5, (-300, -250)), comb.inputs["X"]); comb.inputs["X"].links[0].from_node.inputs[2].default_value = 0.5
    l.new(math("MULTIPLY_ADD", y, 0.5, (-300, -500)), comb.inputs["Y"]); comb.inputs["Y"].links[0].from_node.inputs[2].default_value = 0.5
    l.new(math("MULTIPLY_ADD", z, 0.5, (-100, -300)), comb.inputs["Z"]); comb.inputs["Z"].links[0].from_node.inputs[2].default_value = 0.5
    nm = n.new("ShaderNodeNormalMap"); nm.location = (100, -400)
    l.new(gi.outputs["Normal Strength"], nm.inputs["Strength"])
    l.new(comb.outputs["Vector"], nm.inputs["Color"])
    l.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return g


def _image(path, non_color):
    try:
        img = bpy.data.images.load(path, check_existing=True)
    except RuntimeError:  # missing or unreadable texture: leave the slot empty
        return None
    img.alpha_mode = "CHANNEL_PACKED"
    if non_color:
        img.colorspace_settings.name = "Non-Color"
    return img


def build_material(mat, textures):
    """Rebuilds `mat` with the FAE Weapon group fed by the given texture paths."""
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (400, 0)
    grp = nt.nodes.new("ShaderNodeGroup"); grp.node_tree = weapon_group(); grp.location = (100, 0)
    grp.label = "FAE Weapon"
    nt.links.new(grp.outputs["BSDF"], out.inputs["Surface"])
    y = 200
    for key, sock, non_color in (("albedo", "Albedo", False), ("nog", "NOG", True)):
        if key not in textures:
            continue
        img = _image(textures[key], non_color)
        if img is None:
            continue
        tex = nt.nodes.new("ShaderNodeTexImage"); tex.location = (-400, y); y -= 300
        tex.image = img
        tex.label = key
        nt.links.new(tex.outputs["Color"], grp.inputs[sock])
        nt.links.new(tex.outputs["Alpha"], grp.inputs[sock + " Alpha"])
    for key in ("lbm1", "lbm2"):
        img = _image(textures[key], True) if key in textures else None
        if img is not None:  # loaded now so camos can use them later
            tex = nt.nodes.new("ShaderNodeTexImage"); tex.location = (-400, y); y -= 300
            tex.image = img; tex.label = key
    return mat
