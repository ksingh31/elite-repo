"""Company Drive folder (module drvroot). usage: python3 tests/drvroot_test.py [app.html]
1. Folder reachable: saving uses the company folder; the old backup folder's sub-folders are renamed
   (Sales -> Enquiries, Company -> Company records) and moved into it; nothing else is touched.
2. Folder not shared with this account: saving falls back to the old folder, sub-folders are only renamed,
   and the Backups window explains what to ask for.
3. View-only access counts as not reachable."""
import sys, os
from playwright.sync_api import sync_playwright
T = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, T)
import paths
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
INIT = open(os.path.join(T, 'mock_init.js')).read()
F = 0
def check(c, msg, extra=''):
    global F
    print(('ok   ' if c else 'FAIL ') + msg + (('  ' + str(extra)) if not c and extra else ''))
    if not c: F += 1

# mode: 'ok' | 'missing' | 'viewonly'. Old folder holds Sales, Company, Budget sheets and one movable-refused folder.
WRAP = r'''(()=>{window.__upd=[];const MODE=window.__drMode;
const u=window.claude.use;window.claude.use=n=>u(n).then(x=>{if(n!=='mcp')return x;return {callTool:async(s,t,i)=>{
  if(s==='Google Drive'&&t==='get_file_metadata'){window.__calls.push([s,t,i]);
    if(MODE==='missing')throw {code:'tool_error',message:'Requested entity was not found.'};
    return {payload:{id:i.fileId,capabilities:{canAddChildren:MODE!=='viewonly'}}};}
  if(s==='Google Drive'&&t==='search_files'&&/mimeType = 'application\/vnd.google-apps.folder'/.test(i.query)&&!/title =/.test(i.query)){window.__calls.push([s,t,i]);
    const par=(i.query.match(/parentId = '([^']*)'/)||[])[1];window.__oldSeen=par;
    return {payload:{files:[{id:'F-SALES',title:'Sales',capabilities:{canEdit:true,canMoveItemWithinDrive:true}},
      {id:'F-CO',title:'Company',capabilities:{canEdit:true,canMoveItemWithinDrive:true}},
      {id:'F-BUD',title:'Budget sheets',capabilities:{canEdit:true,canMoveItemWithinDrive:true}},
      {id:'F-LOCK',title:'Someone else',capabilities:{canEdit:false,canMoveItemWithinDrive:false}}]}};}
  if(s==='Google Drive'&&t==='update_file'){window.__calls.push([s,t,i]);window.__upd.push(i);return {payload:{id:i.fileId}};}
  return x.callTool(s,t,i);}};});})();'''

def run(b, mode):
    ctx = b.new_context(viewport={'width': 1300, 'height': 900})
    ctx.add_init_script('window.__drMode=' + repr(mode) + ';')
    ctx.add_init_script(INIT); ctx.add_init_script(WRAP)
    pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('file://' + APP + '#budget')
    pg.wait_for_function("window.__dr && window.__dr.state() !== 'checking'", timeout=20000)
    pg.wait_for_timeout(300)
    return ctx, pg, errs

with sync_playwright() as p:
    b = p.chromium.launch()
    html = open(APP, encoding='utf-8').read()
    import re
    ADMIN = re.search(r"let BACKUP_FOLDER='([^']+)'", html).group(1)
    OLD = re.search(r"OLD_BACKUP_FOLDER='([^']+)'", html).group(1)
    check(ADMIN != OLD, 'company folder and old folder are different ids')

    ctx, pg, errs = run(b, 'ok')
    check(pg.evaluate('window.__dr.state()') == 'ok', 'reachable: state ok')
    check(pg.evaluate('window.__dr.root()') == ADMIN, 'reachable: saving uses the company folder')
    check(pg.evaluate('window.__oldSeen') == OLD, 'only the old backup folder is listed for the tidy-up')
    up = {u['fileId']: u for u in pg.evaluate('window.__upd')}
    check(up.get('F-SALES', {}).get('title') == 'Enquiries' and up['F-SALES'].get('parentId') == ADMIN, 'Sales renamed Enquiries and moved', up)
    check(up.get('F-CO', {}).get('title') == 'Company records' and up['F-CO'].get('parentId') == ADMIN, 'Company renamed Company records and moved', up)
    check(up.get('F-BUD', {}).get('parentId') == ADMIN and 'title' not in up['F-BUD'], 'Budget sheets moved, name kept', up)
    check('F-LOCK' not in up, 'a folder Drive will not let us move is left alone', up)
    check(not any(c[1] in ('trash_file', 'delete_file') for c in pg.evaluate('window.__calls')), 'nothing trashed')
    pg.evaluate("openBackups&&openBackups()") if pg.evaluate("typeof openBackups==='function'") else None
    pg.wait_for_timeout(300)
    a = pg.evaluate("(()=>{const x=document.querySelector('#bkwhere a.bk-wa');return x?[x.textContent,x.href]:null})()")
    if a: check('Estimates' in a[0] and a[1].endswith(ADMIN), 'Backups window links the company folder', a)
    check(not pg.evaluate("!!document.querySelector('.dr-warn')"), 'no warning when the folder is reachable')
    check(not errs, 'no page errors', errs); ctx.close()

    ctx, pg, errs = run(b, 'missing')
    check(pg.evaluate('window.__dr.state()') == 'noaccess', 'not shared: state noaccess')
    check(pg.evaluate('window.__dr.root()') == OLD, 'not shared: saving falls back to the old folder')
    up = {u['fileId']: u for u in pg.evaluate('window.__upd')}
    check(up.get('F-SALES', {}).get('title') == 'Enquiries' and 'parentId' not in up['F-SALES'], 'not shared: Sales renamed only, not moved', up)
    check(not any('parentId' in u for u in up.values()), 'not shared: nothing moved', up)
    w = pg.evaluate("(()=>{const x=document.querySelector('.dr-warn');return x?x.textContent:''})()")
    has_where = pg.evaluate("!!document.querySelector('#bkwhere')")
    if has_where: check('admin@elitecraftbuilders.com' in w and 'Editor' in w, 'not shared: Backups window says what to ask for', w)
    check(not errs, 'no page errors', errs); ctx.close()

    ctx, pg, errs = run(b, 'viewonly')
    check(pg.evaluate('window.__dr.state()') == 'noaccess' and pg.evaluate('window.__dr.root()') == OLD, 'view-only access: falls back to the old folder')
    check(not errs, 'no page errors', errs); ctx.close()
    b.close()
print('drvroot: ' + ('ALL PASSED' if not F else '%d FAILED' % F))
sys.exit(1 if F else 0)
