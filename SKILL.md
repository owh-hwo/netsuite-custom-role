---
name: netsuite-custom-role-xml
description: >-
  Create, edit, check, fix and review NetSuite custom roles and permissions for
  SuiteCloud Development Framework (SDF). Use this to build customrole*.xml, find
  or verify a permkey (ADMI_, LIST_, REGT_, REPO_, TRAN_, GRAP_), choose a
  permlevel, fix SDF validation errors on a role, turn a permission matrix into
  role XML, set a parent role or record restrictions, design a least-privilege or
  integration role, or review a script deployment's run-as role and audience.
  Triggers on "custom role", "customrole", "permkey", "permlevel", "SDF role",
  "role XML", "run as role", "least privilege", "สิทธิ์", "สร้าง role", "ตรวจ role".
license: Includes material from Oracle netsuite-sdf-roles-and-permissions (UPL 1.0)
---

# NetSuite Custom Roles and Permissions

Run commands from this skill's folder. Python 3 only, nothing to install.

| Need | Command |
|---|---|
| Find a permkey | `python3 scripts/role_xml.py lookup "pay bills"` |
| Build a role | `python3 scripts/role_xml.py build spec.json --out <project>/src/Objects` |
| Check a role or script XML | `python3 scripts/role_xml.py check <file> --project <project>/src` |
| Fix a role | `python3 scripts/role_xml.py check <file> --fix` |
| Review least privilege | `python3 scripts/role_xml.py review <file>` |

Do not read `references/permissions.json` whole (736 keys). Use `lookup`.

## Build a role

1. List what the role must do. For common jobs and departments, read
   `references/permission-index.md`.
2. Find every permkey with `lookup`. Never guess or shorten one.
3. Pick the lowest level that works.
4. Write a spec like `assets/role_spec.example.json`, then run `build`.
   It will not overwrite a file unless given `--overwrite`.
5. Run `check`, then `review`. Show the user every note, error and sensitive key.

| Level, low to high | Allows |
|---|---|
| `NONE` | Nothing. Removes a permission inherited from the parent role |
| `VIEW` | Read and search |
| `CREATE` | Add records, not change existing ones |
| `EDIT` | Add and change records |
| `FULL` | Everything, including delete. Needs a reason |

## Fix a role

`--fix` edits only what is wrong. It renames old permkeys, removes empty
`<restriction>` tags and identical duplicates, and lowers levels SDF rejects.
Use `--out` to write a separate copy. `--sort` reorders permissions (optional).

It does not:
- raise access, unless the user agrees and you add `--allow-raise`
- choose between duplicates with different settings
- change unknown permkeys or the disputed keys below
- write anything if a permission would be lost

## Rules to know

- **Custom objects:** write `[scriptid=customrecord_x]`, not `customrecord_x`.
  They must exist in the project or its `manifest.xml`.
- **scriptid:** starts with `customrole`, lowercase, at most 40 characters.
- **Permission `<restriction>`:** `VIEWANDEDIT` or `EDIT`. Never empty.
- **Level limits and renamed keys:** see `scripts/constraints.py`.
- **Feature-gated keys:** valid only if the account has the feature. Drop them if not.
- **Disputed keys:** `LIST_FIND`, `REPO_RECONCILE`, `ADMI_ACCOUNTING`,
  `REPO_SCHEDULE`, `REPO_ANALYTICS`. The original rules and exported roles
  disagree. The script only warns. Confirm with `project:validate`.
- **Unknown permkey warning:** may be a typo or a newer key. Confirm it, do not delete it.

## Script deployments and integration roles

- Do not run production scripts as Administrator. Make a small dedicated role.
- Avoid `<allroles>T</allroles>`. List the roles that need access.
- A REST integration role usually needs `ADMI_RESTWEBSERVICES`, a login
  permission (`ADMI_LOGIN_OAUTH` or `ADMI_LOGIN_OAUTH2`) and only the record
  permissions it uses.

## What to report

For each recommendation give the exact permkey, the level, why that level is
enough, related permissions it may need, and anything not confirmed against the
project. Say clearly when something is a guess.

## Safety

- Never show passwords, tokens or keys.
- Ask when the target account, scope or impact is unclear.
- Passing `check` does not prove a deploy will work. Run
  `suitecloud project:validate` next.
- **Never run `project:deploy` without the user's explicit yes for that account.**

## Files

- `references/sdf-workflow.md`: SDF commands, role fields, limits
- `references/permission-index.md`: permissions by job and department
- `references/permissions.json`: merged permkey list with sources
- `scripts/role_xml.py`, `scripts/constraints.py`: tool and rules
- `tests/test_role_xml.py`: run with `python3 tests/test_role_xml.py`
- `LICENSE-ORACLE-UPL.txt`: license for the Oracle material
