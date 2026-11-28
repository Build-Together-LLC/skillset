# Read-only checks to run BEFORE creating or submitting test documents on a Frappe site. It changes nothing and prints no secrets.
#   cd <bench>/sites && source ../env/bin/activate
#   PREFLIGHT_USERS=demo.a@example.com,demo.b@example.com python <skill>/templates/frappe_run.py <site> <skill>/templates/frappe_preflight.py "Sales Order,Delivery Note"
# STEPS (the third argument) is the list of DocTypes the test touches. Every output line starts with RES.
# Read the WARN lines: they are the things that make a test send a real message, behave differently from the target site,
# or fail for a reason that has nothing to do with the feature.
import os

import frappe

doctypes = [d.strip() for d in STEPS if d.strip()]  # noqa: F821  (given by frappe_run.py)


def say(kind, *parts):
    print("RES", kind, *parts)


def attempt(label, fn):
    try:
        fn()
    except Exception as e:  # a missing app or a stopped service must not hide the other checks
        say("skip", label, type(e).__name__, str(e)[:160])


def outbound():
    muted = frappe.conf.get("mute_emails")
    mails = frappe.get_all("Email Account", filters={"enable_outgoing": 1}, pluck="name")
    say("WARN" if mails and not muted else "ok", "outgoing e-mail accounts:", len(mails), "| mute_emails:", bool(muted))
    for doctype, label in (("WhatsApp Account", "active"), ("SMS Settings", "")):
        if not frappe.db.exists("DocType", doctype):
            continue
        if doctype == "SMS Settings":
            url = frappe.db.get_single_value(doctype, "sms_gateway_url")
            say("WARN" if url else "ok", "SMS gateway set:", bool(url))
        else:
            rows = frappe.get_all(doctype, filters={"status": "Active"}, pluck="name")
            say("WARN" if rows else "ok", f"{doctype} {label}:", len(rows))
    stored = frappe.db.sql("select distinct doctype from `__Auth` where doctype not in ('User') order by doctype", pluck=True)
    say("WARN" if stored else "ok", "records holding stored credentials (a scrub hook may not clear them):", stored)


def per_doctype():
    enabled = bool(frappe.get_common_site_config().get("server_script_enabled"))
    say("info", "server_script_enabled:", enabled)
    for dt in doctypes:
        if not frappe.db.exists("DocType", dt):
            say("WARN", "no such DocType:", dt)
            continue
        scripts = frappe.get_all("Server Script", filters={"reference_doctype": dt, "disabled": 0}, fields=["name", "script_type", "doctype_event"])
        for s in scripts:
            # with server scripts switched off, an enabled event script raises on that event: it is not skipped
            say("WARN", dt, "server script:", s.name, "|", s.script_type, s.doctype_event, "|", "runs here" if enabled else "BLOCKS the event here")
        for kind, filters in (("Client Script", {"dt": dt, "enabled": 1}), ("Webhook", {"webhook_doctype": dt, "enabled": 1}),
                              ("Notification", {"document_type": dt, "enabled": 1}), ("Workflow", {"document_type": dt, "is_active": 1})):
            rows = frappe.get_all(kind, filters=filters, pluck="name")
            if rows:
                say("WARN" if kind in ("Webhook", "Notification") else "info", dt, kind + ":", rows)
        custom = frappe.get_all("Custom DocPerm", filters={"parent": dt}, fields=["role", "permlevel", "read", "write", "submit"], order_by="permlevel, role")
        if custom:
            say("WARN", dt, "has custom permissions: the permission rows in the DocType JSON are IGNORED on this site")
            for p in custom:
                say("info", "  ", p.role, "level", p.permlevel, "read", p.read, "write", p.write, "submit", p.submit)
        rules = frappe.get_all("Document Naming Rule", filters={"document_type": dt, "disabled": 0}, fields=["name", "prefix", "counter"])
        meta = frappe.get_meta(dt)
        say("info", dt, "naming:", meta.autoname, "| naming rules (note the counters before seeding):", [(r.prefix, r.counter) for r in rules])


def users():
    for email in [u.strip() for u in os.environ.get("PREFLIGHT_USERS", "").split(",") if u.strip()]:
        if not frappe.db.exists("User", email):
            say("WARN", "no such user:", email)
            continue
        say("info", email, "roles:", sorted(r for r in frappe.get_roles(email) if r not in ("All", "Guest")))
        for dt in [x for x in doctypes if frappe.db.exists("DocType", x)]:
            can = {p: bool(frappe.has_permission(dt, p, user=email)) for p in ("read", "write", "submit")}
            say("info" if can["read"] else "WARN", "  ", dt, can)


def jobs():
    from frappe.utils.background_jobs import get_queues

    count = sum(1 for q in get_queues() for job in q.jobs if job.kwargs.get("site") == frappe.local.site)
    say("WARN" if count else "ok", "jobs already waiting for this site (check again before purging after the test):", count)


for _label, _fn in (("outbound", outbound), ("doctypes", per_doctype), ("users", users), ("jobs", jobs)):
    attempt(_label, _fn)
