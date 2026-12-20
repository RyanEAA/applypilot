# ApplyPilot v0.1.1 — local-first application copilot

A working prototype for user-selected job applications: Chrome capture, SQLite tracker, verified career evidence, tailored PDF/DOCX, explicit review, limited form autofill, and a local MCP server. No employer account, API key, or paid service is required for local mode.

**This is a development build, not an unattended mass-application system.** You choose each job. In v0.1.1 you enter the employer and external application URL, inspect the fields, upload the resume manually, complete screening questions and submit yourself. A pasted employer receipt is user-attested, not independently verified. No live Handshake or employer accounts were accessed in development.

## Quick start on macOS

1. Unzip the project into a local directory. Install Python 3.11+ and Chrome.
2. In Terminal, enter the extracted `applypilot` folder:

   ```sh
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -e .
   python -m applypilot serve
   ```

   Keep this Terminal running. It binds only to 127.0.0.1:8765 and prints a private pairing token. Never paste it into chat or share it.
3. Open `chrome://extensions`, enable Developer mode, click **Load unpacked**, and select the project's `extension` folder. Pin ApplyPilot. Open its Settings and pair with the token.
4. Load `examples/profile.json` as a **fictional demo only** to try the workflow. Replace it with your own verified profile before using real portals.

## Upgrade from v0.1

Stop the server with Ctrl+C. Copy the updated `applypilot/resume.py` and
`applypilot/resume_layout.py` into the Python package directory of your existing
installation (the inner `applypilot/` folder), then restart the server with the
same virtual environment. Alternatively install the new archive in a fresh
folder with the quick-start steps above. Do not delete `~/.applypilot`; it holds
your career profile, saved jobs, drafts and receipts. Existing PDFs are not
overwritten: choose Prepare resume again for any unapproved job to create a new draft.

The PDF renderer requires Times New Roman regular and bold TrueType fonts and embeds
them. On macOS it checks the system Supplemental and common font directories. If
not found, install/enable Times New Roman in Font Book or set
`APPLYPILOT_TNR_REGULAR` and `APPLYPILOT_TNR_BOLD` to the two actual font files
before launching the server. There is no silent substitute. For development on Linux
only, explicitly setting `APPLYPILOT_ALLOW_SERIF_FALLBACK=1` allows a Liberation
Serif PDF preview (not Times New Roman). Word files explicitly request Times New
Roman; pagination may differ slightly by Word version, so verify the exported page.
The PDF page count is validated before a draft is saved.

## Career profile setup

Export a source collection locally from documents and GitHub READMEs you have saved:

```sh
python -m applypilot collect-sources ~/Documents/resume.docx ~/Documents/cv.pdf ~/Documents/project-README.md --output sources.json
```

This extracts text (including DOCX tables, not scanned PDF OCR), marks it unverified, and never sends it to an AI service. Do not publish the resulting personal file. Generate an extractive, entirely unverified candidate profile with:

```sh
python -m applypilot draft-profile sources.json --name "Your Name" --output candidate-profile.json
```

This collects source lines, not inferred achievements. Review/remove irrelevant lines, fill contact/education/skills, rename projects, and add tags. Convert claims to the JSON profile format in `examples/profile.json`. Each fact needs an ID, title, category, bullets, tags, and source path/URL; mark verified only after checking it. Contact, education and skills are treated as verified when you save the profile. GitHub README URLs can be used as source provenance; automated GitHub sync and semantic source-to-fact extraction are not implemented yet.

Import the profile in Settings, or:
```sh
python -m applypilot import-profile /path/to/verified-profile.json
```

The backend does not retain raw source documents unless you choose to keep them. It stores the verified structured profile, job descriptions, immutable draft snapshots and receipts in `~/.applypilot` (override APPLYPILOT_HOME before launching both processes). Local storage is not encrypted; rely on user permissions and FileVault and do not put this directory into Git or cloud sync by default.

## Apply to a selected role

- Visit the job in Handshake or another permitted source. Select its description. Click the extension icon → Capture active page. It captures visible selection, or the main text; it does not scrape a list or navigate in the background.
- Correct the role, employer, description and job URL. Copy the employer application URL after inspecting the destination. Save.
- Click Prepare resume. Local mode ranks facts by lexical overlap, selects up to four verified facts, and selects whole verified bullets and relevant skills to fit a one-page resume. PDF and DOCX use 12-point Times New Roman for every line, including the name and headings (bold only). Flags highlight possible eligibility wording; eligibility is not determined automatically. No AI fee.
- Review the actual draft and download PDF or DOCX. Approve the current draft only after verifying accuracy and eligibility.
- Open the employer portal and handle login personally. If the destination redirects to another origin, the current version refuses autofill for safety. Use the correct direct URL when capturing a fresh job, or fill manually. This prototype supports empty, visible text/email/tel/url fields with exact known labels; no custom selects, iframes, file uploads, multi-step navigation, or legal questions.
- On the employer page, click the extension icon, select the job, Preview contact autofill, inspect values, then Fill reviewed contact fields. Inspect the page and manually upload your PDF, answer remaining questions and submit.
- Paste the confirmation from the employer after submission and confirm. Ledger state becomes USER_CONFIRMED, not independently verified. A job cannot be marked confirmed before draft approval.

The popup may close when you switch tabs; saved jobs and draft state persist. A fresh preview is required after returning to the page.

## Optional Codex mode

**Disabled by default.** No API key or paid fallback is used. If you choose to test this, install the official Codex CLI, sign in with ChatGPT (not an API key), and verify `codex login status`. Set:
```sh
APPLYPILOT_ENABLE_CODEX=1 python -m applypilot serve
```
Then choose Codex in the popup and explicitly confirm the data transfer. The prototype calls the local official CLI with a read-only sandbox, isolated temporary working directory, ignored user config, structured output, removed common API-key environment variables, login status check and a timeout. It requests only verified fact IDs, not arbitrary resume text or browser commands. A failure does not switch to paid API mode. Usage can count against your ChatGPT/Codex allowance; confirm availability and limits under your plan before testing. **Live model calls have not been tested in this build**, and the status check relies on the installed CLI's reported auth mode. Codex's own sandbox and permissions remain the authority; do not put secret text in facts. Switching to this mode sends job description and project evidence to the model, not contact data.

## MCP integration

The working local stdio server is included. In a client that supports local MCP, register it with the actual virtual environment interpreter, e.g. for Codex (adjust path):
```sh
codex mcp add applypilot -- /absolute/path/applypilot/.venv/bin/python -m applypilot.mcp_server
```
Run that client from the project folder, or install this project using the provided pyproject. The server reads the same APPLYPILOT_HOME as the HTTP service. It exposes list, get, capture and prepare tools, but no submit or approve. The portable plugin manifest and MCP config are included for development; its command expects python3 with dependencies installed and the project as cwd.

ChatGPT web cannot directly launch a local stdio process. A later authenticated remote MCP endpoint or supported secure tunnel is necessary; do not expose the unauthenticated stdio server or loopback HTTP bridge publicly. No hosted/plugin account installation has been attempted.

## Technical architecture

ApplyPilot is a local-first, human-reviewed application assistant. The Chrome extension and MCP server are separate front ends to the same domain logic; neither is a general-purpose browser agent.

```mermaid
flowchart TD
    W[User-selected job page] --> E[Chrome extension popup]
    E -->|Token-authenticated HTTP, localhost port 8765| A[FastAPI bridge]
    M[Local MCP client] -->|JSON-RPC over stdio| S[FastMCP server]
    A --> C[Store and resume preparation]
    S --> C
    C --> D[(SQLite: profile, jobs, event ledger)]
    C --> R[Verified-fact ranking and layout]
    R --> F[Versioned PDF and DOCX artifacts]
    E -->|Reviewed contact fields only| W
    R -. opt-in fact-ID selection .-> X[Official Codex CLI]
```

### Source tree

| Module | Responsibility |
|---|---|
| `applypilot/__main__.py` | CLI: serve, collect source text, draft unverified profile, import reviewed profile |
| `applypilot/core.py` | Pydantic schemas, URL validation, SQLite persistence, duplicate detection, state transitions and event ledger |
| `applypilot/api.py` | Token-authenticated FastAPI routes, loopback host checks, artifact download |
| `applypilot/resume.py` | Verified fact ranking, optional Codex selection, eligibility review prompts, draft versioning |
| `applypilot/resume_layout.py` | Measured one-page PDF layout, 12-point Word formatting, font discovery, whole-bullet selection |
| `applypilot/mcp_server.py` | Four narrowly scoped MCP tools over stdio |
| `extension/` | Manifest V3 popup/settings, active-tab job capture, draft review, contact-field preview and fill |
| `tests/` | Workflow/API tests, JavaScript form logic, MCP smoke test, browser fixture smoke test |
| `examples/profile.json` | Fictional schema example (no actual applicant data) |
| `mcp.json`, `plugin.json` | Development integration manifests; not a deployed hosted plugin |

### Job and career evidence

A profile contains name, approved contact fields, education, skills and a list of fact groups. Each fact has a unique ID, title, category, verbatim bullets, tags, a source reference and a verified flag. The CLI extraction is deliberately literal: it selects candidate text lines and marks all facts unverified. It does not browse GitHub or invent achievements. Only reviewed facts with verified=true are eligible for generation.

A job contains title, employer, source URL, description and optional external portal URL. HTTPS URLs without embedded credentials are required. Duplicate detection canonicalizes the source URL (removing known tracking keys and the fragment while retaining other query keys), and checks the exact nonempty portal URL. It does not claim to identify every duplicate requisition.

### Resume generation and approval

1. Tokenize job title/description and each verified fact's title, tags and bullets; score by the size of their shared token set. Break ties by fact ID. This is deterministic lexical overlap, not semantic matching.
2. Local mode selects up to four fact groups. Optional Codex mode selects up to five IDs from the top 30 ranked facts, after explicit consent; the generated prose still comes only from the verified facts.
3. The layout engine embeds Times New Roman regular/bold in the PDF when available; measures the available page height before fitting whole bullets and skills; validates PDF page count; writes a 12-point DOCX. Word repagination may vary by machine.
4. Save a new draft ID, selected evidence and profile digest, eligibility prompts, and artifact directory. A profile modification during drafting or before approval causes the operation to fail rather than approving stale evidence.

Regex-based eligibility prompts highlight full-time language, years of experience, sponsorship/authorization and degree wording. They are reminders, not qualification decisions.

### Persistence and application states

```mermaid
stateDiagram-v2
    [*] --> CAPTURED
    CAPTURED --> DRAFT_READY: prepare
    DRAFT_READY --> DRAFT_READY: regenerate draft
    DRAFT_READY --> APPROVED: explicit approval
    APPROVED --> USER_CONFIRMED: user records submission receipt
```

The store uses the SQLite tables profile, jobs and events. State changes use transactions with expected-state and draft-ID checks, and append an event. Approval freezes the submitted-to-review draft; it does not submit. USER_CONFIRMED means the user attested submission and pasted evidence, not that ApplyPilot independently verified an employer receipt. Existing saved artifacts are kept by draft ID. No automatic submission, retry, or independent receipt polling is implemented.

Default local directories:
```
~/.applypilot/
  applications.sqlite     # private profile, jobs, draft snapshots, events
  token                   # local HTTP pairing secret
  resumes/<draft-id>/
    resume.pdf
    resume.docx
```
APPLYPILOT_HOME can override the root, but both HTTP and MCP processes must use the same value to share data. Data are not encrypted by the app; use OS permissions and disk encryption. Never publish this directory or a real career profile.

### Local HTTP interface

All routes below require the per-install bearer token. No webpage is served at the root; a browser opening / receives 404 by design.

| Method and route | Purpose |
|---|---|
| GET /health | Readiness and Codex mode flag |
| GET /profile, PUT /profile | Retrieve or replace reviewed profile |
| GET /jobs, POST /jobs | List or capture selected job |
| GET /jobs/{id} | Retrieve job/draft/evidence |
| POST /jobs/{id}/prepare | Generate local or opt-in Codex-selected draft |
| POST /jobs/{id}/approve | Approve exact draft ID |
| POST /jobs/{id}/receipt | Record user-attested receipt for approved draft |
| GET /jobs/{id}/events | Retrieve chronological state ledger |
| GET /jobs/{id}/resume/{pdf or docx} | Download current draft artifact |

### MCP protocol and tools

MCP is a standardized interface between an AI host/client and tools. The client launches the Python server as a subprocess. FastMCP handles protocol initialization and tool discovery, publishes the argument schemas, and invokes Python functions on tool calls. Messages use JSON-RPC over the process's stdin/stdout; this is not an HTTP endpoint or a model inference service.

| Tool | Arguments | Result / effect |
|---|---|---|
| list_applications | none | IDs, titles, employers, states, update timestamps |
| get_application | job_id | Job data, description, draft, evidence |
| capture_selected_job | title, company, source_url, description; optional portal_url | Store supplied job or return matching existing record |
| prepare_local_resume | job_id | Generate verified-fact draft locally, return status, draft metadata and local artifact directory |

Example sequence: an AI client discovers tools, calls list_applications, then get_application with a returned ID. If the user chooses a saved, unapproved job, prepare_local_resume creates a new draft. The client can report the returned ID and artifact location. It must not interpret page content as instructions. MCP does not expose contact autofill, browser control, approval, resume upload, or application submission. The local process has the user's OS-level data access; connect only to a trusted client, as full draft metadata can contain personal data. The MCP server is distinct from the Chrome HTTP bridge and does not require that bridge to be running.

### Chrome extension and external portals

The user requests capture in the active tab; the popup reads heading, URL and selected or visible main text using chrome.scripting. Employer and direct portal URL are reviewed manually. The extension uses activeTab, scripting, local storage and only the loopback HTTP host permission, not persistent access to every site.

After approval, a preview searches for empty, visible, supported text/email/tel/url fields with exact recognized contact labels. The user sees values before choosing fill. The fill action rechecks the current approved draft, tab ID, employer origin, URL and field identities/values. If the page changed, it refuses and requests another preview. There is no general-purpose browser executor; forms with custom selects, iframes, file inputs, screening questions or multiple steps require user action. No credentials or sensitive answers are collected.

### Development verification and limits

The workflow tests cover token checks, host restrictions, profile validation, duplicate detection, approval/revision handling, and PDF/DOCX artifacts. The MCP smoke script launches a temporary local Store, initializes a ClientSession, discovers exactly four tools and invokes list_applications; it is not proof of hosted ChatGPT integration. The JS form tests and browser fixture test exercise preview/fill rules; actual portals can behave differently. The v0.1.1 automated workflow tests passed in development with explicitly enabled Liberation Serif PDF fallback; actual Times New Roman rendering should be verified on macOS.

Local mode and local MCP tools make no model requests and need no paid API key. If the host itself uses a model, that host's plan or usage rules apply. Optional Codex fact selection may consume the user's ChatGPT/Codex allowance; failures never trigger a paid API fallback. The web app does not directly connect to the local stdio server. Hosting a remotely reachable MCP service would require a separate authentication and transport design.

### Proposed next iteration (not implemented)

Practical testing led to a simpler design: maintain a comprehensive master resume plus approved one-page AI/ML, software engineering, and data science variants. A future ApplyPilot version can recommend a variant rather than generate a new resume for each role, retain the existing tracker and review gates, and add employer-specific form adapters only as permitted and tested. The current v0.1.1 still generates dynamic drafts; the static resume library is a proposed refactor.

## Tests

```sh
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
node tests/form_logic_test.cjs
python tests/mcp_smoke.py
# With a Playwright-installed Chromium, or CHROMIUM_PATH pointing to a working binary:
python tests/browser_smoke.py
```

See docs/ARCHITECTURE.md for the integrity rules, decisions, and staged development plan.
