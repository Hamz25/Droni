"""Measure warm NumPy actor latency on the machine that runs this command."""
import argparse
import json
import platform
import time
import numpy as np
from policy import Policy


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bundle",required=True)
    ap.add_argument("--iterations",type=int,default=2000)
    args=ap.parse_args()
    if args.iterations<1: ap.error("iterations must be positive")
    policy=Policy(args.bundle)
    obs=np.zeros(24,np.float32);obs[16:]=1
    for _ in range(50): policy.predict(obs)
    times=[]
    for _ in range(args.iterations):
        start=time.perf_counter_ns();policy.predict(obs)
        times.append((time.perf_counter_ns()-start)/1e6)
    print(json.dumps(dict(machine=platform.machine(),iterations=args.iterations,
                         p50_ms=float(np.percentile(times,50)),p95_ms=float(np.percentile(times,95)),
                         p99_ms=float(np.percentile(times,99)),scope="actor only; excludes sensors and flight link"),indent=2))


if __name__=="__main__": main()
