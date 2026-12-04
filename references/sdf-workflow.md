# SDF Workflow & Reference for Custom Roles

Supporting detail for deploying custom roles via the SuiteCloud Development
Framework. Read the relevant section when the task touches it.

## SuiteCloud CLI commands

```bash
suitecloud account:setup                                  # link an auth/account
suitecloud object:list --type customrole                  # list roles in account
suitecloud object:import --type customrole --scriptid customrole_ap_officer
suitecloud object:import --type customrole --scriptid ALL # import every role
suitecloud project:validate                               # dry-run check
suitecloud project:deploy                                 # push to account: ask the user first
```

Project type is **ACCOUNTCUSTOMIZATION**. Roles live in `src/Objects/` and are
registered for deploy by `src/deploy.xml` (usually a `~/Objects/*` glob, so new
files are picked up automatically).

## Imported XML vs. deployable XML

When you `object:import` a role from NetSuite, custom-record permissions often
come back with an **empty** restriction tag:

```xml
<permkey>[scriptid=customrecord_x]</permkey>
<permlevel>VIEW</permlevel>
<restriction></restriction>      <!-- SDF will REJECT this on deploy -->
```

Before re-deploying an imported role, run
`python3 scripts/role_xml.py check <file> --fix` to strip those empty tags (and
catch any other drift). A `<restriction>` is only valid with a real value
(`VIEWANDEDIT` or `EDIT`); otherwise omit the element.

## Role configuration elements

| Element | Values | Notes |
|---------|--------|-------|
| `centertype` | `ACCOUNTCENTER`, `BASIC`, `ENGINEERCENTER`, `EXECUTIVE`, `HR`, `MARKETCENTER`, `PARTNERCENTER`, `PROJECTCENTER`, `SALESCENTER`, `SHIPPINGCENTER`, `STOREMANAGER`, `SUPPORTCENTER`, `SYSADMINCENTER`, or `[scriptid=custcenter_x]` | Classic Center = `BASIC`. `EMPLOYEE` appears in exported roles but not in the CLI list |
| `coreadminpermission` | `T`/`F` | core admin access (usually `F`) |
| `employeerestriction` | `NONE`, `DEFAULTTOOWN`, `OWNONLY`, `UNASSIGNED` | employee record scope |
| `employeeselectionunrestricted` | `T`/`F` | allow selecting any employee |
| `isinactive` / `issalesrole` / `issupportrole` | `T`/`F` | flags |
| `issinglesignononly` / `iswebserviceonlyrole` | `T`/`F` | access restrictions |
| `restrictbydevice` / `restricttimeandexpenses` | `T`/`F` | flags |
| `tfarequired` | `OFF`, `SMS` | 2FA |
| `tfaduration` | `0`, `4`, `6`, `8`, `12`, then multiples of 24 up to `744` | 2FA trust window, CLI list values |
| `subsidiaryoption` | `ALL`, `ALLACTIVE`, `OWN`, `SELECTED` | needs Subsidiaries feature |
| `subsidiaryviewingallowed` | `T`/`F` | needs Subsidiaries feature |
| `name` | text, `1\|` prefix | display name; escape `&`→`&amp;` |
| `parentrolescriptid` | standard role script id | inherits its permissions |

## Common parent role script IDs

`ACCOUNTANT`, `AP_CLERK`, `AR_CLERK`, `BOOKKEEPER`, `CEO`, `CFO`, `CONTROLLER`,
`EMPLOYEE_CENTER`, `SALES_MANAGER`, `SALES_PERSON`, `WAREHOUSE_MANAGER`.

Using a parent inherits all its permissions; you then add new permkeys or set a
permkey to `NONE` to remove an inherited one. **`parentrolescriptid` cannot be
changed via SDF on an existing role** — to change it, create a new scriptid.

## Record restrictions

Restrict a role's record visibility by segment:

```xml
<recordrestrictions>
  <recordrestriction>
    <restriction>OWNONLY</restriction>   <!-- DEFAULTTOOWN|OWNONLY|UNASSIGNED; omit the block for no restriction -->
    <segment>DEPARTMENT</segment>        <!-- DEPARTMENT|LOCATION|CLASS -->
  </recordrestriction>
</recordrestrictions>
```

Optional sub-elements: `viewingallowed` (`T`/`F` — see outside scope read-only),
`itemsrestricted` (`T`/`F`). Keep sub-elements alphabetical:
`itemsrestricted`, `restriction`, `segment`, `viewingallowed`.

| Restriction | Meaning |
|-------------|---------|
| `DEFAULTTOOWN` | defaults to own segment, can pick others |
| `OWNONLY` | only records in own segment |
| `UNASSIGNED` | only records with no segment set |

## Custom object permission keys

```xml
<permkey>[scriptid=customrecord_ice_budget]</permkey>                         <!-- custom record -->
<permkey>[type=customsegment, scriptid=cseg_project_budget]</permkey>        <!-- custom segment -->
<permkey>[appid=com.netsuite.xxx, scriptid=customrecord_xxx]</permkey>       <!-- SuiteApp record -->
```

Any custom record referenced in a permission **must exist in the target account
and be listed in `src/manifest.xml`** as a dependency, or deploy fails. The
permission level (and restriction, if any) for a custom record must be
consistent with how that record is defined.

## What cannot be set via role XML (configure in the NetSuite UI)

| Feature | Note |
|---------|------|
| Specific subsidiaries | `subsidiaryoption` can be set; the list behind `SELECTED` is not in the CLI role definition |
| Forms sublist | custom form preferences not in XML |
| Searches sublist | saved searches not in XML |
| Dashboard sublist | dashboard layout not in XML |

## Documentation
- Custom Role XML Definition — https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/SDFxml_762449695.html
- Generic Permission Values — https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/SDFxml_4221896102.html
- Custom Roles overview — https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_4718737174.html
