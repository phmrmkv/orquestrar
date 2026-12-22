# Muitos agentes de uma vez, com roteiro

A ferramenta Workflow roda um roteiro em JavaScript que dispara os agentes, espera e junta. Serve quando a mesma sequência se repete em muitos itens: o roteiro não esquece nenhum, e só o resumo volta para a sua conversa.

| Situação | Use |
| --- | --- |
| Até umas 8 partes diferentes entre si | Agent, com um briefing para cada (seção 4 da skill) |
| 10 ou mais itens iguais e independentes | `workflows/em-massa.js` |
| Procurar problemas em várias frentes, com cada achado confirmado por outro agente | `workflows/auditoria.js` |

**O Workflow só roda a pedido do usuário** ("use um workflow", "usa o máximo de agentes", o nome do roteiro). Sem esse pedido, diga em uma linha o que ele faria e quanto deve custar, e pergunte. São até 16 agentes ao mesmo tempo e 1.000 por execução. Para ter uma ideia do custo: uma auditoria com 8 dimensões abriu 16 agentes, gastou 1,8 milhão de tokens e levou pouco mais de 3 minutos.

## Itens iguais: piloto, depois o resto

1. **Piloto.** Faça 1 item com uma frente comum. Escolha um caso médio, não o mais fácil.
2. **Confira o piloto você mesmo** e corrija o briefing com o que apareceu. Erro no briefing agora custa um item; depois, custa todos.
3. **Rode o resto.** Cada item é feito por um agente e conferido por outro, que não vê o que o primeiro declarou.

```
Workflow({
  scriptPath: "<pasta da skill>/workflows/em-massa.js",
  args: {
    itens: [
      { id: "botao", arquivos: ["src/botao.css"] },
      { id: "menu", arquivos: ["src/menu.css"], nota: "usa a variável antiga duas vezes" }
    ],
    briefing: "OBJETIVO\n...o briefing do piloto, já corrigido...",
    agente: "orquestrar:frente"
  }
})
```

Se os agentes `orquestrar:*` não aparecem na sua lista, troque `agente` por `contrato: "<pasta da skill>/agents/frente.md"`.

**Generalize o briefing do piloto.** O mesmo texto vai para todos os itens:

- OBJETIVO sem o nome do item.
- ÁREA igual a "só os arquivos do SEU ITEM".
- CRITÉRIO DE ACEITE que valha para todos, sem caminho nem número do piloto.
- Sem arquivo de relatório: o roteiro já pede o relatório só na resposta.

Todos os itens são feitos primeiro; só depois começam as conferências, em lotes. O conferente recebe o `briefing` e o item como você escreveu. Nada que o executor escreveu.

Item só de leitura também precisa de um arquivo, onde o agente grava a resposta: o que volta para você é o veredito, não o texto dele.

**Argumentos:**

| Campo | O que é |
| --- | --- |
| `itens` | Lista de textos (cada um é o `id` e o único arquivo) ou de objetos `{ id, arquivos, nota }`. Sem `id`, vale a posição. Em objeto, `arquivos` é obrigatório e não pode ser vazio; um texto vira lista de um. `nota` e qualquer outro campo seu são opcionais e chegam aos dois agentes |
| `briefing` | Com OBJETIVO, CONTEXTO, ÁREA, JÁ DESCARTADO, CRITÉRIO DE ACEITE e ORÇAMENTO, cada título começando a própria linha e com conteúdo (a regra do gancho) |
| `agente` ou `contrato` | Um dos dois |
| `modelo`, `esforco`, `modeloConferencia` | Opcionais; padrão `sonnet`, `medium`, `sonnet` |
| `porLote` | Itens por conferente: inteiro de 1 a 20, padrão 5 |

O roteiro recusa, antes de gastar: briefing incompleto, `id` repetido, item que divide arquivo com outro ou tem pasta que contém arquivo de outro item (barra, `./`, `//`, `..`, barra final, espaço nas pontas e caixa não diferenciam) e lista em que itens mais lotes passam de 1.000. Itens que dividem arquivo viram um item só; lista grande demais, divida em mais de uma execução.

4. **Leia o retorno inteiro.** Se ele chegar cortado, o retorno completo fica no arquivo de saída que a ferramenta informa.

| Campo | O que traz |
| --- | --- |
| `total` | Quantos itens entraram |
| `aprovados` | Os `id` que o conferente viu cumprir |
| `refazer` | `{ id, motivo, mudou }`: não cumpriu |
| `naoConferidos` | `{ id, motivo }`: sem veredito |
| `parados` | `{ id, motivo, mudou }`: o executor parou |
| `semResposta` | Os `id` cujo executor não respondeu |
| `ressalvas` | `{ id, texto }`: declarou COM RESSALVA ou divergência, mesmo que aprovado. Leia antes de dar por pronto |

Se vários falharam pelo mesmo motivo, o defeito é do briefing. Agente que não responde ou falha aparece no `log()`, com o nome do item (na auditoria, o da dimensão), e o resto segue.

5. **Confira por amostra:** o maior, o mais estranho e o último. Veja no `git status` se só mudaram os arquivos dos itens, e rode as conferências do conjunto.

## Auditoria: achar e tentar derrubar

```
Workflow({
  scriptPath: "<pasta da skill>/workflows/auditoria.js",
  args: {
    alvo: "a API em src/api, branch atual",
    dimensoes: [
      { nome: "acesso", procurar: "rota que lê ou grava dado sem conferir a permissão" },
      { nome: "dinheiro", procurar: "conta em decimal, arredondamento, cobrança repetida" }
    ],
    contexto: "Testes: npm test. A rota /saude é pública de propósito."
  }
})
```

**Argumentos:** `alvo` e `dimensoes` (lista de `{ nome, procurar }`) são obrigatórios. Opcionais: `contexto`, `modelo`, `esforco`, `modeloConferencia` e `maximo` (achados por dimensão, padrão 12).

**Retorno:**

| Campo | O que traz |
| --- | --- |
| `confirmados`, `naoConferidos` | Achados com `titulo`, `arquivo`, `linha`, `caso`, `gravidade`, `dimensao`, `resultado` e `prova` |
| `derrubados` | Só `titulo`, `arquivo`, `linha`, `gravidade`, `dimensao` e `prova`: veja o que foi descartado e discorde se for o caso |
| `dimensoesSemResposta` | Nomes das dimensões que não voltaram |
| `foraDoLimite` | Quantos achados passaram de `maximo` |
| `naoOlhado` | O que cada dimensão deixou sem olhar |

Se o retorno chegar cortado, o retorno completo fica no arquivo de saída que a ferramenta informa.

De 3 a 6 dimensões que não se repetem costumam bastar. Escreva em `contexto` o que é decisão, para não voltar como defeito. Só `confirmados` vai para o usuário como fato. Achado grave em `naoConferidos`: abra você. Diga também o que ficou em `naoOlhado` e em `foraDoLimite`.

## Roteiro seu

- `model` e `effort` explícitos em todo `agent()`: sem eles, cada agente herda o modelo e o esforço da sua sessão.
- `pipeline()` por padrão: cada item segue sozinho. `parallel()` só quando a etapa seguinte precisa de todos os resultados juntos.
- Resposta com `schema`: texto livre obriga você a reler tudo.
- `agent()` devolve `null` se for parado no meio ou bater num erro de API sem volta. Se falhar de outro jeito (trava em todas as tentativas, ou não responde no `schema`), dentro de `parallel()` ou `pipeline()` vira `null` e o resto segue; aguardado direto, a execução inteira termina com erro. Conte os que faltaram e mostre.
- Limite, amostra e corte aparecem no `log()`. Corte calado parece cobertura completa.
- O gancho da skill não vê o que sai de um roteiro. Confira o briefing dentro dele, como faz o `em-massa.js`.
- Parou no meio? `resumeFromRunId` aproveita o que já terminou.
