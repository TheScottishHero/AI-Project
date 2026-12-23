// Is GitHub, Cloudflare, OpenAI or Claude down right now. Input: {"names": ["github"]} Use for: is github down, is claude down, is openai down, is cloudflare down, outage, service status
const s = await Promise.all((input.names ?? ["github", "cloudflare", "openai", "claude"]).map(n => api.service.status({ name: n }).catch(e => ({ service: n, state: "cannot be read", incidents: [], affected: [] }))));
return { answer: s.map(x => `${x.service}: ${x.state}${x.incidents.length ? ` (${x.incidents.map(i => i.name).slice(0, 3).join("; ")})` : ""}`).join(". ") + ".", details: s };
