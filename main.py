# Fastest run-length encoder (Python 3.13, standard library only).
#
# Instead of a per-letter Python loop, the whole line is treated as one
# big integer and every byte is processed in parallel (SWAR):
#
#   1. XOR the line with itself shifted by one byte.  A zero byte in the
#      result marks a letter equal to its predecessor (a duplicate);
#      a non-zero byte marks the start of a run.
#   2. A parallel prefix scan in byte fields counts each run: starting
#      from 1 in every byte, step k adds the counter k bytes back,
#      masked to positions whose run continues at least k letters back.
#      Steps k = 1, 2, 4, 8, 16 give exact counts for runs up to 32 and
#      cap longer runs at 32 (fixed up afterwards, see step 4).
#   3. The answer is assembled as a 3-byte template per position
#      (letter, tens digit, ones digit) with every byte of non-final
#      run positions zeroed by a mask; deleting the zero bytes in C
#      (bytes.translate) compacts it to the encoding.
#   4. Runs of 32 or more letters are rare: their capped "32" token is
#      spliced out and replaced with the true length, found with one
#      C-level rfind for the run's first letter.
#
# Two shapes short-circuit before the scan: a line with no duplicates
# at all is just the letters interleaved with "1" (slice assignment),
# and a line that is a single run is answered directly.
import os

# bytes.translate tables (256 entries each), built once at startup.
_DUP01 = bytes([1] + [0] * 255)    # xor byte 0 (duplicate) -> 1, else 0
_BND01 = bytes([0] + [1] * 255)    # xor byte non-zero (run start) -> 1
_TENS = bytes([0] * 10 + [48 + i // 10 for i in range(10, 100)] + [0] * 156)
_ONES = bytes([48 + i % 10 for i in range(100)] + [0] * 156)


def encode(d):
    n = len(d)
    if n == 0:
        return b""
    x = int.from_bytes(d, "big")
    # zb[i] = d[i] ^ d[i-1]; zero exactly where d[i] == d[i-1].
    zb = (x ^ (x >> 8)).to_bytes(n, "big")
    if b"\x00" not in zb[1:]:
        # Every run has length 1: interleave letters with "1".
        out = bytearray(2 * n)
        out[0::2] = d
        out[1::2] = b"1" * n
        return bytes(out)
    if zb.count(b"\x00") == n - 1:
        # One single run for the whole line.
        return d[:1] + str(n).encode()

    dup = zb.translate(_DUP01)
    # Continuity masks: mask_k has a 1 byte at i iff the k letters
    # ending at i are all equal (dup at i-k+1 .. i).  Doubling:
    # mask_2k = mask_k & (mask_k shifted back k bytes).
    masks = []
    mask = int.from_bytes(dup, "big")
    k = 1
    while k <= 16:
        masks.append((k, mask))
        mask &= mask >> (8 * k)
        k *= 2
    longmask = mask  # 1 bytes where a run of >= 32 ends/continues

    if longmask and dup.count(b"\x00") < 5000:
        # Very few runs: groupby beats the scan machinery.
        from itertools import groupby
        return b"".join(
            bytes((letter,)) + str(len(list(group))).encode()
            for letter, group in groupby(d)
        )

    # Parallel scan: counter byte at i ends as min(run length ending
    # at i, 32).  m * 255 expands a 0/1 mask to 0x00/0xff bytes.
    c = int.from_bytes(b"\x01" * n, "big")
    for k, m in masks:
        c += (c >> (8 * k)) & (m * 255)
    cb = c.to_bytes(n, "big")

    # Run-final positions: i is final iff i+1 starts a run, or i == n-1.
    end = zb[1:].translate(_BND01) + b"\x01"
    end_int = int.from_bytes(end, "big")
    eff = end_int * 255  # 0xff at run-final positions, else 0x00

    letters = (x & eff).to_bytes(n, "big")
    tens = (int.from_bytes(cb.translate(_TENS), "big") & eff).to_bytes(n, "big")
    ones = (int.from_bytes(cb.translate(_ONES), "big") & eff).to_bytes(n, "big")
    out = bytearray(3 * n)
    out[0::3] = letters
    out[1::3] = tens
    out[2::3] = ones
    res = bytes(out).translate(None, b"\x00")

    if not longmask:
        return res

    # Splice true lengths over the capped "32" tokens of long runs.
    lm = (longmask & end_int).to_bytes(n, "big")  # long-run final positions
    bnd = zb.translate(_BND01)
    parts = []
    last = 0
    prev_p = 0
    tok = 0          # tokens before the current long run
    tens_before = 0  # of those, how many carry a tens digit
    p = lm.find(b"\x01")
    while p >= 0:
        tok += end.count(b"\x01", prev_p, p)
        seg = tens[prev_p:p]
        tens_before += len(seg) - seg.count(b"\x00")
        offset = 2 * tok + tens_before
        start = bnd.rfind(b"\x01", 0, p + 1)  # first letter of this run
        parts.append(res[last:offset])
        parts.append(d[p:p + 1] + str(p - start + 1).encode())
        last = offset + 3  # skip the capped letter+"32" token
        prev_p = p
        p = lm.find(b"\x01", p + 1)
    parts.append(res[last:])
    return b"".join(parts)


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    name = os.listdir(in_dir)[0]
    # Low-level I/O: one read, one write, no buffered-file objects.
    fd = os.open(in_dir + "/" + name, os.O_RDONLY)
    data = os.read(fd, 1000000)
    os.close(fd)
    # Strip whatever line end is present (LF, CR LF, or none).
    data = data.rstrip(b"\r\n")
    stem = name[:-3] if name.endswith(".in") else name
    fd = os.open(out_dir + "/" + stem + ".out", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    os.write(fd, encode(data))
    os.close(fd)


main()
