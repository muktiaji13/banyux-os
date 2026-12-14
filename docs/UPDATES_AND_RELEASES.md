# BANYUX OS Updates, GitHub Releases, and SourceForge Hosting

## 1. How Users Receive Updates After Installing BANYUX OS

A common question is how already-installed users receive updates when a new `.iso` version is released.

Users who already installed **BANYUX OS** **do NOT need to wipe or reinstall the ISO** for normal software, security, or BANYUX OS config updates:

1. Every BANYUX OS install ships with `/etc/apt/sources.list.d/banyux.list` pointing to the official APT repository:
   - **`https://muktiaji13.github.io/banyux-apt-repo`** (`stable main`, signed with `banyux-archive-keyring.gpg`)
2. When BANYUX apps (`banyux-browser`, `banyux-files`, `banyux-terminal`, `banyux-flow`, `banyux-app-hub`, etc.) or `banyux-desktop-base` release a new version tag, `banyux-apt-repo` aggregates the updated `.deb` packages automatically.
3. Installed users get those updates directly via:
   - **BANYUX App Hub** (GUI Software Center) -> **Updates**, or
   - Terminal: `sudo apt update && sudo apt upgrade`

## 2. Role of ISO Hosting (GitHub Releases vs SourceForge)

ISO files (`banyux-os-<version>-amd64.iso`) are **installation images for new installs or VM testing**. Because GitHub Releases and SourceForge only serve static `.iso` downloads, ISO updates are naturally grouped by release tag/folder while `apt` handles live system updates.

### GitHub Releases (`muktiaji13/banyux-os/releases`)
- **Asset Size Limit:** GitHub Releases enforces a hard **`2.0 GiB` (`2,147,483,648` bytes)** maximum per release asset file.
- `banyux-os-0.1.0-amd64.iso` is **`2,063,349,760` bytes (`1.92 GiB`)**, so it fits inside GitHub Releases with ~80 MiB of headroom.
- **Important Upload Rule:** Do **not** upload a `1.92 GiB` file via browser drag-and-drop on GitHub.com, because browser uploads often time out or exhaust browser memory near 2 GB. Always upload large `.iso` assets through the GitHub CLI (`gh release upload`) or streaming HTTP via [`scripts/upload-iso-release.py`](../scripts/upload-iso-release.py).
- If a future ISO (`0.2.0+`) exceeds `2,147,483,648` bytes, host the ISO on **SourceForge** (or Cloudflare R2 / archive mirror) and link it in the GitHub Release notes, while continuing to push `.deb` package updates through `banyux-apt-repo`.

### SourceForge Folder Layout (Optional Mirror)
On SourceForge, ISO files are organized manually into versioned folders, for example:

```text
banyux-os/
├── v0.1.0/
│   ├── banyux-os-0.1.0-amd64.iso
│   ├── banyux-os-0.1.0-amd64.sha256
│   └── banyux-os-0.1.0-amd64.md5
└── v0.2.0/
    ├── banyux-os-0.2.0-amd64.iso
    └── ...
```

SourceForge automatically points its green **Download Latest Version** button to the newest uploaded `.iso`. Keep previous version folders intact so existing download links and checksums never break.
