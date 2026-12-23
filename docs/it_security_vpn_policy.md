# IT Security, VPN & Access Control Policy

**Document ID:** IT-SEC-004
**Effective Date:** March 1, 2026
**Owner:** IT Security

## Authentication & MFA Requirements
- **Multi-Factor Authentication (MFA)** is mandatory on all corporate accounts (Google Workspace, GitHub, Slack, AWS, VPN).
- Hardware security keys (e.g., YubiKey 5C NFC) or passkeys are required for Engineering, Security, and IT Admin roles.
- **Password Policy:** Minimum **14 characters**, unique per service, stored in **1Password Enterprise** (company-provided). Password reuse and plaintext storage are strictly prohibited.
- Passwords must be rotated immediately after any suspected compromise; routine forced rotation every 90 days is **not** required when MFA is enabled.

## Corporate VPN (WireGuard)
- Employees must connect to the **GoAified WireGuard VPN** when accessing internal databases, staging/production dashboards, or working on public/hotel Wi-Fi.
- Split tunneling is disabled on untrusted networks.
- If the VPN disconnects repeatedly (e.g., every 30 minutes on macOS), update to **WireGuard Client v2.4+**, disable macOS Low Power Mode, and open an **IT ticket** if the issue persists.

## Device Security & Incident Reporting
- Full-disk encryption (FileVault on macOS, BitLocker on Windows) and automatic screen lock (**5 minutes** idle timeout) must remain enabled.
- **Lost or stolen device:** Report within **1 hour** by emailing `security@goaified.io` or opening an **urgent IT ticket** so IT can remotely lock/wipe the device and revoke active sessions.
- **Phishing / suspicious links:** Do not click or forward; use the "Report Phish" button in Gmail and notify the Security team channel.

## Data Classification & PII Handling
- Employee PII (SSN, salary, phone numbers, home addresses, personal emails) is classified as **Confidential**.
- Confidential employee PII must never be pasted into public AI tools, external chat apps, or unredacted helpdesk logs.
- The HR/IT Helpdesk Agent enforces automated PII redaction on both inputs and outputs to protect employee confidentiality.
