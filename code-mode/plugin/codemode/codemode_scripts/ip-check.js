// Who owns a public IP address, its open ports and known weaknesses. Input: {"ip": "1.1.1.1"} Use for: ip address, who owns this ip, open ports, ip reputation, ip lookup
const x = await api.net.ip({ ip: input.ip });
return { answer: `${x.ip} belongs to ${x.owner ?? "an unknown owner"} (network ${x.network ?? "unknown"}${x.country ? ", " + x.country : ""}). Open ports seen: ${x.open_ports.join(", ") || "none"}. Known vulnerabilities seen: ${x.known_vulnerabilities.length ? x.known_vulnerabilities.slice(0, 10).join(", ") : "none"}.`, details: x };
