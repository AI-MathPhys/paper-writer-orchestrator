// The host grants read access to a verified Pyodide bundle only. Jobs arrive on stdin.
import {createRequire} from "node:module";
import {pathToFileURL} from "node:url";
globalThis.require = createRequire(import.meta.url);
const dir = Deno.args[0].replaceAll("\\", "/") + "/";
globalThis.__dirname = dir;
const {loadPyodide} = await import(pathToFileURL(dir + "pyodide.mjs").href);
const py = await loadPyodide({indexURL: dir, stdout: () => {}, stderr: () => {}});
await py.loadPackage(["numpy", "scipy"], {messageCallback: () => {}});
py.globals.set("_request", await new Response(Deno.stdin.readable).text());
const answer = py.runPython(String.raw`
import json, traceback
def _dispatch(text):
    job = json.loads(text)
    namespace = {"__name__": "study"}
    try:
        exec(compile(job["source"], "experiment.py", "exec"), namespace)
        if job["phase"] == "fit":
            output = namespace["fit"](job["data"], job["seed"])
        else:
            output = namespace["score"](job["state"], job["data"])
        return json.dumps({"output":output}, allow_nan=False, separators=(",",":"))
    except BaseException as e:
        return json.dumps({"error":traceback.format_exc(limit=5)[-1400:]})
_dispatch(_request)
`);
await Deno.stdout.writable.getWriter().write(new TextEncoder().encode(answer));
