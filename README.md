# Tailor Measurement Keeper

A mobile-friendly Streamlit app for saving customer measurements and tailoring jobs.
It includes customer search and status filters, a job overview, and CSV, Excel, and JSON backup exports.
The Workshop page provides an interactive cutting table with chalk drawing, full-table rulers calibrated to adjustable table dimensions, ruler-guided or freehand cuts, tape measurements in centimeters, pins, seam-ripper cleanup, and movable gridded pattern paper. It includes sample fabrics and custom fabric-image uploads. The workspace is temporary for the current app session.

## Files
- `app.py` — complete application
- `requirements.txt` — Python dependencies

## Run on your computer
1. Install Python 3.10 or newer.
2. Open a terminal in this folder.
3. Run: `pip install -r requirements.txt`
4. Run: `streamlit run app.py`
5. Open the local URL shown by Streamlit.

## Login
- Enter any valid phone number.
- Default 4-digit PIN: `1234`.

## Deploy and share
1. Push `app.py`, `requirements.txt`, `README.md`, and `.streamlit/config.toml` to a GitHub repository. Do not upload the local `tailor_measurements.db` file because it may contain customer information.
2. Visit https://share.streamlit.io and sign in with GitHub.
3. Choose **Create app**, select your repository, branch, and `app.py`.
4. Deploy, then share the generated `https://....streamlit.app` URL.

## Add to a phone home screen
Open the deployed HTTPS link in Chrome on Android, tap the three-dot menu, then choose **Add to Home screen** (or **Install app** if offered).

## Important data-storage note
SQLite saves data persistently in the app's working directory while that storage remains available. Streamlit Community Cloud may replace/rebuild its app container during some maintenance or redeployments, so its local filesystem should not be treated as guaranteed permanent storage. For important production customer records, use persistent storage (for example, a managed database or persistent disk) and configure backups. The built-in JSON backup download lets the tailor export a backup.

## Login security note
This starter app uses the requested default PIN `1234` and accepts any non-empty phone number. Change the PIN in `app.py` before using it with real customer information. The app is not a multi-user authentication system.

## PWA note
Standard Streamlit does not expose a conventional custom web manifest and service worker using only `app.py`. This project supports the browser's **Add to Home screen** shortcut flow after deployment; it is not a Play Store APK or a full offline PWA.
