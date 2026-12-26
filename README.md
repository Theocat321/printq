# printq

A print queue and plate packer for Klipper 3D printers.

Add STLs to one shared queue. printq packs them onto as few plates as it can, slices each plate with OrcaSlicer, and uploads the gcode to your printer through Moonraker. **It never starts a print**: you do that on the printer.

![printq web page showing packed plates in print order](docs/screenshot.png)

- **Packs by real outline.** Parts nest into the gaps of L-shaped and hollow ones, not just side by side as boxes.
- **Keeps a print order.** Due dates first, then the order you added things. Move plates up or down as you like.
- **Warns you early.** Flags plates that run overnight, and plates that need more filament than the spool has left.
- **Web page and command line.** 3D previews, print progress and one-click upload in the browser; everything scriptable from the terminal.
- **Safe to share.** Several terminals, scripts or AI agents on one computer can add jobs at the same time.

## Install

You need:

- Python 3.12 or newer, and `curl`
- macOS or Linux (Windows is not supported)
- [OrcaSlicer](https://github.com/OrcaSlicer/OrcaSlicer)
- a printer running Klipper with Moonraker (only needed for uploads and status)

```sh
pipx install git+https://github.com/Theocat321/printq
```

printq is developed on macOS with a Creality K2 SE. On Linux the tests run in CI, but slicing with OrcaSlicer there has not been tested.

## Set up your printer

```sh
printq config --moonraker http://<printer-ip>:7125
```

The defaults are for a **Creality K2 SE** with PLA. For any other printer, set the bed size and your own OrcaSlicer profiles before slicing, because the machine profile contains the start gcode:

```sh
printq config --bed 350x350 --max-z 340 \
    --machine my-printer.json --filament my-pla.json --process my-0.2mm.json
printq config            # show the current settings
```

Profiles must be complete OrcaSlicer JSON files. A profile that only `inherits` from another one lacks the inherited settings. If OrcaSlicer is not found, add `--orca /path/to/OrcaSlicer`.

## Use

```sh
printq add bracket.stl --qty 4 --color white --due 2027-01-15
printq plan                 # pack and slice (--no-slice only packs, which is fast)
printq serve                # web page at http://127.0.0.1:7431
```

The rest works from the web page or the terminal:

| Command | What it does |
| --- | --- |
| `printq list` | show queued jobs |
| `printq set ID --left 2 --color black` | change a job |
| `printq rm ID` | remove a job |
| `printq add-gcode plate.gcode` | queue a plate you sliced yourself |
| `printq move 3 top` | change the print order |
| `printq send 1` | upload plate 1 to the printer |
| `printq printing --plate 1` | mark plate 1 as printing |
| `printq done --plate 1` | mark plate 1 as printed |
| `printq spool white 640` | set the grams left on a spool |
| `printq status` | show what the printer is doing |

Run `printq COMMAND --help` for all options. For scripts and AI agents that add jobs, `printq runbook` prints a [step-by-step guide](printq/RUNBOOK.md).

## Good to know

- Orient your STLs for printing first. printq turns parts around the vertical axis only.
- Parts share a plate only if they have the same colour and the same process profile.
- One filament profile is used for the whole queue. Colours are labels, not materials.
- Beds must be rectangular with the origin at the front-left corner, so delta printers won't work.
- The web page has no login, so it only listens on your own computer. Its 3D previews load three.js from a CDN and need internet access.

## How it works

- **Queue:** kept in `~/.printq` (change it with `PRINTQ_HOME`), with copies of your STLs and profiles, so you can move the originals.
- **Packer:** tries each part at 0, 90, 180 and 270 degrees and takes the lowest free spot, biggest parts first. Parts stay 5 mm apart.
- **Slicer:** each plate is exported as one STL with the parts in place, then sliced with arranging and orienting turned off.
- **Printer:** printq only uploads files and reads status. It checks the file size after each upload.

## Contributing

Bug reports and pull requests are welcome.

```sh
git clone https://github.com/Theocat321/printq && cd printq
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/pytest
```

Tests use a temporary queue and never contact a printer. The one that needs OrcaSlicer is skipped if it is not installed.

## License

The code is [MIT](LICENSE). The bundled K2 SE slicer profiles come from Creality Print and are AGPL-3.0; see [printq/profiles](printq/profiles/README.md).
