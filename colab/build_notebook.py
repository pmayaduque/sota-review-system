import nbformat as nbf
nb = nbf.v4.new_notebook()
md = nbf.v4.new_markdown_cell
code = nbf.v4.new_code_cell
cells = []
cells.append(md("""# Download a batch of papers to Google Drive (UdeA proxy)

Part of **sota-review-system** (step 1, downloads). Runs in Google Colab, in Google's cloud: nothing is saved on your phone.

**How to use (from your phone or computer):**
1. Open this notebook in Colab (in Drive: tap it, then *Open with Google Colaboratory*).
2. Check the list in cell 3 (`ITEMS`): DOIs or article links, up to 5 per batch.
3. Menu **Runtime > Run all**. Allow Colab to access your Google Drive when asked.
4. When cell 4 asks, type your **UdeA username and password**. They are read in a hidden field, used once to sign in to the proxy, and never saved or printed.
5. Wait for the summary. PDFs go to `documents/` in the run folder; the log goes to `logs/download_log.csv`.

**Rules built in:** at most one download every few seconds; files already in Drive are skipped (safe to re-run); if the proxy session expires the batch stops instead of signing in again.

**Note on subscription papers:** they are downloaded through your UdeA access for your personal, non-commercial research. Keep them private in your Drive and keep the pauses between downloads: heavy automated downloading through the proxy can get UdeA's access suspended."""))
cells.append(code("""# 1. Install the browser (about 1-2 minutes the first time)
!pip -q install playwright requests
!playwright install --with-deps chromium > /dev/null 2>&1
print('Browser ready')"""))
cells.append(code("""# 2. Connect your Google Drive
from google.colab import drive
drive.mount('/content/drive')"""))
cells.append(code("""# 3. Settings: edit the run folder and the batch here
RUN_FOLDER = '/content/drive/MyDrive/SOTA reviews/2026-12-18_digital-product-passport'

# Up to 5 items: a DOI (10.xxxx/...) or an article link (Springer, ScienceDirect, other publishers).
# Leave ITEMS empty to take the next 5 records marked 'to_download' in logs/screening.csv.
ITEMS = [
    '10.1007/s43615-025-00690-5',   # Springer, subscription (review paper, Circular Economy and Sustainability)
    '10.1007/s41207-026-01096-x',   # Springer, subscription (Euro-Mediterranean J. for Environmental Integration)
    'https://www.sciencedirect.com/science/article/pii/S0923474826000834',  # ScienceDirect, subscription (J. Engineering and Technology Management)
    'https://www.sciencedirect.com/science/article/pii/S0969698926005102',  # ScienceDirect, subscription (J. Retailing and Consumer Services)
    '10.1007/s44498-026-00029-9',   # Springer, open access (control: should always work)
]
BATCH_SIZE = 5
PAUSE_SECONDS = 5
PROXY_LOGIN = 'https://login.udea.lookproxy.com/login'
PROXY_SUFFIX = '.udea.lookproxy.com'"""))
cells.append(code(r'''# 4. Sign in and download
import csv, getpass, os, re, time, unicodedata
from datetime import datetime
from urllib.parse import urlparse, urlunparse, urljoin
import requests
from playwright.async_api import async_playwright

DOCS = os.path.join(RUN_FOLDER, 'documents')
LOGS = os.path.join(RUN_FOLDER, 'logs')
os.makedirs(DOCS, exist_ok=True); os.makedirs(LOGS, exist_ok=True)
LOG_FILE = os.path.join(LOGS, 'download_log.csv')
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0 Safari/537.36')

def proxify(url):
    """EZproxy host rewriting: www.sciencedirect.com -> www-sciencedirect-com.udea.lookproxy.com"""
    p = urlparse(url)
    host = p.netloc
    if host.endswith(PROXY_SUFFIX):
        return url
    return urlunparse(p._replace(scheme='https', netloc=host.replace('-', '--').replace('.', '-') + PROXY_SUFFIX))

def publisher_url(item):
    """DOI -> publisher article URL (unproxied); a URL is returned as it is."""
    if not item.startswith('10.'):
        return item
    r = requests.get('https://doi.org/' + item, allow_redirects=False, timeout=30)
    loc = r.headers.get('Location', '')
    m = re.search(r'linkinghub\.elsevier\.com/retrieve/pii/(\w+)', loc)
    if m:
        return 'https://www.sciencedirect.com/science/article/pii/' + m.group(1)
    return loc or ('https://doi.org/' + item)

def slug(text, n=6):
    t = unicodedata.normalize('NFKD', text or '').encode('ascii', 'ignore').decode()
    words = re.findall(r'[A-Za-z0-9]+', t.lower())
    return '-'.join(words[:n]) or 'untitled'

def file_name(meta):
    surname = slug((meta.get('author') or 'Anon').split(',')[0].split()[-1], 1).capitalize()
    year = (re.search(r'(19|20)\d\d', meta.get('date') or '') or [''])[0] or 'nd'
    return f"{surname}_{year}_{slug(meta.get('title'))}.pdf"

def next_from_screening(n):
    path = os.path.join(LOGS, 'screening.csv')
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8', newline='') as f:
        rows = [r for r in csv.DictReader(f) if r.get('download_status') == 'to_download']
    return [r.get('doi') for r in rows if r.get('doi')][:n]

def done_items():
    if not os.path.exists(LOG_FILE):
        return set()
    with open(LOG_FILE, encoding='utf-8', newline='') as f:
        return {r['item'] for r in csv.DictReader(f) if r['status'] == 'downloaded'}

def log(row):
    new = not os.path.exists(LOG_FILE)
    with open(LOG_FILE, 'a', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['time', 'item', 'status', 'file_name', 'doi', 'title', 'reason'])
        if new:
            w.writeheader()
        w.writerow(row)

async def meta_of(page):
    async def m(name):
        el = await page.query_selector(f'meta[name="{name}"]')
        return (await el.get_attribute('content')) if el else ''
    return {'title': await m('citation_title') or await page.title(), 'author': await m('citation_author'),
            'date': await m('citation_publication_date') or await m('citation_date') or await m('citation_online_date'),
            'doi': await m('citation_doi'), 'pdf': await m('citation_pdf_url')}

async def fetch_pdf(context, page, meta):
    candidates = []
    if meta.get('pdf'):
        candidates.append(meta['pdf'])
    for a in await page.query_selector_all('a[href]'):
        href = await a.get_attribute('href') or ''
        if re.search(r'(/content/pdf/|pdfft|/pdf/|\.pdf)', href, re.I):
            candidates.append(urljoin(page.url, href))
    seen = set()
    for url in candidates:
        url = proxify(url)
        if url in seen:
            continue
        seen.add(url)
        try:
            r = await context.request.get(url, timeout=90000)
            body = await r.body()
            if body[:4] == b'%PDF':
                return body, ''
        except Exception as e:  # try the next candidate
            last = str(e)
    return None, 'no downloadable PDF (viewer only, no access, or link left the proxy)'

async def main():
    items = [i for i in (ITEMS or next_from_screening(BATCH_SIZE)) if i][:BATCH_SIZE]
    skip = done_items()
    items = [i for i in items if i not in skip]
    if not items:
        print('Nothing to download: every item is already in Drive.')
        return
    user = input('UdeA username (without @udea.edu.co): ').strip()
    pw = getpass.getpass('UdeA password (hidden, not saved): ')
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(user_agent=UA, accept_downloads=True)
        page = await context.new_page()
        await page.goto(f'{PROXY_LOGIN}?url=https://link.springer.com', timeout=90000)
        await page.get_by_role('textbox', name='Usuario').fill(user)
        await page.get_by_role('textbox', name='Contraseña').fill(pw)
        await page.get_by_role('button', name='Iniciar Sesión').click()
        pw = None
        await page.wait_for_load_state('networkidle', timeout=90000)
        if 'login.udea.lookproxy.com/login' in page.url:
            print('Sign-in failed: check the username and password, then run this cell again.')
            await browser.close()
            return
        print('Signed in to the UdeA proxy.')
        summary = {'downloaded': 0, 'not_retrieved': 0}
        for item in items:
            row = {'time': datetime.now().isoformat(timespec='seconds'), 'item': item,
                   'status': 'not_retrieved', 'file_name': '', 'doi': item if item.startswith('10.') else '',
                   'title': '', 'reason': ''}
            try:
                url = proxify(publisher_url(item))
                await page.goto(url, timeout=90000, wait_until='domcontentloaded')
                await page.wait_for_timeout(3000)
                if 'login.udea.lookproxy.com/login' in page.url:
                    row['reason'] = 'proxy session expired: stopped (AQ-10)'
                    log(row); print('Proxy session expired. Run the cell again to sign in and continue.')
                    break
                meta = await meta_of(page)
                row['title'] = meta['title'][:200]
                row['doi'] = row['doi'] or meta['doi']
                pdf, reason = await fetch_pdf(context, page, meta)
                if pdf:
                    name = file_name(meta)
                    with open(os.path.join(DOCS, name), 'wb') as f:
                        f.write(pdf)
                    row.update(status='downloaded', file_name=name)
                else:
                    row['reason'] = reason
            except Exception as e:
                row['reason'] = f'error: {e}'[:300]
            log(row)
            summary[row['status']] += 1
            print(f"{row['status']:>14}  {row['file_name'] or row['reason']}  <- {item}")
            time.sleep(PAUSE_SECONDS)
        await browser.close()
    print('\nSummary:', summary)
    print('PDFs in:', DOCS)
    print('Log in:', LOG_FILE)

await main()'''))
nb['cells'] = cells
nb['metadata'] = {'colab': {'name': 'download_batch.ipynb'}, 'kernelspec': {'name': 'python3', 'display_name': 'Python 3'}}
nbf.write(nb, '/home/claude/sota-review-system/colab/download_batch.ipynb')
print('ok')
