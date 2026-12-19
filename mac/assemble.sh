#!/bin/zsh
set -eu
cd "${0:A:h}/.."
bundle="${PAPER_BUNDLE:-../Paper Agent 4.0.app}"
port="${PAPER_BUNDLE_PORT:-8771}"
bundle_id="${PAPER_BUNDLE_ID:-local.paperagent.mac.v4}"
[[ "$port" == <1024-65535> && "$bundle_id" =~ '^[a-zA-Z0-9.-]+$' ]]
app="$bundle/Contents"
res="$app/Resources"
mkdir -p "$app/MacOS" "$res/seed/pdf" "$res/PaperService"
.venv/bin/python mac/icon.py
iconutil -c icns .pack/Agent.iconset -o "$res/AppIcon.icns"
sed -e "s|__WORKSPACE__|$PWD|g" -e "s|8768|$port|g" -e "s|service.log|service-$port.log|g" mac/PaperAgent.m > .pack/App.m
clang -fobjc-arc -mmacosx-version-min=13.0 -framework Cocoa -framework WebKit -Wno-deprecated-declarations .pack/App.m -o "$app/MacOS/PaperAgent"
ditto .pack/out/PaperService "$res/PaperService"
cp .pack/PaperOCR "$res/PaperService/PaperOCR"
ditto web "$res/PaperService/_internal/web"
ditto data/e5 "$res/seed/e5"
ditto data/meta "$res/seed/meta"
for f in data/meta/*.json; do
    name="${f:t:r}.pdf"
    source="data/pdf/$name"
    if [[ ! -f "$source" ]]; then
        for seed in ../Paper\ Agent*.app/Contents/Resources/seed/pdf/"$name"(N); do
            source="$seed"
            break
        done
    fi
    if [[ -f "$source" ]]; then cp "$source" "$res/seed/pdf/"; fi
done
cat > "$app/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>$bundle_id</string>
<key>CFBundleName</key><string>Paper Agent 4.0</string>
<key>CFBundleDisplayName</key><string>Paper Agent 4.0</string>
<key>CFBundleExecutable</key><string>PaperAgent</string>
<key>CFBundleIconFile</key><string>AppIcon</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>4.0.0</string>
<key>CFBundleVersion</key><string>15</string>
<key>LSMinimumSystemVersion</key><string>13.0</string>
<key>NSHighResolutionCapable</key><true/>
<key>NSDocumentsFolderUsageDescription</key><string>读取本机 Paper Agent 的文献与研读记录，并保存新报告。</string>
</dict></plist>
PLIST
codesign --force -s - "$bundle"
codesign --verify "$bundle"
