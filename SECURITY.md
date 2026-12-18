# Security

## Reporting a vulnerability

Report vulnerabilities in this library or in the Tesseract Pro API to
**security@tesseractpro.io**, not in a public issue. Include the library version, what you
found and how to reproduce it. We confirm receipt and keep you informed while we fix it.

## API keys

API keys (`tpro_…`) are secrets that act as your account:

- Never put a key in an issue, a pull request, a log or code under version control.
- Use the library on servers only; never ship a key to browsers or users' devices.
- Give a key only the scopes it needs, and an expiry.
- If a key may have leaked, revoke it at once in Tesseract Pro under Settings → API keys.
