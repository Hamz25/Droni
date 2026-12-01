"""Offline replay only. No flight-controller connection exists in this program."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
from policy import Policy
from safety import SafetyGate, observation, enu_to_ned


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bundle",required=True)
    ap.add_argument("--input",required=True,help="JSONL snapshots with recorded now_s")
    ap.add_argument("--output",required=True)
    args=ap.parse_args()
    policy=Policy(args.bundle)
    gate=SafetyGate(max_speed=min(.3,policy.manifest["environment"]["speed_limit"]))
    with open(args.input) as src, open(args.output,"x") as out:
        for line_no,line in enumerate(src,1):
            try:
                s=json.loads(line)
                action=policy.predict(observation(s))
                decision=gate.check(action,s,float(s["now_s"]))
                row=dict(line=line_no,allowed=decision.allowed,reason=decision.reason,
                         action=action.tolist(),sent_to_drone=False,
                         velocity_enu=decision.velocity_enu.tolist() if decision.allowed else None,
                         velocity_ned=enu_to_ned(decision.velocity_enu).tolist() if decision.allowed else None)
            except (ValueError,TypeError,KeyError,OverflowError):
                row=dict(line=line_no,allowed=False,reason="invalid_record",sent_to_drone=False)
            out.write(json.dumps(row,allow_nan=False)+"\n")
    print(f"Shadow replay saved to {args.output}; no commands sent")


if __name__=="__main__": main()
