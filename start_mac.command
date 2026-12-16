#!/bin/zsh
set -e
cd "${0:A:h}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v python3 >/dev/null; then
  echo "Python 3 をインストールしてから起動してください。https://www.python.org/downloads/"
  exit 1
fi
exec python3 -I -B -X utf8 start.py "$@"
