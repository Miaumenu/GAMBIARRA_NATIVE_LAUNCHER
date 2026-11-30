# Sessão: instalação de skills para reduzir gasto de tokens (2026-02-24)

## Pedido
Baixar uma lista de skills de terceiros para reduzir o custo de tokens das sessões.

## Decisões

Instaladas em `~/.claude/skills/` (copiadas de clones rasos em `/tmp/skillsrc`):

- `obra/superpowers` — 15 skills inteiras (brainstorming, writing-plans, executing-plans,
  systematic-debugging, test-driven-development, verification-before-completion,
  requesting-code-review, receiving-code-review, subagent-driven-development,
  dispatching-parallel-agents, using-git-worktrees, finishing-a-development-branch,
  writing-skills, diagnosing-superpowers, using-superpowers).
- `anthropics/skills` — `frontend-design`, `webapp-testing`.
- `vercel-labs/agent-skills` — `react-best-practices` (frontmatter name `vercel-react-best-practices`).
- `mattpocock/skills` — `grill-me`, `tdd`, `improve-codebase-architecture`.
- `vercel-labs/agent-browser` — `agent-browser` (skill; CLI binário ainda ausente).
- `JuliusBrussee/caveman` — curadoria de 6: `caveman`, `caveman-compress`, `caveman-stats`,
  `caveman-help`, `ultracave`, `megacave`.
- `DietrichGebert/ponytail` — 6: `ponytail`, `ponytail-audit`, `ponytail-debt`,
  `ponytail-gain`, `ponytail-help`, `ponytail-review`.

## Recusado / adiado

- `caveman-discover`, `caveman-learn`, `caveman-manage`, `caveman-setup`, `caveman-optimize`,
  `caveman-explore`: exigem conta e gateway na nuvem (Caveman Cloud) + API key. Não instaladas
  para evitar mandar tráfego de LLM para terceiros sem consentimento explícito.
- `rtk-ai/rtk`: não é skill. É o binário "Rust Token Killer" (proxy CLI). Precisa de installer
  próprio. Cuidado com colisão de nome com `reachingforthejack/rtk` (Rust Type Kit).
  As `.claude/skills` do repo são skills de dev do próprio repo, não economizadores.
- `DeusData/codebase-memory-mcp`: não é skill. É servidor MCP em C (17 tools, grafo local de
  código). Precisa de installer + registro MCP.
- `obra/superpowers` traz `plugin.json` em `skills/`; removido da raiz de `~/.claude/skills`.

## Observações

- arXiv 2603.27277 é o paper citado pelo README do codebase-memory-mcp; não verificado em conteúdo.
- Overlap: `test-driven-development` (superpowers) e `tdd` (mattpocock) cobrem o mesmo terreno.
- Skills custam tokens: cada par nome+description carrega no contexto toda sessão. O ganho real
  de custo vem dos proxies (RTK, caveman gateway) e do grafo MCP, não da contagem de skills.
