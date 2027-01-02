#!/bin/bash
# Builds virtax with Splinter's changes on this server. Usage: setup/build.sh
# Needs x86-64 Ubuntu 24.04, about 30 GB of free disk and passwordless sudo.
# VIRTAX_DIR says where the source goes (~/virtax unless given).
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
dir=${VIRTAX_DIR:-$HOME/virtax}
commit=$(cat "$here/virtax/COMMIT")

[ -d "$dir" ] || git clone -q https://github.com/boxd-sh/virtax.git "$dir"
cd "$dir"
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
    echo "build: $dir has changes that are not committed: commit or remove them first" >&2
    exit 1
fi
git cat-file -e "$commit^{commit}" 2>/dev/null || git fetch -q origin
git checkout -q -B splinter "$commit"
git -c user.name=splinter -c user.email=splinter@localhost am -q "$here"/virtax/patches/*.patch
git log --oneline "$commit..splinter"

[ -n "${SKIP_TOOLS:-}" ] || ./setup --release
[ ! -f ~/.cargo/env ] || . ~/.cargo/env
export PATH=$PATH:/usr/local/go/bin
cargo build --release --locked \
    -p virtax-control -p virtax-console -p virtax-worker -p virtax-vmm -p virtax-ingress -p virtax-cli
echo "build: done"
