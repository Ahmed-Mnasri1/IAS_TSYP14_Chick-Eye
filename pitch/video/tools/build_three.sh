#!/usr/bin/env sh
# Bundle Three.js as a classic script for HyperFrames, then make it deterministic:
# Math.random (UUIDs, sampling) -> a seeded mulberry32; requestAnimationFrame (setAnimationLoop,
# which this video never calls) -> an inert name, so the render clock is only the timeline.
set -e
cd "$(dirname "$0")/.."
npx --yes esbuild@0.25.10 tools/three_entry.js --bundle --minify --format=iife \
  --outfile=assets/lib/three.iife.js --alias:three=../deck/node_modules/three/build/three.module.js
SEED='var __hfRand=(function(){var a=20261128;return function(){a|=0;a=a+0x6D2B79F5|0;var t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}})();'
sed -i "s/Math\.random()/__hfRand()/g; s/requestAnimationFrame/__hfNoFrameLoop/g" assets/lib/three.iife.js
printf '%s\n' "$SEED" | cat - assets/lib/three.iife.js > assets/lib/three.tmp && mv assets/lib/three.tmp assets/lib/three.iife.js
