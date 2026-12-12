Name:           aurel-radio
Version:        0.1.0
Release:        1%{?dist}
Summary:        Retro Studio Amber internet radio player for Linux
License:        MIT
URL:            https://github.com/Morfarhagen/aurel-radio
BuildArch:      noarch

Requires:       python3
Requires:       python3-gobject
Requires:       python3-cairo
Requires:       gtk4
Requires:       gstreamer1
Requires:       gstreamer1-plugins-base
Requires:       gstreamer1-plugins-good
Requires:       gstreamer1-plugins-bad-free

%description
A lightweight, retro-styled internet radio player for Linux built with GTK4,
Cairo, and GStreamer in the Studio Amber hi-fi aesthetic.

%install
rm -rf %{buildroot}
install -d %{buildroot}/usr/lib/aurel-radio/aurel_radio
cp -a %{_sourcedir}/aurel_radio/* %{buildroot}/usr/lib/aurel-radio/aurel_radio/

install -d %{buildroot}%{_bindir}
cat <<'EOF' > %{buildroot}%{_bindir}/aurel-radio
#!/usr/bin/env bash
exec env PYTHONPATH="/usr/lib/aurel-radio${PYTHONPATH:+:$PYTHONPATH}" python3 -m aurel_radio "$@"
EOF
chmod 755 %{buildroot}%{_bindir}/aurel-radio

install -Dm644 %{_sourcedir}/packaging/aurel-radio.desktop %{buildroot}%{_datadir}/applications/aurel-radio.desktop
install -Dm644 %{_sourcedir}/packaging/aurel-radio.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/aurel-radio.svg
install -Dm644 %{_sourcedir}/packaging/no.morfarhagen.AurelRadio.metainfo.xml %{buildroot}%{_datadir}/metainfo/no.morfarhagen.AurelRadio.metainfo.xml
install -Dm644 %{_sourcedir}/LICENSE %{buildroot}%{_licensedir}/%{name}/LICENSE

%files
/usr/lib/aurel-radio
%{_bindir}/aurel-radio
%{_datadir}/applications/aurel-radio.desktop
%{_datadir}/icons/hicolor/scalable/apps/aurel-radio.svg
%{_datadir}/metainfo/no.morfarhagen.AurelRadio.metainfo.xml
%license %{_licensedir}/%{name}/LICENSE
