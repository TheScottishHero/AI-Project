// Any question about the CISA known exploited list (KEV): filter by days, year, dates, vendors, ransomware or exploit chance, and count or rank. Input: {"days": 30, "year": 2025, "from": "2025-01-01", "to": "2025-03-31", "vendors": ["Cisco", "Apple"], "ransomware": true, "min_epss": 0.8, "due_within_days": 7, "limit": 10} Every setting is optional. Use for: percentage tied to ransomware, how many different vendors, which vendor has the most, compare vendors, how many in year, count by year, epss above, due date this week
const all = await api.kev.list({}), day = n => new Date(Date.now() - n * 864e5).toISOString().slice(0, 10), lower = s => String(s).toLowerCase();
const from = input.days ? day(input.days) : input.year ? `${input.year}-01-01` : input.from ?? "", to = input.year && !input.days ? `${input.year}-12-31` : input.to ?? "9999";
const known = new Set(all.map(x => lower(x.vendor))), want = (input.vendors ?? (input.vendor ? [input.vendor] : [])).map(String);
const is = (x, v) => known.has(lower(v)) ? lower(x.vendor) === lower(v) : lower(x.vendor).includes(lower(v));
let rows = all.filter(x => x.added >= from && x.added <= to && (!want.length || want.some(v => is(x, v))));
if (input.due_within_days !== undefined) rows = rows.filter(x => x.due >= day(0) && x.due <= day(-input.due_within_days));
const base = rows.length, when = input.days ? `in the last ${input.days} days (since ${from})` : input.year ? `during ${input.year}` : from || to !== "9999" ? `from ${from || "the start"} to ${to === "9999" ? "today" : to}` : "in total, all time";
if (input.ransomware) rows = rows.filter(x => x.ransomware);
let epss = {}; if (rows.length && (input.min_epss !== undefined || rows.length <= 300)) epss = await api.epss.scores({ cves: rows.map(x => x.cve) });
if (input.min_epss !== undefined) rows = rows.filter(x => (epss[x.cve]?.epss ?? -1) >= input.min_epss);
const count = f => Object.entries(rows.reduce((o, x) => (o[f(x)] = (o[f(x)] ?? 0) + 1, o), {})).sort((a, b) => b[1] - a[1]), ransom = rows.filter(x => x.ransomware).length, who = want.length === 1 ? want[0] + " " : "";
const vendors = count(x => x.vendor), top = vendors.filter(x => x[1] === vendors[0]?.[1]), best = [...rows].sort((a, b) => (epss[b.cve]?.epss ?? -1) - (epss[a.cve]?.epss ?? -1))[0];
let answer = want.length > 1
  ? (() => { const t = want.map(v => [v, rows.filter(x => is(x, v)).length, rows.filter(x => is(x, v) && x.ransomware).length]).sort((a, b) => b[1] - a[1]); return `${t[0][1] === t[1][1] ? t.filter(x => x[1] === t[0][1]).map(x => x[0]).join(" and ") + " are level" : t[0][0] + " has the most"} with ${t[0][1]} ${when}. All: ${t.map(x => `${x[0]} ${x[1]} (${x[2]} tied to ransomware)`).join(", ")}.`; })()
  : input.min_epss !== undefined ? `${rows.length} of the ${base} ${who}vulnerabilities added ${when} have an EPSS score of ${input.min_epss} or higher.`
  : `${rows.length} ${who}vulnerabilities ${input.due_within_days !== undefined ? `are due in the next ${input.due_within_days} days` : `were added to the CISA known exploited list ${when}`}${input.ransomware ? " and are tied to ransomware" : `. ${ransom} of them are tied to ransomware${rows.length ? ` (${Math.round(100 * ransom / rows.length)}%)` : ""}`}.`;
if (!want.length) answer += ` They come from ${vendors.length} different vendors.`;
if (!want.length && top.length && top.length <= 3 && top[0][1] > 1) answer += ` Vendor with the most: ${top.map(x => x[0]).join(" and ")} with ${top[0][1]}${top.length > 1 ? " each" : ""}.`;
if (best && epss[best.cve] && want.length < 2) answer += ` Highest exploit chance: ${best.cve} (${best.vendor} ${best.product}), EPSS ${epss[best.cve].epss}.`;
return { answer, count: rows.length, ransomware: ransom, by_vendor: Object.fromEntries(vendors.slice(0, 10)), by_month: from ? Object.fromEntries(count(x => x.added.slice(0, 7)).sort()) : undefined, items: rows.sort((a, b) => b.added.localeCompare(a.added)).slice(0, input.limit ?? 8).map(x => ({ cve: x.cve, vendor: x.vendor, product: x.product, added: x.added, due: x.due, ransomware: x.ransomware, epss: epss[x.cve]?.epss ?? null })) };
