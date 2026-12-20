"""Build colab/download_batch.ipynb (version 4) from scripts/common.py, pdf_tools.py and acquire.py.

The notebook carries an exact copy of the scripts, so what runs in Colab is what the tests check.
Version 4 runs once (AQ-27): open access, then it waits for the researcher's files and takes each
one as it arrives, until the researcher presses Stop or nothing is left. The coordinator closes the
acquisition; the notebook never does. Run:  python colab/build_notebook.py
"""
from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [md("""# Step 1 downloads (version 4): run it once

Part of **sota-review-system**. Runs in Google Colab, in Google's cloud. It never asks for your UdeA password.

**Runtime > Run all, once.** The notebook then:
1. downloads the legal free copy of every document on the study's list (Unpaywall, OpenAlex, repository pages) and the institutions' public files, plus the SJR journal table;
2. shows what is left to download by hand, in two groups: **A** subscription (UdeA link) and **B** free copy listed but not obtained (direct link);
3. **waits for your files**: send the PDFs from your phone or computer to Drive > `SOTA reviews/_inbox`. Every few seconds it takes the new files, recognises them (publisher file name, DOI, title), renames them and files them in the study. Each file is reported: recognised, already in the study, or **not recognised** with the reason;
4. makes every file readable and transferable: OCR when the text layer is missing or garbled; files over 10 MB are compressed and, if needed, also saved in parts (pages are never renumbered).

**When you have sent everything, press Stop (■) on the running cell.** It writes the summary for Claude and finishes. It also finishes by itself when nothing is left to download. You do not run anything else: Claude closes the acquisition and continues."""),
         code("""# 1. Install (about a minute)
!pip -q install pymupdf requests ocrmypdf
!apt-get -qq install -y tesseract-ocr tesseract-ocr-spa ghostscript > /dev/null
!mkdir -p /content/sota"""),
         code("""# 2. Connect your Google Drive
from google.colab import drive
drive.mount('/content/drive')"""),
         code("""# 3. Settings
RUN_FOLDER = '/content/drive/MyDrive/SOTA reviews/STUDY_FOLDER'  # the study (Claude fills this in)
INBOX_FOLDER = '/content/drive/MyDrive/SOTA reviews/_inbox'   # where you send the PDFs
EMAIL = 'you@example.org'   # Unpaywall and OpenAlex ask for a contact address
PAUSE_SECONDS = 3           # pause between downloads
CHECK_INBOX_EVERY = 20      # seconds between looks at _inbox
SJR_URL = 'https://www.scimagojr.com/journalrank.php?out=xls'  # SJR table, all journals, latest year"""),
         code("%%writefile /content/sota/common.py\n" + (ROOT / "scripts/common.py").read_text()),
         code("%%writefile /content/sota/pdf_tools.py\n" + (ROOT / "scripts/pdf_tools.py").read_text()),
         code("%%writefile /content/sota/acquire.py\n" + (ROOT / "scripts/acquire.py").read_text()),
         code(r"""# 4. Run once: open access, then your files as they arrive. Press Stop (■) when you have sent everything.
import sys, importlib, html, time
from pathlib import Path
from IPython.display import HTML, display
sys.path.insert(0, '/content/sota')
import common, pdf_tools, acquire
for m in (common, pdf_tools, acquire):
    importlib.reload(m)

RUN, INBOX = Path(RUN_FOLDER), Path(INBOX_FOLDER)
INBOX.mkdir(parents=True, exist_ok=True)
paths = common.run_paths(RUN)
if not paths['screening'].exists():
    raise SystemExit('This study has no logs/screening.csv yet: Claude writes it first.')

def prepare(names):
    for n in names:
        try:
            r = acquire.prepare_file(RUN, n)
            if r['ocr'] != 'not needed' or r['parts']:
                print(f"   ~ {n}: {r['ocr']}; {r['size_mb']} MB; parts: {len(r['parts'])}")
        except Exception as e:
            print(f"   ! {n}: could not prepare ({e.__class__.__name__}); Claude will handle it")

def show_list():
    ml = acquire.manual_list(RUN)
    def li(i):
        link = i['udea_link'] if i['group'] == 'A' and i['udea_link'] else i['doi_link']
        label = 'UdeA' if i['group'] == 'A' and i['udea_link'] else 'link'
        return (f"<li>{html.escape(i['title'] or i['doi'] or i['record_id'])} <small>({html.escape(i['year'])})</small> "
                + (f"<a href='{html.escape(link)}' target='_blank'>{label}</a>" if link else '') + '</li>')
    parts = []
    for g, head in (('A', 'A. Subscription (open the UdeA link)'), ('B', 'B. Free copy not obtained automatically')):
        items = [i for i in ml['items'] if i['group'] == g]
        if items:
            parts.append(f"<h4>{head}: {len(items)}</h4><ol>{''.join(li(i) for i in items)}</ol>")
    body = ''.join(parts) or '<h4>Nothing left to download by hand.</h4>'
    return ml, f"<h3>Still to download: {ml['to_download_by_hand']}</h3>{body}"

print('1) SJR journal table ...')
try:
    r = acquire._get(SJR_URL, EMAIL)
    if r.status_code == 200 and b'Quartile' in r.content[:2000]:
        paths['sjr'].write_bytes(r.content); print('   saved logs/sjr.csv')
    else:
        print(f'   not saved (HTTP {r.status_code}); Claude will note it')
except Exception as e:
    print(f'   not saved ({e.__class__.__name__}); Claude will note it')

print('2) Open access ...')
oa = acquire.open_access(RUN, EMAIL, PAUSE_SECONDS)
print(f"   downloaded {len(oa['downloaded'])}, no free copy {len(oa['not_found'])}, free copy not obtained {len(oa['blocked'])}")
prepare(oa['downloaded'])

ml, page = show_list()
board = display(HTML(page), display_id=True)
print('3) Waiting for your files in _inbox. Press Stop (■) when you have sent everything.')
reports = []
try:
    while ml['to_download_by_hand'] > 0:
        if any(f.suffix.lower() == '.pdf' for f in INBOX.iterdir() if f.is_file()):
            time.sleep(5)  # let Drive finish writing files still arriving
            res = acquire.intake(RUN, INBOX, EMAIL)
            reports.append(res)
            for m in res['moved']:
                print(f"   + {m['file']}  ->  {m['renamed_to']}   ({m['how']})")
            for m in res['already_in_study']:
                print(f"   = {m['file']}: already in the study (moved to _inbox/already_in_study)")
            for m in res['left_in_inbox']:
                print(f"   ? NOT RECOGNISED {m['file']}: {m['reason']} (left in _inbox)")
            prepare([m['renamed_to'] for m in res['moved']])
            ml, page = show_list()
            board.update(HTML(page))
        time.sleep(CHECK_INBOX_EVERY)
except KeyboardInterrupt:
    print('   stopped by you')
finally:
    s = acquire.summary(RUN, INBOX, reports)
    print('4) Summary for Claude (logs/acquisition_summary.json):')
    print('   by status:', s['by_status'], '| by route:', s['downloaded_by_route'])
    print('   still to download:', s['left_to_download'], '| not recognised in _inbox:', len(s['inbox_files_not_recognised']))
    print('Done. You can close this notebook; Claude continues.')""")]

nb = nbf.v4.new_notebook()
nb["cells"] = cells
nb["metadata"] = {"colab": {"name": "download_batch_v4.ipynb"},
                  "kernelspec": {"name": "python3", "display_name": "Python 3"}}
nbf.write(nb, ROOT / "colab/download_batch.ipynb")
print("ok")
