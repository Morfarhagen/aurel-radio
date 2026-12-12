# Flatpak & Flathub Packaging

## Local Flatpak Build & Test (Linux)
```bash
flatpak install flathub org.gnome.Platform//48 org.gnome.Sdk//48
flatpak-builder --user --install --force-clean build-dir packaging/flatpak/no.morfarhagen.AurelRadio.yml
flatpak run no.morfarhagen.AurelRadio
```

## Submitting to Flathub
1. Capture a clean screenshot of AUREL Radio (e.g. `screenshots/main.png`, 16:9 or window capture), commit it to `Morfarhagen/aurel-radio`, and add a `<screenshots>` block to `packaging/no.morfarhagen.AurelRadio.metainfo.xml` pointing to the raw GitHub URL.
2. Tag a release (e.g. `v0.1.0`) on GitHub.
3. In the manifest submitted to `flathub/flathub`, replace the local `type: dir` source with the pinned release archive:
   ```yaml
   sources:
     - type: archive
       url: https://github.com/Morfarhagen/aurel-radio/archive/refs/tags/v0.1.0.tar.gz
       sha256: <sha256-of-release-tarball>
   ```
4. Fork `https://github.com/flathub/flathub`, branch off `new-pr`, add `no.morfarhagen.AurelRadio.yml`, and open a Pull Request.
5. After approval, optionally verify domain ownership of `no.morfarhagen.AurelRadio` via `https://morfarhagen.no/.well-known/org.flathub.VerifiedApps.txt`.
