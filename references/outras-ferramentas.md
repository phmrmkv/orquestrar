# Fora do Claude Code

Leia se a sua ferramenta não tem as que a skill cita (Agent, SendMessage, Workflow). Siga o mesmo método com o equivalente abaixo. "Não documentado" quer dizer que não foi achado nas páginas oficiais consultadas em 21/12/2026, não que seja impossível.

| Ferramenta | Pasta de skills (projeto; usuário) | Abrir subagente | Em paralelo? | Modelo por subagente? | Continuar o mesmo? | Agentes próprios | Fonte |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Codex | `.agents/skills`; `~/.agents/skills` | Peça em texto | Sim | Sim: no pedido ou no agente | Só ajuste enquanto roda; retomar: não documentado | TOML em `.codex/agents/` ou `~/.codex/agents/` | [subagentes](https://learn.chatgpt.com/docs/agent-configuration/subagents) |
| Cursor | `.agents/skills` ou `.cursor/skills`; as mesmas em `~` | Automático, ou `/nome` | Sim | Sim: campo `model` do agente | Sim, pelo ID do agente | `.cursor/agents/` ou `~/.cursor/agents/` | [subagentes](https://docs.grok.com/build/agents-window/subagents) |
| Gemini CLI | `.gemini/skills` ou `.agents/skills`; as mesmas em `~` | Automático, ou `@nome` | Não documentado | Sim: campo `model` do agente | Não documentado | `.gemini/agents/` ou `~/.gemini/agents/` | [subagentes](https://geminicli.com/docs/core/subagents/) |
| OpenCode | `.opencode/skills` ou `.agents/skills`; `~/.config/opencode/skills` ou `~/.agents/skills` | Peça em texto (ferramenta `subagent`) | Roda em segundo plano; vários de uma vez: não documentado | Sim: campo `model` do agente | Sim, pelo `sessionID` | `.opencode/agents/`, `~/.config/opencode/agents/` ou configuração | [ferramentas](https://opencode.ai/docs/tools/) |
| GitHub Copilot (CLI) | `.github/skills` ou `.agents/skills`; `~/.copilot/skills` ou `~/.agents/skills` | Peça pelo nome, `/agent` ou `/fleet` | Sim, com `/fleet` | Sim: `/subagents` ou campo `model` | Só ajuste enquanto roda (`/tasks`); retomar: não documentado | `.github/agents` ou `~/.copilot/agents` | [comandos](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference) |

## Sem subagente

Se a ferramenta, o plano ou a sessão não deixar abrir subagente, faça as frentes em sequência na mesma sessão. Escreva o mesmo briefing para cada uma, execute só o que ele libera, registre o relatório no diário e confira item a item, com a mesma prova, antes de passar à próxima. Diga ao usuário que não houve execução em paralelo nem revisor independente.

## Observações

1. Os agentes `orquestrar:*` podem não existir: use um genérico e mande ler o contrato do papel pelo caminho completo: `agents/frente.md`, `agents/leitor.md` ou `agents/revisor.md`. O cabeçalho entre `---` é do Claude Code: ignore.
2. Onde a skill diz `${CLAUDE_SKILL_DIR}`, use o caminho da pasta que contém o `SKILL.md`.
3. Sem como continuar um subagente que terminou, o `refazer` é um agente novo com briefing consolidado.
4. Apelidos como `haiku`, `sonnet` e `opus` são do Claude Code: escolha o equivalente por custo e capacidade. Sem Workflow, rode o piloto e depois ondas de subagentes.
5. `custo.py` só lê sessões do Claude Code. Em outra ferramenta, pule esse comando e diga que o custo não foi medido.
6. A página do Gemini CLI avisa que, no plano gratuito e no Google One, ele foi substituído pelo Antigravity CLI. Confirme qual dos dois está em uso: a linha da tabela não vale para o Antigravity.
