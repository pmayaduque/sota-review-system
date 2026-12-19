import nbformat as nbf
nb = nbf.v4.new_notebook()
md = nbf.v4.new_markdown_cell
code = nbf.v4.new_code_cell
cells = []
cells.append(md("""# Download a batch of papers to Google Drive (UdeA proxy) - version 2

Part of **sota-review-system** (step 1, downloads). Runs in Google Colab, in Google's cloud: nothing is saved on your phone.

**How to use (from your phone or computer):**
1. Open this notebook in Colab (in Drive: tap it, then *Open with Google Colaboratory*).
2. Check the list in cell 3 (`ITEMS`): DOIs or article links, up to 5 per batch.
3. Menu **Runtime > Run all**. Allow Colab to access your Google Drive when asked.
4. When cell 4 asks, type your **UdeA username and password**. They are read in a hidden field, used once to sign in to the proxy, and never saved or printed.
5. Wait for the summary. PDFs go to `documents/` in the run folder; the log goes to `logs/download_log.csv`.

**Order of attempts:** (1) free legal open-access copy via Unpaywall/OpenAlex; (2) PDF through the UdeA proxy; (3) if the PDF link fails but the full text is visible, the full-text page is saved as PDF (`..._fulltext-page.pdf`); (4) anything else goes to `logs/manual_download_list.md` with a one-tap proxy link.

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
PROXY_SUFFIX = '.udea.lookproxy.com'
UNPAYWALL_EMAIL = 'pmayaduque@gmail.com'   # Unpaywall asks for a contact email"""))
cells.append(code(r"""# 4. Sign in and download (version 2)
import csv, getpass, os, re, time, unicodedata
from datetime import datetime
from urllib.parse import urlparse, urlunparse, urljoin, quote
import requests
from playwright.async_api import async_playwright

DOCS = os.path.join(RUN_FOLDER, 'documents')
LOGS = os.path.join(RUN_FOLDER, 'logs')
os.makedirs(DOCS, exist_ok=True); os.makedirs(LOGS, exist_ok=True)
LOG_FILE = os.path.join(LOGS, 'download_log.csv')
MANUAL_FILE = os.path.join(LOGS, 'manual_download_list.md')
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0 Safari/537.36')
FIELDS = ['time', 'item', 'status', 'route', 'file_name', 'doi', 'title', 'reason', 'proxy_link']
if os.path.exists(LOG_FILE):  # a log from version 1 has other columns: keep it aside
    with open(LOG_FILE, encoding='utf-8') as f:
        if f.readline().strip() != ','.join(FIELDS):
            os.replace(LOG_FILE, os.path.join(LOGS, 'download_log_v1.csv'))

def proxify(url):
    p = urlparse(url)
    if p.netloc.endswith(PROXY_SUFFIX):
        return url
    return urlunparse(p._replace(scheme='https', netloc=p.netloc.replace('-', '--').replace('.', '-') + PROXY_SUFFIX))

def publisher_url(item):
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
    return '-'.join(re.findall(r'[a-z0-9]+', t.lower())[:n]) or 'untitled'

def file_name(meta, suffix=''):
    a = meta.get('author') or 'Anon'
    a = a.split(',')[0] if ',' in a else a.split()[-1]
    surname = ''.join(w.capitalize() for w in slug(a, 4).split('-'))
    year = (re.search(r'(19|20)\d\d', meta.get('date') or '') or [''])[0] or 'nd'
    return f"{surname}_{year}_{slug(meta.get('title'))}{suffix}.pdf"

def crossref_meta(doi):
    try:
        m = requests.get('https://api.crossref.org/works/' + quote(doi), timeout=30).json()['message']
        a = (m.get('author') or [{}])[0]
        y = (m.get('issued', {}).get('date-parts') or [[None]])[0][0]
        return {'title': (m.get('title') or [''])[0], 'author': a.get('family', ''), 'date': str(y or ''), 'doi': doi}
    except Exception:
        return {'title': '', 'author': '', 'date': '', 'doi': doi}

def is_pdf(data):
    return data is not None and data[:4] == b'%PDF'

def open_access_pdf(doi):
    # Tier 1: free legal copy via Unpaywall, then OpenAlex.
    urls = []
    try:
        j = requests.get(f'https://api.unpaywall.org/v2/{quote(doi)}', params={'email': UNPAYWALL_EMAIL}, timeout=30).json()
        for loc in [j.get('best_oa_location')] + (j.get('oa_locations') or []):
            if loc and loc.get('url_for_pdf'):
                urls.append(loc['url_for_pdf'])
    except Exception:
        pass
    try:
        j = requests.get('https://api.openalex.org/works/doi:' + doi, timeout=30).json()
        for loc in [j.get('best_oa_location')] + (j.get('locations') or []):
            if loc and loc.get('is_oa') and loc.get('pdf_url'):
                urls.append(loc['pdf_url'])
    except Exception:
        pass
    for u in dict.fromkeys(urls):
        try:
            r = requests.get(u, headers={'User-Agent': UA}, timeout=60)
            if is_pdf(r.content):
                return r.content, u
        except Exception:
            continue
    return None, ''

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
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction='ignore')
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

async def try_pdf_links(context, page, meta):
    cands = [meta['pdf']] if meta.get('pdf') else []
    for a in await page.query_selector_all('a[href]'):
        href = await a.get_attribute('href') or ''
        if re.search(r'(/content/pdf/|pdfft|/pdf/|\.pdf)', href, re.I):
            cands.append(urljoin(page.url, href))
    for url in dict.fromkeys(proxify(c) for c in cands):
        try:
            r = await context.request.get(url, timeout=90000)
            body = await r.body()
            if is_pdf(body):
                return body
        except Exception:
            continue
    return None

async def has_full_text(page):
    # ScienceDirect: full text sits in #body; Springer: in .c-article-body / section[data-title]
    for sel in ['#body', 'div.c-article-body', 'section[data-title="Introduction"]']:
        el = await page.query_selector(sel)
        if el and len((await el.inner_text()).strip()) > 3000:
            return True
    return False

async def main():
    items = [i for i in (ITEMS or next_from_screening(BATCH_SIZE)) if i][:BATCH_SIZE]
    skip = done_items()
    items = [i for i in items if i not in skip]
    if not items:
        print('Nothing to download: every item is already in Drive.')
        return
    summary, manual = {}, []
    remaining = []
    # Tier 1: open access, no sign-in needed
    for item in items:
        if not item.startswith('10.'):
            remaining.append(item); continue
        pdf, src = open_access_pdf(item)
        if pdf:
            meta = crossref_meta(item)
            name = file_name(meta)
            open(os.path.join(DOCS, name), 'wb').write(pdf)
            log({'time': datetime.now().isoformat(timespec='seconds'), 'item': item, 'status': 'downloaded',
                 'route': 'open_access', 'file_name': name, 'doi': item, 'title': meta['title'][:200], 'reason': src})
            summary['downloaded (open access)'] = summary.get('downloaded (open access)', 0) + 1
            print(f'      downloaded  [open access] {name}')
            time.sleep(2)
        else:
            remaining.append(item)
    if not remaining:
        print('\nSummary:', summary); return
    # Tier 2: subscription through the UdeA proxy
    user = input('UdeA username (without @udea.edu.co): ').strip()
    pw = getpass.getpass('UdeA password (hidden, not saved): ')
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(user_agent=UA, accept_downloads=True)
        page = await context.new_page()
        await page.goto(f'{PROXY_LOGIN}?url=https://www.sciencedirect.com', timeout=90000)
        await page.get_by_role('textbox', name='Usuario').fill(user)
        await page.get_by_role('textbox', name='Contraseña').fill(pw)
        await page.get_by_role('button', name='Iniciar Sesión').click()
        pw = None
        await page.wait_for_load_state('networkidle', timeout=90000)
        if 'login.udea.lookproxy.com/login' in page.url:
            print('Sign-in failed: check the username and password, then run this cell again.')
            await browser.close(); return
        print('Signed in to the UdeA proxy.')
        for item in remaining:
            row = {'time': datetime.now().isoformat(timespec='seconds'), 'item': item, 'status': 'not_retrieved',
                   'route': 'proxy', 'file_name': '', 'doi': item if item.startswith('10.') else '',
                   'title': '', 'reason': '', 'proxy_link': ''}
            try:
                url = proxify(publisher_url(item))
                row['proxy_link'] = url
                await page.goto(url, timeout=90000, wait_until='domcontentloaded')
                try:
                    await page.wait_for_load_state('networkidle', timeout=30000)
                except Exception:
                    pass
                if 'login.udea.lookproxy.com/login' in page.url:
                    row['reason'] = 'proxy session expired: stopped (AQ-10)'
                    log(row); print('Proxy session expired. Run the cell again to sign in and continue.')
                    break
                title = await page.title()
                if 'challenge' in title.lower() or 'just a moment' in title.lower():
                    row['status'] = 'blocked_bot_check'
                    row['reason'] = 'publisher shows a bot check to cloud browsers: download it by hand'
                else:
                    meta = await meta_of(page)
                    row['title'] = meta['title'][:200]; row['doi'] = row['doi'] or meta['doi']
                    pdf = await try_pdf_links(context, page, meta)
                    if pdf:
                        name = file_name(meta)
                        open(os.path.join(DOCS, name), 'wb').write(pdf)
                        row.update(status='downloaded', route='proxy_pdf', file_name=name)
                    elif await has_full_text(page):
                        name = file_name(meta, '_fulltext-page')
                        await page.emulate_media(media='print')
                        await page.pdf(path=os.path.join(DOCS, name), format='A4', print_background=False)
                        row.update(status='downloaded', route='proxy_fulltext_page', file_name=name,
                                   reason='PDF link leaves the proxy; saved the full-text page as PDF')
                    else:
                        row['status'] = 'no_access'
                        row['reason'] = 'only the abstract is visible: UdeA may not subscribe to this journal'
            except Exception as e:
                row['reason'] = f'error: {e}'[:300]
            log(row)
            key = row['status'] if row['status'] != 'downloaded' else f"downloaded ({row['route']})"
            summary[key] = summary.get(key, 0) + 1
            print(f"{row['status']:>18}  {row['file_name'] or row['reason']}  <- {item}")
            if row['status'] != 'downloaded':
                manual.append(row)
            time.sleep(PAUSE_SECONDS)
        await browser.close()
    if manual:
        with open(MANUAL_FILE, 'a', encoding='utf-8') as f:
            f.write(f"\n## Batch {datetime.now():%Y-%m-%d %H:%M}\n\nOpen each link on your phone (signed in to UdeA), download the PDF and share it to the Drive folder `documents`.\n\n")
            for i, r in enumerate(manual, 1):
                f.write(f"{i}. {r['title'] or r['item']}: {r['proxy_link'] or r['item']} ({r['reason']})\n")
    print('\nSummary:', summary)
    print('PDFs in:', DOCS)
    print('Log:', LOG_FILE)
    if manual:
        print('Manual download list:', MANUAL_FILE)

await main()"""))
nb['cells'] = cells
nb['metadata'] = {'colab': {'name': 'download_batch.ipynb'}, 'kernelspec': {'name': 'python3', 'display_name': 'Python 3'}}
nbf.write(nb, '/home/claude/sota-review-system/colab/download_batch.ipynb')
print('ok')
