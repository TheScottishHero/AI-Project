// Weather forecast for a town. Input: {"place": "Paris", "days": 3} Use for: weather, forecast, will it rain, temperature in
const f = await api.weather.forecast({ place: input.place, days: input.days ?? 3 });
return { answer: `${f.place}: ` + f.days.map(d => `${d.date} ${Math.round(d.min_c)} to ${Math.round(d.max_c)} °C, ${d.rain_chance}% chance of rain`).join("; ") + ".", days: f.days };
