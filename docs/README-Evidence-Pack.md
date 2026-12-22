# OpsDesk Evidence Pack

The submission PDF is `OpsDesk_Evidence_Pack.pdf`. It summarizes the implemented product, architecture, selected UI screenshots, recorded test evidence, and the public Render health check.

## Regenerate

1. Install Microsoft Edge or Google Chrome.
2. From the repository root, run:

   ```powershell
   python docs/generate_evidence_pack.py
   ```

   On macOS or Linux, use the equivalent `python3` command. If the browser is not found automatically, set `CHROME_BIN` to the full path of the Edge or Chrome executable.

The script uses only the Python standard library and the five sanitized PNG files in `docs/evidence/assets/screenshots/`. It writes the PDF to `docs/OpsDesk_Evidence_Pack.pdf`. No application files, dependencies, services, or deployment resources are changed by generation.

The screenshots are the project owner's supplied captures. Account identifiers and contact details are redacted in the stored copies. Screenshots document visible UI states; they do not prove that a visible action succeeded. Test results are labelled by their database and verification source in the PDF.
