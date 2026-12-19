#!/usr/bin/env bash
set -euo pipefail
n=xhs-cli
m=xhs-mcp
v="$1"
[[ "$v" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || exit 2
case "$(uname -m)" in arm64) a=arm64;; x86_64) a=x64;; *) exit 2;; esac
test "$(uname -s)" = Darwin
asset="$n-v$v-macos-$a.tar.gz"
store="$HOME/Library/Caches/sitekeeply-private/$n/$v"
mkdir -p "$store"
gh release download "$v" -R "sitekeeply/$n" -p "$asset" -p SHA256SUMS -D "$store" --clobber
(cd "$store"; awk -v a="$asset" '$2==a {print; n++} END {if(n!=1)exit 3}' SHA256SUMS | shasum -a 256 -c -)
tap=sitekeeply/local-private
brew tap | grep -Fxq "$tap" || brew tap-new "$tap"
f="$(brew --repository "$tap")/Formula/$n.rb"
mkdir -p "$(dirname "$f")"
hash="$(shasum -a 256 "$store/$asset" | awk '{print $1}')"
python3 - "$f" "$store/$asset" "$n" "$m" "$v" "$hash" <<'PYFORMULA'
from pathlib import Path
import sys
f,asset,n,m,v,sha=sys.argv[1:]
klass=''.join(w.capitalize() for w in n.split('-'))
Path(f).write_text(f'''class {klass} < Formula
  desc "Install the authenticated and verified {n} release"
  homepage "https://github.com/sitekeeply/{n}"
  url "{Path(asset).as_uri()}"
  sha256 "{sha}"
  version "{v}"
  def install
    libexec.install Dir["*"]
    bin.install_symlink libexec/"{n}", libexec/"{m}"
  end
  test do
    assert_match "{v}", shell_output("#{{bin}}/{n} --version")
  end
end
''')
PYFORMULA
if brew list --formula "$tap/$n" >/dev/null 2>&1; then brew reinstall "$tap/$n"; else brew install "$tap/$n"; fi
brew test "$tap/$n"
