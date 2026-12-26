"""Node groups "FAE Weapon" / "FAE Camo UV" and per-material shader setup.

MW4 packs gloss, normal and occlusion in one "NOG" texture: R = gloss, G = normal X,
B = occlusion, A = normal Y. Camos use the same packing. A weapon material has two camo
masks (lbm1, lbm2); a camo has one albedo + NOG per mask. Camos use the second UV map.
"""
import bpy

GROUP = "FAE Weapon"
UV_GROUP = "FAE Camo UV"
GROUP_VERSION = 4
CAMO_UV_MAP = "map2"


SKIN_SSS = "FAE Skin SSS"
SSS_CM = 0.2                 # light goes ~2 mm into skin (more turns shadowed fingers red), in the models' centimeters

def _socket(group, name, in_out, kind, default=None, lo=None, hi=None):
    s = group.interface.new_socket(name=name, in_out=in_out, socket_type=kind)
    if default is not None:
        s.default_value = default
    if lo is not None:
        s.min_value = lo
    if hi is not None:
        s.max_value = hi
    return s


class _Builder:
    def __init__(self, tree):
        self.n, self.l = tree.nodes, tree.links

    def link(self, a, b):
        self.l.new(a, b)

    def math(self, op, a=None, b=None, c=None, clamp=False, loc=(0, 0)):
        m = self.n.new("ShaderNodeMath"); m.operation = op; m.use_clamp = clamp; m.location = loc
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                m.inputs[i].default_value = v
            else:
                self.link(v, m.inputs[i])
        return m.outputs[0]

    def mix(self, a, b, fac, kind="FLOAT", loc=(0, 0)):
        m = self.n.new("ShaderNodeMix"); m.data_type = kind; m.location = loc
        # Mix node sockets: 0 Factor, 2/3 float A/B, 6/7 color A/B; outputs 0 float, 2 color
        ia, ib, out = (2, 3, 0) if kind == "FLOAT" else (6, 7, 2)
        for sock, v in ((m.inputs[0], fac), (m.inputs[ia], a), (m.inputs[ib], b)):
            if isinstance(v, (int, float)):
                sock.default_value = v if sock.type == "VALUE" else (v, v, v, 1)
            else:
                self.link(v, sock)
        return m.outputs[out]

    def separate(self, color, loc=(0, 0)):
        s = self.n.new("ShaderNodeSeparateColor"); s.location = loc
        self.link(color, s.inputs["Color"])
        return s.outputs


def weapon_group():
    g = bpy.data.node_groups.get(GROUP)
    if g and g.get("fae_version") == GROUP_VERSION:
        return g
    if g:  # older layout: keep it for materials that still use it, build a fresh one
        g.name = GROUP + " (old)"
    g = bpy.data.node_groups.new(GROUP, "ShaderNodeTree")
    g["fae_version"] = GROUP_VERSION
    C, F = "NodeSocketColor", "NodeSocketFloat"
    _socket(g, "Albedo", "INPUT", C, (0.2, 0.2, 0.2, 1))
    _socket(g, "Albedo Alpha", "INPUT", F, 0.0, 0, 1)
    _socket(g, "NOG", "INPUT", C, (1, 0.5, 1, 1))
    _socket(g, "NOG Alpha", "INPUT", F, 0.5, 0, 1)
    _socket(g, "Metal From Alpha", "INPUT", F, 1.0, 0, 1)
    _socket(g, "Gloss Strength", "INPUT", F, 1.0, 0, 2)
    _socket(g, "AO Strength", "INPUT", F, 1.0, 0, 1)
    _socket(g, "Normal Strength", "INPUT", F, 1.0, 0, 5)
    _socket(g, "Flip Normal Y", "INPUT", F, 1.0, 0, 1)
    _socket(g, "Camo Amount", "INPUT", F, 0.0, 0, 1)
    _socket(g, "Camo Metal", "INPUT", F, 0.0, 0, 1)
    _socket(g, "Mask 1", "INPUT", F, 0.0, 0, 1)
    _socket(g, "Mask 2", "INPUT", F, 0.0, 0, 1)
    for i in (1, 2):
        _socket(g, f"Camo {i} Color", "INPUT", C, (0.5, 0.5, 0.5, 1))
        _socket(g, f"Camo {i} NOG", "INPUT", C, (0.5, 0.5, 1, 1))
        _socket(g, f"Camo {i} NOG Alpha", "INPUT", F, 0.5, 0, 1)
    _socket(g, "Camo Glow", "INPUT", C, (0, 0, 0, 1))
    _socket(g, "Camo Glow Strength", "INPUT", F, 0.0, 0, 50)
    _socket(g, "BSDF", "OUTPUT", "NodeSocketShader")

    b = _Builder(g)
    gi = b.n.new("NodeGroupInput"); gi.location = (-1800, 0)
    go = b.n.new("NodeGroupOutput"); go.location = (800, 0)
    bsdf = b.n.new("ShaderNodeBsdfPrincipled"); bsdf.location = (500, 0)
    b.link(bsdf.outputs["BSDF"], go.inputs["BSDF"])
    I = gi.outputs

    m1 = b.math("MULTIPLY", I["Mask 1"], I["Camo Amount"], loc=(-1500, 600))
    m2 = b.math("MULTIPLY", I["Mask 2"], I["Camo Amount"], loc=(-1500, 450))
    cover = b.math("ADD", m1, m2, clamp=True, loc=(-1300, 500))

    w = b.separate(I["NOG"], (-1500, -100))
    c1 = b.separate(I["Camo 1 NOG"], (-1500, -300))
    c2 = b.separate(I["Camo 2 NOG"], (-1500, -500))

    # Base color: weapon albedo, replaced by camo 1 / camo 2 where their masks are
    col = b.mix(I["Albedo"], I["Camo 1 Color"], m1, "RGBA", (-1100, 400))
    col = b.mix(col, I["Camo 2 Color"], m2, "RGBA", (-900, 400))
    # Occlusion: weapon AO x camo AO under the masks, blended by AO Strength
    cao = b.mix(1.0, c1[2], m1, loc=(-1100, 200))
    cao = b.mix(cao, c2[2], m2, loc=(-900, 200))
    ao = b.math("MULTIPLY", w[2], cao, loc=(-700, 200))
    ao = b.math("MULTIPLY_ADD", ao, I["AO Strength"], b.math("SUBTRACT", 1.0, I["AO Strength"], loc=(-700, 300)),
                loc=(-500, 200))
    base = b.n.new("ShaderNodeMix"); base.data_type = "RGBA"; base.blend_type = "MULTIPLY"; base.location = (-300, 350)
    base.inputs["Factor"].default_value = 1.0
    b.link(col, base.inputs["A"]); b.link(ao, base.inputs["B"])
    b.link(base.outputs["Result"], bsdf.inputs["Base Color"])

    # Glowing pictures of a camo (Orion Reforged), only under the camo masks
    b.link(I["Camo Glow"], bsdf.inputs["Emission Color"])
    b.link(b.math("MULTIPLY", I["Camo Glow Strength"], cover, loc=(-300, 550)), bsdf.inputs["Emission Strength"])

    # Metal comes from the weapon albedo alpha; under the camo it is "Camo Metal" (paint = 0)
    metal = b.math("MULTIPLY", I["Albedo Alpha"], I["Metal From Alpha"], loc=(-700, 50))
    metal = b.mix(metal, I["Camo Metal"], cover, loc=(-500, 50))
    b.link(metal, bsdf.inputs["Metallic"])

    # Gloss: weapon gloss, replaced by camo gloss under the masks
    gloss = b.mix(w[0], c1[0], m1, loc=(-1100, -100))
    gloss = b.mix(gloss, c2[0], m2, loc=(-900, -100))
    rough = b.math("SUBTRACT", 1.0, b.math("MULTIPLY", gloss, I["Gloss Strength"], loc=(-700, -100)),
                   clamp=True, loc=(-500, -100))
    b.link(rough, bsdf.inputs["Roughness"])

    # Normal: weapon detail + masked camo detail (x/y added), z rebuilt
    yflip = b.math("MULTIPLY_ADD", I["Flip Normal Y"], -2.0, 1.0, loc=(-1300, -900))

    def xy(gx, ay, y0):
        x = b.math("MULTIPLY_ADD", gx, 2.0, -1.0, loc=(-1300, y0))
        y = b.math("MULTIPLY", b.math("MULTIPLY_ADD", ay, 2.0, -1.0, loc=(-1300, y0 - 60)), yflip, loc=(-1150, y0 - 60))
        return x, y

    wx, wy = xy(w[1], I["NOG Alpha"], -650)
    ax, ay = xy(c1[1], I["Camo 1 NOG Alpha"], -800)
    bx, by = xy(c2[1], I["Camo 2 NOG Alpha"], -950)
    nx = b.math("ADD", wx, b.math("ADD", b.math("MULTIPLY", ax, m1, loc=(-1000, -800)),
                                  b.math("MULTIPLY", bx, m2, loc=(-1000, -950)), loc=(-850, -850)), loc=(-700, -700))
    ny = b.math("ADD", wy, b.math("ADD", b.math("MULTIPLY", ay, m1, loc=(-1000, -860)),
                                  b.math("MULTIPLY", by, m2, loc=(-1000, -1010)), loc=(-850, -950)), loc=(-700, -800))
    vec = b.n.new("ShaderNodeCombineXYZ"); vec.location = (-550, -750)
    b.link(nx, vec.inputs["X"]); b.link(ny, vec.inputs["Y"])
    vec.inputs["Z"].default_value = 0.0
    xy_len2 = b.n.new("ShaderNodeVectorMath"); xy_len2.operation = "DOT_PRODUCT"; xy_len2.location = (-400, -850)
    b.link(vec.outputs[0], xy_len2.inputs[0]); b.link(vec.outputs[0], xy_len2.inputs[1])
    nz = b.math("SQRT", b.math("MAXIMUM", b.math("SUBTRACT", 1.0, xy_len2.outputs["Value"], loc=(-250, -850)), 0.0,
                                loc=(-100, -850)), loc=(50, -850))
    comb = b.n.new("ShaderNodeCombineXYZ"); comb.location = (50, -700)
    b.link(nx, comb.inputs["X"]); b.link(ny, comb.inputs["Y"]); b.link(nz, comb.inputs["Z"])
    enc = b.n.new("ShaderNodeVectorMath"); enc.operation = "MULTIPLY_ADD"; enc.location = (200, -700)
    b.link(comb.outputs[0], enc.inputs[0])
    enc.inputs[1].default_value = (0.5, 0.5, 0.5); enc.inputs[2].default_value = (0.5, 0.5, 0.5)
    nm = b.n.new("ShaderNodeNormalMap"); nm.location = (350, -600)
    b.link(I["Normal Strength"], nm.inputs["Strength"])
    b.link(enc.outputs[0], nm.inputs["Color"])
    b.link(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return g


CAMO_CONTROLS = (("Scale", 1.0), ("Rotation", 0.0), ("Offset X", 0.0), ("Offset Y", 0.0))


def camo_uv_group():
    """Shared camo mapping: changing its values moves the camo on every material at once."""
    g = bpy.data.node_groups.get(UV_GROUP)
    if g:
        return g
    g = bpy.data.node_groups.new(UV_GROUP, "ShaderNodeTree")
    _socket(g, "Vector", "OUTPUT", "NodeSocketVector")
    b = _Builder(g)
    uv = b.n.new("ShaderNodeUVMap"); uv.uv_map = CAMO_UV_MAP; uv.location = (-600, 0)
    vals = {}
    for i, (name, default) in enumerate(CAMO_CONTROLS):
        v = b.n.new("ShaderNodeValue"); v.name = v.label = name; v.location = (-600, -150 - i * 90)
        v.outputs[0].default_value = default
        vals[name] = v.outputs[0]
    mp = b.n.new("ShaderNodeMapping"); mp.location = (-200, 0)
    b.link(uv.outputs["UV"], mp.inputs["Vector"])
    loc = b.n.new("ShaderNodeCombineXYZ"); loc.location = (-400, -150)
    b.link(vals["Offset X"], loc.inputs["X"]); b.link(vals["Offset Y"], loc.inputs["Y"])
    b.link(loc.outputs[0], mp.inputs["Location"])
    rot = b.n.new("ShaderNodeCombineXYZ"); rot.location = (-400, -300)
    b.link(b.math("RADIANS", vals["Rotation"], loc=(-500, -320)), rot.inputs["Z"])
    b.link(rot.outputs[0], mp.inputs["Rotation"])
    sc = b.n.new("ShaderNodeCombineXYZ"); sc.location = (-400, -450)
    b.link(vals["Scale"], sc.inputs["X"]); b.link(vals["Scale"], sc.inputs["Y"]); sc.inputs["Z"].default_value = 1
    b.link(sc.outputs[0], mp.inputs["Scale"])
    go = b.n.new("NodeGroupOutput"); go.location = (0, 0)
    b.link(mp.outputs["Vector"], go.inputs["Vector"])
    return g


def camo_controls():
    """{name: socket} of the shared camo mapping values, for the UI."""
    g = camo_uv_group()
    return {name: g.nodes[name].outputs[0] for name, _ in CAMO_CONTROLS}


def _image(path, non_color):
    try:
        img = bpy.data.images.load(path, check_existing=True)
    except RuntimeError:  # missing or unreadable texture: leave the slot empty
        return None
    img.alpha_mode = "CHANNEL_PACKED"
    if non_color:
        img.colorspace_settings.name = "Non-Color"
    return img


def _tex(nt, img, label, loc):
    tex = nt.nodes.new("ShaderNodeTexImage"); tex.location = loc
    tex.image = img; tex.label = tex.name = label
    return tex


def fae_group_node(mat):
    if not mat or not mat.use_nodes:
        return None
    return next((n for n in mat.node_tree.nodes if n.type == "GROUP" and n.node_tree
                 and n.node_tree.name.startswith(GROUP)), None)


def build_material(mat, textures):
    """Rebuilds `mat` with the FAE Weapon group fed by the given texture paths."""
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (400, 0)
    grp = nt.nodes.new("ShaderNodeGroup"); grp.node_tree = weapon_group(); grp.location = (100, 0)
    grp.label = "FAE Weapon"
    nt.links.new(grp.outputs["BSDF"], out.inputs["Surface"])
    y = 300
    for key, sock, non_color in (("albedo", "Albedo", False), ("nog", "NOG", True)):
        img = _image(textures[key], non_color) if key in textures else None
        if img is None:
            continue
        tex = _tex(nt, img, key, (-400, y)); y -= 300
        nt.links.new(tex.outputs["Color"], grp.inputs[sock])
        nt.links.new(tex.outputs["Alpha"], grp.inputs[sock + " Alpha"])
        if key == "albedo":                     # vest materials have hashed names: any kind
            y = _print_layer(nt, tex, grp, textures, y)
    for key, sock in (("lbm1", "Mask 1"), ("lbm2", "Mask 2")):
        img = _image(textures[key], True) if key in textures else None
        if img is not None:
            tex = _tex(nt, img, key, (-400, y)); y -= 300
            nt.links.new(tex.outputs["Color"], grp.inputs[sock])
    kind = textures.get("kind", "weapon")
    if kind != "weapon":
        _character(mat, grp, out, textures, kind, y)
    return mat


def _print_layer(nt, albedo, grp, textures, y):
    """A team logo printed over the albedo (CDL vests): its color where its mask is, on the second UV map."""
    if "lbm1" in textures or not textures.get("layer_color") or not textures.get("layer_mask"):
        return y
    col_img, mask_img = _image(textures["layer_color"], False), _image(textures["layer_mask"], True)
    if col_img is None or mask_img is None:
        return y
    uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = CAMO_UV_MAP; uv.location = (-700, y)
    uv.label = "print UV"
    col = _tex(nt, col_img, "print color", (-400, y)); y -= 300
    mask = _tex(nt, mask_img, "print mask", (-400, y)); y -= 300
    for t in (col, mask):
        nt.links.new(uv.outputs["UV"], t.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.label = "print"
    mix.location = (-150, 300)
    nt.links.new(mask.outputs["Color"], mix.inputs[0])
    nt.links.new(albedo.outputs["Color"], mix.inputs[6])
    nt.links.new(col.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], grp.inputs["Albedo"])
    return y


def _blend(mat, mode):
    """EEVEE transparency settings that exist in this Blender version."""
    for attr, val in (("surface_render_method", "DITHERED" if mode == "HASHED" else "BLENDED"),
                      ("blend_method", mode)):
        if hasattr(mat, attr):
            try:
                setattr(mat, attr, val)
            except (TypeError, ValueError):
                pass


def _character(mat, grp, out, textures, kind, y):
    """Skin, hair, eyes, tear film and glass on top of the FAE Weapon group:
    no metal from the albedo alpha, then scatter / cut-out / transparency as the kind needs."""
    nt = mat.node_tree
    grp.label = "FAE " + kind.title()
    grp.inputs["Metal From Alpha"].default_value = 0.0
    mat["fae_kind"] = kind
    shader = grp.outputs["BSDF"]
    if kind == "skin" and "sss" in textures:
        img = _image(textures["sss"], False)
        if img is not None:
            tex = _tex(nt, img, "sss", (-400, y))
            sss = nt.nodes.new("ShaderNodeSubsurfaceScattering"); sss.location = (100, -250)
            sss.name = SKIN_SSS
            sss.inputs["Scale"].default_value = SSS_CM          # models are in centimeters
            sss.inputs["Radius"].default_value = (1.0, 0.35, 0.2)
            alb = next((n for n in nt.nodes if n.type == "TEX_IMAGE" and n.name == "albedo"), None)
            nt.links.new((alb or tex).outputs["Color"], sss.inputs["Color"])
            amount = nt.nodes.new("ShaderNodeMath"); amount.operation = "MULTIPLY"; amount.location = (100, -450)
            nt.links.new(tex.outputs["Alpha"], amount.inputs[0])
            amount.inputs[1].default_value = 0.35
            amount.label = "Skin scatter amount"
            mix = nt.nodes.new("ShaderNodeMixShader"); mix.location = (300, 0)
            nt.links.new(amount.outputs[0], mix.inputs["Fac"])
            nt.links.new(shader, mix.inputs[1]); nt.links.new(sss.outputs[0], mix.inputs[2])
            shader = mix.outputs[0]
    elif kind == "hair" and "opacity" in textures:
        img = _image(textures["opacity"], True)
        if img is not None:
            tex = _tex(nt, img, "opacity", (-400, y))
            shader = _cutout(nt, shader, tex.outputs["Color"])
            _blend(mat, "HASHED")
    elif kind == "trans" and "sss" in textures:
        img = _image(textures["sss"], False)
        if img is not None:
            tex = _tex(nt, img, "opacity", (-400, y))
            shader = _cutout(nt, shader, tex.outputs["Alpha"])
            _blend(mat, "HASHED")
    elif kind == "eye":
        grp.inputs["Gloss Strength"].default_value = 1.15
    elif kind in ("wet", "glass"):
        alpha = 0.0 if kind == "wet" else 0.35
        val = nt.nodes.new("ShaderNodeValue"); val.location = (-100, -300); val.label = "Opacity"
        val.outputs[0].default_value = alpha
        shader = _cutout(nt, shader, val.outputs[0])
        _blend(mat, "BLEND")
    nt.links.new(shader, out.inputs["Surface"])


def _cutout(nt, shader, alpha):
    tr = nt.nodes.new("ShaderNodeBsdfTransparent"); tr.location = (100, -200)
    mix = nt.nodes.new("ShaderNodeMixShader"); mix.location = (300, 0)
    nt.links.new(alpha, mix.inputs["Fac"])
    nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(shader, mix.inputs[2])
    return mix.outputs[0]


def apply_camo(mat, camo):
    """camo: {"color1", "nog1", "color2", "nog2"} -> paths. Returns True if the material takes camos."""
    grp = fae_group_node(mat)
    if grp is None or "Camo Amount" not in grp.inputs:
        return False
    nt = mat.node_tree
    if not any(n.type == "TEX_IMAGE" and n.label in ("lbm1", "lbm2") for n in nt.nodes):
        return False
    for n in [n for n in nt.nodes if n.label.startswith("camo") or n.label == "Camo UV"]:
        nt.nodes.remove(n)
    uv = nt.nodes.new("ShaderNodeGroup"); uv.node_tree = camo_uv_group(); uv.label = "Camo UV"
    uv.location = (-1300, -900)
    if "Camo Glow Strength" in grp.inputs:
        grp.inputs["Camo Glow Strength"].default_value = 0.0
        if camo.get("glow"):
            return _glow_camo(nt, grp, uv, camo)
    fx = camo_fx_group() if camo.get("fxflow") else None
    fx_node = None
    if fx:
        flow = _image(camo["fxflow"], True)
        if flow is not None:
            ftex = _tex(nt, flow, "camo fxflow", (-1000, -700))
            nt.links.new(uv.outputs["Vector"], ftex.inputs["Vector"])
            fx_node = nt.nodes.new("ShaderNodeGroup"); fx_node.node_tree = fx; fx_node.label = "camo fx"
            fx_node.location = (-1000, -950)
            nt.links.new(ftex.outputs["Color"], fx_node.inputs["Flow"])
    y = -900
    for i in (1, 2):
        for kind, non_color in (("color", False), ("nog", True)):
            path = camo.get(f"{kind}{i}")
            img = _image(path, non_color) if path else None
            if img is None:
                continue
            tex = _tex(nt, img, f"camo {kind}{i}", (-700, y)); y -= 280
            if fx_node is not None and kind == "color":
                # mastery camos: color textures are gradients sampled by the animated FX value
                tex.extension = "EXTEND"
                nt.links.new(fx_node.outputs[f"Ramp {i}"], tex.inputs["Vector"])
            else:
                nt.links.new(uv.outputs["Vector"], tex.inputs["Vector"])
            if kind == "color":
                nt.links.new(tex.outputs["Color"], grp.inputs[f"Camo {i} Color"])
            else:
                nt.links.new(tex.outputs["Color"], grp.inputs[f"Camo {i} NOG"])
                nt.links.new(tex.outputs["Alpha"], grp.inputs[f"Camo {i} NOG Alpha"])
    grp.inputs["Camo Amount"].default_value = 1.0
    if "Camo Metal" in grp.inputs:
        grp.inputs["Camo Metal"].default_value = 1.0 if fx_node is not None else 0.0
    return True


GLOW_STRENGTH = 3.0          # the pictures are dark (mean 0.03): this makes them read in daylight


def _glow_camo(nt, grp, uv, camo):
    """Picture camos: the nebula and its second color version blended by a noise, plus stars, glowing on a
    glossy black base."""
    def tex(key, label, y, non_color=False, scale=1.0):
        img = _image(camo[key], non_color) if camo.get(key) else None
        if img is None:
            return None
        t = _tex(nt, img, "camo " + label, (-900, y))
        vec = uv.outputs["Vector"]
        if scale != 1.0:
            sc = nt.nodes.new("ShaderNodeVectorMath"); sc.operation = "SCALE"; sc.label = "camo scale"
            sc.location = (-1100, y); sc.inputs["Scale"].default_value = scale
            nt.links.new(vec, sc.inputs[0]); vec = sc.outputs[0]
        nt.links.new(vec, t.inputs["Vector"])
        return t

    def mix(a, b, fac, blend, y):
        m = nt.nodes.new("ShaderNodeMix"); m.data_type = "RGBA"; m.blend_type = blend; m.label = "camo mix"
        m.location = (-500, y)
        if isinstance(fac, float):
            m.inputs[0].default_value = fac
        else:
            nt.links.new(fac, m.inputs[0])
        nt.links.new(a, m.inputs[6]); nt.links.new(b, m.inputs[7])
        return m.outputs[2]

    main = tex("glow", "glow", -900)
    if main is None:
        return False
    col = main.outputs["Color"]
    alt, noise = tex("glow_alt", "glow alt", -1180), tex("glow_blend", "glow blend", -1460, True)
    if alt is not None:
        fac = 0.5
        if noise is not None:
            rng = nt.nodes.new("ShaderNodeMapRange"); rng.label = "camo blend"; rng.location = (-650, -1460)
            rng.interpolation_type = "SMOOTHSTEP"
            rng.inputs["From Min"].default_value, rng.inputs["From Max"].default_value = 0.35, 0.65
            nt.links.new(noise.outputs["Color"], rng.inputs["Value"]); fac = rng.outputs["Result"]
        col = mix(col, alt.outputs["Color"], fac, "MIX", -1000)
    for key, label, y, scale in (("glow_extra", "glow extra", -1740, 1.0), ("glow_stars", "glow stars", -2020, 2.0)):
        t = tex(key, label, y, scale=scale)
        if t is not None:
            col = mix(col, t.outputs["Color"], 1.0, "ADD", y)
    nt.links.new(col, grp.inputs["Camo Glow"])
    grp.inputs["Camo Glow Strength"].default_value = GLOW_STRENGTH
    nog = tex("glow_nog", "nog", -2300, True)
    for i in (1, 2):
        grp.inputs[f"Camo {i} Color"].default_value = (0.004, 0.003, 0.006, 1)
        if nog is not None:
            nt.links.new(nog.outputs["Color"], grp.inputs[f"Camo {i} NOG"])
            nt.links.new(nog.outputs["Alpha"], grp.inputs[f"Camo {i} NOG Alpha"])
    grp.inputs["Camo Amount"].default_value = 1.0
    if "Camo Metal" in grp.inputs:
        grp.inputs["Camo Metal"].default_value = 0.0
    return True


FX_GROUP = "FAE Camo FX"
FX_CONTROLS = (("Distortion", 0.6), ("Phase", 0.0), ("Ramp Scale", 1.0))


def camo_fx_group():
    """Mastery camos: a view-angle + flow-map value picks a color from each gradient texture.
    "Phase" can be keyframed to animate the shimmer like in game."""
    g = bpy.data.node_groups.get(FX_GROUP)
    if g:
        return g
    g = bpy.data.node_groups.new(FX_GROUP, "ShaderNodeTree")
    _socket(g, "Flow", "INPUT", "NodeSocketColor", (0.5, 0.5, 0.5, 1))
    _socket(g, "Ramp 1", "OUTPUT", "NodeSocketVector")
    _socket(g, "Ramp 2", "OUTPUT", "NodeSocketVector")
    b = _Builder(g)
    gi = b.n.new("NodeGroupInput"); gi.location = (-900, 0)
    vals = {}
    for i, (name, default) in enumerate(FX_CONTROLS):
        v = b.n.new("ShaderNodeValue"); v.name = v.label = name; v.location = (-900, -200 - i * 90)
        v.outputs[0].default_value = default
        vals[name] = v.outputs[0]
    lw = b.n.new("ShaderNodeLayerWeight"); lw.location = (-900, 200); lw.inputs["Blend"].default_value = 0.5
    sep = b.separate(gi.outputs["Flow"], (-700, 0))
    dist = b.math("MULTIPLY", b.math("SUBTRACT", sep[0], 0.5, loc=(-550, 0)), vals["Distortion"], loc=(-400, 0))
    t = b.math("ADD", lw.outputs["Facing"], dist, loc=(-250, 100))
    t = b.math("MULTIPLY_ADD", t, vals["Ramp Scale"], vals["Phase"], loc=(-100, 100))
    t = b.math("FRACT", t, loc=(50, 100))
    go = b.n.new("NodeGroupOutput"); go.location = (400, 0)
    r1 = b.n.new("ShaderNodeCombineXYZ"); r1.location = (200, 100); r1.inputs["X"].default_value = 0.5
    b.link(t, r1.inputs["Y"]); b.link(r1.outputs[0], go.inputs["Ramp 1"])
    r2 = b.n.new("ShaderNodeCombineXYZ"); r2.location = (200, -100); r2.inputs["Y"].default_value = 0.5
    b.link(t, r2.inputs["X"]); b.link(r2.outputs[0], go.inputs["Ramp 2"])
    return g


def camo_fx_controls():
    g = bpy.data.node_groups.get(FX_GROUP)
    return {name: g.nodes[name].outputs[0] for name, _ in FX_CONTROLS} if g else {}


def remove_camo(mat):
    grp = fae_group_node(mat)
    if grp is None or "Camo Amount" not in grp.inputs:
        return False
    nt = mat.node_tree
    for n in [n for n in nt.nodes if n.label.startswith("camo") or n.label == "Camo UV"]:
        nt.nodes.remove(n)
    grp.inputs["Camo Amount"].default_value = 0.0
    if "Camo Glow Strength" in grp.inputs:
        grp.inputs["Camo Glow Strength"].default_value = 0.0
    if "Camo Metal" in grp.inputs:
        grp.inputs["Camo Metal"].default_value = 0.0
    return True


def set_skin_scale(objects, scene_scale):
    """Skin scattering depth for objects scaled by scene_scale (Studio shrinks cm models to meters:
    0.01). Set, not multiplied, so building a scene twice doesn't shrink it again."""
    for ob in objects:
        if ob.type != "MESH":
            continue
        for mat in ob.data.materials:
            if mat and mat.node_tree:
                node = mat.node_tree.nodes.get(SKIN_SSS)
                if node:
                    node.inputs["Scale"].default_value = SSS_CM * scene_scale
