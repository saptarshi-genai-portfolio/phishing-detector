# Demo Email Samples (`samples/`)

Curated `.eml` fixtures for live client demonstrations of the dual-engine phishing detector (Deterministic Pre-Checks + Text NLP Engine + Playwright Vision Engine).

> All HTML samples use self-contained inline styles and inline SVG marks (no external CSS/image dependencies) and safe RFC 2606/5737 `.example` domains and documentation IP addresses.

## Sample Matrix

| # | File | Category | Det. Score | Expected Verdict | Demo Talking Points |
|---|------|----------|------------|------------------|---------------------|
| 01 | `01_phishing_microsoft365_mfa.eml` | Phishing | `1.0` | `PHISHING` | Failed SPF/DKIM/DMARC, Reply-To mismatch, raw IP URL (`198.51.100.42`), spoofed Microsoft 365 SVG logo & login card |
| 02 | `02_phishing_paypal_invoice_scam.eml` | Phishing | `0.7` | `PHISHING` | Display-name/domain spoof (`paypal.com` vs `paypa1-resolution.example`), `$649.00` dispute lure, PayPal-styled HTML card |
| 03 | `03_phishing_docusign_credential_harvest.eml` | Phishing | `1.0` | `PHISHING` | Failed DKIM/DMARC, Reply-To mismatch, raw IP mirror (`203.0.113.77`), DocuSign SSO credential-harvest UI |
| 04 | `04_phishing_bec_ceo_wire_transfer.eml` | Phishing | `0.7` | `PHISHING` | Plain-text only (`Vision = 0.0` "No HTML body found"); shows Text Engine catching CEO wire-fraud social engineering |
| 05 | `05_normal_github_pr_notification.eml` | Normal | `0.0` | `LIKELY_SAFE` | Passing SPF/DKIM/DMARC, matching `github.com` headers, clean PR diff notification |
| 06 | `06_normal_aws_monthly_invoice.eml` | Normal | `0.0` | `LIKELY_SAFE` | Legitimate `$142.87` AWS autopay invoice; contrasts cleanly against `02_phishing_paypal_invoice_scam.eml` |
| 07 | `07_normal_internal_team_newsletter.eml` | Normal | `0.0` | `LIKELY_SAFE` | Polished multi-section internal HTML digest with zero deceptive UI cues |
| 08 | `08_mixed_suspicious_vendor_survey.eml` | Mixed | `0.0` | `SUSPICIOUS` | Weak auth (`dkim=none`), 24-hour `$50` gift card lure, tracking URL, and info-harvest form aesthetic |
| 09 | `09_mixed_visual_brand_spoof_minimal_text.eml` | Mixed | `0.0` | `PHISHING` (Vision-led) | Minimal plain text (`"View this message in an HTML-capable client."`) + `spf=pass`; Playwright + Vision catch fake Apple/iCloud storage login card |
| 10 | `10_mixed_legit_urgent_security_alert.eml` | Mixed | `0.0` | `LIKELY_SAFE` | False-positive resistance check: urgent security-alert wording backed by `spf=pass; dkim=pass; dmarc=pass` and clean official guidance |

## Suggested Client Demo Flow
1. **Baseline Safe (`05` or `06`)** → Show fast `LIKELY_SAFE` clearance with `0.0` deterministic score.
2. **Full Dual-Engine Phish (`01`)** → Highlight deterministic pre-check flags (`1.0`), Text NLP indicators, and Vision brand-impersonation cues.
3. **Why Dual-Engine Matters (`04` then `09`)** → Contrast plain-text BEC (`04`, caught by Text) with visual-heavy iCloud spoof (`09`, caught by Vision despite minimal text).
4. **Nuance & Middle Tier (`08` then `10`)** → Show `SUSPICIOUS` gray-zone triage (`08`) and avoiding false alarms on real security alerts (`10`).
