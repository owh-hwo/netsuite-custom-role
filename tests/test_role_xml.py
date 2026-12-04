"""Run: python3 tests/test_role_xml.py"""
import sys, unittest
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import role_xml as R


def role(*perms):
    body = "".join(f"\n    <permission>{p}</permission>" for p in perms)
    return (f'<role scriptid="customrole_t">\n  <centertype>BASIC</centertype>\n  <name>T</name>\n'
            f'  <permissions>{body}\n  </permissions>\n</role>\n')


def p(k, l, extra=""):
    return f"<permkey>{k}</permkey><permlevel>{l}</permlevel>{extra}"


class T(unittest.TestCase):
    def keys(self, x):
        return [k for k, _, _ in R.perm_list(R.ET.fromstring(x))]

    def test_fix_keeps_permission_written_in_other_order(self):
        x = role("<permlevel>FULL</permlevel><permkey>TRAN_SALESORD</permkey>", p("REPO_GL", "FULL"))
        out, ch, _ = R.fix_role(x)
        self.assertEqual(self.keys(out), ["TRAN_SALESORD", "REPO_GL"])
        self.assertEqual(len(ch), 1)

    def test_fix_never_raises_access_by_default(self):
        x = role(p("ADMI_AUDITLOGIN", "VIEW"))
        out, ch, und = R.fix_role(x)
        self.assertEqual((out, ch, len(und)), (x, [], 1))
        self.assertIn(">FULL<", R.fix_role(x, allow_raise=True)[0])

    def test_disputed_not_changed(self):
        x = role(p("LIST_FIND", "FULL"))
        self.assertEqual(R.fix_role(x, allow_raise=True)[0], x)

    def test_unknown_key_warns_and_survives(self):
        x = role(p("TRAN_SALESORDD", "VIEW", "<restriction/>"))
        self.assertTrue(any("TRAN_SALESORD" in w and "did you mean" in w for w in R.check_role(x)[1]))
        self.assertEqual(self.keys(R.fix_role(x)[0]), ["TRAN_SALESORDD"])

    def test_empty_restriction_both_forms(self):
        for r in ("<restriction/>", "<restriction></restriction>"):
            x = role(p("LIST_VENDOR", "VIEW", r))
            self.assertTrue(any("empty" in e for e in R.check_role(x)[0]))
            self.assertNotIn("restriction", R.fix_role(x)[0])

    def test_real_restriction_kept(self):
        x = role(p("[scriptid=customrecord_a]", "VIEW", "<restriction>EDIT</restriction>"))
        self.assertEqual(R.fix_role(x)[0], x)

    def test_duplicates(self):
        same = R.fix_role(role(p("LIST_ITEM", "VIEW"), p("LIST_ITEM", "VIEW")))[0]
        self.assertEqual(self.keys(same), ["LIST_ITEM"])
        x = role(p("LIST_ITEM", "VIEW"), p("LIST_ITEM", "FULL"))
        out, _, und = R.fix_role(x)
        self.assertEqual(out, x)
        self.assertTrue(und)

    def test_rename_into_existing_key(self):
        out = R.fix_role(role(p("LIST_MRP", "VIEW"), p("LIST_MATERIALREQUIREMENTSPLAN", "VIEW")))[0]
        self.assertEqual(self.keys(out), ["LIST_MATERIALREQUIREMENTSPLAN"])

    def test_comments_ignored_and_kept(self):
        x = role("<!-- n -->" + p("LIST_MRP", "VIEW")).replace(
            "<permissions>", "<permissions><!-- <permission>" + p("LIST_ITEM", "FULL") + "</permission> -->")
        out = R.fix_role(x)[0]
        self.assertEqual(self.keys(out), ["LIST_MATERIALREQUIREMENTSPLAN"])
        self.assertIn("<!-- n -->", out)
        self.assertIn("LIST_ITEM", out)

    def test_missing_key_refuses(self):
        with self.assertRaises(ValueError):
            R.fix_role(role("<permlevel>FULL</permlevel>"))

    def test_sort_keeps_all(self):
        out = R.fix_role(role(p("TRAN_CHECK", "VIEW"), p("LIST_ITEM", "VIEW")), sort=True)[0]
        self.assertEqual(self.keys(out), ["LIST_ITEM", "TRAN_CHECK"])

    def test_build(self):
        spec = {"name": "A & B", "permissions": {"LIST_ITEM": "VIEW"}}
        sid, xml, err, _ = R.build_xml(spec)
        self.assertEqual((sid, err), ("customrole_a_and_b", []))
        self.assertIn("1|A &amp; B", xml)
        self.assertEqual(R.build_xml(dict(spec, name="2|X"))[1].count("1|"), 0)
        self.assertTrue(R.build_xml(dict(spec, permisions={}))[2])
        self.assertTrue(R.build_xml(dict(spec, permissions={"ADMI_AUDITLOGIN": "VIEW"}))[2])
        self.assertFalse(R.build_xml(dict(spec, permissions={"ADMI_AUDITLOGIN": "VIEW"}), True)[2])
        self.assertIn("<subsidiaryoption>OWN<", R.build_xml(dict(spec, subsidiaryoption="OWN"))[1])

    def test_script_deployment(self):
        x = ('<suitelet scriptid="customscript_x"><scriptdeployments><scriptdeployment scriptid="customdeploy_x">'
             '<allroles>T</allroles><runasrole>ADMINISTRATOR</runasrole></scriptdeployment></scriptdeployments></suitelet>')
        self.assertEqual(len(R.check_role(x)[1]), 2)

    def test_bad_xml(self):
        self.assertTrue(R.check_role("<role>")[0])


unittest.main()
