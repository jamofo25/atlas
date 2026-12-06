#!/usr/bin/env bash
# zypheryon-env.sh - prints facts about this machine as key=value lines. Safe to run anywhere.
#   os=macos|windows|linux|wsl|unknown
#   downloads=<absolute path>          (set ZYPHERYON_DEV_DOWNLOADS to override, used by tests)
#   plugin=<release stamp> | plugin=development copy
#   perl=ok | perl=missing:<modules>
#   suitecloud=<version> | suitecloud=none      (informational; true SDF validation needs an account anyway)
# Windows: must be run from Git Bash (Git for Windows is required to install this plugin).
set -u
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

os_kind() {
  case "$(uname -s 2>/dev/null || true)" in
    Darwin*)              echo macos ;;
    MINGW*|MSYS*|CYGWIN*) echo windows ;;
    Linux*) if grep -qi microsoft /proc/version 2>/dev/null; then echo wsl; else echo linux; fi ;;
    *) if [ "${OS:-}" = "Windows_NT" ]; then echo windows; else echo unknown; fi ;;
  esac
}

downloads_dir() {
  if [ -n "${ZYPHERYON_DEV_DOWNLOADS:-}" ]; then echo "$ZYPHERYON_DEV_DOWNLOADS"; return; fi
  case "$1" in
    macos|linux) echo "${XDG_DOWNLOAD_DIR:-$HOME/Downloads}" ;;
    windows)
      local win
      win="$(powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "$(cygpath -w "$here/get-downloads.ps1")" 2>/dev/null | tr -d '\r')"
      if [ -n "$win" ]; then cygpath -u "$win"; else echo "$(cygpath -u "${USERPROFILE:-$HOME}")/Downloads"; fi ;;
    *) echo "$HOME/Downloads" ;;
  esac
}

os="$(os_kind)"
echo "os=$os"
echo "downloads=$(downloads_dir "$os")"
if [ -f "$here/../PUBLISHED.txt" ]; then echo "plugin=$(head -1 "$here/../PUBLISHED.txt")"; else echo "plugin=development copy"; fi

if command -v perl >/dev/null 2>&1; then
  missing=""
  for m in JSON::PP IO::Compress::Zip IO::Uncompress::Unzip File::Find File::Path FindBin Encode; do
    perl -M"$m" -e1 >/dev/null 2>&1 || missing="$missing $m"
  done
  if [ -z "$missing" ]; then echo "perl=ok"; else echo "perl=missing:${missing# }"; fi
else
  echo "perl=missing:perl"
fi

if command -v suitecloud >/dev/null 2>&1; then echo "suitecloud=$(suitecloud --version 2>/dev/null | head -1)"; else echo "suitecloud=none"; fi
if java -version >/dev/null 2>&1; then echo "java=$(java -version 2>&1 | head -1)"; else echo "java=none"; fi
