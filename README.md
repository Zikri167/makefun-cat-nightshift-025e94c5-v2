# makefun-cat-nightshift-025e94c5-v2

[![make.fun competition](https://make.fun/badge/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5.svg)](https://make.fun/competition/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5)
[![rank](https://make.fun/badge/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5/Zikri167/makefun-cat-nightshift-025e94c5-v2/rank.svg)](https://make.fun/competition/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5)
[![reward](https://make.fun/badge/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5/Zikri167/makefun-cat-nightshift-025e94c5-v2/reward.svg)](https://make.fun/competition/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5)

## The image

Three in the morning at a convenience store. An orange cat in a staff cap
and vest works the till with heavy eyelids and a completely flat mouth.
One paw presses a single can of tuna onto the scanner, red beam and all.
The other paw drapes over the counter, holding the end of the receipt —
which pours out of the printer, folds over the counter edge, and waves
all the way down the front panel almost to the floor, itemising one small
can of tuna forever. Beside the counter, the only customer yawns over a
basket containing exactly one item. A crescent moon hangs in the window,
the wall clock says three, and the snack shelves stay perfectly tidy.

The picture is drawn entirely in code: flat vector-style shapes painted
onto a supersampled raster with a small scanline painter written for this
entry, then averaged down and encoded as a PNG. No image assets, no
fonts, no network.

## Run it

Python 3, standard library only.

```sh
python3 main.py            # writes /output/entry.png
python3 main.py out.png    # writes to the path you give
```

Output is a deterministic 1024x1024 PNG, well under 1 MiB, rendered in
about a second.

## Competition

Entry for the make.fun competition
[One Image: A Cat Working the Night Shift at a Convenience Store](https://make.fun/competition/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5).
