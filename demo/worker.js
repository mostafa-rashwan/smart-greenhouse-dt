// Runs the project's Python code in the browser with Pyodide, away from the page so that it stays responsive.
// It loads the same source files as the rest of the repository (files.json), not a copy.
import { loadPyodide } from "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.mjs";

let py = null;

async function start() {
  postMessage({ type: "progress", text: "Loading Python (about 10 MB the first time)" });
  py = await loadPyodide();
  await py.loadPackage(["numpy", "pyyaml", "jsonschema"]);
  postMessage({ type: "progress", text: "Loading the greenhouse code" });
  const root = new URL("../", import.meta.url);
  const files = await (await get(new URL("demo/files.json", root))).json();
  await Promise.all(files.map(async (name) => {
    const text = await (await get(new URL(name, root))).text();
    const path = "/app/" + name;
    py.FS.mkdirTree(path.slice(0, path.lastIndexOf("/")));
    py.FS.writeFile(path, text);
  }));
  py.runPython("import sys, json\nsys.path[:0] = ['/app/src', '/app/demo']\nfrom session import Session");
}

async function get(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${url.pathname} answered ${res.status}`);
  return res;
}

// Calls `session.<method>(**args)` and returns its result; JSON keeps the border between the languages simple.
function call(method, args) {
  py.globals.set("_args", JSON.stringify(args));
  return JSON.parse(py.runPython(`json.dumps(session.${method}(**json.loads(_args)))`));
}

const ready = start();

onmessage = async ({ data }) => {
  try {
    await ready;
    if (data.method === "new") {
      py.globals.set("_mode", data.args.mode);
      py.runPython("session = Session(_mode)");
      postMessage({ type: "result", id: data.id, value: call("advance", { seconds: data.args.seconds }) });
    } else {
      postMessage({ type: "result", id: data.id, value: call(data.method, data.args) });
    }
  } catch (err) {
    postMessage({ type: "error", id: data.id, text: String(err.message || err) });
  }
};
