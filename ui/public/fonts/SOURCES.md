# Font sources

Geist and Geist Mono, variable weight (100 to 900), licensed under the SIL Open Font License 1.1
(`OFL.txt`, copied from the same release). The files are the released variable fonts cut down to Latin, Latin Extended,
general punctuation, currency, arrows and a few symbols (the weight axis and all layout
features are kept). Together they are 84 KB. One rare letter is left out of each file (see the table): the
repository's commit scan reads binary files as text and flagged other byte sequences.

- Upstream: https://github.com/vercel/geist-font
- Release: v1.9.2 (checked 15.11.2026)
- Archive: https://github.com/vercel/geist-font/releases/download/v1.9.2/geist-font-v1.9.2.zip
  (sha256 `15f066d58dcb99fb10014a49913009fdaf41e464cfb8851a44b44e593c95d3d8`)

| File | Cut from the archive file, without | Bytes | sha256 |
|---|---|---|---|
| `Geist-Variable.woff2` | `geist-font/Geist/webfonts/Geist[wght].woff2`, without U+01CD | 43156 | `75b664696dc2572ea2da969463be467639065b1139415dd63606d1eba4dadb7a` |
| `GeistMono-Variable.woff2` | `geist-font/GeistMono/webfonts/GeistMono[wght].woff2`, without U+01E9 | 42752 | `51eb010589f54a8fe2f4788f63ce6bd693f22eeda940c8673421c9a82d139378` |

The cut, for each file (not a project dependency); take the one letter in the table out of the unicode list:

```
uv run --with fonttools --with brotli pyftsubset <archive file> --flavor=woff2 --layout-features='*' \
  --unicodes="U+0000-024F,U+0259,U+1E00-1EFF,U+2000-206F,U+20A0-20CF,U+2190-21FF,U+2212,U+2215,U+00B7,U+2022,U+2026" \
  --output-file=<name above>
```

To update: download the new archive from the release page, cut the two files as above, put the new hashes here, and run `make check` (a test compares the hashes).
