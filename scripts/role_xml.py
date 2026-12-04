#!/usr/bin/env python3
"""Build, check, fix and review NetSuite SDF custom role XML. Standard library only.

  role_xml.py lookup "pay bills"              find permkeys by name or id
  role_xml.py build spec.json --out src/Objects
  role_xml.py check role.xml [--project src]  report problems, change nothing
  role_xml.py check role.xml --fix [--out new.xml] [--sort] [--allow-raise]
  role_xml.py review role.xml                 least-privilege review

--fix never raises access unless --allow-raise is given, and refuses to write
if any permission would be lost. `check` also accepts script XML and looks for
risky deployments (run as Administrator, all roles).
"""
import argparse
import difflib
import json
import os
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import constraints as C

HERE = Path(__file__).resolve().parent.parent
PERMS = json.loads((HERE / "references/permissions.json").read_text("utf-8"))["permissions"]
STANDARD_ROLES = set(json.loads((HERE / "references/standard-roles.json").read_text("utf-8")))

DEFAULTS = {
    "centertype": "ACCOUNTCENTER", "employeerestriction": "NONE",
    "employeeselectionunrestricted": "F", "isinactive": "F", "issalesrole": "F",
    "issinglesignononly": "F", "issupportrole": "F", "iswebserviceonlyrole": "F",
    "restrictbydevice": "F", "restricttimeandexpenses": "F",
    "tfaduration": "0", "tfarequired": "OFF",
}
OPTIONAL = ("accountingbooksoption", "coreadminpermission", "employeeviewingallowed",
            "ispartnerrole", "issuerole", "parentrolescriptid", "restrictip",
            "subsidiaryoption", "subsidiaryviewingallowed")
SPEC_KEYS = set(DEFAULTS) | set(OPTIONAL) | {
    "scriptid", "name", "permissions", "recordrestrictions", "extra"}


def rank(level):
    return C.LEVEL_ORDER.index(level)


def allowed_level(key, level):
    """Return (level SDF is expected to accept, reason or None)."""
    if key in C.FIXED_LEVEL and level not in (C.FIXED_LEVEL[key], "NONE"):
        return C.FIXED_LEVEL[key], f"only accepts {C.FIXED_LEVEL[key]}"
    if key in C.VIEW_ONLY and level not in ("NONE", "VIEW"):
        return "VIEW", "only accepts VIEW"
    if key in C.FULL_ONLY and level in ("VIEW", "EDIT"):
        return "FULL", "only accepts FULL"
    if key in C.EDIT_REJECTED and level == "EDIT":
        return "FULL", "rejects EDIT"
    return level, None


def key_warnings(key):
    out = []
    if key.startswith("["):
        if not re.fullmatch(r"\[(?:\w+=[\w.]+)(?:,\s*\w+=[\w.]+)*\]", key) or "scriptid=" not in key:
            out.append(f"odd custom permkey {key}; expected [scriptid=customrecord_x]")
    elif key.startswith("custom"):
        out.append(f"{key}: write custom objects as [scriptid={key}]")
    elif key not in PERMS:
        near = difflib.get_close_matches(key, PERMS, 3, 0.75)
        out.append(f"unknown permkey {key}" + (f"; did you mean {', '.join(near)}?" if near else ""))
    elif PERMS[key]["sources"] == ["observed"]:
        out.append(f"{key} was only seen in exported roles; confirm with project:validate")
    if key in C.FEATURE_GATED:
        out.append(f"{key} needs the feature '{C.FEATURE_GATED[key]}' in the target account")
    if key in C.SPECIALTY_LEVEL:
        out.append(f"{key}: accepted level depends on the account ({C.SPECIALTY_LEVEL[key]})")
    return out


def atomic_write(path, text):
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".role_", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


# ---------------------------------------------------------------- build

def esc(v):
    return (str(v).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def name_to_scriptid(name):
    s = re.sub(r"[^a-z0-9]+", "_", name.lower().replace("&", " and ")).strip("_")
    return f"customrole_{s}"[:40].rstrip("_")


def build_xml(role, allow_raise=False):
    errors, notes = [], []
    if not role.get("name"):
        return None, None, ["name is required"], notes
    for k in sorted(set(role) - SPEC_KEYS):
        errors.append(f"unknown spec field '{k}' (put custom fields under \"extra\")")
    sid = role.get("scriptid") or name_to_scriptid(role["name"])
    perms = {}
    for key, level in (role.get("permissions") or {}).items():
        level = str(level).strip().upper()
        if level not in C.LEVEL_ORDER:
            errors.append(f"{key}: invalid level '{level}'")
            continue
        if key in C.CORRECTED_PERMKEYS:
            notes.append(f"renamed {key} -> {C.CORRECTED_PERMKEYS[key]}")
            key = C.CORRECTED_PERMKEYS[key]
        new, why = allowed_level(key, level)
        if why:
            if key in C.DISPUTED:
                notes.append(f"{key} {level}: rule says '{why}' but real roles disagree; left as asked")
            elif rank(new) > rank(level) and not allow_raise:
                errors.append(f"{key} {why}. Asked for {level}; {new} gives more access. "
                              f"Ask the user, then set {new} or use --allow-raise")
            else:
                notes.append(f"{key} {level} -> {new} ({why})")
                level = new
        notes += key_warnings(key)
        if key in perms and perms[key] != level:
            errors.append(f"{key} listed twice with {perms[key]} and {level}")
        perms[key] = level

    head = {k: role.get(k, d) for k, d in DEFAULTS.items()}
    for k in OPTIONAL:
        if role.get(k) not in (None, ""):
            head[k] = role[k]
    ct = str(head["centertype"])
    if ct.upper() in C.CENTERTYPE_ALIASES:
        head["centertype"] = C.CENTERTYPE_ALIASES[ct.upper()]
        notes.append(f"centertype {ct} -> {head['centertype']}")
    elif not ct.startswith("["):
        head["centertype"] = ct.upper()
    if "coreadminpermission" in head:
        notes.append("coreadminpermission: some accounts reject this field")
    name = role["name"]
    head["name"] = name if re.match(r"\d+\|", name) or name.startswith("[") else "1|" + name
    head.update(role.get("extra") or {})

    L = [f'<role scriptid="{esc(sid)}">']
    L += [f"  <{k}>{esc(head[k])}</{k}>" for k in sorted(head)]
    L.append("  <permissions>")
    for k in sorted(perms):
        L += ["    <permission>", f"      <permkey>{esc(k)}</permkey>",
              f"      <permlevel>{perms[k]}</permlevel>", "    </permission>"]
    L.append("  </permissions>")
    if role.get("recordrestrictions"):
        L.append("  <recordrestrictions>")
        for rr in role["recordrestrictions"]:
            L.append("    <recordrestriction>")
            L += [f"      <{k}>{esc(rr[k])}</{k}>" for k in sorted(rr) if rr[k] not in (None, "")]
            L.append("    </recordrestriction>")
        L.append("  </recordrestrictions>")
    L.append("</role>")
    xml = "\n".join(L) + "\n"
    e2, _ = check_role(xml)
    errors += [e for e in e2 if not any(e.split()[0] == x.split()[0].rstrip(":") for x in errors)]
    return sid, xml, errors, notes


# ---------------------------------------------------------------- check

def perm_list(root):
    return [((p.findtext("permkey") or "").strip(), (p.findtext("permlevel") or "").strip(),
             p.findtext("restriction")) for p in root.findall("./permissions/permission")]


def check_role(text, project=None):
    """Return (errors, warnings). Never changes anything."""
    err, warn = [], []
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        return [f"XML is not well-formed: {e}"], warn
    if root.tag != "role":
        return check_script(root)
    sid = root.get("scriptid") or ""
    if not re.fullmatch(r"customrole[a-z0-9_]*", sid):
        err.append(f"scriptid '{sid}' must start with customrole, lowercase/digits/underscore")
    if len(sid) > 40:
        err.append(f"scriptid is {len(sid)} characters; maximum is 40")
    for f in ("centertype", "name"):
        if not (root.findtext(f) or "").strip():
            err.append(f"<{f}> is required")
    ct = (root.findtext("centertype") or "").strip()
    if ct and not ct.startswith("[") and ct not in C.VALID_CENTERTYPES:
        (warn if ct in C.OBSERVED_CENTERTYPES else err).append(
            f"centertype {ct} is not in the CLI list")
    for f, allowed in (("employeerestriction", C.EMPLOYEE_RESTRICTIONS),
                       ("subsidiaryoption", C.SUBSIDIARY_OPTIONS),
                       ("tfarequired", C.TFA_REQUIRED), ("tfaduration", C.TFA_DURATIONS)):
        v = (root.findtext(f) or "").strip()
        if v and v not in allowed:
            err.append(f"{f} '{v}' is not allowed")
    parent = (root.findtext("parentrolescriptid") or "").strip()
    if parent == "ADMINISTRATOR":
        warn.append("parent role is ADMINISTRATOR; prefer a smaller role")
    elif parent and parent not in STANDARD_ROLES and not parent.startswith("["):
        warn.append(f"parent role {parent} is not in the CLI's standard role list")
    for rr in root.iter("recordrestriction"):
        s, r = (rr.findtext("segment") or ""), (rr.findtext("restriction") or "")
        if s not in C.RECORD_SEGMENTS:
            (warn if re.match(r"\[|-?\d+$", s) else err).append(f"recordrestriction segment '{s}' is not in the CLI list")
        if r not in C.RECORD_RESTRICTIONS:
            err.append(f"recordrestriction '{r}' is not allowed (omit the block for no restriction)")
    seen = {}
    for key, level, restr in perm_list(root):
        if not key or not level:
            err.append(f"permission without permkey or permlevel: {key or '(no key)'}")
            continue
        if level not in C.LEVEL_ORDER:
            err.append(f"{key}: invalid level '{level}'")
            continue
        if key in C.CORRECTED_PERMKEYS:
            err.append(f"{key} was renamed to {C.CORRECTED_PERMKEYS[key]}")
        else:
            warn += key_warnings(key)
        new, why = allowed_level(key, level)
        if why and key in C.DISPUTED:
            warn.append(f"{key} {level}: rule says '{why}' but real roles disagree; confirm with project:validate")
        elif why:
            tag = " (RAISES access)" if rank(new) > rank(level) else ""
            err.append(f"{key} {why}; has {level}, suggest {new}{tag}")
        if restr is not None:
            if not restr.strip():
                err.append(f"{key} has an empty <restriction>")
            elif restr.strip() not in C.PERMISSION_RESTRICTIONS:
                err.append(f"{key}: restriction '{restr.strip()}' must be VIEWANDEDIT or EDIT")
        if key in seen:
            same = "same level" if seen[key] == level else f"levels {seen[key]} and {level}"
            err.append(f"{key} appears more than once ({same})")
        seen.setdefault(key, level)
        if project and key.startswith("[") and "appid=" not in key:
            m = re.search(r"scriptid=([\w.]+)", key)
            if m and not in_project(project, m.group(1)):
                warn.append(f"{m.group(1)} is not in the project's Objects or manifest.xml")
    return err, warn


def in_project(src, sid):
    src = Path(src)
    if any(src.glob(f"Objects/**/{sid}.xml")):
        return True
    mf = src / "manifest.xml"
    return mf.exists() and bool(re.search(rf">\s*{re.escape(sid)}\s*<", mf.read_text("utf-8")))


def check_script(root):
    """Script XML: flag risky deployment settings."""
    deps = list(root.iter("scriptdeployment"))
    if not deps:
        return [f"root element is <{root.tag}>; expected <role> or a script"], []
    warn = []
    for d in deps:
        i = d.get("scriptid", "?")
        if (d.findtext("runasrole") or "").strip().upper() == "ADMINISTRATOR":
            warn.append(f"{i} runs as ADMINISTRATOR; use a dedicated least-privilege role")
        if (d.findtext("allroles") or "").strip() == "T":
            warn.append(f"{i} is open to all roles; list only the roles that need it")
    return [], warn


# ---------------------------------------------------------------- fix

def mask_comments(text):
    return re.sub(r"<!--.*?-->|<!\[CDATA\[.*?\]\]>", lambda m: " " * len(m.group()), text, flags=re.S)


def fix_role(text, allow_raise=False, sort=False):
    """Edit only what is wrong. Return (new_text, changes, undecided).
    Raises ValueError when a safe edit is not possible."""
    before = perm_list(ET.fromstring(text))
    masked = mask_comments(text)
    blocks = list(re.finditer(r"<permission>.*?</permission>", masked, re.S))
    if len(blocks) != len(before):
        raise ValueError("could not match every <permission>; fix this file by hand")
    changes, undecided, edits, expected = [], [], [], []
    seen = {}
    for m in blocks:
        s, body = m.start(), m.group()
        km = re.search(r"<permkey>\s*(.*?)\s*</permkey>", body, re.S)
        lm = re.search(r"<permlevel>\s*(.*?)\s*</permlevel>", body, re.S)
        if not km or not lm:
            raise ValueError("a <permission> has no readable permkey/permlevel; fix it by hand")
        key, level = km.group(1), lm.group(1)
        nk = C.CORRECTED_PERMKEYS.get(key, key)
        nl = level
        new, why = allowed_level(nk, level) if level in C.LEVEL_ORDER else (level, None)
        if why:
            if nk in C.DISPUTED:
                undecided.append(f"{nk} {level}: rule disputed, not changed")
            elif rank(new) > rank(level) and not allow_raise:
                undecided.append(f"{nk} {level} -> {new} would RAISE access; needs --allow-raise")
            else:
                nl = new
        rm = re.search(r"\s*<restriction\s*/>|\s*<restriction>(.*?)</restriction>", body, re.S)
        rval = (rm.group(1) or "").strip() if rm else ""
        sig = (nl, rval)
        if nk in seen:
            if seen[nk] == sig:
                i = s
                while i > 0 and text[i - 1] in " \t":
                    i -= 1
                if i > 0 and text[i - 1] == "\n":
                    i -= 1
                edits.append((i, m.end(), ""))
                changes.append(f"removed identical duplicate {nk}")
                continue
            undecided.append(f"{nk} appears twice with different settings; not changed")
        seen.setdefault(nk, sig)
        if nk != key:
            edits.append((s + km.start(1), s + km.end(1), nk))
            changes.append(f"renamed {key} -> {nk}")
        if nl != level:
            edits.append((s + lm.start(1), s + lm.end(1), nl))
            changes.append(f"{nk} {level} -> {nl} ({why})")
        if rm and not rval:
            edits.append((s + rm.start(), s + rm.end(), ""))
            changes.append(f"removed empty <restriction> on {nk}")
        expected.append((nk, nl, rval))
    out = text
    for a, b, rep in sorted(edits, reverse=True):
        out = out[:a] + rep + out[b:]
    if sort:
        out, did = sort_perms(out)
        if did:
            changes.append("sorted permissions")
    after = [(k, l, (r or "").strip()) for k, l, r in perm_list(ET.fromstring(out))]
    if sorted(after) != sorted(expected):
        raise ValueError("safety check failed: permissions would change unexpectedly; nothing written")
    return out, changes, undecided


def sort_perms(text):
    masked = mask_comments(text)
    m = re.search(r"<permissions>(.*)</permissions>", masked, re.S)
    if not m:
        return text, False
    if masked[m.start(1):m.end(1)] != text[m.start(1):m.end(1)]:
        return text, False  # comments inside: leave order alone
    blocks = re.findall(r"<permission>.*?</permission>", m.group(1), re.S)
    key = lambda b: re.search(r"<permkey>\s*(.*?)\s*</permkey>", b, re.S).group(1)
    ordered = sorted(blocks, key=key)
    if ordered == blocks:
        return text, False
    it = iter(ordered)
    inner = re.sub(r"<permission>.*?</permission>", lambda _: next(it), m.group(1), flags=re.S)
    return text[:m.start(1)] + inner + text[m.end(1):], True


# ---------------------------------------------------------------- commands

def cmd_lookup(a):
    q = a.query.lower()
    words = re.findall(r"\w+", q)
    hits = []
    for k, e in PERMS.items():
        hay = (k + " " + " ".join(e["names"])).lower()
        if q in hay or all(w in hay for w in words):
            hits.append(k)
    legacy = C.CORRECTED_PERMKEYS.get(a.query.strip().upper())
    if legacy:
        print(f"{a.query.upper()} is an old name. Use {legacy}")
        if legacy not in hits:
            hits.insert(0, legacy)
    if not hits:
        pool = {n.lower(): k for k, e in PERMS.items() for n in e["names"] + [k]}
        hits = [pool[n] for n in difflib.get_close_matches(q, pool, 5, 0.6)]
        print("No exact match." + (" Closest:" if hits else ""))
    for k in hits[:a.limit]:
        e, rule = PERMS[k], []
        if k in C.FIXED_LEVEL: rule.append(f"only {C.FIXED_LEVEL[k]}")
        if k in C.VIEW_ONLY: rule.append("only VIEW")
        if k in C.FULL_ONLY: rule.append("only FULL")
        elif k in C.EDIT_REJECTED: rule.append("rejects EDIT")
        if k in C.DISPUTED: rule.append("rule disputed")
        if k in C.FEATURE_GATED: rule.append(f"needs {C.FEATURE_GATED[k]}")
        if k in C.SENSITIVE: rule.append("sensitive")
        print(f"{k} | {' / '.join(e['names']) or '(no display name)'} | {'; '.join(rule) or '-'} | {','.join(e['sources'])}")
    if len(hits) > a.limit:
        print(f"... {len(hits) - a.limit} more; use --limit")
    return 0 if hits else 1


def cmd_build(a):
    spec = json.loads(Path(a.spec).read_text("utf-8"))
    roles = spec if isinstance(spec, list) else [spec]
    bad = 0
    for r in roles:
        sid, xml, errors, notes = build_xml(r, a.allow_raise)
        for n in notes:
            print(f"  note: {n}")
        if errors:
            bad = 1
            print(f"NOT written: {sid or r.get('name')}")
            for e in errors:
                print(f"  error: {e}")
            continue
        path = Path(a.out) / f"{sid}.xml"
        if path.exists() and not a.overwrite:
            bad = 1
            print(f"NOT written: {path} exists (use --overwrite)")
            continue
        atomic_write(path, xml)
        print(f"wrote {path}")
    return bad


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return f.read()


def cmd_check(a):
    text = read(a.xml)
    if a.fix:
        try:
            if ET.fromstring(text).tag != "role":
                raise ValueError("--fix works on role files only")
            new, changes, undecided = fix_role(text, a.allow_raise, a.sort)
        except (ValueError, ET.ParseError) as e:
            print(f"NOT written: {e}")
            return 1
        target = a.out or a.xml
        if new != text or a.out:
            atomic_write(target, new)
        print(f"{len(changes)} change(s) -> {target}")
        for c in changes:
            print(f"  changed: {c}")
        for u in undecided:
            print(f"  needs a decision: {u}")
        text = new
    err, warn = check_role(text, a.project)
    for e in err:
        print(f"  error: {e}")
    for w in warn:
        print(f"  warning: {w}")
    print(f"{len(err)} error(s), {len(warn)} warning(s)")
    return 1 if err else 0


def cmd_review(a):
    root = ET.fromstring(read(a.xml))
    if root.tag != "role":
        print("not a role file")
        return 1
    ps = perm_list(root)
    count = {l: sum(1 for p in ps if p[1] == l) for l in reversed(C.LEVEL_ORDER)}
    print(f"{root.get('scriptid')}: {len(ps)} permissions; " + ", ".join(f"{k} {v}" for k, v in count.items() if v))
    parent = (root.findtext("parentrolescriptid") or "").strip()
    if parent:
        print(f"parent role: {parent} (may add permissions not listed here)")
    sens = [f"{k} {l}" for k, l, _ in ps if k in C.SENSITIVE and l != "NONE"]
    admi = [f"{k} {l}" for k, l, _ in ps if k.startswith("ADMI_") and k not in C.SENSITIVE and l in ("EDIT", "FULL")]
    full = [k for k, l, _ in ps if l == "FULL" and not k.startswith("ADMI_") and k not in C.SENSITIVE]
    for title, items in (("Sensitive - justify each", sens), ("Other setup access at EDIT/FULL", admi),
                         ("Other FULL - can EDIT or CREATE do the job?", full)):
        print(f"{title}: {len(items)}")
        for i in items[:a.limit]:
            print(f"  {i}")
        if len(items) > a.limit:
            print(f"  ... {len(items) - a.limit} more; use --limit")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("lookup"); p.add_argument("query"); p.add_argument("--limit", type=int, default=20)
    p = sub.add_parser("build"); p.add_argument("spec"); p.add_argument("--out", default=".")
    p.add_argument("--allow-raise", action="store_true"); p.add_argument("--overwrite", action="store_true")
    p = sub.add_parser("check"); p.add_argument("xml"); p.add_argument("--fix", action="store_true")
    p.add_argument("--out"); p.add_argument("--sort", action="store_true")
    p.add_argument("--allow-raise", action="store_true"); p.add_argument("--project")
    p = sub.add_parser("review"); p.add_argument("xml"); p.add_argument("--limit", type=int, default=30)
    a = ap.parse_args()
    return {"lookup": cmd_lookup, "build": cmd_build, "check": cmd_check, "review": cmd_review}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
