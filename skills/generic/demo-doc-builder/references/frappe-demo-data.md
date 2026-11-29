# Taking screenshots of a Frappe / ERPNext app without touching real data

Lessons from real runs. Follow them every time.

1. **Never screenshot a real site.** Create a throwaway site, install the app, seed demo data, drop the site afterwards.

   ```bash
   bench new-site demo-doc.localhost --db-root-password <root pw> --admin-password admin --mariadb-user-host-login-scope='%'
   bench --site demo-doc.localhost install-app <app> && bench --site demo-doc.localhost migrate
   ```
2. **Skip the setup wizard**, otherwise every page is "Get Started":
   `update \`tabInstalled Application\` set is_setup_complete=1;` and `System Settings.setup_complete = 1`, then `clear_cache`.
3. **`bench start` serves only the default site.** With `serve_default_site` and `default_site` set, every Host header
   (and `X-Frappe-Site-Name`) is answered by the default site. Serve the demo site on its own port:
   `bench --site demo-doc.localhost serve --port 9100` and shoot `http://localhost:9100`.
4. **The scheduler of the shared bench also runs for the demo site.** Demo records can trigger real jobs (for example a
   job that syncs sessions with an external service). Drop the demo site as soon as you have the shots.
5. **Login for screenshots** with a plain form fill and Enter on the password field; selectors on Frappe v16 are
   `#login_email` and `#login_password` (the button selector changes between versions).
6. **v16 URLs**: `/app/...` redirects to `/desk/...`. Wait for `domcontentloaded`, not `load` (socket.io polling never settles).
7. **Seed through the app's own functions**, not raw inserts, so list screens show what real data produces
   (for example child tables that a list query joins on).
8. **Users for access demos**: create a second user and log in with a second browser context (`contexts` in the plan).
9. **Run tests only on the throwaway site.** A test that calls a data-migrating function can move files on disk that a
   database rollback cannot undo.
10. **A data-scrubbing `after_migrate` hook** (common on UAT / local copies) blanks Password fields on every migrate.
    Enter secrets again after migrating, or keep them out of the page being documented.
11. Pixelate QR codes, API keys, tokens, e-mail addresses and phone numbers before use (`annotate.py` `pixelate`).
12. **No throwaway site?** (no database root password) Use the development site, but seed only fictional records, log every one in a
    manifest, save the settings pages you change, and tear it all down afterwards: `templates/frappe_seed_teardown.py`. Name everything
    `Demo ...` and `demo.<role>@example.com`, and filter list views by that prefix in the URL
    (`/app/<doctype>?name=%5B%22like%22%2C%22Demo%25%22%5D`) so real rows never appear.
13. **Do not run the product's tests on that site between seeding and shooting.** Tests commonly reset Single doctypes (settings pages) and
    wipe the demo configuration. If it happens, re-apply the demo settings and shoot again.
14. **Run seed and teardown scripts with `templates/frappe_run.py`**, not through `bench console`. The console reads piped lines as separate cells:
    a multi-line function, a variable set on the first line (`STEPS`) or `exec(..., globals())` can fail with `NameError`, and the first line can be lost.
    The runner does `frappe.init`, `frappe.connect` and `exec` with an explicit namespace: `python frappe_run.py <site> seed.py users,core,slots`
    from the `sites` folder with the bench's Python. Print lines that start with `RES` and grep for them: the output also holds warnings.
15. **Starting and stopping the dev server**: first check that nothing listens on the port (`lsof -nP -iTCP:8000 -sTCP:LISTEN`). If something does, it is
    someone else's server: use another port or ask. Otherwise run `bench --site <site> serve --port 8000` in the background, note its pid, wait for
    `/api/method/ping`, and stop that pid only. The same goes for Redis: never `redis-cli shutdown` a server you did not start. Never use `pkill -f <pattern>` or `pgrep -f <pattern> | xargs kill`: the pattern also matches your own shell command and kills it (exit code 144).
16. **If bench prints "Redis Queue ... connection refused"**, start the redis servers the bench is configured for
    (`redis-server config/redis_cache.conf --daemonize yes`, same for `redis_queue.conf`) and try again.
17. **Selectors**: a form field is `[data-fieldname=<fieldname>]`; use that in `targets` so annotation boxes land on the right field. A Select field is set with the
    step `{"select": [selector, value]}`. A custom search box needs a fill, a wait and a click on its first option.
18. **Some forms render blank in a headless shot** (a script error in that doctype's form). Do not fight it: show a list view, an error log or a table instead.
19. **Show an e-mail the product queued**: read the Email Queue row, parse its MIME message, write the HTML part to a file and screenshot it with a `file://` base.
    Check recipients and any colleague lists before using it.
20. **Dates**: make seed dates relative to today so slots and bookings are in the future when you shoot, and say "as at <date>" in the document.
21. **Scripted login**: use the form login of a demo user. If you must use an API key for the administrator to shoot, create it for the shoot and remove it afterwards.
22. **Background jobs need a worker.** A button that only queues a job (bulk create, send, sync) does nothing until a worker runs, and the next
    steps find no data. Start a worker for that queue only (`bench --site <site> worker --queue long`), not all queues, so old jobs and emails do not fire.
    Wait for the job to finish before shooting the result. A job id may be de-duplicated for a while, so delete what a failed take created before the next take.
23. **A slow first load is normal on a dev site.** A desk page can take 10 seconds to reach `load` and 30 seconds when a service is down. Wait for
    `domcontentloaded`, allow a navigation timeout of 45 seconds, and check both Redis servers are running before a long shoot (they stop between sessions).
24. **Mirror the real site's configuration, not its data.** When the document must match UAT or production, read the live settings through the API
    (read only, with the key the owner gave you for that purpose), set the demo site to the same service names, policies and wording, and say in the
    document that the screens come from a demo copy of that setup. Do not create or change records on a shared site unless the owner asks, and when
    they do: dry run first, skip password and key fields, skip site-specific ids (for example a WhatsApp number id), and read the result back.
25. **Lists fill themselves with real people.** Host chips, link drop-downs, search lists, "Assigned To" and linked-record cards show real names and
    work emails even when the seed is fictional. Hide or rewrite them before shooting (see `security-and-privacy.md`, "Real data inside auto-filled lists").
26. **No database root password and an existing empty site.** `bench new-site` is out, so check what the site holds (students, company, workflow) and whether the
    apps are current. Take a backup first (`bench --site <site> backup`), run `bench --site <site> migrate --skip-failing` (patches of apps that are newer than the
    site fail and are skipped), then expect the leftovers of a half-installed site: a Custom Field on `Company` that points at a DocType of an uninstalled app makes
    every `Company` insert fail with "Module import failed for ..." (delete the field after checking `frappe.db.exists('DocType', options)`), a missing `Warehouse Type`
    `Transit`, and the setup wizard on every page (`update \`tabInstalled Application\` set is_setup_complete=1` and System Settings `setup_complete`).
    Create a company with the abbreviation the seed expects. Say in the hand-over that the site was changed and where the backup is.
27. **Seed scripts guard their site name** on purpose. Do not edit the guard: run a retargeted copy from your build folder, only after you have shown that the site holds
    nothing. Remove the config flags the guard needs (`allow_tests`) and any `mute_emails` you set when you are done. `bench remove-config` does not exist, edit `site_config.json`.
28. **Shoot a flow that changes data with one harness.** Follow the product in the order a person would, reset first, and write the target boxes while the page is on
    screen (see `templates/docshots_harness.example.js`): boxes in image pixels need no scroll arithmetic, `{"box": [shot, n]}` in annotate.py uses them as they are,
    a `Range` over a text node gives the exact span of one sentence inside a popup, and pictures that need two states are shot as pieces and stacked afterwards
    (`templates/make_final.example.py`). Shoot a state that exists only mid-flow (a matched pair, a pending request) before the action that consumes it.
29. **Stacked pictures must stay short.** A stack of three full pages is three slides tall and spills over two extra pages. Crop each piece to a band around its target.
30. **Frappe desk selectors that bit.** Link-field options are `ul[role=listbox]:visible div[role=option]`. A form can carry two buttons named Actions (custom tools and
    workflow): use `.page-actions button.btn-primary:visible:has-text("Actions")`, not `nth`. A search for `Ria` matches `Maria`: type the full name. A list view
    keeps the last filter: pass one in the url. Leaving a new, unsaved form raises a prompt: accept it (`page.on('dialog', d => d.accept())`) or the navigation is cancelled.
31. **Give the demo login the roles the screens check**, and ask whether a missing button is missing for the demo user or for everyone. In one app it was missing for
    everyone, because a custom page's template passed a `user` key that Frappe's website context overwrites with the username string, so the browser saw no roles.
    That is a product bug to report, not a screenshot to fake.
32. **Run `templates/frappe_preflight.py` before creating or submitting anything.** It lists what could send a real e-mail, WhatsApp or SMS, which
    credentials are still stored, the server scripts and custom permissions on the DocTypes you touch, naming counters and waiting jobs.
    A local copy of a live site can still hold working integration credentials after a data-scrubbing hook. Switch outgoing channels off for
    the test, remember the old values, and restore them.
33. **The target site may not behave like your copy.** Server scripts live in the database and run only where `server_script_enabled` is set. With it
    off, an enabled DocType Event script makes the event fail ("Server Scripts are disabled") rather than being skipped. Compare the scripts on the
    target (read only), set the flag locally when the target runs them, and put the flag back afterwards. A web server reads the flag when it
    starts: restart your own server after changing it.
34. **Inside server scripts some Python is blocked** (for example `str.format`). A branch of an old script can therefore end in a code error only when
    it is reached. Test each refusal, not just the success.
35. **Custom DocPerm replaces the DocType's own permissions.** A role added in a DocType JSON has no effect on a site that has custom permissions for
    that DocType. A row at permission level 1 or higher grants no access to the document. Check with `frappe.has_permission(doctype, "write", user=...)`
    and by signing in as that role.
36. **A hidden button is not a server check.** Call the whitelisted method as a developer could, with the wrong document type or state.
37. **Submitting documents queues jobs.** Note whether the queue was empty before the test. If only your jobs are there afterwards, purge them
    (`bench --site <site> purge-jobs`) before any worker can send them. A worker that is already running takes them at once, so switch channels off first.
38. **Naming counters stay advanced after you delete demo records** when the site uses Document Naming Rules or a shared series. Note the counters
    before seeding and set back only a counter that still equals the last number you created.
39. **Date fields in desk dialogs**: `cur_dialog.set_value('<field>', 'yyyy-mm-dd')`, then blur the input to close the date picker.
40. **A copied document keeps real links.** `frappe.copy_doc` of a real invoice or payment keeps its contact person, contact display,
    phone, email, address and bank account. Clear them or set demo records, then check the form and its print view before shooting.
41. **Deleting demo records may need Redis.** `frappe.delete_doc` of some ERPNext records (reconciliation runs, submitted documents) queues
    jobs and fails with "Redis Queue ... connection refused" after the stack is stopped. Start the two Redis servers (item 16), delete, stop them.
    Delete child logs before their parent run.
