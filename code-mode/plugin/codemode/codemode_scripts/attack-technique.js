// Look up MITRE ATT&CK techniques by id or words: name, tactic, what it is. Input: {"query": "T1486"} Use for: mitre, att&ck, attack technique, ttp, tactic, t1
const r = await api.attack.search({ query: input.query, limit: input.limit ?? 5 }); if (!r.length) return { answer: `No ATT&CK technique matches "${input.query}".` };
const one = /^t\d{4}(\.\d{3})?$/i.test(input.query.trim()) ? r.filter(x => x.id.toLowerCase() === input.query.trim().toLowerCase()) : r;
return { answer: one.length ? one.map(x => `${x.id} is "${x.name}" (${x.tactics.join(", ")})${x.retired ? `, now retired${x.replaced_by ? ` and replaced by ${x.replaced_by}` : ""}` : ""}`).join("; ") + "." : `${input.query} is not an active ATT&CK technique.`, techniques: one };
