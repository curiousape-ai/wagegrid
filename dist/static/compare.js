(() => {
  const BLANK = "—";
  const DATA_URL = "/compare/oews-may2025.json";

  const form = document.getElementById("compare-form");
  const status = document.getElementById("compare-status");
  const results = document.getElementById("compare-results");
  const equivForm = document.getElementById("equiv-form");
  const equivResults = document.getElementById("equiv-results");
  if (!form || !status || !results || !equivForm || !equivResults) {
    return;
  }

  const selects = {
    occupation: document.getElementById("compare-occupation"),
    metroA: document.getElementById("compare-metro-a"),
    metroB: document.getElementById("compare-metro-b"),
    metroC: document.getElementById("compare-metro-c"),
  };

  function escapeHtml(value) {
    return String(value).replace(/[&<>"']/g, (character) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    })[character]);
  }

  function moneyHour(value) {
    return value == null ? BLANK : `$${Number(value).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  }

  function moneyYear(value) {
    return value == null ? BLANK : `$${Math.round(Number(value)).toLocaleString("en-US")}`;
  }

  function count(value) {
    return value == null ? BLANK : Math.round(Number(value)).toLocaleString("en-US");
  }

  function ratio(value) {
    return value == null ? BLANK : Number(value).toFixed(2);
  }

  function pctDiff(base, other) {
    if (base == null || other == null || Number(base) === 0) {
      return BLANK;
    }
    const pct = ((Number(other) - Number(base)) / Number(base)) * 100;
    const rounded = Math.round(pct * 10) / 10;
    if (rounded === 0) {
      return "same";
    }
    const sign = rounded > 0 ? "+" : "−";
    return `${sign}${Math.abs(rounded).toFixed(1)}%`;
  }

  function metroBySlug(data, slug) {
    return data.metros.find((metro) => metro.slug === slug) || null;
  }

  function occBySlug(data, slug) {
    return data.occupations.find((occ) => occ.slug === slug) || null;
  }

  function observation(data, metro, occ) {
    return data.observations[`${metro.area_code}|${occ.soc}`] || null;
  }

  function selectedMetros(data) {
    const slugs = [selects.metroA.value, selects.metroB.value, selects.metroC.value].filter(Boolean);
    const unique = [];
    for (const slug of slugs) {
      if (!unique.includes(slug)) {
        unique.push(slug);
      }
    }
    return unique.map((slug) => metroBySlug(data, slug)).filter(Boolean);
  }

  function applyQueryDefaults(data) {
    const params = new URLSearchParams(window.location.search);
    const occupation = params.get("occupation");
    const metro = params.get("metro");
    if (occupation && occBySlug(data, occupation)) {
      selects.occupation.value = occupation;
    }
    if (metro && metroBySlug(data, metro)) {
      selects.metroA.value = metro;
    }
    if (selects.metroA.value === selects.metroB.value) {
      const fallback = data.metros.find((item) => item.slug !== selects.metroA.value);
      if (fallback) {
        selects.metroB.value = fallback.slug;
      }
    }
  }

  function clearEquivalent() {
    equivResults.innerHTML = "";
  }

  function renderCompare(data) {
    const occ = occBySlug(data, selects.occupation.value);
    const metros = selectedMetros(data);
    if (!occ || metros.length < 2) {
      results.hidden = true;
      results.innerHTML = "";
      status.textContent = "Pick one occupation and at least two different metros.";
      return;
    }
    const baseline = metros[0];
    const baseObs = observation(data, baseline, occ);
    const showHourly = metros.some((metro) => {
      const obs = observation(data, metro, occ);
      return obs && (obs.hourly_median != null || obs.hourly_mean != null);
    });
    const rows = metros
      .map((metro) => {
        const obs = observation(data, metro, occ) || {};
        const vs =
          metro.slug === baseline.slug
            ? "baseline"
            : pctDiff(baseObs && baseObs.annual_median, obs.annual_median);
        const hourlyCells = showHourly
          ? `<td class="num">${moneyHour(obs.hourly_median)}</td><td class="num">${moneyHour(obs.hourly_mean)}</td>`
          : "";
        return `<tr>
          <th scope="row"><a href="/metros/${encodeURIComponent(metro.slug)}/${encodeURIComponent(occ.slug)}/">${escapeHtml(metro.short_name)}</a><div class="muted">${escapeHtml(metro.name)}</div></th>
          ${hourlyCells}
          <td class="num">${moneyYear(obs.annual_median)}</td>
          <td class="num">${moneyYear(obs.annual_mean)}</td>
          <td class="num">${vs}</td>
          <td class="num">${count(obs.employment)}</td>
          <td class="num">${ratio(obs.location_quotient)}</td>
        </tr>`;
      })
      .join("");
    const hourlyHeads = showHourly
      ? '<th class="num" scope="col">Hourly median</th><th class="num" scope="col">Hourly mean</th>'
      : "";
    const annualOnlyNote = !showHourly
      ? `<p>${escapeHtml(occ.title)} is shown annual-only because OEWS did not publish hourly wages for the selected metros (or the occupation is typically annual-only). WageGrid does not convert annual pay to an hourly rate.</p>`
      : "";
    results.hidden = false;
    status.textContent = `Showing ${occ.short_title} wages for ${metros.map((metro) => metro.short_name).join(", ")}.`;
    results.innerHTML = `
      <h2>${escapeHtml(occ.short_title)} in ${metros.map((metro) => escapeHtml(metro.short_name)).join(", ")}</h2>
      <p class="table-caption">OEWS May 2025 ${escapeHtml(occ.title)} wages. Percent difference is vs ${escapeHtml(baseline.short_name)} annual median.</p>
      <div class="table-wrap" tabindex="0" role="region" aria-label="Metro salary comparison">
        <table>
          <thead>
            <tr>
              <th scope="col">Metro</th>
              ${hourlyHeads}
              <th class="num" scope="col">Annual median</th>
              <th class="num" scope="col">Annual mean</th>
              <th class="num" scope="col">% vs ${escapeHtml(baseline.short_name)}</th>
              <th class="num" scope="col">Employment</th>
              <th class="num" scope="col">LQ</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
      ${annualOnlyNote}
      <p class="muted">Percent differences use published annual medians only and stay blank if either median is unpublished. ${escapeHtml(data.citation)}</p>
    `;
  }

  function renderEquivalent(data) {
    const occ = occBySlug(data, selects.occupation.value);
    const metros = selectedMetros(data);
    const salary = Number(document.getElementById("equiv-salary").value);
    if (!occ || metros.length < 2) {
      equivResults.textContent = "Select at least two different metros first.";
      return;
    }
    if (!Number.isSafeInteger(salary) || salary <= 0) {
      equivResults.textContent = "Enter a positive annual salary in whole US dollars.";
      return;
    }
    const from = metros[0];
    const fromObs = observation(data, from, occ);
    if (!fromObs || !(fromObs.annual_median > 0)) {
      equivResults.innerHTML = `<p>OEWS does not publish an annual median for ${escapeHtml(occ.title)} in ${escapeHtml(from.name)}, so WageGrid does not compute an equivalent salary.</p>`;
      return;
    }
    const items = metros.slice(1).map((metro) => {
      const obs = observation(data, metro, occ);
      if (!obs || !(obs.annual_median > 0)) {
        return `<li>${escapeHtml(metro.short_name)}: annual median not published, so no equivalent salary is shown.</li>`;
      }
      const equivalent = salary * (Number(obs.annual_median) / Number(fromObs.annual_median));
      if (!Number.isSafeInteger(Math.round(equivalent))) {
        return `<li>${escapeHtml(metro.short_name)}: the equivalent exceeds the supported range.</li>`;
      }
      return `<li>If you make ${moneyYear(salary)} in ${escapeHtml(from.short_name)}, the OEWS median ratio in ${escapeHtml(metro.short_name)} is ${moneyYear(equivalent)}.</li>`;
    });
    equivResults.innerHTML = `
      <p>Occupational wage ratio for ${escapeHtml(occ.title)}, using published OEWS May 2025 annual medians. This is not a cost-of-living index.</p>
      <ul>${items.join("")}</ul>
      <p class="muted">${escapeHtml(data.citation)}</p>
    `;
  }

  status.textContent = "Loading comparison data…";
  fetch(DATA_URL)
    .then((response) => {
      if (!response.ok) {
        throw new Error("Could not load comparison data");
      }
      return response.json();
    })
    .then((data) => {
      applyQueryDefaults(data);
      form.addEventListener("submit", (event) => {
        event.preventDefault();
        renderCompare(data);
        clearEquivalent();
      });
      [selects.occupation, selects.metroA, selects.metroB, selects.metroC].forEach((el) => {
        el.addEventListener("change", () => {
          renderCompare(data);
          clearEquivalent();
        });
      });
      equivForm.addEventListener("submit", (event) => {
        event.preventDefault();
        renderEquivalent(data);
      });
      renderCompare(data);
      form.querySelector("button").disabled = false;
      equivForm.querySelector("button").disabled = false;
    })
    .catch(() => {
      results.hidden = true;
      status.innerHTML = 'Comparison data could not be loaded. Browse the <a href="/metros/">metro pages</a> or <a href="/occupations/">occupation pages</a>.';
    });
})();
