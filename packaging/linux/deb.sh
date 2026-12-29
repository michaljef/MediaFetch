#!/bin/sh
# dist/MediaFetch -> dist/mediafetch_<version>_amd64.deb. Run "python packaging/build.py --no-archive" first.
set -e
cd "$(dirname "$0")/../.."
id=cz.atrixx.michaljef.mediafetch
version=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' mediafetch/__init__.py)
root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT
chmod 755 "$root"
mkdir -p "$root/opt" "$root/usr/bin" "$root/DEBIAN"
cp -r dist/MediaFetch "$root/opt/mediafetch"
ln -s /opt/mediafetch/MediaFetch "$root/usr/bin/mediafetch"
install -Dm644 "packaging/linux/$id.desktop" -t "$root/usr/share/applications"
install -Dm644 "packaging/linux/$id.metainfo.xml" -t "$root/usr/share/metainfo"
install -Dm644 mediafetch/assets/icon.svg "$root/usr/share/icons/hicolor/scalable/apps/$id.svg"
install -Dm644 LICENSE "$root/usr/share/doc/mediafetch/copyright"
chmod -R u=rwX,go=rX "$root/opt" "$root/usr"
cat > "$root/DEBIAN/control" <<CONTROL
Package: mediafetch
Version: $version
Architecture: amd64
Maintainer: michaljef and Atrixx <95983356+michaljef@users.noreply.github.com>
Installed-Size: $(du -sk "$root/opt" | cut -f1)
Section: video
Priority: optional
Homepage: https://github.com/michaljef/MediaFetch
Depends: libc6 (>= 2.35), libstdc++6, libgcc-s1, libegl1, libgl1, libfontconfig1, ffmpeg
Recommends: nodejs
Suggests: handbrake-cli, libimage-exiftool-perl
Description: Download, organize, convert and encode media
 One window for downloading video and music, keeping a music library,
 converting, encoding and editing metadata.
CONTROL
dpkg-deb --root-owner-group -Zxz --build "$root" "dist/mediafetch_${version}_amd64.deb"
