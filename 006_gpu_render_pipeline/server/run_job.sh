#!/usr/bin/env bash
# Runs one Blender job on the Hostinger VPS workshop (docker project "blender-lab").
#   run_job.sh <script path inside the repo> [script args...]
# Blender 5.3 and the MPFB extension live in /cache (kept between jobs).
# Renders go to /out/lab, which is served at https://render.srv2082532.hstgr.cloud/lab/
set -e
export DEBIAN_FRONTEND=noninteractive
export BLENDER_USER_RESOURCES=/cache/bconfig
REPO=/cache/repo
BLENDER=/cache/blender/blender

apt-get update -qq
apt-get install -y -qq curl ca-certificates xz-utils git libxi6 libxxf86vm1 libxfixes3 libxrender1 \
  libgl1 libxkbcommon0 libsm6 libice6 libegl1 libx11-6 libxext6 libglu1-mesa libwayland-client0 \
  libdecor-0-0 > /dev/null

if [ ! -x "$BLENDER" ]; then
  V=$(curl -s https://download.blender.org/release/Blender5.3/ | grep -o 'blender-5\.3\.[0-9]*-linux-x64\.tar\.xz' | sort -V | tail -1)
  mkdir -p /cache/blender
  curl -sL "https://download.blender.org/release/Blender5.3/$V" | tar -xJ -C /cache/blender --strip-components=1
fi
"$BLENDER" --version | head -1

mkdir -p /out/lab
SCRIPT="$1"; shift
echo "== job: $SCRIPT $*"
START=$(date +%s)
"$BLENDER" -b -P "$REPO/$SCRIPT" -- "$@" 2>&1 | grep -vE '^\[INFO|^\[DEBUG|Fra:|EGL|Read prefs|^Blender quit' || true
echo "== job seconds: $(( $(date +%s) - START ))"
echo JOBDONE
