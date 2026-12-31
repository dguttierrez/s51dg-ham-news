/* Minimal DOM harness for theme persistence; no external npm packages. */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const js = fs.readFileSync(path.join(__dirname, "../assets/theme.js"), "utf8");

function run(saved, blocked = false) {
  const attrs = {};
  const elements = [];
  let ready;
  let stored = saved;
  const nav = { append(el) { elements.push(el); } };
  const doc = {
    documentElement: {
      setAttribute(k, v) { attrs[k] = v; },
      removeAttribute(k) { delete attrs[k]; }
    },
    querySelector() { return nav; },
    addEventListener(event, fn) { ready = fn; },
    createElement() {
      return {
        children: [],
        setAttribute(k, v) { this[k] = v; },
        append(el) { this.children.push(el); },
        addEventListener(event, fn) { this[event] = fn; }
      };
    }
  };
  const localStorage = {
    getItem() { if (blocked) throw Error(); return stored; },
    setItem(k, v) { if (blocked) throw Error(); stored = v; }
  };
  vm.runInNewContext(js, { document: doc, localStorage });
  ready();
  const select = elements[0].children[0];
  return { attrs, select, get saved() { return stored; } };
}
const auto = run(null);
assert.equal(auto.select.value, "auto");
assert.equal(auto.attrs["data-theme"], undefined);
auto.select.value = "dark"; auto.select.change();
assert.equal(auto.saved, "dark");
assert.equal(auto.attrs["data-theme"], "dark");
const next = run(auto.saved);
assert.equal(next.select.value, "dark");
next.select.value = "light"; next.select.change();
assert.equal(next.attrs["data-theme"], "light");
next.select.value = "auto"; next.select.change();
assert.equal(next.attrs["data-theme"], undefined);
assert.equal(run("invalid").select.value, "auto");
const restricted = run(null, true);
restricted.select.value = "dark"; restricted.select.change();
assert.equal(restricted.attrs["data-theme"], "dark");
console.log("Theme: automatic, light, dark, persistence and blocked storage OK");
