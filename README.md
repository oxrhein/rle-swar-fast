# rle-swar-fast

[![make.fun](https://make.fun/badge/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58.svg)](https://make.fun/c/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)
[![rank](https://make.fun/badge/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58/oxrhein/rle-swar-fast/rank.svg)](https://make.fun/c/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)
[![reward](https://make.fun/badge/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58/oxrhein/rle-swar-fast/reward.svg)](https://make.fun/c/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)

Fastest run-length encoder in Python 3.13: the whole line is treated as
one big integer and every byte is counted in parallel (SWAR parallel
prefix scan in byte fields), then a masked 3-byte template per position
is compacted with `bytes.translate`. No per-letter Python loop; runs of
32+ letters get their true length spliced in afterwards.
