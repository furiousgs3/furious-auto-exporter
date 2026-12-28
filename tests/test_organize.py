import os
from pathlib import Path
from fae import organize, autodetect

W = {"codename": "ar_mike4", "name": "M4A1", "aliases": ["M4"]}


def part(models, name):
    d = Path(models) / name
    (d / "_images" / "m").mkdir(parents=True)
    (d / "_images" / "m" / "a.png").write_bytes(b"png")
    c = d / f"{name}_LOD0.cast"
    c.write_bytes(b"cast")
    return c


def test_names():
    assert organize.safe_name('F.N.G. "x"?.') == "F.N.G. x"
    assert organize.blueprint_tag("v09") == "BP09" and organize.blueprint_tag("") == ""
    assert organize.weapon_label(W, "v09") == "M4A1 BP09"


def test_reuses_hand_made_alias_folder(tmp_path):
    (tmp_path / "m4").mkdir()
    assert organize.weapon_folder(tmp_path, W).name == "m4"
    assert organize.weapon_folder(tmp_path, W, "v09").name == "M4A1_BP09"


def test_fresh_moves_old_links(tmp_path):
    tmp_path = tmp_path / "models"
    fresh = part(tmp_path, "att_rex_vm_ar_mike4_bar_v0")
    old = part(tmp_path, "att_rex_vm_ar_mike4_rec_v0")
    target = tmp_path / "M4A1"
    out = organize.place([fresh, old], target, fresh=[fresh])
    assert out[0] == target / fresh.parent.name / fresh.name and out[0].is_file()
    assert not fresh.exists()                                        # moved
    assert old.is_file() and out[1].is_file()                         # linked, original kept
    assert (out[1].parent / "_images" / "m" / "a.png").is_file()
    assert organize.place([out[0]], target) == [out[0]]               # already there


def test_split_versions_and_receiver(tmp_path):
    a = part(tmp_path, "att_rex_vm_sm_fmgolf_mag_v0")
    b = part(tmp_path, "att_rex_vm_sm_fmgolf_mag_v02_att_rex_vm_sm_fmgolf_mag_v0")
    groups = autodetect.split_versions([a, b])
    assert groups[""] == [a] and groups["v02"] == [b]
    sub = tmp_path / "CSG-35"
    sub.mkdir()
    rec = part(sub, "att_rex_vm_sm_fmgolf_rec_v0")
    assert autodetect.receiver_for(tmp_path, "sm_fmgolf", [a]) == rec


def test_not_in_a_models_folder_stays(tmp_path):
    c = part(tmp_path, "att_rex_vm_ar_mike4_bar_v0")
    assert organize.place([c], tmp_path / "M4A1", fresh=[c]) == [c]


def test_already_exported_ignores_alias_for_base(tmp_path):
    from fae.gui.workers import already_exported
    w = {"codename": "sm_fmgolf"}
    alias = part(tmp_path, "att_rex_vm_sm_fmgolf_rec_v02_att_rex_vm_sm_fmgolf_rec_v0")
    assert already_exported([alias], w, {"receiver": "rec_v0"}) == {}
    assert already_exported([alias], w, {"receiver": "rec_v0"}, "v02") == {"receiver": alias}


def test_exported_again_new_files_win(tmp_path):
    models = tmp_path / "models"
    target = models / "M4A1"
    first = part(models, "att_rex_vm_ar_mike4_bar_v0")
    organize.place([first], target, fresh=[first])
    again = part(models, "att_rex_vm_ar_mike4_bar_v0")
    again.write_bytes(b"new")
    out = organize.place([again], target, fresh=[again])
    assert out[0].read_bytes() == b"new" and not again.parent.exists()


def test_skin_rest():
    assert autodetect.skin_rest("cdl_thieves_male_home", "CDL Thieves") == "Male Home"
