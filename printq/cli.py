"""printq command line."""
import argparse
import datetime as dt
import getpass
import os
import sys
from pathlib import Path

from . import config, planner, printer, store


def _date(text: str) -> str:
    return dt.date.fromisoformat(text).isoformat()


def _existing_file(text: str) -> str:
    p = Path(text).expanduser().resolve()
    if not p.is_file():
        raise argparse.ArgumentTypeError(f"no such file: {text}")
    return str(p)


def _fmt_jobs(jobs) -> str:
    rows = [f"{'id':8}  {'name':28} {'left':>4}/{'qty':<4} {'colour':8} {'due':10}  process"]
    for j in jobs:
        rows.append(
            f"{j.id:8}  {j.name[:28]:28} {j.remaining:>4}/{j.qty:<4} {j.color:8} "
            f"{(j.due or '-'):10}  {os.path.basename(j.process)}"
        )
    return "\n".join(rows)


def fmt_time(seconds) -> str:
    if seconds is None:
        return "-"
    return f"{seconds // 3600}h{seconds % 3600 // 60:02d}m"


def fmt_plan(plan) -> str:
    if not plan.plates:
        return "queue empty - nothing to plan"
    header = f"plan {plan.created}"
    rows = [header, f"{'plate':>5}  {'colour':8} {'process':24} {'time':>7} {'grams':>7}  parts / flags"]
    total_s = total_g = 0
    for p in plan.plates:
        parts = ", ".join(f"{p.names[j]} x{c}" for j, c in p.parts.items())
        flags = []
        if p.printed:
            flags.append("PRINTED")
        elif p.printing:
            flags.append("PRINTING")
        if p.overnight:
            flags.append("overnight")
        if p.spool_warning:
            flags.append("! " + p.spool_warning)
        grams = "-" if p.grams is None else f"{p.grams:.0f} g"
        rows.append(f"{p.n:>5}  {p.color:8} {os.path.basename(p.process)[:24]:24} "
                    f"{fmt_time(p.seconds):>7} {grams:>7}  {parts}" + (f"  [{'; '.join(flags)}]" if flags else ""))
        total_s += p.seconds or 0
        total_g += p.grams or 0
    rows.append(f"{len(plan.plates)} plates, {fmt_time(total_s)}, {total_g:.0f} g")
    return "\n".join(rows)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="printq", description="3D print queue and plate packer")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("add", help="queue an STL (already oriented for printing)")
    a.add_argument("stl")
    a.add_argument("--qty", type=int, default=1)
    a.add_argument("--color", default="white")
    a.add_argument("--process", help="Orca process JSON (default: see printq config)")
    a.add_argument("--due", type=_date, help="YYYY-MM-DD; earlier due prints first")
    a.add_argument("--note", default="")
    a.add_argument("--by", default=os.environ.get("PRINTQ_BY", getpass.getuser()))

    g = sub.add_parser("add-gcode", help="queue a pre-sliced gcode as its own plate (not re-packed)")
    g.add_argument("gcode")
    g.add_argument("--color", default="white", help="starting filament, e.g. grey or grey+white")
    g.add_argument("--note", default="", help="e.g. 'PAUSE at Z44.48: swap to white'")
    g.add_argument("--due", type=_date, help="YYYY-MM-DD")
    g.add_argument("--on-printer", action="store_true", help="already uploaded under the same file name")
    g.add_argument("--printer-file", help="already uploaded under this name")
    g.add_argument("--by", default=os.environ.get("PRINTQ_BY", getpass.getuser()))

    ls = sub.add_parser("list", help="show queued jobs")
    ls.add_argument("--all", action="store_true", help="include finished jobs")

    st = sub.add_parser("set", help="change a queued job: copies left, colour or process")
    st.add_argument("id")
    st.add_argument("--left", type=int)
    st.add_argument("--color")
    st.add_argument("--process", help="Orca process JSON")

    r = sub.add_parser("rm", help="remove a job")
    r.add_argument("id")

    d = sub.add_parser("done", help="mark parts printed")
    d.add_argument("id", nargs="?")
    d.add_argument("--count", type=int, default=1)
    d.add_argument("--plate", type=int, help="mark every part on plate N of the current plan printed")
    d.add_argument("--plan", help="refuse unless this plan id is current")

    pr = sub.add_parser("printing", help="mark plate N as on the printer now")
    pr.add_argument("--plate", type=int, required=True)
    pr.add_argument("--off", action="store_true", help="undo: plate is not printing")
    pr.add_argument("--plan", help="refuse unless this plan id is current")

    mv = sub.add_parser("move", help="change print order of plate N")
    mv.add_argument("plate", type=int)
    mv.add_argument("direction", choices=["up", "down", "top", "bottom"])

    cf = sub.add_parser("config", help="show or change settings (printer, bed, profiles)")
    cf.add_argument("--moonraker", help="e.g. http://192.168.1.50:7125")
    cf.add_argument("--bed", type=config.parse_bed, metavar="XxY", help="bed size in mm, e.g. 220x215")
    cf.add_argument("--max-z", type=config.parse_mm, metavar="MM", help="tallest part in mm")
    cf.add_argument("--orca", type=_existing_file, help="OrcaSlicer executable")
    cf.add_argument("--machine", type=_existing_file, help="Orca machine profile JSON")
    cf.add_argument("--filament", type=_existing_file, help="Orca filament profile JSON")
    cf.add_argument("--process", type=_existing_file, help="default Orca process profile JSON")

    sub.add_parser("runbook", help="step-by-step guide for scripts and AI agents")

    pl = sub.add_parser("plan", help="pack + slice the queue into plates")
    pl.add_argument("--no-slice", action="store_true", help="pack only (fast)")

    s = sub.add_parser("spool", help="set grams left on a spool")
    s.add_argument("color")
    s.add_argument("grams", type=float)
    se = sub.add_parser("send", help="upload plate N gcode to the printer (does not start it)")
    se.add_argument("plate", type=int)
    se.add_argument("--plan", help="refuse unless this plan id is current")

    sub.add_parser("status", help="printer status")

    sv = sub.add_parser("serve", help="run the web page")
    sv.add_argument("--port", type=int, default=None)
    return p


def run(args) -> None:
    if args.cmd == "add":
        j = store.add_job(args.stl, args.qty, args.color, args.process, args.due, args.note, args.by)
        print(f"queued {j.id}  {j.name} x{j.qty} ({j.color})")
    elif args.cmd == "add-gcode":
        pf = args.printer_file or (os.path.basename(args.gcode) if args.on_printer else None)
        j = store.add_gcode_job(args.gcode, args.color, args.note, pf, args.due, args.by)
        print(f"queued {j.id}  {j.name} (pre-sliced, {fmt_time(j.seconds)}, {j.grams:.0f} g)")
    elif args.cmd == "list":
        print(_fmt_jobs(store.list_jobs(include_done=args.all)))
    elif args.cmd == "set":
        if args.left is None and not args.color and not args.process:
            raise ValueError("give --left, --color and/or --process")
        j = store.get_job(args.id)
        if args.left is not None:
            j = store.set_remaining(args.id, args.left)
        if args.color or args.process:
            j = store.update_job(args.id, color=args.color, process=args.process)
        print(f"{j.id} {j.name}: {j.remaining} left, {j.color}, {os.path.basename(j.process)}")
    elif args.cmd == "rm":
        store.remove_job(args.id)
        print(f"removed {args.id}")
    elif args.cmd == "done":
        if args.plate:
            planner.complete_plate(args.plate, plan_id=args.plan)
            print(f"plate {args.plate} marked printed")
        elif args.id:
            j = store.mark_done(args.id, args.count)
            print(f"{j.id} {j.name}: {j.remaining} left")
        else:
            raise ValueError("give a job id or --plate N")
    elif args.cmd == "printing":
        if args.off:
            planner.stop_plate(args.plate, plan_id=args.plan)
            print(f"plate {args.plate} no longer marked printing")
        else:
            planner.start_plate(args.plate, plan_id=args.plan)
            print(f"plate {args.plate} marked printing")
    elif args.cmd == "move":
        delta = {"up": -1, "down": 1, "top": -10**6, "bottom": 10**6}[args.direction]
        planner.move_plate(args.plate, delta)
        print(fmt_plan(planner.load_plan()))
    elif args.cmd == "config":
        for key in ("moonraker", "bed", "max_z", "orca", "machine", "filament", "process"):
            value = getattr(args, key)
            if value is not None:
                config.set_value(key, value)
        x, y = config.bed()
        print(f"moonraker: {config.moonraker() or '(not set)'}\nbed:       {x:g}x{y:g} mm, max height {config.max_z():g} mm\n"
              f"orca:      {config.orca()}\nmachine:   {config.machine()}\n"
              f"filament:  {config.filament()}\nprocess:   {config.process()}")
    elif args.cmd == "runbook":
        print(config.RUNBOOK.read_text())
    elif args.cmd == "plan":
        print(fmt_plan(planner.make_plan(do_slice=not args.no_slice)))
    elif args.cmd == "send":
        name = printer.send_plate(args.plate, plan_id=args.plan)
        print(f"uploaded {name} - start it from the printer screen")
    elif args.cmd == "serve":
        from . import web

        web.serve(args.port or config.PORT)
    elif args.cmd == "status":
        st = printer.status()
        pct = "" if st["progress"] is None else f" {st['progress'] * 100:.0f}%"
        print(f"{st['state']}{pct} {st['filename'] or ''}".strip())
    elif args.cmd == "spool":
        store.set_spool(args.color, args.grams)
        print(f"{args.color}: {args.grams:.0f} g")


def main(argv=None) -> None:
    args = build_parser().parse_args(argv)
    try:
        run(args)
    except printer.PrinterError as e:
        print(f"printq: {e}", file=sys.stderr)
        sys.exit(2)
    except OSError as e:
        print(f"printq: {e}", file=sys.stderr)
        sys.exit(1)
    except (ValueError, KeyError, RuntimeError) as e:
        msg = e.args[0] if e.args else str(e)
        print(f"printq: {msg}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
