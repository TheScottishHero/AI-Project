// Currency exchange rate from the European Central Bank. Input: {"base": "GBP", "to": ["USD"], "amount": 1} Use for: exchange rate, currency, convert pounds, convert dollars, convert euros, gbp to, usd to, eur to
const n = Number(input.amount ?? 1), r = await api.money.rates({ base: input.base ?? "GBP", to: input.to ?? ["USD", "EUR"] });
return { answer: Object.entries(r.rates).map(([k, v]) => `${n} ${r.base} = ${(n * v).toFixed(2)} ${k} (rate ${v})`).join(", ") + `, European Central Bank rate of ${r.date}.`, rates: r.rates };
