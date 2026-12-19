"""Build colab/download_batch.ipynb (version 3) from scripts/common.py and scripts/acquire.py.

The notebook carries an exact copy of the two scripts, so what runs in Colab is what
tests/test_acquire.py checks. Run:  python colab/build_notebook.py
"""
from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [md("""# Step 1 downloads: open access + the files you download by hand (version 3)

Part of **sota-review-system**. Runs in Google Colab, in Google's cloud. It never asks for your UdeA password.

**What it does each time you run it (Runtime > Run all):**
1. **Open access:** downloads the legal free copy (Unpaywall, OpenAlex) of every document on the study's list, and the public files of the institutions (grey literature).
2. **Your files:** takes every PDF in Drive > `SOTA reviews/_inbox`, recognises which document of the list it is (DOI, publisher file name or title), renames it (`Author_Year_short-title.pdf`) and moves it to the study's `documents/` folder. PDFs from other studies stay in `_inbox`.
3. **What is left:** shows the documents still to download by hand, most important first, each with a **UdeA** link (opens through the proxy) and a **DOI** link. The same list is saved in `logs/manual_download_list.md`.

**Your part, on the phone:** open the links in your own Chrome, download each PDF into the phone folder *SOTA reviews*, then select all the files > Send > Drive > `SOTA reviews/_inbox`. Run this notebook again. Repeat as you like; nothing is downloaded twice.

**Last cell:** only when you have finished, at hand-over: closes the list (whatever is left is recorded as *not retrieved*)."""),
         code("""# 1. Install (a few seconds)
!pip -q install pymupdf requests
!mkdir -p /content/sota"""),
         code("""# 2. Connect your Google Drive
from google.colab import drive
drive.mount('/content/drive')"""),
         code("""# 3. Settings
RUN_FOLDER = '/content/drive/MyDrive/SOTA reviews/2026-12-18_digital-product-passport'  # the study
INBOX_FOLDER = '/content/drive/MyDrive/SOTA reviews/_inbox'   # where you send the PDFs from the phone
EMAIL = 'pmayaduque@gmail.com'   # Unpaywall and OpenAlex ask for a contact address
PAUSE_SECONDS = 3                # pause between downloads

# Only for a test: used when the study has no logs/screening.csv yet (the search agent writes it).
PILOT_ITEMS = [
    '10.1007/s43615-025-00690-5',
    '10.1007/s41207-026-01096-x',
    'https://www.sciencedirect.com/science/article/pii/S0923474826000834',
    'https://www.sciencedirect.com/science/article/pii/S0969698926005102',
    '10.1007/s44498-026-00029-9',   # open access: should download by itself
]"""),
         code("%%writefile /content/sota/common.py\n" + (ROOT / "scripts/common.py").read_text()),
         code("%%writefile /content/sota/acquire.py\n" + (ROOT / "scripts/acquire.py").read_text()),
         code(r"""# 4. Run: open access, your files, what is left
import sys, importlib, html
from pathlib import Path
from IPython.display import HTML, display
sys.path.insert(0, '/content/sota')
import common, acquire
importlib.reload(common); importlib.reload(acquire)

RUN, INBOX = Path(RUN_FOLDER), Path(INBOX_FOLDER)
INBOX.mkdir(parents=True, exist_ok=True)
paths = common.run_paths(RUN)
if not paths['screening'].exists():
    if not PILOT_ITEMS:
        raise SystemExit('This study has no logs/screening.csv yet: the search agent writes it first.')
    rows = [{'record_id': f'P{i}', 'source': 'pilot', 'decision': 'included', 'rank': str(i),
             'download_status': 'to_download',
             'doi': it if it.startswith('10.') else '', 'url': '' if it.startswith('10.') else it}
            for i, it in enumerate(PILOT_ITEMS, 1)]
    common.write_csv(paths['screening'], rows, common.CSV_COLUMNS['screening'])
    print('Test list created from PILOT_ITEMS.')

print('1) Open access ...')
oa = acquire.open_access(RUN, EMAIL, PAUSE_SECONDS)
print(f"   downloaded {len(oa['downloaded'])}, no free copy {len(oa['not_found'])}, free copy not obtained {len(oa['blocked'])}")
for n in oa['downloaded']:
    print('   +', n)

print('2) Your files in _inbox ...')
res = acquire.intake(RUN, INBOX, EMAIL)
for m in res['moved']:
    print(f"   + {m['file']}  ->  {m['renamed_to']}   ({m['how']})")
for m in res['already_in_study']:
    print(f"   = {m['file']}: already in the study, moved to _inbox/already_in_study")
for m in res['left_in_inbox']:
    print(f"   ? {m['file']}: {m['reason']} (left in _inbox)")

ml = acquire.manual_list(RUN)
st = acquire.status(RUN)
print('3) Status:', st['by_status'], '| downloaded by route:', st['downloaded_by_route'])
items = ml['items']
rows_html = ''.join(
    f"<li>{html.escape(i['title'] or i['doi'] or i['record_id'])} "
    f"<small>({html.escape(i['year'])})</small> "
    + (f"<a href='{html.escape(i['udea_link'])}' target='_blank'>UdeA</a> " if i['udea_link'] else '')
    + (f"<a href='{html.escape(i['doi_link'])}' target='_blank'>DOI</a>" if i['doi_link'] else '')
    + '</li>' for i in items)
display(HTML(f"<h3>Download by hand: {len(items)}</h3><ol>{rows_html}</ol>" if items
             else '<h3>Nothing left to download by hand.</h3>'))"""),
         code("""# 5. ONLY at hand-over, when you have finished downloading by hand
CLOSE_ACQUISITION = False   # change to True and run this cell
if CLOSE_ACQUISITION:
    out = acquire.close(RUN)
    print('Closed. Not retrieved:', len(out['not_retrieved']), '| documents in the study:', out['bibliography_rows'])
else:
    print('Not closed: set CLOSE_ACQUISITION = True when you have finished.')""")]

nb = nbf.v4.new_notebook()
nb["cells"] = cells
nb["metadata"] = {"colab": {"name": "download_batch_v3.ipynb"},
                  "kernelspec": {"name": "python3", "display_name": "Python 3"}}
nbf.write(nb, ROOT / "colab/download_batch.ipynb")
print("ok")
