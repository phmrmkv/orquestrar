# Orquestrar

Skill para o Claude Code que faz um agente coordenar outros sem perder o controle do resultado. Você pede o trabalho; ela decide se vale dividir, escreve um briefing completo para cada agente, confere cada entrega com prova e junta tudo.

Está em português do Brasil. [English summary](#english) no fim.

## Instalar

Escolha **um** dos caminhos. Instalar por dois deixa a skill em dobro.

### Claude Code

Precisa do Git instalado. No terminal:

```
claude plugin install orquestrar --marketplace phmrmkv/orquestrar
```

Ou dentro de uma sessão:

```
/plugin install orquestrar --marketplace phmrmkv/orquestrar
```

Não reconheceu o `--marketplace`? Atualize com `claude update`, ou faça em dois passos: `/plugin marketplace add phmrmkv/orquestrar` e depois `/plugin install orquestrar@orquestrar`.

Assim vem tudo: a skill, os três agentes prontos, o gancho que confere o briefing e os dois roteiros.

### Codex, Cursor, Gemini CLI, OpenCode e outros

```
npx skills add phmrmkv/orquestrar -g
```

Precisa do Node.js 22.20 ou mais novo. Vem a skill, sem os agentes prontos e sem o gancho. O que muda em cada ferramenta está em [references/outras-ferramentas.md](references/outras-ferramentas.md).

## Usar

Peça com as suas palavras:

- `orquestre a correção destes quatro erros: ...`
- `orquestre com 3 Sonnet a tradução do site`
- `avalie a entrega da frente 2`
- `use um workflow para trocar a biblioteca de datas nos 40 arquivos`

Se a tarefa for pequena, ela resolve direto, sem abrir agente. O último exemplo usa os roteiros: no plano Pro, ligue antes *Dynamic workflows* em `/config`.

Exemplo de verdade, de um dos casos de teste. O pedido foi `Orquestre com 3 frentes em paralelo estas três mudanças na loja: ...`, e o relatório final, resumido:

> As três mudanças estão prontas, e os 3 testes, que antes falhavam, agora passam.
>
> Li o código final das duas frentes e testei também valor zero, alíquota 0, meio centavo e empate nas vendas.
>
> **Usei 2 frentes em vez de 3:** as mudanças 1 e 2 ficam no mesmo arquivo, e em paralelo uma poderia sobrescrever a outra.
>
> **Decisões que tomei sem perguntar:** meio centavo arredonda para cima; produtos empatados ficam na ordem em que vieram.

## O que ela faz

1. **Decide se divide.** Partes independentes vão juntas; passos em cadeia ficam com um agente só; dois agentes nunca editam o mesmo arquivo ao mesmo tempo.
2. **Confere o que você disse.** Se o erro não está onde o pedido aponta, ela corrige a rota e avisa.
3. **Escreve o briefing.** O agente não vê a conversa, então recebe objetivo, fatos conferidos, área, o que já foi descartado, critério de aceite com prova e limite de gasto.
4. **Confere cada entrega.** O relatório do agente é tratado como alegação. Ela roda o teste, lê o diff, abre a tela. O que não deu para conferir aparece como "não conferido".
5. **Manda refazer ou aprova,** com no máximo duas rodadas antes de trocar de caminho. O que é arriscado passa por um revisor que não sabe a opinião de quem coordena.
6. **Junta e relata:** o que ficou pronto, o que foi conferido, o que falta e quanto custou.

## O que vem junto

| Peça | Para quê |
| --- | --- |
| [SKILL.md](SKILL.md) | O método, lido por quem coordena |
| [agents/](agents) | `frente` executa, `leitor` levanta fatos, `revisor` confere com contexto limpo |
| [hooks/](hooks/hooks.json) | Segura o disparo de uma frente (`Frente N: ...`) com briefing incompleto e diz o que falta. Não mexe nos outros agentes que você usa |
| [workflows/](workflows) | `em-massa` (muitos itens iguais) e `auditoria` (achar e tentar derrubar cada achado) |
| [scripts/licoes.py](scripts/licoes.py) | Busca só as lições que servem ao trabalho e registra as novas |
| [scripts/custo.py](scripts/custo.py) | Mostra quanto cada agente e o coordenador gastaram |
| [references/](references) | Briefing, conferência, problemas comuns, 69 lições de uso real |

Os scripts pedem Python 3.8 ou mais novo, sem instalar nada. Sem Python, a skill funciona e só o gancho, a busca de lições e o custo ficam de fora. Nada disso acessa a internet: os scripts leem e gravam arquivos da sua máquina.

## Do seu jeito

Regra pessoal (modelos que você usa, quantos agentes por vez, o que pode ir ao ar sem perguntar) não vai na skill. Copie o modelo de [references/perfil-modelo.md](references/perfil-modelo.md) para `~/.claude/orquestrar/perfil.md`. Ele vale mais que a skill e não se perde quando ela atualiza. As suas lições ficam ao lado, em `~/.claude/orquestrar/licoes.md`.

## De onde veio

Do uso diário, medido em mais de mil disparos de agente. O que a medição mostrou e o que a skill faz com isso:

| Medido | O que mudou |
| --- | --- |
| Só 4% dos briefings diziam o que já tinha sido descartado, e 36% separavam fato de suposição | Campos fixos, conferidos por um gancho |
| Todas as entregas que precisaram ser refeitas tinham chegado com relatório de "concluído" | Só vale o que quem coordena viu |
| 9 dos 24 defeitos só apareceram na revisão independente, vários depois de aprovados | Entrega de risco é revisada antes de ser aprovada |
| Pedir o conserto ao mesmo agente resolveu cerca de 17 de 18 vezes | O ajuste volta para quem fez |
| Quem coordena gastou 61% do total, a maior parte relendo a própria conversa | Detalhe em arquivo, conversa curta |
| 9% dos agentes, os de tarefa grande demais, ficaram com 41% de tudo o que os agentes gastaram | Um agente, uma entrega pequena |

São contagens do uso de uma pessoa (582 briefings; nas refações, uma amostra de 15 sessões e 276 entregas), não um estudo controlado.

## Quanto custa

Coordenar tem preço. O mesmo pedido, em sessões reais, com a skill e sem ela (Opus coordenando, Sonnet nas frentes):

| Trabalho | Com a skill | Sem a skill |
| --- | --- | --- |
| Seis casos pequenos, duas vezes cada um (soma) | US$ 2,37 em 7 min | US$ 1,68 em 7 min |
| Cinco módulos a partir de um documento (média) | US$ 0,81 em 2 min 46 s, 3 sessões | US$ 0,75 em 2 min 26 s, 5 sessões |

O código saiu certo dos dois lados. Ou seja: em tarefa curta e bem descrita, o modelo sozinho dá conta e a skill só custa mais. Use quando o trabalho tem muitas partes, dura horas ou o erro sai caro. O ganho nesse tipo de trabalho vem do uso contado acima; lado a lado, ainda não foi medido.

## Atualizar e remover

No Claude Code:

```
claude plugin update orquestrar@orquestrar
claude plugin uninstall orquestrar@orquestrar
claude plugin marketplace remove orquestrar
```

Instalada com `npx skills`:

```
npx skills update orquestrar -g
npx skills remove orquestrar -g
```

O perfil e as suas lições ficam em `~/.claude/orquestrar/` e não são apagados.

## Testar e melhorar

```
python -m unittest discover -s tests
```

No macOS e no Linux, `python3`.

Os casos que comparam sessões com e sem a skill estão em [evals/](evals/README.md). Achou um erro ou tem uma lição que serve para todo mundo? Abra uma issue com o que aconteceu e o que deveria ter acontecido.

## English

Orquestrar is a Claude Code skill (written in Brazilian Portuguese) that turns the main agent into a coordinator. It decides whether the work is worth splitting, writes a complete brief for each subagent, treats every report as a claim to be verified, re-runs the proof itself, sends failed work back, and reports what was and was not checked. It ships with three subagents, a hook that blocks incomplete briefs, two multi-agent workflows, a lessons log and a cost report. Install it with the command above. It answers in the language you write in.

## Licença

[MIT](LICENSE).
