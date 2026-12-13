# Security policy

## Supported versions

| Version | Security fixes |
| --- | --- |
| 1.5.x | Yes |
| 1.4.x | Critical fixes only |
| Older | No |

## Reporting a vulnerability

Do not open a public issue for a vulnerability, and do not attach real lab
records, credentials, institution templates, or personal data.

Use GitHub's private vulnerability reporting for this repository:

<https://github.com/SYSUSKY/bio-scroll/security/advisories/new>

If that form is unavailable, open a minimal issue that asks the maintainer for
a private channel without describing the exploit.

Please include the affected version, the command or file involved, and a
minimal reproduction that uses anonymous data. A first response is targeted
within seven days; this is a volunteer project, so no stricter SLA is offered.

## Scope

In scope: the release builder and updater, archive extraction and checksum
handling, record parsing and export, and any path that could copy private lab
data into a release archive.

Out of scope: vulnerabilities in Python, `python-docx`, GitHub, or a user's
operating system; risks that require an attacker to already control the
installation directory; and content errors in third-party protocol corpora,
which should be reported to the original source.
