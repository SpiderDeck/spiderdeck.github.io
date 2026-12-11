# SpiderDeck site (auto-publishing)

Add files, commit, and the site rebuilds itself in about a minute. The theme is applied automatically.

| I want to add... | Do this |
|---|---|
| A writeup or blog post (shown on the site as a "catch") | Upload a `.md` file into `writeups/` (name it `YYYY-MM-DD-your-title.md`) |
| A pentest report | Upload the `.pdf` into `reports/` (optional `.txt` with the same name for severity and details) |
| A project | Open `index.html`, find the project card, replace `href="#"` on "View repo" with your GitHub repo URL |
| Pictures for a post | Upload to `assets/img/` and use `![description](../assets/img/file.png)` in the .md |

## Writeup format (Markdown)
Optional header at the very top (everything is optional):

    ---
    title: My writeup title
    date: 2027-01-15
    category: HackTheBox
    summary: One sentence shown on the homepage card.
    ---

Then write normally: `#`/`##`/`###` headings, lists, tables, code blocks, images.
The first `# Heading` is used as the title if you skip the header. Without a date, the date in the file name is used.
Severity badge anywhere in the text: `{sev:critical}` `{sev:high}` `{sev:medium}` `{sev:low}` `{sev:info}`

## One-time setup
1. Repo Settings > Pages > Source: **GitHub Actions**.
2. Make sure the repo has no old Chirpy/Jekyll files and no `.nojekyll` file.
3. Upload everything in this folder, including `.github/workflows/build.yml`.
4. Open the **Actions** tab: the run "Build and deploy site" must turn green.

## About the view-only reports
Reports are converted to page images with a watermark, and the PDF is never published on the site. This stops casual downloading and printing. It cannot stop screenshots, and if your repo is public, anyone can still open the original PDF in the GitHub repo itself. Never publish confidential client reports; use lab, CTF or sanitised reports.

## Optional: preview on your computer
Install Python, run `pip install markdown pymupdf pillow`, then `python build.py` and open `_site/index.html`.
