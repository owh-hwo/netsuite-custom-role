# netsuite-custom-role

Agent skill (Claude Code / Codex) for NetSuite custom roles in SuiteCloud Development Framework (SDF):
create, check, fix and review `customrole*.xml`, look up permkeys and permission levels, and design
least-privilege roles.

It merges an iCE in-house role skill with Oracle's `netsuite-sdf-roles-and-permissions`
(736 permkeys from SuiteCloud CLI 2025.2 metadata and Oracle's reference).

## Install

```bash
git clone --depth 1 https://github.com/owh-hwo/netsuite-custom-role.git
cp -R netsuite-custom-role ~/.claude/skills/netsuite-custom-role-xml   # Codex: ~/.codex/skills/
rm -rf ~/.claude/skills/netsuite-custom-role-xml/.git
```

The skill folder name must be `netsuite-custom-role-xml` (the `name` in `SKILL.md`).
If Oracle's `netsuite-sdf-roles-and-permissions` is installed, remove it: this skill replaces it.

## Use

```bash
python3 scripts/role_xml.py lookup <word>          # find permkeys
python3 scripts/role_xml.py check <file.xml>       # validate a role
python3 scripts/role_xml.py check <file.xml> --fix --out fixed.xml
python3 scripts/role_xml.py review <file.xml>      # least-privilege review
python3 tests/test_role_xml.py                     # tests
```

`--fix` never drops a permission it cannot parse and never raises an access level unless
`--allow-raise` is given.

## License

MIT (see `LICENSE`). Permission data from Oracle is under UPL 1.0 (`LICENSE-ORACLE-UPL.txt`).
