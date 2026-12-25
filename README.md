# Bregma

A web home on your own computer for a folder of plain files. See what matters, act on it, start your own small tools.

Status: scaffold. Home with a tasks overview, an empty Tasks page and settings for the look. What comes next is in [docs/SPEC.md](docs/SPEC.md).

## Start it

You need [uv](https://docs.astral.sh/uv/) and [Node](https://nodejs.org/) 22 or newer.

```bash
uv run bregma open /path/to/your/folder
```

The first start builds the interface, which takes a moment. Then your browser opens, signed in. Bregma runs until you press Ctrl-C in the terminal. Next time `uv run bregma open` is enough: it remembers the folder.

Opening a folder changes nothing in it. When you save something, Bregma keeps it in a `.bregma` folder there.

## Safety

It runs only on this computer, every browser has to be signed in, and nothing is sent anywhere. The rules are in [docs/SPEC.md](docs/SPEC.md), section 7.

## Develop

```bash
make check
```

## Licence

Apache-2.0. See `LICENSE` and `NOTICE`.
