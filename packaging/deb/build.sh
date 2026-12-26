#!/bin/bash
# Build .deb package for meshctx
set -euo pipefail
umask 022
VERSION=$(sed -n 's/^__version__ = "\([^"]*\)"/\1/p' src/__init__.py)
[[ "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "Invalid source version"; exit 1; }
if [[ "${GITHUB_REF_NAME:-}" == v[0-9]* && "$GITHUB_REF_NAME" != "v$VERSION" ]]; then
  echo "Debian version mismatch" >&2
  exit 1
fi
if [[ -e src/core/desktop_tool.py ]] || ! grep -q '本文件为 meshctx 开源接口 stub' src/core/super_brain.py; then
  echo "Build the source .deb from the public tree before installing the private core." >&2
  exit 1
fi
echo "Building meshctx version: ${VERSION}"
DEB_ROOT=$(mktemp -d)
trap 'rm -rf -- "$DEB_ROOT"' EXIT

mkdir -p "${DEB_ROOT}/DEBIAN"
mkdir -p "${DEB_ROOT}/opt/meshctx"
mkdir -p "${DEB_ROOT}/etc/systemd/system"
mkdir -p "${DEB_ROOT}/usr/local/bin"
install -D -m 0755 packaging/deb/setup-runtime "${DEB_ROOT}/usr/lib/meshctx/setup-runtime"

# Copy source files
cp -r src "${DEB_ROOT}/opt/meshctx/"
if [[ -d plugins ]]; then cp -r plugins "${DEB_ROOT}/opt/meshctx/"; fi
cp -r docs templates "${DEB_ROOT}/opt/meshctx/"
mkdir -p "${DEB_ROOT}/opt/meshctx/static"
cp -r static/lib static/*.png static/*.svg static/*.js static/*.css static/manifest.json "${DEB_ROOT}/opt/meshctx/static/"
cp meshctx.yaml requirements.txt "${DEB_ROOT}/opt/meshctx/"
find "${DEB_ROOT}/opt/meshctx" -name '*.py[co]' -delete
chmod -R a+rX,go-w "$DEB_ROOT"

# Launcher script
cat > "${DEB_ROOT}/usr/local/bin/meshctx" << 'EOF'
#!/bin/bash
set -eu
exec /var/lib/meshctx-runtime/current/bin/python -m uvicorn src.main:app \
    --app-dir /opt/meshctx --host 127.0.0.1 --port 3001 "$@"
EOF
chmod 755 "${DEB_ROOT}/usr/local/bin/meshctx"

# Systemd service
cat > "${DEB_ROOT}/etc/systemd/system/meshctx.service" << 'EOF'
[Unit]
Description=MeshCtx AI Agent
After=network.target

[Service]
Type=simple
User=meshctx
Environment=HOME=/var/lib/meshctx
WorkingDirectory=/var/lib/meshctx
ExecStart=/usr/local/bin/meshctx
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

# Control file
cat > "${DEB_ROOT}/DEBIAN/control" << ENDCTL
Package: meshctx
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: all
Depends: python3 (>= 3.10), python3-venv, ca-certificates
Maintainer: MeshCtx <jason.liu@meshctx.com>
Description: meshctx public source edition
 13 brain regions, 100+ models, 28 providers.
ENDCTL

# Post-install / pre-remove
cp packaging/deb/postinst "${DEB_ROOT}/DEBIAN/postinst"
chmod 755 "${DEB_ROOT}/DEBIAN/postinst"

cat > "${DEB_ROOT}/DEBIAN/prerm" << 'EOF'
#!/bin/bash
systemctl stop meshctx 2>/dev/null || true
if [ "$1" = remove ]; then systemctl disable meshctx 2>/dev/null || true; fi
EOF
chmod 755 "${DEB_ROOT}/DEBIAN/prerm"

cat > "${DEB_ROOT}/DEBIAN/postrm" << 'EOF'
#!/bin/bash
if [ "$1" = purge ]; then
    rm -rf -- /var/lib/meshctx-runtime
fi
EOF
chmod 755 "${DEB_ROOT}/DEBIAN/postrm"

# Build
dpkg-deb --root-owner-group --build "${DEB_ROOT}" "meshctx_${VERSION}_all.deb"
ls -lh meshctx_*.deb
