#!/usr/bin/env python3
"""Runs the Playwright suites and fails if any check fails.
   python3 tests/run_all.py                 every suite (regression + features + standalone smoke)
   python3 tests/run_all.py regression      the original regression set (run.sh)
   python3 tests/run_all.py features        feature suites (all.sh)
   python3 tests/run_all.py modules         suites of the later modules (budget table, search, client invoices, enquiries, ...)
   python3 tests/run_all.py <name> [...]    only the named suites, e.g. run_all.py up_test th_test
   APP_HTML=/path/to/app.html python3 tests/run_all.py    test another copy of the app (e.g. a new artifact export)
Each suite prints PASS/FAIL lines and ends with "N / M" (or "errors []" / "BAD []" for the audit / layout sweeps)."""
import os, re, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
REGRESSION = ['bk_test', 'sheetsync_test', 'sync_test', 'inv_test', 'modal_test', 'cp_test', 'bc_test', 'save_test', 'audit', 'report_test_src']
FEATURES = ['tc_test','tc_dup_test','home_test', 'reopen_test', 'noreload_test', 'move_test', 'up_test', 'up_sheet_test', 'lay_test', 'th_test']
# later modules; they run against the same app (sample store) and seed their own made-up data where needed
MODULES = ['fix_openfix_test', 'fix_engine_test', 'fix_rforms_test', 'fix_rmisc_test', 'fix_budact_test', 'fix_save_test',
           'fix_money_test', 'fix_backups_test', 'fix_billsend_test', 'fix_billmoney_test', 'fix_budtab_test',
           'fix_vendors_test', 'fix_merge_test', 'fix_sales_test', 'fix_rbudget_test', 'fix_rinv_test',
           'fix_rsync_test', 'fix_rmerge_test', 'coedit_test', 'fdjump_test', 'drvroot_test', 'gtab_test',
           'gmenq_test', 'pick_test', 'bsearch_test', 'paynow_test', 'tfix_test', 'enq_test', 'enqsave_test',
           'aimail_test', 'assign_test', 'bulk_test', 'sandbox_test', 'morning_test', 'gmail_test', 'irep_test',
           'irset_test', 'dirty_test', 'invsave_test', 'invarch_test', 'redesign_mobud_test', 'redesign_refund_test',
           'multiuser_test', 'ui_uisearch_test', 'ui_uiedit_test', 'ui_uisave_test']
SMOKE = ['standalone_smoke']
GROUPS = {'regression': REGRESSION, 'features': FEATURES, 'modules': MODULES, 'smoke': SMOKE}
args = sys.argv[1:] or ['all']
suites = []
for a in args:
    suites += GROUPS.get(a) or ([a[:-3] if a.endswith('.py') else a] if a != 'all' else REGRESSION + FEATURES + MODULES + SMOKE)
failed = []
for s in suites:
    t0 = time.time()
    p = subprocess.run([sys.executable, os.path.join(HERE, s + '.py')], capture_output=True, text=True, timeout=1200)
    out = p.stdout + p.stderr
    try:  # the full output of each suite, kept with the screenshots (CI uploads tests/out when a job fails)
        os.makedirs(os.path.join(HERE, 'out', 'logs'), exist_ok=True); open(os.path.join(HERE, 'out', 'logs', s + '.txt'), 'w', encoding='utf-8').write(out)
    except OSError: pass
    fails = [l for l in out.splitlines() if l.startswith('FAIL')]
    debug = [l[:2000] for l in out.splitlines() if l.startswith('DEBUG')]
    counts = re.findall(r'(\d+) ?/ ?(\d+)\s*$', out, re.M)
    ok = p.returncode == 0 and not fails and 'Traceback' not in out
    if counts:
        a, b = counts[-1]; ok = ok and a == b
    if s == 'audit': ok = ok and 'errors []' in out
    if s == 'lay_test': ok = ok and 'BAD []' in out
    if s == 'noreload_test': ok = ok and out.count('[True,') == 2 and ' closed True None' in out
    summary = (counts[-1][0] + '/' + counts[-1][1]) if counts else ''
    print(('ok   ' if ok else 'FAIL ') + s.ljust(18) + summary.ljust(10) + '%5.0fs' % (time.time() - t0), flush=True)
    if not ok:
        failed.append(s)
        # where a crash happened in the suite itself (the last lines are usually Playwright internals)
        where = [l for l in out.splitlines() if l.strip().startswith('File ') and os.sep + 'tests' + os.sep in l and 'site-packages' not in l]
        print('\n'.join(('    ' + l) for l in (debug + fails + where[-2:] + (out.strip().splitlines()[-6:] if 'Traceback' in out else []) or out.strip().splitlines()[-15:])))
print('\nALL PASSED' if not failed else '\nFAILED: ' + ', '.join(failed))
sys.exit(1 if failed else 0)
