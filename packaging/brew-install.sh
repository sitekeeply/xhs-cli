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
url_for() {
  local LC_ALL=C value="$1" out="" ch esc i
  for ((i=0;i<${#value};i++)); do
    ch="${value:i:1}"
    case "$ch" in
      [a-zA-Z0-9._~/-]) out+="$ch";;
      *) printf -v esc '%%%02X' "'$ch"; out+="$esc";;
    esac
  done
  printf 'file://%s' "$out"
}
uri="$(url_for "$store/$asset")"
cat > "$f" <<FORMULA
class XhsCli < Formula
  desc "Install the authenticated and verified $n release"
  homepage "https://github.com/sitekeeply/$n"
  url "$uri"
  sha256 "$hash"
  version "$v"
  def install
    libexec.install Dir["*"]
    bin.install_symlink libexec/"$n", libexec/"$m"
  end
  test do
    assert_match "$v", shell_output("#{bin}/$n --version")
  end
end
FORMULA
if brew list --formula "$tap/$n" >/dev/null 2>&1; then brew reinstall "$tap/$n"; else brew install "$tap/$n"; fi
brew test "$tap/$n"
