---
title: DNS & Email Authentication Misconfigurations: Causes, Impact and Fixes
date: 2026-12-10
category: Research
summary: A practical guide to common DNS and email authentication misconfigurations (SPF, DKIM, DMARC, AXFR, DNSSEC and more) with fixes and detection commands.
---

A field guide to the DNS and email-delivery misconfigurations that show up most often in External Attack Surface (EAS) and Vulnerability Assessment (VA) work. Each finding covers what it is, why it happens, the impact, how to fix it, and how to check for it.

> **Scope note:** run the detection commands only against domains you own or are explicitly authorised to test. Severity ratings are indicative defaults; adjust them to the client's context.

## Findings at a glance

| # | Finding | Severity |
|---|---------|----------|
| 1 | SPF missing, `+all`, `?all` or softfail | {sev:high} |
| 2 | DKIM not set or weak keys | {sev:high} |
| 3 | DMARC not enforced (`p=none`) | {sev:high} |
| 4 | MTA-STS missing | {sev:medium} |
| 5 | DANE/TLSA missing | {sev:medium} |
| 6 | Open zone transfer (AXFR) | {sev:high} |
| 7 | Dangling DNS records (subdomain takeover) | {sev:high} |
| 8 | Wildcard DNS entries | {sev:medium} |
| 9 | Split-brain DNS leaks | {sev:medium} |
| 10 | DNSSEC missing or weak | {sev:high} |
| 11 | Publicly enabled recursion | {sev:high} |
| 12 | ANY query enabled | {sev:medium} |
| 13 | TXT records leaking secrets | {sev:high} |
| 14 | CNAME misconfigurations | {sev:medium} |
| 15 | PTR (reverse DNS) misconfigured | {sev:medium} |
| 16 | Exposed staging/test domains | {sev:high} |
| 17 | Excessive TTL | {sev:low} |

## Part 1: Email authentication

### 1. SPF missing or misconfigured

{sev:high}

- **What:** Sender Policy Framework is a DNS TXT record listing the hosts allowed to send mail for a domain.
- **Why it happens:** record never published; `+all` or `?all` used as a shortcut; third-party senders left out of `include:`.
- **Impact:** easier spoofing and phishing from the domain, and weaker deliverability.
- **Fix:** inventory every legitimate sender, publish one precise record such as `v=spf1 ip4:198.51.100.0/24 include:_spf.example.com -all`, use `~all` only during rollout, and watch DMARC reports. Keep to one SPF record and under 10 DNS lookups, or evaluation fails.
- **Detect:** `dig +short TXT example.com | grep spf1`

### 2. DKIM not set or weak keys

{sev:high}

- **What:** DKIM signs outgoing mail; the public key is published as a DNS TXT record under a selector.
- **Why it happens:** legacy mail setups, short keys (512-bit RSA) or defaults, and several sending services that do not sign consistently.
- **Impact:** messages can be altered in transit undetected, receivers trust the domain less, and impersonation is easier when nothing signs.
- **Fix:** sign all outbound mail with 2048-bit RSA or stronger, publish selectors in DNS, rotate keys periodically, remove unused selectors, and test with a validator.
- **Detect:** `dig +short TXT selector._domainkey.example.com` (you need the selector, found in message headers)

### 3. DMARC not enforced (p=none)

{sev:high}

- **What:** DMARC ties SPF and DKIM to a policy that tells receivers what to do with mail that fails, and adds reporting.
- **Why it happens:** fear of breaking legitimate mail, confusing reports, and unaccounted external senders.
- **Impact:** spoofed mail is still delivered even when SPF and DKIM exist.
- **Fix:** start at `p=none` with `rua=` reporting, find legitimate senders that fail, move to `p=quarantine` and then `p=reject`, and ramp with `pct=`. Aggregate (`rua`) reports are the useful ones; many providers do not send forensic (`ruf`) reports.
- **Detect:** `dig +short TXT _dmarc.example.com`

### 4. MTA-STS missing

{sev:medium}

- **What:** MTA-STS tells sending servers to use TLS when delivering mail and optionally to refuse insecure delivery.
- **Why it happens:** it is a newer standard and needs an HTTPS host with a valid certificate.
- **Impact:** mail can be downgraded or intercepted in transit.
- **Fix:** publish the policy at `https://mta-sts.example.com/.well-known/mta-sts.txt`, start in `testing` mode, then move to `enforce`, and add TLS-RPT for reporting.
- **Detect:** `dig +short TXT _mta-sts.example.com`

### 5. DANE/TLSA missing

{sev:medium}

- **What:** DANE binds a mail server's TLS certificate to a DNS record, using DNSSEC to protect it.
- **Why it happens:** it needs DNSSEC, which is complex, and adoption is low.
- **Impact:** TLS trust stays with the CA system, which is exposed to mis-issuance and some man-in-the-middle cases.
- **Fix:** deploy DNSSEC, publish TLSA records for each mail server, automate certificate renewal and TLSA updates, and test with a DANE validator.
- **Detect:** `dig +short TLSA _25._tcp.mail.example.com`

## Part 2: DNS infrastructure

### 6. Open zone transfer (AXFR)

{sev:high}

- **What:** AXFR copies a whole DNS zone between servers. If any host may request it, an attacker gets the full zone.
- **Why it happens:** permissive defaults such as `allow-transfer { any; };`, or secondaries never locked down.
- **Impact:** full list of hostnames, IPs and subdomains, which speeds up recon and takeover attacks.
- **Fix:** restrict transfers to named secondaries by IP or TSIG key, block them on public-facing servers, restrict IXFR the same way, and alert on transfer requests.
- **Detect:** `dig AXFR example.com @ns1.example.com`

### 7. Dangling DNS records

{sev:high}

- **What:** records (usually CNAMEs) that still point to external services the company no longer owns, such as a deleted bucket or app.
- **Why it happens:** resources are deprovisioned but DNS is not cleaned up, helped by team churn and weak asset inventory.
- **Impact:** an attacker can claim the target and serve content on the company's subdomain, enabling phishing, cookie theft and code injection.
- **Fix:** keep an inventory of external dependencies, remove DNS entries when a service is retired, monitor CNAMEs to third parties, and check DNS before teardown.
- **Detect:** `dig +short CNAME sub.example.com`, then check whether the target still exists and who owns it.

### 8. Wildcard DNS entries

{sev:medium}

- **What:** a record like `*.example.com` answers for any name without its own record.
- **Why it happens:** convenience for dev and test, or templates that include wildcards.
- **Impact:** hides typos and stale records, makes subdomain enumeration noisy, can send unexpected hostnames to real hosts, and causes certificate mismatches.
- **Fix:** avoid wildcards on public zones, use explicit records managed by automation, and document and limit any wildcard you must keep.
- **Detect:** `dig +short random-9f3k2.example.com` (an answer for a made-up name suggests a wildcard)

### 9. Split-brain DNS leaks

{sev:medium}

- **What:** internal-only records accidentally published on public DNS servers.
- **Why it happens:** misconfigured zone replication, or tooling that pushes internal zone files to public servers.
- **Impact:** internal hostnames, IP ranges and architecture are exposed for targeted recon.
- **Fix:** separate internal and external DNS, require review and CI/CD controls for zone changes, and scan public DNS for internal names.
- **Detect:** look for private (RFC 1918) addresses or internal naming patterns in public enumeration results.

### 10. DNSSEC missing or weak

{sev:high}

- **What:** DNSSEC cryptographically signs DNS data so tampering and spoofed answers can be detected by validating resolvers.
- **Why it happens:** key management and rollover are complex, and some providers do not support it.
- **Impact:** DNS answers can be forged for resolvers that validate nothing, and DANE cannot work.
- **Fix:** sign authoritative zones with modern algorithms (for example ECDSA P-256), follow rollover procedures, publish the DS record at the registrar, and monitor for signing failures.
- **Detect:** `dig +dnssec example.com` and `dig DS example.com`

### 11. Publicly enabled recursion

{sev:high}

- **What:** a resolver that answers recursive queries from anyone on the internet.
- **Why it happens:** default settings, or internal resolvers exposed publicly.
- **Impact:** abuse for amplification DDoS, information leakage, and recon.
- **Fix:** disable recursion on authoritative servers, limit it to trusted networks (`allow-recursion { trusted; };`), rate-limit and monitor public resolvers, and scan periodically.
- **Detect:** from an outside host, `dig @203.0.113.53 example.org A` (a reply with the `ra` flag means recursion is on)

### 12. ANY query enabled

{sev:medium}

- **What:** the `ANY` query type asks for every record at a name.
- **Why it happens:** old troubleshooting habits and servers that answer verbosely by default.
- **Impact:** large responses that help amplification attacks, and extra data exposure.
- **Fix:** return minimal answers to `ANY` (as RFC 8482 allows), add response rate limiting, and update the DNS software.
- **Detect:** `dig ANY example.com @ns1.example.com`

### 13. TXT records leaking sensitive data

{sev:high}

- **What:** secrets such as API keys or provisioning tokens placed in TXT records.
- **Why it happens:** convenience during testing, and not realising DNS is public and cached.
- **Impact:** credential exposure and lateral movement if the secrets still work.
- **Fix:** never store secrets in DNS, rotate anything already published, use a secrets manager, and audit TXT records for long random strings.
- **Detect:** `dig +short TXT example.com`

### 14. CNAME misconfigurations

{sev:medium}

- **What:** CNAME chains, a CNAME at the zone apex, or aliases pointing at external or removed targets.
- **Why it happens:** misunderstanding that a CNAME cannot coexist with other records at the same name, and repointing services without checks.
- **Impact:** resolution and mail delivery failures, plus takeover risk toward third parties.
- **Fix:** avoid apex CNAMEs and long chains, verify target ownership, remove stale aliases, and test across resolvers.
- **Detect:** `dig +noall +answer CNAME www.example.com`

### 15. PTR (reverse DNS) misconfigured

{sev:medium}

- **What:** reverse DNS records mapping an IP back to a hostname, usually controlled by the IP's owner.
- **Why it happens:** no PTR set, or a PTR that does not match the mail server's HELO/EHLO name.
- **Impact:** outbound mail is rejected or marked suspicious, and reputation suffers.
- **Fix:** ask the hosting provider or ISP to set the PTR, match it to the HELO/EHLO name, and update it when IPs are reassigned.
- **Detect:** `dig -x 198.51.100.10 +short`

### 16. Exposed staging and test domains

{sev:high}

- **What:** staging or test hostnames published in public DNS.
- **Why it happens:** test zones pushed to production, or automation that mirrors production and staging.
- **Impact:** weakly hardened services, debug endpoints and leaked credentials, and an easier path into production.
- **Fix:** keep staging in internal DNS, remove test records from public zones, harden what must stay reachable, and audit public DNS for names such as `dev`, `test` and `staging`.
- **Detect:** search certificate transparency logs and enumeration output for those keywords.

### 17. Excessive TTL

{sev:low}

- **What:** TTL controls how long resolvers cache a record. Very high values slow every change.
- **Why it happens:** high defaults in templates, or performance tuning that is never revisited.
- **Impact:** slow rollouts after migrations or incidents, and stale or revoked hosts that keep resolving.
- **Fix:** use moderate TTLs (roughly 300 to 3600 seconds), lower them before planned changes, and document the strategy.
- **Detect:** `dig +noall +answer example.com` (the number after the name is the TTL)

## Quick audit checklist

1. Pull SPF, DKIM, DMARC, MTA-STS and TLSA records for every domain in scope.
2. Test every authoritative name server for AXFR, recursion and `ANY` behaviour.
3. Enumerate subdomains, then check each CNAME target for dangling or claimable services.
4. Review TXT records and public hostnames for secrets and internal or staging names.
5. Confirm DNSSEC signing, DS records and sensible TTLs.
6. Record each result with the exact command, output and a remediation owner.

## References

- RFC 7208 (SPF), RFC 6376 (DKIM), RFC 7489 (DMARC)
- RFC 8461 (MTA-STS), RFC 7672 (DANE for SMTP)
- RFC 4033 to 4035 (DNSSEC), RFC 5936 (AXFR), RFC 8945 (TSIG)
- RFC 4592 (wildcards), RFC 8482 (minimal ANY responses)
