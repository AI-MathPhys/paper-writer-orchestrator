"""Private worker. Only JSON goes into or out of the V8 guest. No Python callbacks."""
import json
import sys

# This worker is launched with -I -S. Only the installed engine directory is added.
sys.path.append(sys.argv[1])
from py_mini_racer import mini_racer

PRELUDE = """
"use strict";
for (const k of ["Date","performance","setTimeout","clearTimeout","setInterval","clearInterval",
                 "WebAssembly","SharedArrayBuffer","Atomics","Intl"]) {
    Object.defineProperty(globalThis, k, {value:undefined, configurable:false});
}
Object.defineProperty(Math, "random", {value:undefined});
const __experiment = (run, job) => {
    let state = job.seed >>> 0;
    const rng = () => {
        state = (state + 0x6D2B79F5) >>> 0;
        let x = Math.imul(state ^ (state >>> 15), state | 1);
        x ^= x + Math.imul(x ^ (x >>> 7), x | 61);
        return (((x ^ (x >>> 14)) >>> 0) + 0.5) / 4294967296;
    };
    const normal = () => Math.sqrt(-2*Math.log(rng())) * Math.cos(2*Math.PI*rng());
    return JSON.stringify(run({...job, rng, normal}));
};
"""


def main():
    packet = json.loads(sys.stdin.buffer.read())
    literal = json.dumps(json.dumps(packet["job"], allow_nan=False))
    program = PRELUDE + "\n" + packet["source"] + "\n;__experiment(run, JSON.parse(" + literal + "));"
    with mini_racer() as ctx:
        ctx.set_hard_memory_limit(160 * 1024**2)
        result = ctx.eval(program, timeout_sec=packet["seconds"])
        if not isinstance(result, str) or len(result) > 10_000_000:
            raise ValueError("Invalid output size")
        sys.stdout.buffer.write(result.encode("utf-8"))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Never reflect arbitrary guest text or table values into repair prompts.
        sys.stderr.write(type(exc).__name__)
        sys.exit(1)
