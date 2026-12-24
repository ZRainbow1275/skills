#!/usr/bin/env python3
"""Describe surface variation in UTF-8 Chinese prose, with no style score or thresholds."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import re
import statistics
import sys
import unicodedata

# Han / non-Latin letters by code point, Latin words and decimal numbers by run.
TOKEN = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ]+(?:['’\-][A-Za-zÀ-ÖØ-öø-ÿ]+)*|\d+(?:\.\d+)*|[^\W\d_]", re.U)
END = re.compile(r"[。！？!?]+|(?<!\d)\.|\.(?!\d)")


def prose(raw):
    buf, fence = [], ""
    for line in raw.splitlines()+[""]:
        s = line.strip()
        if fence:
            if re.fullmatch(re.escape(fence[0])+"{"+str(len(fence))+",}", s):
                fence = ""
            continue
        if re.match(r"^(?:```+|~~~+)", s):
            fence = re.match(r"^(?:```+|~~~+)", s).group()
            s = ""
        if re.match(r"^#{1,6}\s|^(?:[-=*_] *){3,}$", s) or "|" in s or line.startswith("    "):
            s = ""
        if not s or re.match(r"^(?:[-+*]|\d+[.)])\s+", s):
            if buf:
                yield " ".join(buf).strip()
            buf.clear()
        if s:
            s = re.sub(r"^(?:[-+*]|\d+[.)])\s+", "", s)
            s = re.sub(r"!\[[^\]]*\]\([^)]*\)|`[^`]*`|<[^>]+>", "", s)
            s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
            s = re.sub(r"(?:https?://|www\.)[^\s，。！？；、）]+", "", s, flags=re.I)
            s = unicodedata.normalize("NFKC", s.translate(str.maketrans("", "", "*_~"))).strip()
            if TOKEN.search(s):
                buf.append(s)
    if buf:
        yield " ".join(buf).strip()


def cv(lengths):
    if len(lengths) < 2 or not sum(lengths):
        return None
    return round(statistics.pstdev(lengths) / statistics.mean(lengths), 6)


def summarize(raw):
    paragraphs = list(prose(raw))
    cleaner = lambda s: "".join(s.split())
    plain = [cleaner(p) for p in paragraphs]
    ns = [len(p) for p in plain]
    sentences = [len(cleaner(s)) for p in paragraphs for s in END.split(p) if TOKEN.search(s)]
    pairs = Counter((a,b) for p in plain for a,b in zip(p,p[1:]))
    total = sum(pairs.values())
    starts = Counter(a for p in plain for a in p[:-1])
    h = -sum(n*math.log2(n/starts[a]) for (a,b),n in pairs.items())/total if total else None
    # Keep spaces as token separators but exclude them from the 100-character count.
    joined = " ".join(paragraphs)
    offsets = [m.start() for m in re.finditer(r"\S", joined)]
    ratio_sum = nwin = 0
    for i in range(len(offsets) - 99):
        words = TOKEN.findall(joined[offsets[i]:offsets[i+99]+1].casefold())
        if words:
            ratio_sum += len(set(words))/len(words)
            nwin += 1
    return dict(schema="industry.style/1", characters=sum(ns), pairs=total,
                entropy_bits=None if h is None else abs(round(h,6)), window=100, stride=1,
                windows=nwin, mean_ttr=round(ratio_sum/nwin,6) if nwin else None,
                n_sentences=len(sentences), sentence_cv=cv(sentences),
                n_paragraphs=len(ns), paragraph_cv=cv(ns), paragraphs_over_280=sum(n>280 for n in ns),
                long_paragraph_indices=[i for i,n in enumerate(ns,1) if n>280])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("text", type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    try:
        if args.out and args.text.resolve()==args.out.resolve():
            raise ValueError("output must differ from input")
        result = summarize(args.text.read_text(encoding="utf-8-sig"))
        out = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)+"\n"
        if args.out:
            args.out.write_text(out, encoding="utf-8")
        else:
            print(out, end="")
    except (ValueError,OSError) as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
