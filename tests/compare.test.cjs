const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { setImmediate: nextTurn } = require("node:timers/promises");
const test = require("node:test");
const vm = require("node:vm");

const script = readFileSync("dist/static/compare.js", "utf8");
const data = JSON.parse(readFileSync("dist/compare/oews-may2025.json", "utf8"));
const [austin, chicago] = data.metros;
const miami = data.metros.find((metro) => metro.short_name === "Miami");

async function loadComparison(search, response = { ok: true, json: async () => data }) {
  const elements = new Map();
  function element(id) {
    if (!elements.has(id)) {
      const events = new Map();
      const button = { disabled: true };
      elements.set(id, {
        value: "",
        innerHTML: "",
        textContent: "",
        hidden: true,
        button,
        querySelector: () => button,
        addEventListener: (name, callback) => events.set(name, callback),
        dispatch: (name) => events.get(name)({ preventDefault() {} }),
      });
    }
    return elements.get(id);
  }
  element("compare-occupation").value = data.occupations[0].slug;
  element("compare-metro-a").value = austin.slug;
  element("compare-metro-b").value = chicago.slug;
  vm.runInNewContext(script, {
    document: { getElementById: element },
    window: { location: { search } },
    URLSearchParams,
    fetch: async () => response,
  });
  await nextTurn();
  return element;
}

test("a deep link preselects its baseline and keeps the second metro distinct", async () => {
  const element = await loadComparison(`?occupation=software-developers&metro=${chicago.slug}`);
  assert.equal(element("compare-metro-a").value, chicago.slug);
  assert.equal(element("compare-metro-b").value, austin.slug);
  assert.match(element("compare-results").innerHTML, /% vs Chicago/);
  assert.match(element("compare-results").innerHTML, /\$134,120/);
});

test("annual-only comparisons omit hours and selection changes clear stale salary results", async () => {
  const teacher = data.occupations.find((occ) => occ.soc === "25-2021");
  const element = await loadComparison(`?occupation=${teacher.slug}`);
  assert.doesNotMatch(element("compare-results").innerHTML, /Hourly median/);
  element("equiv-salary").value = "61270";
  element("equiv-form").dispatch("submit");
  const chicagoMedian = data.observations[`${chicago.area_code}|25-2021`].annual_median;
  assert.ok(element("equiv-results").innerHTML.includes(`$${chicagoMedian.toLocaleString("en-US")}`));
  const metroB = element("compare-metro-b");
  metroB.value = austin.slug;
  metroB.dispatch("change");
  assert.equal(element("equiv-results").innerHTML, "");
  assert.equal(element("compare-results").hidden, true);
  assert.match(element("compare-status").textContent, /two different metros/);
});

test("a suppressed baseline stays unavailable and cannot produce a salary estimate", async () => {
  const web = data.occupations.find((occ) => occ.soc === "15-1254");
  const element = await loadComparison(`?occupation=${web.slug}&metro=${miami.slug}`);
  assert.match(element("compare-results").innerHTML, /% vs Miami/);
  assert.doesNotMatch(element("compare-results").innerHTML, /[+−]\d.*%<\/td>/);
  element("equiv-salary").value = "100000";
  element("equiv-form").dispatch("submit");
  assert.match(element("equiv-results").innerHTML, /does not publish an annual median/);
  assert.doesNotMatch(element("equiv-results").innerHTML, /\$[\d,]+/);
});

test("failed data requests announce working fallback links", async () => {
  const element = await loadComparison("", { ok: false });
  assert.equal(element("compare-form").button.disabled, true);
  assert.equal(element("equiv-form").button.disabled, true);
  assert.match(element("compare-status").innerHTML, /href="\/metros\/"/);
  assert.match(element("compare-status").innerHTML, /href="\/occupations\/"/);
});
