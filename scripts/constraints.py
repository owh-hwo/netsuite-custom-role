"""
constraints.py — SDF custom role permission constraints (single source of truth).

These are the permission keys whose accepted permlevel set differs from the
generic NONE/VIEW/EDIT/CREATE/FULL. If you deploy with the wrong level (or a
permkey NetSuite renamed internally), `suitecloud project:validate` rejects the
object. role_xml.py reads these tables to auto-correct before writing XML.

The key list itself is in references/permissions.json.
"""

VALID_LEVELS = {"NONE", "VIEW", "EDIT", "CREATE", "FULL"}

# Reject EDIT — deploy as FULL instead.
EDIT_REJECTED = {
    "ADMI_ACCOUNTING", "ADMI_ACCTPERIODS", "ADMI_ACCTSETUP",
    "ADMI_ALLOW_JS_HTML_UPLOAD", "ADMI_AUDITLOGIN", "ADMI_CAMPAIGNEMAIL",
    "ADMI_CAMPAIGNSETUP", "ADMI_ENTITYSTATUS", "ADMI_IMPORTCSVFILE",
    "ADMI_KPIREPORT", "ADMI_LOGIN_OAUTH", "ADMI_MANUFACTURING",
    "ADMI_MOBILE_ACCESS", "ADMI_PI_REMOVAL_CREATE", "ADMI_RESTWEBSERVICES",
    "ADMI_REVIEW_CUSTOM_GL_RUNS", "ADMI_SAVEDASHBOARD", "ADMI_SETUPCOMPANY",
    "ADMI_SETUPIMAGERESIZE", "ADMI_SS_SCHEDULING", "ADMI_TAXPERIODS",
    "ADMI_UPSELLSETUP", "ADMI_VICARIOUS_EMAILS", "ADMI_WEBSERVICES",
    "LIST_AUDITTRAIL", "LIST_OTHER_ADDRESS", "LIST_PUBLIC_TEMPLATE_CATEGORY",
    "REPO_SCHEDULE", "TRAN_AUTO_CASH",
}

# Subset of the above that ALSO rejects VIEW — only FULL is accepted.
FULL_ONLY = {"ADMI_ACCOUNTING", "ADMI_AUDITLOGIN", "LIST_AUDITTRAIL", "REPO_SCHEDULE"}

# Always deploy at this exact level regardless of what was requested.
FIXED_LEVEL = {
    "LIST_EXPORT": "CREATE",       # rejects VIEW/EDIT/FULL
    "LIST_FIND": "VIEW",           # rejects EDIT
    "REPO_ACCOUNTDETAIL": "VIEW",  # rejects FULL
    "REPO_RECONCILE": "VIEW",      # rejects EDIT/FULL
}

# Report/graph permissions are VIEW-only — they reject EDIT/CREATE/FULL
# ("Invalid permlevel reference key FULL for permkey REPO_X"). Cap them to VIEW
# (NONE is still allowed, to suppress an inherited perm). NOT every REPO_* is
# here: REPO_SCHEDULE (FULL_ONLY) and REPO_CUSTOMIZATION accept FULL, so list
# them explicitly rather than prefix-matching.
# NOTE: REPO_ANALYTICS and LIST_TABLEAU_WORKBOOK_EXPORT are deliberately NOT here
# — they reject VIEW too (see SPECIALTY_LEVEL below), so capping them to VIEW
# would still fail.
VIEW_ONLY = {
    "REPO_AMORTIZATION", "REPO_AP", "REPO_AR",
    "REPO_BALANCESHEET", "REPO_BOOKINGS", "REPO_DEFERREDEXPENSE",
    "REPO_FINANCIALS", "REPO_GL", "REPO_INVENTORY", "REPO_MARKETING",
    "REPO_NONPOSTING", "REPO_PANDL", "REPO_PURCHASEORDER", "REPO_PURCHASES",
    "REPO_QUOTA", "REPO_REMINDEREMPLOYEE", "REPO_RETURNAUTH", "REPO_SALES",
    "REPO_SALESORDER", "REPO_SALES_PARTNER", "REPO_SALES_PROMO", "REPO_SFA",
    "REPO_SNAPSHOTLEAD", "REPO_TAX", "REPO_TIME", "REPO_TRAN",
    "REPO_TRIALBALANCE",
    "GRAP_AP", "GRAP_AR", "GRAP_EXP", "GRAP_INC", "GRAP_NETWORTH",
}

# Permkeys some matrices/exports use that NetSuite actually rejects — the value
# is the permkey SDF accepts. (left = wrong/legacy, right = deploy.)
CORRECTED_PERMKEYS = {
    "LIST_INVENTORY": "LIST_INVCOSTTEMPLATE",
    "LIST_MRP": "LIST_MATERIALREQUIREMENTSPLAN",
    "LIST_TAXRECORDS": "LIST_TAXITEM",
    "LIST_UNITSTYPE": "LIST_UNIT",
    "TRAN_ALLOCATION": "TRAN_ALLOCSCHEDULE",
    "TRAN_FULFILLORD": "TRAN_SALESORDFULFILL",
    "TRAN_INVCAPPRV": "TRAN_CUSTINVCAPPRV",
    "TRAN_INVCSALESORD": "TRAN_SALESORDINVOICE",
    "TRAN_PURCHORDREC": "TRAN_PURCHORDRECEIVE",
    "TRAN_TRANSFERORD": "TRAN_TRNFRORD",
    "TRAN_TRANSFERORDAPPRV": "TRAN_TRNFRORDAPPRV",
    "TRAN_VENDRTN": "TRAN_VENDAUTHRETURN",
    "TRAN_VENDRTNAUTHAPPRV": "TRAN_VENDAUTHAPPRV",
}

# Permkeys that only EXIST when a specific feature/edition is enabled in the
# target account. They are real, spellable permkeys (and may carry a level
# constraint above), but `project:validate` rejects them as
# 'Invalid "permkey" reference key' on any account where the feature is OFF.
# They are NOT remapped or auto-dropped — they're valid where the feature is on.
# role_xml.py emits a warning when a spec includes one so you can drop it for a
# target account that lacks the feature (esp. when generating a broad/all-perms
# "admin-equivalent" role). Value = the feature/edition the key depends on.
FEATURE_GATED = {
    "LIST_AUDITTRAIL": "Audit Trail / System Notes",
    "LIST_BULK_PROCESSING": "Bulk Processing",
    "LIST_GIFT_CERTIFICATE": "Gift Certificates",
    "LIST_INSTALLMENT_PAYMENT_LINKS": "Installments / Payment Instruments",
    "LIST_OTHER_ADDRESS": "Other Addresses (custom address forms)",
    "TRAN_ORDRESV": "Order Reservations / Inventory Commitment",
}

# Specialty permissions whose ACCEPTED permlevel is account/feature-specific and
# does NOT follow the usual ladder: this account rejects BOTH VIEW and FULL for
# them ("Invalid permlevel reference key VIEW/FULL for permkey X") — only an
# intermediate level (CREATE/EDIT) applies, and only when the underlying feature
# (SuiteAnalytics Workbook / Tableau) is provisioned. There is no level safe to
# pick blind, so for a broad/all-permissions "admin-equivalent" role just DROP
# them and add them in the UI if actually needed. role_xml.py warns (does not
# auto-drop) so narrow roles that intentionally include one still build.
SPECIALTY_LEVEL = {
    "REPO_ANALYTICS": "SuiteAnalytics Workbook (rejects VIEW and FULL)",
    "LIST_TABLEAU_WORKBOOK_EXPORT": "Tableau Workbook Export (rejects VIEW and FULL)",
}

# The ONLY values SDF accepts for <centertype> (from the CLI's bundled
# sdf_metadata/list/role_centertype.xml). Anything else fails local validation
# with: Invalid "centertype" reference key "X". Note there is NO "CLASSIC" — the
# UI's "Classic Center" maps to BASIC.
VALID_CENTERTYPES = {
    "ACCOUNTCENTER", "BASIC", "ENGINEERCENTER", "EXECUTIVE", "HR",
    "MARKETCENTER", "PARTNERCENTER", "PROJECTCENTER", "SALESCENTER",
    "SHIPPINGCENTER", "STOREMANAGER", "SUPPORTCENTER", "SYSADMINCENTER",
}

# Friendly/UI names -> the SDF reference key they actually deploy as.
CENTERTYPE_ALIASES = {
    "CLASSIC": "BASIC",            # UI "Classic Center"
    "CLASSICCENTER": "BASIC",
    "ACCOUNTING": "ACCOUNTCENTER",
    "ACCOUNTINGCENTER": "ACCOUNTCENTER",
}


# Level rules above that disagree with roles exported from a real account.
# Nobody has confirmed which side is right, so `check` warns and --fix never
# changes these. Confirm with `suitecloud project:validate`.
DISPUTED = {"LIST_FIND", "REPO_RECONCILE", "ADMI_ACCOUNTING", "REPO_SCHEDULE",
            "REPO_ANALYTICS"}

# low -> high, from the CLI's generic_permission_level.xml
LEVEL_ORDER = ["NONE", "VIEW", "CREATE", "EDIT", "FULL"]

# From the CLI's sdf_metadata/list (2025.2.1). EMPLOYEE is not in that list but
# appears in exported roles, so it only gets a warning.
OBSERVED_CENTERTYPES = {"EMPLOYEE"}
PERMISSION_RESTRICTIONS = {"VIEWANDEDIT", "EDIT"}
EMPLOYEE_RESTRICTIONS = {"NONE", "DEFAULTTOOWN", "UNASSIGNED", "OWNONLY"}
RECORD_RESTRICTIONS = {"DEFAULTTOOWN", "UNASSIGNED", "OWNONLY"}
RECORD_SEGMENTS = {"CLASS", "DEPARTMENT", "LOCATION"}
SUBSIDIARY_OPTIONS = {"ALL", "ALLACTIVE", "OWN", "SELECTED"}
TFA_REQUIRED = {"OFF", "SMS"}
TFA_DURATIONS = {"0", "4", "6", "8", "12"} | {str(h) for h in range(24, 745, 24)}

# Powerful permissions: always named in the least-privilege review.
SENSITIVE = {
    "ADMI_MANAGEUSERS", "ADMI_MANAGEROLES", "ADMI_ENABLEFEATURES",
    "ADMI_CUSTOMSCRIPT", "ADMI_KEYS", "ADMI_SECRETS", "ADMI_SETUPCOMPANY",
    "ADMI_MANAGE_OAUTH_TOKENS", "ADMI_ACCTPERIODS", "ADMI_BACKUPEXPORT",
    "LIST_EMPLOYEE_CONFIDENTIAL", "LIST_PAYCHECK", "TRAN_MANAGEPAYROLL",
    "TRAN_PAYROLLRUN", "TRAN_JOURNALAPPRV", "TRAN_VENDPYMTAPPRV",
}
