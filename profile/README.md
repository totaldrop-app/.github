<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/totaldrop-app/totaldrop/main/docs/assets/lockup-dark.svg">
  <img src="https://raw.githubusercontent.com/totaldrop-app/totaldrop/main/docs/assets/lockup-light.svg" alt="TotalDrop" width="280">
</picture>

**Any file, to anyone, anywhere.**

*Free, open-source, post-quantum end-to-end encrypted file transfer written in Rust — native Qt 6 / Wayland on Linux, Material 3 Expressive on Android, zero accounts by default, and a formally verified serverless Ghost Ring for familiar devices.*

**[Website](https://totaldrop.app)** · **[Download](https://totaldrop.app/download/)** · **[Main Repository](https://github.com/totaldrop-app/totaldrop)** · [Architecture & ADRs](https://github.com/totaldrop-app/totaldrop-core/tree/main/docs) · [Roadmap](https://totaldrop.app/roadmap/) · [Donate](https://totaldrop.app/donate/) · [X](https://x.com/totaldropapp) · [Instagram](https://www.instagram.com/totaldropapp/) · [Threads](https://www.threads.com/@totaldropapp)

[![CI](https://img.shields.io/github/actions/workflow/status/totaldrop-app/totaldrop/ci.yml?branch=main&event=push&style=flat-square&label=CI)](https://github.com/totaldrop-app/totaldrop/actions/workflows/ci.yml)
[![Linux](https://img.shields.io/github/v/release/totaldrop-app/totaldrop?filter=linux-v*&include_prereleases&style=flat-square&label=Linux&color=6D4AE0)](https://github.com/totaldrop-app/totaldrop/releases?q=linux&expanded=true)
[![Android](https://img.shields.io/badge/Android-closed%20beta-6D4AE0?style=flat-square)](https://totaldrop.app/download/)
[![Core](https://img.shields.io/badge/Core-Rust%20%7C%20unsafe%20forbidden-dea584?style=flat-square)](https://github.com/totaldrop-app/totaldrop/tree/main/crates)
[![Formal Proofs](https://img.shields.io/badge/Tamarin-6%20Models%20%C2%B7%2061%20Lemmas-00756b?style=flat-square)](https://github.com/totaldrop-app/totaldrop/tree/main/formal)
[![Languages](https://img.shields.io/badge/Interface-35%20Languages%20%284%20RTL%29-1E47B8?style=flat-square)](https://github.com/totaldrop-app/totaldrop/tree/main/l10n)
[![License](https://img.shields.io/badge/License-GPL--3.0%20%C2%B7%20MIT%2FApache--2.0%20%C2%B7%20AGPL--3.0-22184F?style=flat-square)](https://github.com/totaldrop-app/totaldrop/blob/main/LICENSING.md)

[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/totaldrop-app/totaldrop/badge)](https://scorecard.dev/viewer/?uri=github.com/totaldrop-app/totaldrop)
[![OpenSSF Best Practices](https://www.bestpractices.dev/projects/16332/badge)](https://www.bestpractices.dev/projects/16332)
[![Sponsor](https://img.shields.io/github/sponsors/ozdil?style=flat-square&label=Sponsor&logo=githubsponsors&color=EA4AAA)](https://github.com/sponsors/ozdil)

<br>

<img src="https://raw.githubusercontent.com/totaldrop-app/totaldrop/main/docs/assets/android.png" alt="TotalDrop on Android: the home screen in light and dark mode, and a verified received transfer" width="820">

<sub>TotalDrop on Android (Material You &amp; Material 3 Expressive): follows system light/dark mode and dynamic colour live</sub>

</div>

---

## Why TotalDrop

| | |
| :--- | :--- |
| **One Short Code, Zero Accounts** | Pick files and share a short code like `7-harbor-rocket` or show a QR code — no email, no phone number, no sign-up. Optional **Ghost Ring** accounts for familiar devices stay strictly serverless on your own hardware ([ADR 0013](https://github.com/totaldrop-app/totaldrop-core/blob/main/docs/decisions/0013-ghost-ring-accounts.md)). |
| **Post-Quantum End-to-End Encryption** | **CPace** turns the short code into a strong session key with a one-guess limit and zero offline brute force, seeding **Noise XXpsk3 + ML-KEM-768** over **QUIC** (TLS 1.3 with pinned raw public keys) and authenticated **STREAM** chunks (`ChaCha20-Poly1305` + `BLAKE3`). Both screens show four verification words before a byte moves. |
| **Direct Across the Internet** | A zero-log rendezvous server introduces both peers and steps aside. Devices connect directly over QUIC wherever networks allow; when firewalls or NAT stand in the way, an encrypted zero-knowledge relay carries traffic it cannot read. Like any hosted endpoint, the server sees IP addresses and Cloudflare retains a request sample for at least 31 days ([privacy policy](https://totaldrop.app/privacy)). |
| **Formally Verified & Memory-Safe Rust** | All cryptography, wire parsers, and path-confinement helpers live strictly in Rust (`unsafe_code = "forbid"`, zeroize-on-drop) — never in UI layers. Backed by **6 Tamarin Prover models** (**61 lemmas**, **27 regression mutants**) and **6 `cargo-fuzz` targets**. |
| **At Home on Every System** | Follows your system's light or dark theme, accent colour, language, regional number formats, and reduced-motion preference live without restarting. Linux ships native **Qt 6 + QML on Wayland** (adapting live to KDE Plasma, Hyprland, GNOME, and Omarchy); Android uses **Material 3 Expressive**; native WinUI 3 and SwiftUI clients are on the roadmap. |
| **Free, Open Source & Donation-Funded** | Zero ads, zero trackers, zero venture capital, zero paid tiers. Every package builds reproducibly in GitHub Actions with `SHA256SUMS` and keyless **Sigstore** provenance. Every cost and donation is published line by line at [totaldrop.app/donate](https://totaldrop.app/donate/). |

---

## Native Linux Desktop

<div align="center">

<img src="https://raw.githubusercontent.com/totaldrop-app/totaldrop/main/docs/assets/linux.png" alt="TotalDrop on Linux (Omarchy): native Qt 6 and QML taking colours, corners, fonts, and icons from the desktop" width="600">

<sub>Native Qt 6 &amp; QML on Wayland (Omarchy): colours, corners, fonts, and icons follow KDE Plasma, Hyprland, GNOME, and Omarchy themes live</sub>

</div>

---

## How a Transfer Works

```mermaid
flowchart LR
    A["Short Code<br/>(7-harbor-rocket / QR)"] --> B["CPace PAKE<br/>(1 guess per transfer)"]
    B --> C["Rendezvous<br/>(zero-log introduction)"]
    C --> D["QUIC Direct<br/>(or Zero-Knowledge Relay)"]
    D --> E["Noise XXpsk3<br/>+ ML-KEM-768"]
    E --> F["4-Word Verification<br/>&amp; STREAM BLAKE3"]
```

1. **Short code:** The sender requests a short code from rendezvous — the sole secret shared between the two people.
2. **Online-only PAKE:** Both devices derive a strong key with **CPace**; an attacker gets one guess per transfer and cannot brute-force codes offline.
3. **Hybrid post-quantum channel:** Peers connect over **QUIC** (TLS 1.3 with pinned raw public keys) and complete **Noise XXpsk3 + ML-KEM-768**, then confirm the same four verification words.
4. **Authenticated streaming:** Payloads move in 1 MiB **STREAM** chunks authenticated with `ChaCha20-Poly1305` and domain-separated `BLAKE3` keys as each chunk arrives.

Full specification notes live in [docs/protocol-v0.1-notes.md](https://github.com/totaldrop-app/totaldrop/blob/main/docs/protocol-v0.1-notes.md), the server boundary in the [threat model](https://github.com/totaldrop-app/totaldrop-core/blob/main/docs/threat-model.md), and operational disclosures in the [privacy policy](https://totaldrop.app/privacy).

---

## Download & Quick Start

| Platform | Get it | Notes |
| :--- | :--- | :--- |
| **Linux** (`x86-64` & `ARM64`) | [GitHub Releases](https://github.com/totaldrop-app/totaldrop/releases?q=linux&expanded=true) · [totaldrop.app/download](https://totaldrop.app/download/) | Native packages: Arch / Omarchy (`.pkg.tar.zst`), Debian / Ubuntu (`.deb`), Fedora (`.rpm`), Flatpak (Qt 6.8+) |
| **Android** | [Join closed beta](mailto:hello@totaldrop.app?subject=TotalDrop%20Android%20beta) | Android 15 or newer, Google Play by invitation |
| **Command line** | `cargo install --git https://github.com/totaldrop-app/totaldrop totaldrop-cli` | Linux, macOS, Windows (prebuilt Linux CLI binaries on GitHub Releases) |
| **Windows, macOS, iOS** | [Roadmap](https://totaldrop.app/roadmap/) | Native WinUI 3 (Microsoft Store) and SwiftUI 6 (Apple signing funded first by donations) |

Every release artifact is built exclusively in GitHub Actions from a tagged commit — never on a developer's machine — and ships with `SHA256SUMS` and keyless Sigstore build provenance:

```bash
gh attestation verify <package-file> --repo totaldrop-app/totaldrop
```

> [!NOTE]
> **Beta.** TotalDrop has not undergone an independent third-party security audit yet. Do not rely on beta builds for sensitive files.

---

## Detailed Reference

<details>
<summary><strong>Active Repository &amp; Modular Ecosystem (11 Repositories · 53 Active Sub-Platform × CPU Targets)</strong></summary>

Active day-to-day development, GitHub Releases, CI, and `totaldrop.app` deployments run in **[totaldrop-app/totaldrop](https://github.com/totaldrop-app/totaldrop)**. The modular repositories below isolate platform-specific packaging recipes, formal verification suites, and architecture mirrors ([ADR 0019](https://github.com/totaldrop-app/totaldrop-core/blob/main/docs/decisions/0019-english-by-default.md), [ADR 0020](https://github.com/totaldrop-app/totaldrop-core/blob/main/docs/decisions/0020-modular-subplatform-matrix.md)). The `53` active target count covers client repositories only (`linux` 16 + `android` 10 + `windows` 6 + `macos` 6 + `ios-tvos` 6 + `cli-bsd` 9), excluding `totaldrop-core` and `totaldrop-servers`.

| Repository | Scope | Sub-Platform Formats &amp; CPU Architectures |
| :--- | :--- | :--- |
| **[totaldrop](https://github.com/totaldrop-app/totaldrop)** | Active flagship repository: Rust core, CLI, Linux Qt 6, Android Flutter, formal models, fuzzers, servers &amp; site | Active releases (`linux-v*`, `android-v*`, `cli-v*`) &amp; Cloudflare production deploys |
| **[totaldrop-core](https://github.com/totaldrop-app/totaldrop-core)** | Shared Rust protocol (`CPace`, `Noise XXpsk3`, `ML-KEM-768`), Ghost Ring primitives, 35-language `l10n/` single source of truth, and canonical `docs/` | `x86_64`, `arm64`, `riscv64gc`, `armv7`, `wasm32-simd128` _(pure-Rust `wasm32-unknown-unknown` library check only; browser target shelved)_ |
| **[totaldrop-formal-fuzz](https://github.com/totaldrop-app/totaldrop-formal-fuzz)** | Tamarin Prover symbolic security proofs &amp; `cargo-fuzz` harnesses | Formal models (`formal/*.spthy`) &amp; continuous fuzzing |
| **[totaldrop-servers](https://github.com/totaldrop-app/totaldrop-servers)** | Cloudflare Rendezvous &amp; Relay Workers + self-hosted Rust servers | Cloudflare Edge + Linux (`x86_64`, `arm64`) |
| **[totaldrop-site](https://github.com/totaldrop-app/totaldrop-site)** | `totaldrop.app` static site, 35-language URLs &amp; privacy policy | Cloudflare Pages (`totaldrop.app`) |
| **[totaldrop-linux](https://github.com/totaldrop-app/totaldrop-linux)** | Native Qt 6 / Wayland desktop client &amp; file-manager menus | `deb`, `rpm`, `tar.gz`, `arch` (`x86_64`, `arm64`, `riscv64`) · `flatpak`, `appimage` (`x86_64`, `arm64`) |
| **[totaldrop-android](https://github.com/totaldrop-app/totaldrop-android)** | Android (Material 3 Expressive) &amp; Android TV client | `play-aab` · `fdroid-apk`, `split-apk`, `tv-apk` (`arm64-v8a`, `armeabi-v7a`, `x86_64`) |
| **[totaldrop-windows](https://github.com/totaldrop-app/totaldrop-windows)** | Native WinUI 3 client over Rust IPC/FFI bridge | `msix`, `winget`, `portable-zip` (`x86_64`, `arm64`) |
| **[totaldrop-macos](https://github.com/totaldrop-app/totaldrop-macos)** | Native SwiftUI 6 / AppKit macOS client | `dmg`, `pkg`, `homebrew` (`arm64`, `x86_64`) |
| **[totaldrop-ios-tvos](https://github.com/totaldrop-app/totaldrop-ios-tvos)** | Native SwiftUI 6 iOS, iPadOS &amp; tvOS client + Share Extension | `ios-ipa`, `tvos-ipa` (`arm64`, `sim-arm64`, `sim-x86_64`) |
| **[totaldrop-cli-bsd](https://github.com/totaldrop-app/totaldrop-cli-bsd)** | Standalone terminal CLI &amp; BSD packages | `static-tar.gz`, `freebsd-pkg`, `openbsd-pkg` (`x86_64`, `arm64`, `riscv64`) |
| **[totaldrop-web-wasm](https://github.com/totaldrop-app/totaldrop-web-wasm)** | _Reserved / shelved_[^web-wasm] | None (`wasm32-simd128`, `wasm32-baseline` shelved) |

</details>

<details>
<summary><strong>Cryptographic Suite (TD0) &amp; Security Verification</strong></summary>

| Layer | Implementation |
| :--- | :--- |
| **PAKE** | `CPace` — one online guess per transfer; eliminates offline dictionary attacks on short codes |
| **Transport** | `QUIC` (TLS 1.3 with pinned raw public keys) + automatic fallback over an encrypted zero-knowledge relay |
| **Post-Quantum Handshake** | `Noise XXpsk3` + `ML-KEM-768` (FIPS 203), seeded with the CPace pre-shared key |
| **Payload &amp; KDF** | `ChaCha20-Poly1305` `STREAM` authenticated 1 MiB chunks (`16`-byte Poly1305 tag) + domain-separated `BLAKE3` (`Purpose`-scoped contexts) + 4-word SAS |
| **Ghost Ring Design** | Serverless device-ring accounts using hybrid `Ed25519` + `ML-DSA-65` signatures ([ADR 0013](https://github.com/totaldrop-app/totaldrop-core/blob/main/docs/decisions/0013-ghost-ring-accounts.md)) |
| **Memory &amp; Boundary Safety** | `unsafe_code = "forbid"` in Rust protocol crates, `zeroize` / `ZeroizeOnDrop` on key material and handshake secrets, strict receiver path confinement, Bidi/control-char sanitization |
| **Formal Proofs** | **6** Tamarin Prover symbolic models, **61** lemmas, and **27** regression mutants verified automatically in CI (`formal/`) |
| **Continuous Fuzzing** | **6** `cargo-fuzz` harnesses (`code`, `message`, `path`, `portmap`, `relay`, `wire`) covering untrusted wire, code, relay, and path parsers |
| **Supply Chain** | Reproducible CI builds (`SOURCE_DATE_EPOCH`), `SHA256SUMS`, keyless Sigstore attestations, `cargo-deny`, REUSE/SPDX checks, OpenSSF Scorecard &amp; Best Practices (`#16332`) |

</details>

<details>
<summary><strong>Try Locally in Three Terminals (CLI &amp; Self-Hosted Rendezvous)</strong></summary>

```bash
git clone https://github.com/totaldrop-app/totaldrop.git
cd totaldrop
cargo build --release
```

Run a complete local end-to-end transfer on one machine in three terminals:

```bash
# 1. Start a local rendezvous server
./target/release/totaldrop-rendezvous 127.0.0.1:4000

# 2. Send a folder (prints a transfer code such as 3-harbor-rocket)
TOTALDROP_SERVER=ws://127.0.0.1:4000 ./target/release/totaldrop send ./photos

# 3. Receive on the other side
TOTALDROP_SERVER=ws://127.0.0.1:4000 ./target/release/totaldrop receive 3-harbor-rocket
```

Both sides display the same four verification words. Unencrypted `ws://` is accepted exclusively for a loopback server on the same host; remote endpoints always require `wss://`.

</details>

<details>
<summary><strong>35 Interface Languages &amp; Regional Formatting</strong></summary>

TotalDrop ships in **35 languages** from a single `l10n/` source of truth with ICU plurals and CLDR regional number formatting ([ADR 0008](https://github.com/totaldrop-app/totaldrop-core/blob/main/docs/decisions/0008-languages-and-regions.md)): Arabic, Bengali, Chinese (Simplified &amp; Traditional), Czech, Danish, Dutch, English, Finnish, French, German, Greek, Hebrew, Hindi, Hungarian, Indonesian, Italian, Japanese, Korean, Malay, Norwegian Bokmål, Persian, Polish, Portuguese (Brazil &amp; Portugal), Romanian, Russian, Spanish, Swahili, Swedish, Thai, Turkish, Ukrainian, Urdu, and Vietnamese — including **4 right-to-left (RTL)** layouts (Arabic, Hebrew, Persian, Urdu).

English and Turkish are native-speaker reviewed; the remaining 33 languages are community drafts, so the apps keep critical security prompts (verification words, wrong code, accept, and decline) locked to English until a native reviewer signs off. Help translate in [docs/ceviri.md](https://github.com/totaldrop-app/totaldrop/blob/main/docs/ceviri.md).

</details>

<details>
<summary><strong>Licensing &amp; Governance</strong></summary>

| Scope | License | Rationale |
| :--- | :--- | :--- |
| Protocol libraries (`totaldrop-crypto`, `totaldrop-proto`, `totaldrop-core`, `totaldrop-l10n`), `fuzz/`, and `l10n/` | `MIT OR Apache-2.0` | Anyone can implement a compatible client or library without license friction |
| Client apps (`totaldrop-cli`, Android, Linux), packaging, tooling &amp; `site/` | `GPL-3.0-or-later` | Keeps TotalDrop apps and derived clients free software (bundled fonts: `OFL-1.1`) |
| Rendezvous &amp; relay servers (`server/`) | `AGPL-3.0-or-later` | Ensures modified hosted servers publish their source code |

All engineering, issues, pull requests, and reviews across `totaldrop-app` run **100% in English** ([ADR 0019](https://github.com/totaldrop-app/totaldrop-core/blob/main/docs/decisions/0019-english-by-default.md)), tracked publicly on the [TotalDrop Organization Kanban Board](https://github.com/orgs/totaldrop-app/projects/1). Every merge to `main` requires passing `CI` and explicit Co-Maintainer approval (`@ozdil` / `@sadikkuzu`) with zero direct pushes or bypass actors ([GOVERNANCE.md](https://github.com/totaldrop-app/.github/blob/main/GOVERNANCE.md)).

</details>

---

## Security, Contributing & Support

* **Security:** Report vulnerabilities privately via [SECURITY.md](https://github.com/totaldrop-app/.github/blob/main/SECURITY.md) (`security@totaldrop.app`) or GitHub Private Vulnerability Reporting — never in a public issue.
* **Contributing:** Read [CONTRIBUTING.md](https://github.com/totaldrop-app/.github/blob/main/CONTRIBUTING.md), [GOVERNANCE.md](https://github.com/totaldrop-app/.github/blob/main/GOVERNANCE.md), and [CODE_OF_CONDUCT.md](https://github.com/totaldrop-app/.github/blob/main/CODE_OF_CONDUCT.md) before opening a pull request.
* **Support:** Donations fund relay infrastructure, Apple Developer Program signing for macOS and iOS, and an independent security audit prior to 1.0 ([ADR 0005](https://github.com/totaldrop-app/totaldrop-core/blob/main/docs/decisions/0005-donations.md)). Support development via [GitHub Sponsors](https://github.com/sponsors/ozdil) or [Buy Me a Coffee](https://buymeacoffee.com/ozdil), and inspect the public ledger at [totaldrop.app/donate](https://totaldrop.app/donate/).

<a href="https://github.com/sponsors/ozdil"><img src="https://img.shields.io/badge/Sponsor%20on%20GitHub-EA4AAA?logo=githubsponsors&logoColor=white&style=flat-square" alt="Sponsor on GitHub"></a>

[^web-wasm]: Browser receiver is marked `Not planned` in [totaldrop-app/totaldrop#30](https://github.com/totaldrop-app/totaldrop/issues/30); Rendezvous and Relay servers reject WebSocket requests carrying a browser `Origin` header with HTTP `403` per [totaldrop-app/totaldrop#450](https://github.com/totaldrop-app/totaldrop/issues/450), [totaldrop-app/totaldrop#453](https://github.com/totaldrop-app/totaldrop/pull/453), and threat model [T9](https://github.com/totaldrop-app/totaldrop/blob/3d43e09279dc80b532beb0efe1c522233ad84ca1/docs/tehdit-modeli.md?plain=1#L73).
