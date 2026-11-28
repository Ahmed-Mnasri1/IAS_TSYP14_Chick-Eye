#!/usr/bin/env sh
# Render the 3D-only twin pass and drop it into assets/ for compositions/twin.html.
set -e
cd "$(dirname "$0")/.."
mkdir -p twin3d/assets
cp assets/lib/gsap.min.js assets/lib/three.iife.js assets/twin_data.js assets/chicken_geo.js assets/twin_scene.js twin3d/assets/
npx --yes hyperframes@0.9.16 render twin3d -o assets/twin3d.mp4 -w 1 --quality delivery
