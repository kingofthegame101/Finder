# Component Finder — Machine Parts & Used Machine Search

## Request to Agent

Please build a web application for searching machine components **and used (second-hand) machines** online, and displaying scraped results in an easy-to-use interface.

## Goal & Background

I am helping my dad search for a large number of machine components and machines. Manually searching on Google and copying details into Google Sheets is tedious and inefficient. This website should automate the search and data collection process so that both of us can find what we need quickly without manual copy-pasting.

## Core Functionality

1. **Search Input with Requirement Details**
   - Type the machine component **or machine** being looked for, plus any specific requirement details (e.g. dimensions, material, voltage, number of colours, year, location).
2. **Two Search Types**
   - **Machine Parts** — supplier and datasheet pages (bearings, motors, sensors, cylinders, ...).
   - **Used Machines** — mainly second-hand machines. Main target right now: **Gallus EM 280** (narrow-web label printing press). Searches used-machinery marketplaces and extracts year, number of colours / print units, web width, drying system (UV), die-cutting, condition, location, and price.
3. **Automated Online Search & Web Scraping**
   - The application searches the internet, scrapes the result pages, and extracts the important information (name, specs, seller/source, price or "price on request", direct link).
   - Can search **English / global** websites or **Chinese websites (中文网站)**.
4. **Clear Results Display**
   - Structured cards or a comparison table, with requirement matches highlighted.

## UI & UX Requirements

- **Simple & Straightforward**: Clean layout, clear labels, large readable text, no jargon.
- **Dad-Friendly**: Usable by a non-technical person without instructions.
- **Works on Phones**: Dad must be able to open it on his phone.
- **Bilingual**: English and **Chinese (简体中文)** language switch.
- **Interactive**: Refine searches, view details, open source links, save, add notes, export to Google Sheets / CSV.
- **Public**: Accessible from anywhere via a public link (protected with an access code).

---

## How to Run

### On this PC only
Double-click `start.bat` → opens http://127.0.0.1:8000

### Share with Dad's phone (from this PC)
Double-click `start_public.bat`. It asks for a password, then:
- **Same Wi-Fi**: the phone opens `http://<PC-IP>:8000` (the IP is printed in the window).
- **Anywhere on the internet**: if Cloudflare Tunnel is installed (`winget install --id Cloudflare.cloudflared`), a public `https://….trycloudflare.com` link is created automatically.
- The PC must stay on while Dad uses it.

### Permanent public website (recommended, PC can be off)
The folder is ready to deploy to a cloud host:
- **Render.com** (free plan): push this folder to GitHub → Render → *New → Blueprint* → select the repo (uses `render.yaml`). Enter an `APP_ACCESS_CODE` when asked.
- **Any Docker host** (Google Cloud Run, Fly.io, Railway, …): uses the included `Dockerfile`.

### Settings (environment variables)
| Variable | Purpose |
|---|---|
| `APP_ACCESS_CODE` | Password required to open the site (any username + this password). Strongly recommended when public. |
| `DATA_DIR` | Folder for `saved_components.json` (point to a persistent disk on cloud hosts so the saved list survives restarts). |

## Project Files
- `app.py` — FastAPI server (search API, saved list, CSV export, access-code protection)
- `scraper.py` — web search + scraping for parts and used machines (standard library only)
- `static/index.html`, `static/styles.css`, `static/app.js` — the mobile-friendly UI
- `static/i18n.js` — English / Chinese translations
- `start.bat`, `start_public.bat` — Windows launchers
- `Dockerfile`, `render.yaml`, `requirements.txt` — deployment
