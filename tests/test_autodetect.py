import unittest
from pathlib import Path
from fae import autodetect as a


class ClassifyTest(unittest.TestCase):
    def test_sorts_a_batch(self):
        m = "/x/mw7/models/"
        files = [m + "att_rex_vm_ar_mike4_barhvy_v0/att_rex_vm_ar_mike4_barhvy_v0_LOD0.cast",
                 m + "att_rex_vm_ar_mike4_barhvy_v0/att_rex_vm_ar_mike4_barhvy_v0_LOD1.cast",
                 m + "att_rex_vm_ar_mike4_rec_v0/att_rex_vm_ar_mike4_rec_v0_LOD0.cast",
                 m + "rex_body_mp_dallas_6_1/rex_body_mp_dallas_6_1_LOD0.cast",
                 m + "rex_head_mp_dallas_6_1_base/rex_head_mp_dallas_6_1_base_LOD0.cast",
                 "/x/mw7/animations/vm_p01_ar_mike4_reload.cast",
                 "/x/mw7/merged/M4A1_merged.cast"]
        c = a.classify(files)
        self.assertEqual(sorted(p.name for p in c["weapons"]["ar_mike4"]),
                         ["att_rex_vm_ar_mike4_barhvy_v0_LOD0.cast", "att_rex_vm_ar_mike4_rec_v0_LOD0.cast"])
        self.assertEqual(len(c["characters"]["dallas_6_1"]), 2)
        self.assertEqual(len(c["animations"]), 1)
        self.assertEqual(c["other"], [])

    def test_labels(self):
        self.assertEqual(a.skin_label("dallas_6_1"), "Dallas 6_1")
        self.assertEqual(a.model_name(Path("/m/rex_vm_arms_mp_x/rex_vm_arms_mp_x_LOD0.cast")), "rex_vm_arms_mp_x")


if __name__ == "__main__":
    unittest.main()
