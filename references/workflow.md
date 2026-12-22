# Muitos agentes de uma vez, com roteiro

A ferramenta Workflow roda um roteiro em JavaScript que dispara os agentes, espera e junta. Serve quando a mesma sequência se repete em muitos itens: o roteiro não esquece nenhum, e só o resumo volta para a sua conversa.

| Situação | Use |
| --- | --- |
| Até umas 8 partes diferentes entre si | Agent, com um briefing para cada (seção 4 da skill) |
| 10 ou mais itens iguais e independentes | `workflows/em-massa.js` |
| Procurar problemas em várias frentes, com cada achado confirmado por outro agente | `workflows/auditoria.js` |

**O Workflow só roda a pedido do usuário** ("use um workflow", "usa o máximo de agentes", o nome do roteiro). Sem esse pedido, diga em uma linha o que ele faria e quanto deve custar, e pergunte. São até 16 agentes ao mesmo tempo e 1.000 por execução.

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

Se os agentes `orquestrar:*` não aparecem na sua lista, troque `agente` por `contrato: "<pasta da skill>/references/contrato-da-frente.md"`.

O roteiro recusa briefing sem os campos obrigatórios e item que divide arquivo com outro. Itens que dividem arquivo viram um item só.

4. **Leia o retorno inteiro.** `aprovados` é o que o conferente viu cumprir. `refazer`, `naoConferidos`, `parados` e `semResposta` ainda são trabalho seu. Se vários falharam pelo mesmo motivo, o defeito é do briefing.
5. **Confira por amostra:** o maior, o mais estranho e o último. Depois rode as conferências do conjunto.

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

De 3 a 6 dimensões que não se repetem costumam bastar. Escreva em `contexto` o que é decisão, para não voltar como defeito. Só `confirmados` vai para o usuário como fato. Achado grave em `naoConferidos`: abra você. Diga também o que ficou em `naoOlhado` e em `foraDoLimite`.

## Roteiro seu

- `model` e `effort` explícitos em todo `agent()`: sem eles, cada agente herda o modelo e o esforço da sua sessão.
- `pipeline()` por padrão: cada item segue sozinho. `parallel()` só quando a etapa seguinte precisa de todos os resultados juntos.
- Resposta com `schema`: texto livre obriga você a reler tudo.
- Agente que falha devolve `null`. Conte os que faltaram e mostre.
- Limite, amostra e corte aparecem no `log()`. Corte calado parece cobertura completa.
- O gancho da skill não vê o que sai de um roteiro. Confira o briefing dentro dele, como fazem os dois acima.
- Parou no meio? `resumeFromRunId` aproveita o que já terminou.
