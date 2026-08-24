# Claimify browser extension

The `extension` branch adds a compact Chrome/Edge popup and a right-click action for selected text. It talks only to Claimify running locally on port `8000`; the Firecrawl key remains on the server and is never stored in the browser.

## Run the API

From the repository root:

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Confirm that `http://127.0.0.1:8000/health` returns a healthy response.

## Load the extension

1. Open `chrome://extensions` in Chrome or `edge://extensions` in Edge.
2. Enable **Developer mode**.
3. Choose **Load unpacked**.
4. Select this repository's `extension` folder.

The popup can verify page content in three ways:

- **Verify selection** reads highlighted text from the active tab and verifies it immediately.
- **Verify visible page** reads the visible headings and paragraphs from the main page area and verifies them immediately.
- The right-click **Verify with Claimify** action queues selected text for the popup.

The page-reading permission is temporary: Chrome or Edge grants it only after you open Claimify on the active tab. Restricted browser pages such as `chrome://extensions` cannot be read.

## Security boundary

The manifest permits requests only to:

- `http://127.0.0.1:8000/*`
- `http://localhost:8000/*`

The extension cannot save or call a remote API address. Keep `FIRECRAWL_API_KEY` only in the backend `.env` file.

## Verify the branch

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
node --check extension\popup.js
node --check extension\service-worker.js
```
