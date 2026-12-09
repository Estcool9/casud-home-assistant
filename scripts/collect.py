#!/usr/bin/env python3
"""Portable CLI: use the same validated engine as Home Assistant."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"custom_components"/"casud"))
from engine import source,model


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    s=sub.add_parser("search");s.add_argument("query");s.add_argument("--commune",choices=source.COMMUNES);s.add_argument("--save",type=Path);s.add_argument("--select",type=int)
    u=sub.add_parser("sync");u.add_argument("--config",type=Path,required=True);u.add_argument("--output",type=Path,required=True)
    i=sub.add_parser("ics");i.add_argument("--input",type=Path,required=True);i.add_argument("--output",type=Path,required=True);i.add_argument("--language",choices=["en","fr"],default="fr")
    args=p.parse_args()
    if args.command=="search":
        rows=source.search_addresses(args.query,args.commune)
        for n,r in enumerate(rows,1):print(f'{n}. {r["street"]} — {r["detail"]} ({r["sector"]})')
        if args.save:
            if args.select is None or not 1<=args.select<=len(rows):p.error("--save requires a valid --select number")
            selected={k:v for k,v in rows[args.select-1].items() if k!="links"};selected["query"]=args.query
            source.write_json(args.save,selected)
        return 0 if rows else 1
    if args.command=="sync":
        result=source.update(json.loads(args.config.read_text()),args.output)
        print(result["status"],"years:",", ".join(result["years"]))
        return int(result["status"] in ("error","missing_current"))
    data=json.loads(args.input.read_text());model.validate(data,data["sector"])
    args.output.write_text(model.ical(data,language=args.language),encoding="utf-8",newline="")
    return 0

if __name__=="__main__":raise SystemExit(main())
