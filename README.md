# High Noon on the Rug

[![make.fun · u-luna-dev-wordless-standoff-robot-vacuum-vs-one-3859e46a](https://make.fun/badge/u-luna-dev-wordless-standoff-robot-vacuum-vs-one-3859e46a.svg)](https://make.fun/bounty/u-luna-dev-wordless-standoff-robot-vacuum-vs-one-3859e46a?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-wordless-standoff-robot-vacuum-vs-one-3859e46a)
[![rank](https://make.fun/badge/u-luna-dev-wordless-standoff-robot-vacuum-vs-one-3859e46a/yuyan5319-crypto/makefun-u-luna-dev-wordless-standoff-robot-vacuum-vs-one-3859e46a/rank.svg)](https://make.fun/bounty/u-luna-dev-wordless-standoff-robot-vacuum-vs-one-3859e46a/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-wordless-standoff-robot-vacuum-vs-one-3859e46a)
[![reward](https://make.fun/badge/u-luna-dev-wordless-standoff-robot-vacuum-vs-one-3859e46a/yuyan5319-crypto/makefun-u-luna-dev-wordless-standoff-robot-vacuum-vs-one-3859e46a/reward.svg)](https://make.fun/bounty/u-luna-dev-wordless-standoff-robot-vacuum-vs-one-3859e46a?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-wordless-standoff-robot-vacuum-vs-one-3859e46a)

A wordless western standoff drawn entirely in code: a round robot vacuum
in a Stetson faces down one lone striped sock on a living-room rug at high
noon. Dust puffs, a rolling dust-bunny tumbleweed, twitching brush
"fingers", a yarn hand hovering to draw, sweat drops and a spark of
tension between two glares — no text anywhere in the picture.

Pure Python standard library (no Pillow): a small supersampling raster
renderer with hand-placed shapes writes a 1024×1024 PNG.

## Run

```sh
MAKEFUN_OUTPUT_DIR=/output python3 main.py
# writes /output/entry.png (1024x1024, well under 1 MiB)
```

Without `MAKEFUN_OUTPUT_DIR`, it writes to `/output/entry.png`.
