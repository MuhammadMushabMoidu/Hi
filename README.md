# Hi

Personal, manual check-in shortcut for Grovex. Only tap Hi when you are starting work and permitted to use this shortcut. Opening the page does nothing. OK means today's card showed a saved arrival after reload, including an existing arrival. NOT means no arrival was confirmed, which can include an unavailable portal. The result returns to Hi in six seconds. If a click might have been sent, later taps only read the status for that day until confirmed or the process restarts. Check the portal before restarting to avoid duplicates. Never schedules actions, checks out, or supplies a simulated location.

On each tap, the service reads the Grovex Today card. A confirmed afternoon arrival counts for the rest of that day. At the next tap after midnight India time, it discards the previous day's client-side data and pending attempts, keeps login cookies, and checks the current page again. There is no scheduled check-in.

## Remote Chrome

[Open the browser shortcut](https://muhammadmushabmoidu.github.io/Hi/?remote=1). Tapping Hi navigates the same tab to the official Grovex attendance page. Use the correct signed-in account there. This mode cannot read the portal from GitHub Pages or submit a check-in itself. Verify the Today card directly. Only use this route with a trusted browser.

## Hosted one-button service

A single Docker container serves both the page and authenticated API over the same HTTPS origin. Use a single instance behind the hosting provider's HTTPS proxy. The Docker image contains no secrets. Only use a provider approved for your workplace account. Never paste credentials, signed cookies or owner keys into chat, a URL, or GitHub.

[Deploy the free Render blueprint](https://render.com/deploy?repo=https://github.com/MuhammadMushabMoidu/Hi). Check the plan and resources before deployment. On other Docker hosts, set PORTAL_EMAIL and PORTAL_PASSWORD as protected environment variables along with OWNER_KEY (at least 32 random characters) and PUBLIC_ORIGIN (bare HTTPS origin). The Render blueprint generates OWNER_KEY and the server detects its Render or Railway domain automatically. Use the host's environment settings for all secret values. Keep the owner key private.

1. Open /pair on the **hosted service** in the browser you want to authorize. Click Get code. Keep the tab open.
2. On your own trusted device, visit /approve on that same service. Enter the code and the generated owner key from the hosting dashboard. Verify the service domain and the requesting browser first. Leave the checkbox clear for read-only access. Checking it authorizes that browser to submit check-ins on your account for up to 24 hours.
3. After approval, use /?status=1 on the hosted service to check today's status without submitting. The browser must keep its first-party cookie. Use / for the regular button. A read-only browser remains read-only even on the main page. Never use the GitHub Pages address for this pairing process.
4. To change a browser's permission, pair it again. Rotate OWNER_KEY and restart to revoke all outstanding sessions immediately. New codes last five minutes. A restart clears pending codes and in-memory duplicate protection. After any uncertain result, verify the official portal before another submission.

The free service may sleep. Waking it and loading Chromium can take time. No location, CAPTCHA, MFA or device requirements are bypassed. If Grovex needs an interactive sign-in, use the direct browser shortcut. /health only tests server availability. It does not inspect credentials or contact the portal.

For automated tests install requirements-cloud.txt and Chromium, then run python -m unittest -v and node test_ui.cjs. Tests use fake portal data.

## iPhone with Safari

This option uses your current Safari account and does not require a running computer.

1. Install [Userscripts](https://apps.apple.com/app/id1463298887). Open the app once and enable the extension in Safari settings.
2. Open [Hi.user.js](https://muhammadmushabmoidu.github.io/Hi/Hi.user.js) in Safari. Open the Safari extensions menu, choose Userscripts and install the script. Allow it on muhammadmushabmoidu.github.io and app.grovexmarketing.com. The code runs on these two sites, so review it before installation.
3. Sign into the intended staff account on [Grovex](https://app.grovexmarketing.com/staff/attendance) in the same Safari profile. Confirm that the active account belongs to you. The script never fills your password.
4. For a read-only test, open [Status](https://muhammadmushabmoidu.github.io/Hi/?status=1) in a new Safari tab and tap Hi. A confirmed arrival returns OK. A missing or unconfirmed arrival returns NOT. This test link never presses Check in.
5. For a real check-in use [Hi](https://muhammadmushabmoidu.github.io/Hi/). Tap once, keep the tab visible, and allow Safari to go to Grovex and return. It only presses Check in if the Today card is ready. The script reopens the card to verify the saved time. It does not press Check out. No scheduled actions run.

The extension must be enabled on both sites. Use Safari directly, outside in-app browsers. If sign-in expires, complete it on Grovex within two minutes. If a redirect drops the request or you leave the tab, check the portal directly before retrying. An uncertain submission blocks another automated attempt for the same India calendar day until an arrival can be confirmed. When in doubt use the portal directly. The script expects the English Today, Came at and Check in labels. It does not bypass location checks, MFA or any other portal requirements.

## GitHub Pages with Windows

The plain public page has no account access. Download the repository ZIP, extract it and use the Windows setup below. Keep only one launcher open at a time. Use Status.cmd or Start.cmd until the updated index.html has been published. Do not enter any private link into an older page.

- **Status.cmd** opens a local tab in read-only mode. Tap Hi to verify a saved arrival without ever pressing Check in. If there is no confirmed arrival, the result is NOT.
- Only after this version of index.html has been deployed to GitHub Pages, **Pages.cmd** opens a paired Pages tab with check-in enabled. Tap Hi to check the current record and submit once only if ready. An existing arrival also returns OK.
- **Start.cmd** keeps everything local and does not enable requests from Pages.

Allow local network access for this site if prompted. If the browser blocks the connection, use the complete Direct fallback link printed by the launcher in the same mode. A new tab opened with the public address alone is unpaired. Always use the private link from your own launcher. The browser removes the fragment and keeps the pairing in session storage. Do not forward the private link, publish it, or share screenshots of the console. Close the server to revoke its temporary key. A configured ACCESS_KEY must be rotated separately. Trust all content served from this GitHub Pages origin before pairing because projects under the same origin share browser storage.

For iPhone, follow the private HTTPS instructions below. After setting the environment variables, run .\Status.cmd or .\Pages.cmd in that PowerShell window and use the printed private link on your phone. The computer must remain on and reachable. A loopback link only works on the computer running the server.

## Windows setup

1. Right-click the ZIP and choose **Extract All**. Use a fresh folder. Opening index.html by itself cannot start the service.
2. Install 64-bit Python 3.12 from https://www.python.org/downloads/windows/ if needed. Include the Python launcher or add Python to PATH.
3. Double-click **Verify.cmd** for a read-only login test or **Start.cmd** for normal use. The first launch creates a local environment and installs dependencies. It checks for Playwright Chromium, Microsoft Edge and Google Chrome before downloading Chromium. Internet access is required for setup.
4. Enter your Grovex email and password in the terminal. Password typing stays invisible. Use the Grovex password login. Google-only login and interactive MFA are unsupported.
5. Start.cmd opens the private page automatically. If your browser does not open, use the full link printed in the terminal. Leave the terminal open. Ctrl+C stops the server. A restart creates a new private link. Do not share the link.

If setup fails, keep the last error lines. Hide any private links or account details before sharing a screenshot. A port conflict usually means another copy is still running. If you moved a previous installation, extract a fresh copy without the old .venv folder.

### Manual PowerShell alternative

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe app.py
```

Enter the email and password in the terminal. The password prompt hides input. Open the full private link printed there. Keep the terminal running. Restarting creates a new link by default. Session cookies and local storage stay in process memory between taps. The server uses its own browser session, separate from Safari. The first tap is live. The portal must have compatible English controls. MFA, location prompts, changed labels or an unrecognized page may prevent completion. Verify the first real result directly.

## Read-only verification

Before the first live tap, run this from the project directory, with the same environment as above.

```powershell
.\.venv\Scripts\python.exe app.py --verify
```

It can sign in and inspect Today but cannot press Check in. A result of ready means a check-in control was found. A result of saved means an arrival was found. Unknown or a timeout means the portal needs manual inspection. Run app.py without the flag to start the service. For a missing Chromium download, set `$env:BROWSER_CHANNEL = "msedge"` or `$env:BROWSER_CHANNEL = "chrome"` before launching if that browser is installed.

The app assumes the English Grovex login at /login and a Today card with a Check in button or a Came at time. A saved arrival counts even after checkout. The server uses India time for duplicate prevention. Only run one instance. No local history is stored across restarts.

## Phone

The default link works on the host computer only. To use an iPhone, run one copy on a trusted machine with a private HTTPS reverse proxy pointing to 127.0.0.1:8787. For example, with Tailscale installed and connected to the same private network on both devices, on an unused host run this in a separate terminal and keep it running.

```powershell
tailscale serve http://127.0.0.1:8787
```

Use the HTTPS address it provides without a trailing slash. In the project terminal run

```powershell
$env:PUBLIC_ORIGIN = Read-Host "HTTPS origin"
$env:ACCESS_KEY = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
"$env:PUBLIC_ORIGIN/#$env:ACCESS_KEY"
.\.venv\Scripts\python.exe app.py
```

Save the complete printed link privately before opening it in Safari. The fragment disappears from the address bar. Anyone with that link and network access can trigger the action. Rotate the key by restarting with a fresh one. Never use a public proxy or share the link. The portal sees the host machine's network. Follow workplace location and device rules.

## GitHub

Upload source files only to a private repository. Never upload credentials, browser profiles or the private link. GitHub Pages cannot run this backend. For unattended server startup use a secret manager to set PORTAL_EMAIL and PORTAL_PASSWORD. Run offline browser tests using the same Python environment with `python -m unittest -v` after installing Chromium.

For logic-only tests run `python -m unittest test_logic`. The simulated timeout printed by the lost-response test is expected. With Node 18+ installed, run `node test_ui.cjs` to test the button.
