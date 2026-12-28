<!-- SPDX-FileCopyrightText: 2026 The TotalDrop Contributors -->
<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/hero-dark.svg">
  <img src="./assets/hero-light.svg" alt="TotalDrop — Protocol TD0 Monochrome Systems Overview. Any file, to anyone, anywhere. Open-source, post-quantum end-to-end encrypted file transfer written in Rust across desktop, mobile, tablet, wearable, TV, spatial, and CLI platforms." width="100%">
</picture>

<br>

[`totaldrop.app`](https://totaldrop.app) · [`download`](https://totaldrop.app/download/) · [`kanban #1`](https://github.com/orgs/totaldrop-app/projects/1) · [`protocol & adrs`](https://github.com/totaldrop-app/totaldrop-core/tree/main/docs) · [`roadmap`](https://totaldrop.app/roadmap/) · [`team`](https://totaldrop.app/team/) · [`brand`](https://totaldrop.app/brand/) · [`donate`](https://totaldrop.app/donate/) · [`x`](https://x.com/totaldropapp) · [`instagram`](https://www.instagram.com/totaldropapp/) · [`threads`](https://www.threads.com/@totaldropapp)

<br>

[![CI](https://img.shields.io/github/actions/workflow/status/totaldrop-app/totaldrop/ci.yml?branch=main&event=push&style=flat-square&label=CI&labelColor=09090B&color=27272E)](https://github.com/totaldrop-app/totaldrop/actions/workflows/ci.yml)
[![Linux](https://img.shields.io/github/v/release/totaldrop-app/totaldrop?filter=linux-v*&include_prereleases&style=flat-square&label=Linux&labelColor=09090B&color=27272E)](https://github.com/totaldrop-app/totaldrop/releases?q=linux&expanded=true)
[![Android](https://img.shields.io/badge/Android-closed%20beta-27272E?style=flat-square&labelColor=09090B)](https://totaldrop.app/download/)
[![Rust Core](https://img.shields.io/badge/Core-Rust%20%7C%20unsafe%20forbidden-27272E?style=flat-square&labelColor=09090B)](https://github.com/totaldrop-app/totaldrop-core)
[![Formal Proofs](https://img.shields.io/badge/Tamarin-Formal%20Proofs-27272E?style=flat-square&labelColor=09090B)](https://github.com/totaldrop-app/totaldrop-formal)
[![Languages](https://img.shields.io/badge/L10n-35%20Languages%20%284%20RTL%29-27272E?style=flat-square&labelColor=09090B)](https://github.com/totaldrop-app/totaldrop-core/tree/main/l10n)
[![OpenSSF Scorecard](https://img.shields.io/ossf-scorecard/github.com/totaldrop-app/totaldrop?style=flat-square&label=OpenSSF%20Scorecard&labelColor=09090B&color=27272E)](https://scorecard.dev/viewer/?uri=github.com/totaldrop-app/totaldrop)
[![OpenSSF Best Practices](https://img.shields.io/cii/level/16332?style=flat-square&label=OpenSSF%20Best%20Practices&labelColor=09090B&color=27272E)](https://www.bestpractices.dev/projects/16332)
[![Sponsor](https://img.shields.io/github/sponsors/ozdil?style=flat-square&label=Sponsor&logo=githubsponsors&logoColor=F4F4F5&labelColor=09090B&color=27272E)](https://github.com/sponsors/ozdil)

</div>

---

## `01 //` Transfer Pipeline

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/pipeline-dark.svg">
  <img src="./assets/pipeline-light.svg" alt="TotalDrop TD0 Monochrome Cryptographic Pipeline: 01 Short Code with CPace PAKE, 02 Introduction-Only Rendezvous and Direct QUIC or Encrypted Relay, 03 Hybrid Post-Quantum Noise XXpsk3 plus ML-KEM-768 Handshake with 4-word SAS, 04 ChaCha20-Poly1305 STREAM with BLAKE3." width="100%">
</picture>

</div>

1. **One short code, zero accounts:** The sender requests a one-time code (such as `7-harbor-rocket`) or shows a QR code. Optional **Ghost Ring** accounts for familiar devices stay strictly serverless on your own hardware ([ADR 0013](https://github.com/totaldrop-app/totaldrop-core/blob/main/docs/decisions/0013-ghost-ring-accounts.md)).
2. **Online-only PAKE (`CPace`):** Eliminates offline dictionary brute force — an attacker gets a single online guess per transfer.
3. **Direct QUIC first, zero-knowledge relay fallback:** A rendezvous server that keeps no logs of its own introduces peers and steps aside. When NAT or firewalls block direct UDP/QUIC, an encrypted relay forwards ciphertext it cannot read. Like any hosted endpoint, the server sees IP addresses and Cloudflare retains a request sample for at least 31 days ([privacy policy](https://totaldrop.app/privacy)).
4. **Post-quantum E2EE &amp; verified streaming:** Peers complete **Noise XXpsk3 + ML-KEM-768** over pinned TLS 1.3 raw public keys, confirm the same four verification words, and stream 1 MiB `ChaCha20-Poly1305` chunks authenticated with domain-separated `BLAKE3` into a strictly confined receiver directory.

---

## `02 //` Shipped Native Clients

| Platform | UI Stack | Native Integration | Status |
| :--- | :--- | :--- | :--- |
| **`ANDROID`** | Flutter · Material You &amp; Material 3 Expressive | System light/dark mode, dynamic colour, share sheet, clipboard send, 35 languages live | [`● CLOSED BETA`](https://github.com/totaldrop-app/totaldrop#download) |
| **`LINUX`** | Native Qt 6 + QML on Wayland | Live theme adaptation for KDE Plasma, Hyprland, GNOME, and Omarchy; Dolphin / Files / Nemo actions; `.pkg.tar.zst`, `.deb`, `.rpm`, Flatpak | `● BETA` |
| **`CLI`** | Pure Safe Rust (`totaldrop-cli`) | Headless files, folders, and stdin/stdout text across Linux, macOS, and Windows | `● AVAILABLE` |

---

## `03 //` Modular 1-Platform-1-Repository Topology

Every platform, packaging format, formal verifier, and fuzzing suite lives in its own dedicated repository under `totaldrop-app` so contributors, reviewers, CI runners, and store pipelines remain cleanly isolated and easy to assign ([ADR 0020](https://github.com/totaldrop-app/totaldrop-core/blob/main/docs/decisions/0020-modular-subplatform-matrix.md), [Kanban Project #1](https://github.com/orgs/totaldrop-app/projects/1)).

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/ecosystem-dark.svg">
  <img src="./assets/ecosystem-light.svg" alt="TotalDrop Modular 1-Platform-1-Repository Monochrome Topology grouped into Core and Security, Desktop and CLI, Mobile and Tablet, Edge and Spatial, and Web and Org." width="100%">
</picture>

</div>

| Layer | Repository | Scope &amp; Stack | Status |
| :--- | :--- | :--- | :--- |
| `core` | **[`totaldrop-core`](https://github.com/totaldrop-app/totaldrop-core)** | Shared Rust TD0 protocol (`CPace`, `Noise XXpsk3`, `ML-KEM-768`), planned Ghost Ring architecture (ADR 0013), 35-language `l10n/` SSOT &amp; canonical `docs/` | `● BETA` |
| `security` | **[`totaldrop-formal`](https://github.com/totaldrop-app/totaldrop-formal)** | Tamarin Prover symbolic proofs (protocol models, lemmas, and regression mutants verified in CI) | `○ SPLIT` |
| `security` | **[`totaldrop-fuzz`](https://github.com/totaldrop-app/totaldrop-fuzz)** | Continuous `cargo-fuzz` harnesses for wire, protocol, path, IPC &amp; platform parsers | `○ SPLIT` |
| `infra` | **[`totaldrop-servers`](https://github.com/totaldrop-app/totaldrop-servers)** | Cloudflare Rendezvous &amp; Relay Workers + self-hosted Rust servers (`x86_64`, `arm64`) | `● PROD` |
| `desktop` | **[`totaldrop-linux`](https://github.com/totaldrop-app/totaldrop-linux)** | Native Qt 6 / QML Wayland Linux &amp; SteamOS client (`deb`, `rpm`, `arch`, `flatpak`, `appimage`, `tar.gz`) | `● BETA` |
| `desktop` | **[`totaldrop-windows`](https://github.com/totaldrop-app/totaldrop-windows)** | Native Windows 11 WinUI 3 (.NET Native AOT, Fluent 2) + File Explorer extension (`msix`, `winget`, `zip`) | `◐ DEV` |
| `desktop` | **[`totaldrop-macos`](https://github.com/totaldrop-app/totaldrop-macos)** | Native Swift 6 / SwiftUI &amp; AppKit macOS client (`dmg`, `pkg`, `homebrew` · `arm64`, `x86_64`) | `◐ DEV` |
| `cli` | **[`totaldrop-cli`](https://github.com/totaldrop-app/totaldrop-cli)** | Universal headless Rust CLI (`totaldrop`) across Linux, macOS &amp; Windows (`x86_64`, `arm64`, `riscv64`) | `○ SPLIT` |
| `bsd` | **[`totaldrop-freebsd`](https://github.com/totaldrop-app/totaldrop-freebsd)** | Native FreeBSD port &amp; `pkg` units (`x86_64`, `arm64`, `riscv64`) | `○ SPLIT` |
| `bsd` | **[`totaldrop-openbsd`](https://github.com/totaldrop-app/totaldrop-openbsd)** | Native OpenBSD port &amp; `pkg` units (`x86_64`, `arm64`, `riscv64`) | `○ SPLIT` |
| `mobile` | **[`totaldrop-android`](https://github.com/totaldrop-app/totaldrop-android)** | Native Material 3 Expressive Android phone, tablet &amp; foldable client (`16 KB` ELF · `play-aab`, `fdroid-apk`, `split-apk`) | [`● CLOSED BETA`](https://github.com/totaldrop-app/totaldrop#download) |
| `mobile` | **[`totaldrop-ios`](https://github.com/totaldrop-app/totaldrop-ios)** | Native Swift 6 / SwiftUI iOS client &amp; Share Extension (`arm64` &amp; Simulator XCFramework) | `○ SPLIT` |
| `tablet` | **[`totaldrop-ipados`](https://github.com/totaldrop-app/totaldrop-ipados)** | Native Swift 6 / SwiftUI iPadOS client (Stage Manager, Split View, Drag &amp; Drop, keyboard shortcuts) | `○ SPLIT` |
| `wearable` | **[`totaldrop-wearos`](https://github.com/totaldrop-app/totaldrop-wearos)** | Native Jetpack Compose for Wear OS client (quick-code receive, 4-word SAS, Ghost Ring handoff) | `○ OPEN` |
| `tv` | **[`totaldrop-android-tv`](https://github.com/totaldrop-app/totaldrop-android-tv)** | Native Jetpack Compose for TV (Android TV / Google TV) client with D-pad focus navigation | `○ SPLIT` |
| `wearable` | **[`totaldrop-watchos`](https://github.com/totaldrop-app/totaldrop-watchos)** | Native Swift 6 / SwiftUI Apple watchOS companion &amp; wrist verification client | `○ OPEN` |
| `tv` | **[`totaldrop-tvos`](https://github.com/totaldrop-app/totaldrop-tvos)** | Native Swift 6 / SwiftUI Apple tvOS living-room client &amp; Siri Remote focus UX | `○ SPLIT` |
| `spatial` | **[`totaldrop-visionos`](https://github.com/totaldrop-app/totaldrop-visionos)** | Native Swift 6 / SwiftUI Apple visionOS spatial computing client | `○ OPEN` |
| `web` | **[`totaldrop-site`](https://github.com/totaldrop-app/totaldrop-site)** | Zero-tracker 35-language static site on Cloudflare Pages (`totaldrop.app`) | `● PROD` |
| `umbrella` | **[`totaldrop`](https://github.com/totaldrop-app/totaldrop)** | Active flagship release repository (`linux-v*`, `android-v*`, `cli-v*`) &amp; Cloudflare production deploys | `● RELEASES` |
| `org` | **[`.github`](https://github.com/totaldrop-app/.github)** | Organization profile, `GOVERNANCE.md`, `SECURITY.md`, issue templates &amp; Project #1 Kanban sync | `● PROD` |
| `reserved` | **[`totaldrop-web-wasm`](https://github.com/totaldrop-app/totaldrop-web-wasm)** | _Reserved / shelved_[^web-wasm] — no browser receiver planned | `× HOLD` |

> **Transition notice:** Combined legacy repositories (`totaldrop-ios-tvos`, `totaldrop-cli-bsd`, `totaldrop-formal-fuzz`) remain non-destructively open while pending pull requests finish Co-Maintainer review, after which their code migrates to the standalone repositories above.

---

## `04 //` Install &amp; Verify Provenance

| Platform | Channel | Notes |
| :--- | :--- | :--- |
| `Linux` (`x86_64`, `ARM64`) | [GitHub Releases](https://github.com/totaldrop-app/totaldrop/releases?q=linux&expanded=true) · [totaldrop.app/download](https://totaldrop.app/download/) | Arch / Omarchy (`.pkg.tar.zst`), Debian / Ubuntu (`.deb`), Fedora (`.rpm`), Flatpak (Qt 6.8+) |
| `Android` | [Join closed beta](mailto:hello@totaldrop.app?subject=TotalDrop%20Android%20beta) | Android 15 or newer, Google Play by invitation |
| `CLI` | `cargo install --git https://github.com/totaldrop-app/totaldrop totaldrop-cli` | Linux, macOS, Windows (prebuilt Linux CLI binaries on GitHub Releases) |
| `Windows / Apple / Wearables` | [Roadmap](https://totaldrop.app/roadmap/) · [Project #1 Kanban](https://github.com/orgs/totaldrop-app/projects/1) | Native WinUI 3, SwiftUI 6 (Apple signing funded by donations), Compose for Wear OS &amp; TV |

Every official binary builds exclusively in GitHub Actions from a tagged commit (`SOURCE_DATE_EPOCH`) and ships with `SHA256SUMS` and keyless **Sigstore** provenance:

```bash
gh attestation verify <package-file> --repo totaldrop-app/totaldrop
```

---

## `05 //` Engineering Appendices

<details>
<summary><code>[SPEC]</code> <strong>Cryptographic Suite (TD0) &amp; Security Guarantees</strong></summary>

| Layer | Implementation |
| :--- | :--- |
| `PAKE` | `CPace` — one online guess per transfer; eliminates offline dictionary attacks on short codes |
| `Transport` | `QUIC` (TLS 1.3 with pinned raw public keys) + automatic fallback over an encrypted zero-knowledge relay |
| `Post-Quantum KEX` | `Noise XXpsk3` + `ML-KEM-768` (FIPS 203), seeded with the CPace pre-shared key |
| `Payload &amp; KDF` | `ChaCha20-Poly1305` `STREAM` authenticated 1 MiB chunks (`16`-byte Poly1305 tag) + domain-separated `BLAKE3` (`Purpose`-scoped contexts) + 4-word SAS |
| `Ghost Ring` | Planned ([ADR 0013](https://github.com/totaldrop-app/totaldrop-core/blob/main/docs/decisions/0013-ghost-ring-accounts.md), pre-implementation Tamarin proofs): serverless device-ring accounts using hybrid `Ed25519` + `ML-DSA-65` signatures |
| `Memory &amp; I/O Safety` | `unsafe_code = "forbid"` in Rust protocol crates, `zeroize` / `ZeroizeOnDrop` on key material and handshake secrets, strict receiver path confinement, Bidi/control-char sanitization |
| `Formal Proofs` | Tamarin Prover symbolic models, security lemmas, and regression mutants verified automatically in CI (`totaldrop/formal/`, migrating to `totaldrop-formal`) |
| `Continuous Fuzzing` | Continuous `cargo-fuzz` harnesses (`code`, `message`, `path`, `portmap`, `relay`, `wire`, plus platform IPC/URI parsers in `totaldrop-fuzz`) |
| `Supply Chain` | Reproducible CI builds (`SOURCE_DATE_EPOCH`), `SHA256SUMS`, keyless Sigstore attestations, `cargo-deny`, REUSE 3.3 / SPDX checks, OpenSSF Scorecard &amp; Best Practices (`#16332`) |

</details>

<details>
<summary><code>[DEMO]</code> <strong>Try Locally in Three Terminals (CLI &amp; Self-Hosted Rendezvous)</strong></summary>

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
<summary><code>[L10N]</code> <strong>35 Interface Languages &amp; Regional Formatting</strong></summary>

TotalDrop ships in **35 languages** from a single `totaldrop-core/l10n/` source of truth with ICU plurals and CLDR regional number formatting ([ADR 0008](https://github.com/totaldrop-app/totaldrop-core/blob/main/docs/decisions/0008-languages-and-regions.md)): Arabic, Bengali, Chinese (Simplified &amp; Traditional), Czech, Danish, Dutch, English, Finnish, French, German, Greek, Hebrew, Hindi, Hungarian, Indonesian, Italian, Japanese, Korean, Malay, Norwegian Bokmål, Persian, Polish, Portuguese (Brazil &amp; Portugal), Romanian, Russian, Spanish, Swahili, Swedish, Thai, Turkish, Ukrainian, Urdu, and Vietnamese — including **4 right-to-left (RTL)** layouts (Arabic, Hebrew, Persian, Urdu).

English and Turkish are native-speaker reviewed; the remaining 33 languages are community drafts, so apps keep critical security prompts (verification words, wrong code, accept, and decline) locked to English until a native reviewer signs off.

</details>

<details>
<summary><code>[GOV ]</code> <strong>Licensing &amp; Governance</strong></summary>

| Scope | License | Rationale |
| :--- | :--- | :--- |
| Protocol libraries (`totaldrop-crypto`, `totaldrop-proto`, `totaldrop-core`, `totaldrop-l10n`), core-only `totaldrop/fuzz/`, and `l10n/` | `MIT OR Apache-2.0` | Anyone can implement a compatible client or library without license friction |
| Client apps (`totaldrop-cli`, Linux, Android, Windows, Apple, Wearables, TV, Spatial, BSD), `totaldrop-formal`, `totaldrop-formal-fuzz/fuzz/` (links GPL bridges), packaging &amp; `totaldrop-site` | `GPL-3.0-or-later` | Keeps TotalDrop apps and derived clients free software (bundled fonts: `OFL-1.1`) |
| Rendezvous, relay &amp; mail servers (`totaldrop-servers`, `totaldrop/server/`, `totaldrop/server/fuzz/`) | `AGPL-3.0-or-later` | Ensures modified hosted servers publish their source code |

All engineering, issues, pull requests, and reviews across `totaldrop-app` run **100% in English** ([ADR 0019](https://github.com/totaldrop-app/totaldrop-core/blob/main/docs/decisions/0019-english-by-default.md)), tracked publicly on the [TotalDrop Organization Kanban Board](https://github.com/orgs/totaldrop-app/projects/1). Every merge to `main` requires passing `CI` and explicit Co-Maintainer approval (`@ozdil` / `@sadikkuzu`) with zero direct pushes or bypass actors ([GOVERNANCE.md](https://github.com/totaldrop-app/.github/blob/main/GOVERNANCE.md)).

</details>

---

## `06 //` Security, Contributing &amp; Support

* **Security:** Report vulnerabilities privately via [SECURITY.md](https://github.com/totaldrop-app/.github/blob/main/SECURITY.md) (`security@totaldrop.app`) or GitHub Private Vulnerability Reporting — never in a public issue.
* **Contributing &amp; Open Roles:** Pick any platform repository above or browse the [Organization Kanban Board](https://github.com/orgs/totaldrop-app/projects/1). Read [CONTRIBUTING.md](https://github.com/totaldrop-app/.github/blob/main/CONTRIBUTING.md), [GOVERNANCE.md](https://github.com/totaldrop-app/.github/blob/main/GOVERNANCE.md), and [CODE_OF_CONDUCT.md](https://github.com/totaldrop-app/.github/blob/main/CODE_OF_CONDUCT.md) before opening a pull request.
* **Support:** Donations fund relay infrastructure, Apple Developer Program signing for macOS and Apple devices, and an independent security audit prior to 1.0 ([ADR 0005](https://github.com/totaldrop-app/totaldrop-core/blob/main/docs/decisions/0005-donations.md)). Support development via [GitHub Sponsors](https://github.com/sponsors/ozdil) and inspect the public line-by-line ledger at [totaldrop.app/donate](https://totaldrop.app/donate/).

<a href="https://github.com/sponsors/ozdil"><img src="https://img.shields.io/badge/Sponsor%20on%20GitHub-totaldrop-27272E?logo=githubsponsors&logoColor=F4F4F5&labelColor=09090B&style=flat-square" alt="Sponsor on GitHub"></a>

[^web-wasm]: Browser receiver is marked `Not planned` in [totaldrop-app/totaldrop#30](https://github.com/totaldrop-app/totaldrop/issues/30); Rendezvous and Relay servers reject WebSocket requests carrying a browser `Origin` header with HTTP `403` per [totaldrop-app/totaldrop#450](https://github.com/totaldrop-app/totaldrop/issues/450), [totaldrop-app/totaldrop#453](https://github.com/totaldrop-app/totaldrop/pull/453), and threat model [T9](https://github.com/totaldrop-app/totaldrop/blob/3d43e09279dc80b532beb0efe1c522233ad84ca1/docs/tehdit-modeli.md?plain=1#L73).
