// Latest commits of any GitHub repository, newest first. Input: {"repo": "owner/name", "limit": 5} Use for: latest commits, recent commits, github repo, what changed in
const c = await api.github.commits({ repo: input.repo, limit: input.limit ?? 5 });
return { answer: `Latest ${c.length} commits in ${input.repo}: ` + c.map(x => `${x.sha.slice(0, 7)} (${x.when.slice(0, 10)}) ${x.message}`).join("; "), commits: c };
