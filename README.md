# Eight Arms, One Ramen Pot

[![make.fun](https://make.fun/badge/u-bryanphan-eight-arms-one-ramen-pot-918097a0.svg)](https://make.fun/bounty/u-bryanphan-eight-arms-one-ramen-pot-918097a0) [![rank](https://make.fun/badge/u-bryanphan-eight-arms-one-ramen-pot-918097a0/mbahjito087-stack/u-bryanphan-eight-arms-one-ramen-pot-918097a0/rank.svg)](https://make.fun/bounty/u-bryanphan-eight-arms-one-ramen-pot-918097a0) [![reward](https://make.fun/badge/u-bryanphan-eight-arms-one-ramen-pot-918097a0/mbahjito087-stack/u-bryanphan-eight-arms-one-ramen-pot-918097a0/reward.svg)](https://make.fun/bounty/u-bryanphan-eight-arms-one-ramen-pot-918097a0)

The lunch rush is on, and one very serious octopus is running the whole
ramen counter alone. Wearing a hachimaki headband and a teal apron, all
eight arms are busy at once: balancing a stack of clean bowls, fanning
the steam, lifting a glossy tangle of noodles with chopsticks, stirring
the big stock pot, sprinkling spring onions from above, curling two
tentacles on the counter for balance, and serving a finished bowl on a
tray straight toward the viewer. Warm lantern light, a noren curtain,
shelves of spice jars, and steam curling off every bowl complete the
busy little kitchen. No text anywhere in the picture.

## Run

```sh
python3 main.py
```

Pure Python standard library only. The program paints the scene into a
supersampled pixel buffer and encodes a deterministic 1024x1024 PNG by
hand (zlib + struct), writing it to `/output/entry.png` (falling back to
`output/entry.png` when `/output` is not writable).
