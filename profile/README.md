<!-- SPDX-FileCopyrightText: 2026 The TotalDrop Contributors -->
<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/hero-dark.svg">
  <img src="./assets/hero-light.svg" alt="TotalDrop — Any file, to anyone, anywhere. Open-source, post-quantum end-to-end encrypted file transfer written in Rust across desktop, mobile, tablet, wearable, TV, spatial, and CLI platforms." width="100%">
</picture>

<br>

**[Website](https://totaldrop.app)** · **[Download](https://totaldrop.app/download/)** · **[Organization Kanban (#1)](https://github.com/orgs/totaldrop-app/projects/1)** · **[Core Protocol &amp; ADRs](https://github.com/totaldrop-app/totaldrop-core/tree/main/docs)** · **[Roadmap](https://totaldrop.app/roadmap/)** · **[Donate](https://totaldrop.app/donate/)** · [X](https://x.com/totaldropapp) · [Instagram](https://www.instagram.com/totaldropapp/) · [Threads](https://www.threads.com/@totaldropapp)

<br>

[![CI](https://img.shields.io/github/actions/workflow/status/totaldrop-app/totaldrop/ci.yml?branch=main&event=push&style=flat-square&label=CI)](https://github.com/totaldrop-app/totaldrop/actions/workflows/ci.yml)
[![Linux](https://img.shields.io/github/v/release/totaldrop-app/totaldrop?filter=linux-v*&include_prereleases&style=flat-square&label=Linux&color=1E47B8)](https://github.com/totaldrop-app/totaldrop/releases?q=linux&expanded=true)
[![Android](https://img.shields.io/badge/Android-closed%20beta-1E47B8?style=flat-square)](https://totaldrop.app/download/)
[![Rust Core](https://img.shields.io/badge/Core-Rust%20%7C%20unsafe%20forbidden-0F766E?style=flat-square)](https://github.com/totaldrop-app/totaldrop-core)
[![Formal Proofs](https://img.shields.io/badge/Tamarin-Formal%20Proofs-0F766E?style=flat-square)](https://github.com/totaldrop-app/totaldrop-formal)
[![Languages](https://img.shields.io/badge/Interface-35%20Languages%20%284%20RTL%29-1E47B8?style=flat-square)](https://github.com/totaldrop-app/totaldrop-core/tree/main/l10n)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/totaldrop-app/totaldrop/badge)](https://scorecard.dev/viewer/?uri=github.com/totaldrop-app/totaldrop)
[![OpenSSF Best Practices](https://www.bestpractices.dev/projects/16332/badge)](https://www.bestpractices.dev/projects/16332)
[![Sponsor](https://img.shields.io/github/sponsors/ozdil?style=flat-square&label=Sponsor&logo=githubsponsors&color=EA4AAA)](https://github.com/sponsors/ozdil)

</div>

---

## Transfer Pipeline

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/pipeline-dark.svg">
  <img src="./assets/pipeline-light.svg" alt="TotalDrop TD0 Zero-Knowledge Pipeline: 01 One-Time Code with CPace PAKE, 02 Introduction-Only Rendezvous and Direct QUIC or Encrypted Relay, 03 Hybrid Post-Quantum Noise XXpsk3 plus ML-KEM-768 Handshake with 4-word SAS, 04 ChaCha20-Poly1305 STREAM with BLAKE3." width="100%">
</picture>

</div>

1. **One short code, zero accounts:** The sender requests a one-time code (such as `7-harbor-rocket`) or shows a QR code. Optional **Ghost Ring** accounts for familiar devices stay strictly serverless on your own hardware ([ADR 0013](https://github.com/totaldrop-app/totaldrop-core/blob/main/docs/decisions/0013-ghost-ring-accounts.md)).
2. **Online-only PAKE (`CPace`):** Eliminates offline dictionary brute force — an attacker gets a single online guess per transfer.
3. **Direct QUIC first, zero-knowledge relay fallback:** A rendezvous server that keeps no logs of its own introduces peers and steps aside. When NAT or firewalls block direct UDP/QUIC, an encrypted relay forwards ciphertext it cannot read. Like any hosted endpoint, the server sees IP addresses and Cloudflare retains a request sample for at least 31 days ([privacy policy](https://totaldrop.app/privacy)).
4. **Post-quantum E2EE &amp; verified streaming:** Peers complete **Noise XXpsk3 + ML-KEM-768** over pinned TLS 1.3 raw public keys, confirm the same four verification words, and stream 1 MiB `ChaCha20-Poly1305` chunks authenticated with domain-separated `BLAKE3` into a strictly confined receiver directory.

---

## Shipped Native Apps

<div align="center">

<img src="https://raw.githubusercontent.com/totaldrop-app/totaldrop/main/docs/assets/android.png" alt="TotalDrop on Android: home screen in light and dark mode, and a verified received transfer" width="840">

<sub><strong>Android (Material You &amp; Material 3 Expressive):</strong> adapts live to system light/dark mode, dynamic colour, and 35 interface languages</sub>

<br><br>

<img src="https://raw.githubusercontent.com/totaldrop-app/totaldrop/main/docs/assets/linux.png" alt="TotalDrop on Linux (Omarchy): native Qt 6 and QML taking colours, corners, fonts, and icons from the desktop" width="620">

<sub><strong>Linux (Qt 6 + QML on Wayland):</strong> adapts live to KDE Plasma, Hyprland, GNOME, and Omarchy themes without restarting</sub>

</div>

---

## Modular 1-Platform-1-Repository Ecosystem

Every platform, packaging format, formal verifier, and fuzzing suite lives in its own dedicated repository under `totaldrop-app` so contributors, reviewers, CI runners, and store pipelines remain cleanly isolated and easy to assign ([ADR 0020](https://github.com/totaldrop-app/totaldrop-core/blob/main/docs/decisions/0020-modular-subplatform-matrix.md), [Kanban Project #1](https://github.com/orgs/totaldrop-app/projects/1)).

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/ecosystem-dark.svg">
  <img src="./assets/ecosystem-light.svg" alt="TotalDrop Modular 1-Platform-1-Repository Architecture grouped into Core and Security, Desktop and CLI, Mobile and Tablet, Wearables TV and Spatial, and Web and Governance." width="100%">
</picture>

</div>

### Repository Directory &amp; Contributor Ownership

| Category | Repository | Scope &amp; Stack | Stage |
| :--- | :--- | :--- | :--- |
| **Core** | **[totaldrop-core](https://github.com/totaldrop-app/totaldrop-core)** | Shared Rust TD0 protocol (`CPace`, `Noise XXpsk3`, `ML-KEM-768`), Ghost Ring primitives, 35-language `l10n/` SSOT &amp; canonical `docs/` | `Shipped Beta` |
| **Security** | **[totaldrop-formal](https://github.com/totaldrop-app/totaldrop-formal)** | Tamarin Prover symbolic proofs (protocol models, lemmas, and regression mutants verified in CI) | `Split Bootstrap` |
| **Security** | **[totaldrop-fuzz](https://github.com/totaldrop-app/totaldrop-fuzz)** | Continuous `cargo-fuzz` harnesses for wire, protocol, path, IPC &amp; platform parsers | `Split Bootstrap` |
| **Infra** | **[totaldrop-servers](https://github.com/totaldrop-app/totaldrop-servers)** | Cloudflare Rendezvous &amp; Relay Workers + self-hosted Rust servers (`x86_64`, `arm64`) | `Production` |
| **Desktop** | **[totaldrop-linux](https://github.com/totaldrop-app/totaldrop-linux)** | Native Qt 6 / QML Wayland Linux &amp; SteamOS client (`deb`, `rpm`, `arch`, `flatpak`, `appimage`, `tar.gz`) | `Shipped Beta` |
| **Desktop** | **[totaldrop-windows](https://github.com/totaldrop-app/totaldrop-windows)** | Native Windows 11 WinUI 3 (.NET Native AOT, Fluent 2) + File Explorer extension (`msix`, `winget`, `zip`) | `Active Dev` |
| **Desktop** | **[totaldrop-macos](https://github.com/totaldrop-app/totaldrop-macos)** | Native Swift 6 / SwiftUI &amp; AppKit macOS client (`dmg`, `pkg`, `homebrew` · `arm64`, `x86_64`) | `Active Dev` |
| **CLI** | **[totaldrop-cli](https://github.com/totaldrop-app/totaldrop-cli)** | Universal headless Rust CLI (`totaldrop`) across Linux, macOS &amp; Windows (`x86_64`, `arm64`, `riscv64`) | `Split Bootstrap` |
| **BSD** | **[totaldrop-freebsd](https://github.com/totaldrop-app/totaldrop-freebsd)** | Native FreeBSD port &amp; `pkg` units (`x86_64`, `arm64`, `riscv64`) | `Split Bootstrap` |
| **BSD** | **[totaldrop-openbsd](https://github.com/totaldrop-app/totaldrop-openbsd)** | Native OpenBSD port &amp; `pkg` units (`x86_64`, `arm64`, `riscv64`) | `Split Bootstrap` |
| **Mobile** | **[totaldrop-android](https://github.com/totaldrop-app/totaldrop-android)** | Native Material 3 Expressive Android phone, tablet &amp; foldable client (`16 KB` ELF · `play-aab`, `fdroid-apk`, `split-apk`) | `Closed Beta` |
| **Mobile** | **[totaldrop-ios](https://github.com/totaldrop-app/totaldrop-ios)** | Native Swift 6 / SwiftUI iOS client &amp; Share Extension (`arm64` &amp; Simulator XCFramework) | `Split Bootstrap` |
| **Tablet** | **[totaldrop-ipados](https://github.com/totaldrop-app/totaldrop-ipados)** | Native Swift 6 / SwiftUI iPadOS client (Stage Manager, Split View, Drag &amp; Drop, keyboard shortcuts) | `Split Bootstrap` |
| **Wearable** | **[totaldrop-wearos](https://github.com/totaldrop-app/totaldrop-wearos)** | Native Jetpack Compose for Wear OS client (quick-code receive, 4-word SAS, Ghost Ring handoff) | `Open Roles` |
| **TV** | **[totaldrop-android-tv](https://github.com/totaldrop-app/totaldrop-android-tv)** | Native Jetpack Compose for TV (Android TV / Google TV) client with D-pad focus navigation | `Split Bootstrap` |
| **Wearable** | **[totaldrop-watchos](https://github.com/totaldrop-app/totaldrop-watchos)** | Native Swift 6 / SwiftUI Apple watchOS companion &amp; wrist verification client | `Open Roles` |
| **TV** | **[totaldrop-tvos](https://github.com/totaldrop-app/totaldrop-tvos)** | Native Swift 6 / SwiftUI Apple tvOS living-room client &amp; Siri Remote focus UX | `Split Bootstrap` |
| **Spatial** | **[totaldrop-visionos](https://github.com/totaldrop-app/totaldrop-visionos)** | Native Swift 6 / SwiftUI Apple visionOS spatial computing client | `Open Roles` |
| **Web** | **[totaldrop-site](https://github.com/totaldrop-app/totaldrop-site)** | Zero-tracker 35-language static site on Cloudflare Pages (`totaldrop.app`) | `Production` |
| **Umbrella** | **[totaldrop](https://github.com/totaldrop-app/totaldrop)** | Active flagship release repository (`linux-v*`, `android-v*`, `cli-v*`) &amp; Cloudflare production deploys | `Active Releases` |
| **Policy** | **[.github](https://github.com/totaldrop-app/.github)** | Organization profile, `GOVERNANCE.md`, `SECURITY.md`, issue templates &amp; Project #1 Kanban sync | `Production` |
| **Reserved** | **[totaldrop-web-wasm](https://github.com/totaldrop-app/totaldrop-web-wasm)** | _Reserved / shelved_[^web-wasm] — no browser receiver planned | `Not Planned` |

> **Transition notice:** Combined legacy repositories (`totaldrop-ios-tvos`, `totaldrop-cli-bsd`, `totaldrop-formal-fuzz`) remain non-destructively open while pending pull requests finish Co-Maintainer review, after which their code migrates to the standalone repositories above.

---

## Download &amp; Verify Provenance

| Platform | Channel | Notes |
| :--- | :--- | :--- |
| **Linux** (`x86_64` &amp; `ARM64`) | [GitHub Releases](https://github.com/totaldrop-app/totaldrop/releases?q=linux&expanded=true) · [totaldrop.app/download](https://totaldrop.app/download/) | Arch / Omarchy (`.pkg.tar.zst`), Debian / Ubuntu (`.deb`), Fedora (`.rpm`), Flatpak (Qt 6.8+) |
| **Android** | [Join closed beta](mailto:hello@totaldrop.app?subject=TotalDrop%20Android%20beta) | Android 15 or newer, Google Play by invitation |
| **Command line** | `cargo install --git https://github.com/totaldrop-app/totaldrop totaldrop-cli` | Linux, macOS, Windows (prebuilt Linux CLI binaries on GitHub Releases) |
| **Windows, Apple &amp; Wearables** | [Roadmap](https://totaldrop.app/roadmap/) · [Project #1 Kanban](https://github.com/orgs/totaldrop-app/projects/1) | Native WinUI 3, SwiftUI 6 (Apple signing funded by donations), Compose for Wear OS &amp; TV |

Every official binary builds exclusively in GitHub Actions from a tagged commit (`SOURCE_DATE_EPOCH`) and ships with `SHA256SUMS` and keyless **Sigstore** provenance:

```bash
gh attestation verify <package-file> --repo totaldrop-app/totaldrop
```

---

## Technical Deep Dives

<details>
<summary><strong>Cryptographic Suite (TD0) &amp; Security Guarantees</strong></summary>

| Layer | Implementation |
| :--- | :--- |
| **PAKE** | `CPace` — one online guess per transfer; eliminates offline dictionary attacks on short codes |
| **Transport** | `QUIC` (TLS 1.3 with pinned raw public keys) + automatic fallback over an encrypted zero-knowledge relay |
| **Post-Quantum Handshake** | `Noise XXpsk3` + `ML-KEM-768` (FIPS 203), seeded with the CPace pre-shared key |
| **Payload &amp; KDF** | `ChaCha20-Poly1305` `STREAM` authenticated 1 MiB chunks (`16`-byte Poly1305 tag) + domain-separated `BLAKE3` (`Purpose`-scoped contexts) + 4-word SAS |
| **Ghost Ring Design** | Serverless device-ring accounts using hybrid `Ed25519` + `ML-DSA-65` signatures ([ADR 0013](https://github.com/totaldrop-app/totaldrop-core/blob/main/docs/decisions/0013-ghost-ring-accounts.md)) |
| **Memory &amp; Boundary Safety** | `unsafe_code = "forbid"` in Rust protocol crates, `zeroize` / `ZeroizeOnDrop` on key material and handshake secrets, strict receiver path confinement, Bidi/control-char sanitization |
| **Formal Proofs** | Tamarin Prover symbolic models, security lemmas, and regression mutants verified automatically in CI (`totaldrop/formal/`, migrating to `totaldrop-formal`) |
| **Continuous Fuzzing** | Continuous `cargo-fuzz` harnesses (`code`, `message`, `path`, `portmap`, `relay`, `wire`, plus platform IPC/URI parsers in `totaldrop-fuzz`) |
| **Supply Chain** | Reproducible CI builds (`SOURCE_DATE_EPOCH`), `SHA256SUMS`, keyless Sigstore attestations, `cargo-deny`, REUSE 3.3 / SPDX checks, OpenSSF Scorecard &amp; Best Practices (`#16332`) |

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

TotalDrop ships in **35 languages** from a single `totaldrop-core/l10n/` source of truth with ICU plurals and CLDR regional number formatting ([ADR 0008](https://github.com/totaldrop-app/totaldrop-core/blob/main/docs/decisions/0008-languages-and-regions.md)): Arabic, Bengali, Chinese (Simplified &amp; Traditional), Czech, Danish, Dutch, English, Finnish, French, German, Greek, Hebrew, Hindi, Hungarian, Indonesian, Italian, Japanese, Korean, Malay, Norwegian Bokmål, Persian, Polish, Portuguese (Brazil &amp; Portugal), Romanian, Russian, Spanish, Swahili, Swedish, Thai, Turkish, Ukrainian, Urdu, and Vietnamese — including **4 right-to-left (RTL)** layouts (Arabic, Hebrew, Persian, Urdu).

English and Turkish are native-speaker reviewed; the remaining 33 languages are community drafts, so apps keep critical security prompts (verification words, wrong code, accept, and decline) locked to English until a native reviewer signs off.

</details>

<details>
<summary><strong>Licensing &amp; Governance</strong></summary>

| Scope | License | Rationale |
| :--- | :--- | :--- |
| Protocol libraries (`totaldrop-crypto`, `totaldrop-proto`, `totaldrop-core`, `totaldrop-l10n`), `totaldrop-fuzz`, and `l10n/` | `MIT OR Apache-2.0` | Anyone can implement a compatible client or library without license friction |
| Client apps (`totaldrop-cli`, Linux, Android, Windows, Apple, Wearables, TV, Spatial, BSD), `totaldrop-formal`, packaging &amp; `totaldrop-site` | `GPL-3.0-or-later` | Keeps TotalDrop apps and derived clients free software (bundled fonts: `OFL-1.1`) |
| Rendezvous &amp; relay servers (`totaldrop-servers`) | `AGPL-3.0-or-later` | Ensures modified hosted servers publish their source code |

All engineering, issues, pull requests, and reviews across `totaldrop-app` run **100% in English** ([ADR 0019](https://github.com/totaldrop-app/totaldrop-core/blob/main/docs/decisions/0019-english-by-default.md)), tracked publicly on the [TotalDrop Organization Kanban Board](https://github.com/orgs/totaldrop-app/projects/1). Every merge to `main` requires passing `CI` and explicit Co-Maintainer approval (`@ozdil` / `@sadikkuzu`) with zero direct pushes or bypass actors ([GOVERNANCE.md](https://github.com/totaldrop-app/.github/blob/main/GOVERNANCE.md)).

</details>

---

## Security, Contributing &amp; Support

* **Security:** Report vulnerabilities privately via [SECURITY.md](https://github.com/totaldrop-app/.github/blob/main/SECURITY.md) (`security@totaldrop.app`) or GitHub Private Vulnerability Reporting — never in a public issue.
* **Contributing &amp; Open Roles:** Pick any platform repository above or browse the [Organization Kanban Board](https://github.com/orgs/totaldrop-app/projects/1). Read [CONTRIBUTING.md](https://github.com/totaldrop-app/.github/blob/main/CONTRIBUTING.md), [GOVERNANCE.md](https://github.com/totaldrop-app/.github/blob/main/GOVERNANCE.md), and [CODE_OF_CONDUCT.md](https://github.com/totaldrop-app/.github/blob/main/CODE_OF_CONDUCT.md) before opening a pull request.
* **Support:** Donations fund relay infrastructure, Apple Developer Program signing for macOS and Apple devices, and an independent security audit prior to 1.0 ([ADR 0005](https://github.com/totaldrop-app/totaldrop-core/blob/main/docs/decisions/0005-donations.md)). Support development via [GitHub Sponsors](https://github.com/sponsors/ozdil) and inspect the public line-by-line ledger at [totaldrop.app/donate](https://totaldrop.app/donate/).

<a href="https://github.com/sponsors/ozdil"><img src="https://img.shields.io/badge/Sponsor%20on%20GitHub-EA4AAA?logo=githubsponsors&logoColor=white&style=flat-square" alt="Sponsor on GitHub"></a>

[^web-wasm]: Browser receiver is marked `Not planned` in [totaldrop-app/totaldrop#30](https://github.com/totaldrop-app/totaldrop/issues/30); Rendezvous and Relay servers reject WebSocket requests carrying a browser `Origin` header with HTTP `403` per [totaldrop-app/totaldrop#450](https://github.com/totaldrop-app/totaldrop/issues/450), [totaldrop-app/totaldrop#453](https://github.com/totaldrop-app/totaldrop/pull/453), and threat model [T9](https://github.com/totaldrop-app/totaldrop/blob/3d43e09279dc80b532beb0efe1c522233ad84ca1/docs/tehdit-modeli.md?plain=1#L73).
