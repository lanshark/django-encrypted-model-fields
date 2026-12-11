# Security Policy

## Supported Versions

Security fixes are made on the `main` branch and released in a new version. Only the
latest release receives fixes; upgrade to it to get them.

| Version | Supported |
| ------- | --------- |
| Latest release | Yes |
| Earlier releases | No |

## Reporting a Vulnerability

Please do not report security vulnerabilities through public GitHub issues, pull
requests, or other public channels.

Report them privately through GitHub: on the repository's **Security** tab, choose
**Report a vulnerability**
(<https://github.com/lanshark/django-encrypted-model-fields/security/advisories/new>).

Include, where possible:

- A description of the vulnerability and its impact.
- Steps to reproduce it, or a minimal proof of concept.
- The affected version or commit, and your Python, Django, cryptography, and
  database versions.
- Any suggested mitigation.

Never include real encryption keys, secrets, or production data in a report.

Maintainers will acknowledge the report, investigate it, and coordinate a fix and
disclosure with the reporter. Please allow time for a fix before sharing details
publicly.

## Scope

Reports are in scope when they concern this package: how it encrypts, stores,
decrypts, or exposes field values, how it reads `FIELD_ENCRYPTION_KEY`, and this
repository's automation, such as its release workflow.

Some things are outside what the package protects:

- Key storage and management beyond reading the Django setting. Anyone who can read
  `FIELD_ENCRYPTION_KEY` can decrypt the data.
- Values once they are decrypted in your application, for example in logs, caches,
  templates, or API responses.
- Metadata the database can still see, such as which rows have a value and the
  approximate length of each value.

Vulnerabilities in Django, cryptography, or a database driver should be reported to
those projects.

## Disclosure

After a fix is released, maintainers will describe the impact and the fix in the
changelog and the release notes, and publish a GitHub security advisory where
appropriate. Reporters may be credited with their permission.
