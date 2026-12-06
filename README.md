# Cutest Cat Photo Contest

[![Cutest Cat Photo Contest](https://make.fun/badge/u-mfnakmal-cutest-cat-photo-contest-a8f65d39.svg)](https://make.fun/bounty/u-mfnakmal-cutest-cat-photo-contest-a8f65d39)
[![Rank](https://make.fun/badge/u-mfnakmal-cutest-cat-photo-contest-a8f65d39/nandorp28/u-mfnakmal-cutest-cat-photo-contest-a8f65d39/rank.svg)](https://make.fun/bounty/u-mfnakmal-cutest-cat-photo-contest-a8f65d39)
[![Reward](https://make.fun/badge/u-mfnakmal-cutest-cat-photo-contest-a8f65d39/nandorp28/u-mfnakmal-cutest-cat-photo-contest-a8f65d39/reward.svg)](https://make.fun/bounty/u-mfnakmal-cutest-cat-photo-contest-a8f65d39)

Entry for the [Cutest Cat Photo Contest](https://make.fun/bounty/u-mfnakmal-cutest-cat-photo-contest-a8f65d39) on make.fun.

## What it is

`main.py` draws an original cute-kitten illustration programmatically and
writes it to `$MAKEFUN_OUTPUT_DIR/entry.png` (default `/output`): a
cream-white kitten, front-on and filling the frame, with huge glossy
amber eyes, its tongue out in a blep, a daisy crown, hugging a smiling
blue plush fish in both front paws, one paw raised in a wave with pink
toe beans, on a plain bright warm background. Shapes use radial shading
and feathered edges to approximate a soft 3D-render look.

## Run

```sh
python3 main.py
# or: MAKEFUN_OUTPUT_DIR=/tmp/out python3 main.py
```

Output: one PNG, 1024×1024, well under the 1 MiB gate (~234 KB),
deterministic — repeated runs are byte-identical.

## Notes

- Python standard library only (`hashlib`, `math`, `os`, `struct`, `sys`,
  `zlib`). No Pillow, no network, no third-party packages — it runs with
  `python3 -S` and with Pillow import blocked.
- The program writes only to `$MAKEFUN_OUTPUT_DIR/entry.png` and never
  writes beside itself.
- No shipped image file: the picture is drawn at runtime, so the
  repository holds only code.

## License

MIT — see [LICENSE](LICENSE).
