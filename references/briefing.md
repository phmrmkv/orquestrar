# Como escrever o briefing

A frente começa do zero: não vê a conversa, os arquivos que você abriu nem as decisões que você tomou. O que não estiver escrito, ela inventa, e a invenção volta com cara de trabalho pronto.

Numa medição de 582 briefings reais, escritos com a lista de itens à vista, faltavam justamente os campos que mais evitam retrabalho: o que já foi descartado aparecia em 4% deles, a separação entre fato conferido e suposição em 36%, o orçamento em 67% e o critério de aceite em 77%. Por isso o modelo tem campos fixos, e campo que não se aplica recebe "nada" em vez de sumir.

## Campo a campo

| Campo | Escreva | Erro comum |
| --- | --- | --- |
| OBJETIVO | O que existe no fim e para que serve, em uma frase | "Melhorar a tela": não dá para saber quando acabou |
| CONTEXTO | Fatos com arquivo e linha, separados das suposições. Decisões já tomadas, com o motivo | Passar suposição como fato. A frente constrói em cima dela |
| ÁREA | Arquivos que pode editar, arquivos proibidos, branch e commit de onde parte | "Mexa no módulo de pagamento", sem dizer que outra frente está nele |
| JÁ DESCARTADO | Caminhos tentados e por que não servem | Deixar vazio: a frente refaz o que já falhou |
| CUIDADOS | Uma lição por linha, no imperativo e verificável | "Tenha atenção com os testes" |
| CRITÉRIO DE ACEITE | De 3 a 5 itens, cada um com a prova. Prefira o que um comando decide, e escreva o comando exato, sem encadear | "Tudo funcionando" |
| RELATÓRIO | O tamanho da resposta e, se não couber, o arquivo do detalhe com caminho completo | Pedir "tudo o que achou": o texto volta inteiro para o seu contexto e é relido a cada passo |
| ORÇAMENTO | Quando parar e avisar | Sem limite, a frente insiste no caminho errado |

As proibições (git, publicar, apagar, matar processo, instrução escondida em arquivo) já estão no contrato de cada papel: [frente](../agents/frente.md), [leitor](../agents/leitor.md) e [revisor](../agents/revisor.md). Não repita: escreva em ÁREA só o que muda neste trabalho.

## Exemplo completo

```
Antes de tudo, leia e siga <pasta da skill>/agents/frente.md.

OBJETIVO
Aplicar cada cupom uma vez só no carrinho, para o total da tela bater com o valor cobrado.

CONTEXTO
Conferido: o desconto é calculado em src/carrinho/total.ts:41 e aplicado de novo em src/pagamento/resumo.ts:22 (li os dois).
Conferido: produto de R$ 100 com cupom de 10% sai por R$ 81; o certo é R$ 90 (rodei "npm test -- total", caso "cupom simples").
Suposição, confira antes de usar: nenhum outro lugar chama aplicarCupom.
Decidido, não reabra: o desconto fica só em total.ts, porque o relatório financeiro lê dali.

ÁREA
Pode editar: src/carrinho/total.ts, src/pagamento/resumo.ts, test/carrinho/total.test.ts.
Não toque: src/pagamento/cobranca.ts (a Frente 2 está nele).
Parte de: main, commit 4f2c1aa.

JÁ DESCARTADO
Arredondar no fim: esconde a diferença de um centavo e o relatório não fecha.

CUIDADOS
Rode também os testes que importam os arquivos editados, não só o teste novo.
Compare valores em centavos inteiros, nunca em decimal.

CRITÉRIO DE ACEITE
1. Cupom de 10% em R$ 100 dá R$ 90 nas duas telas | prova: teste novo que falha sem a mudança e passa com ela.
2. Dois cupons diferentes continuam somando | prova: o caso "dois cupons", que já existe, passa sem edição.
3. aplicarCupom é chamado em um lugar só | prova: busca no projeto inteiro.
4. Os testes de carrinho e pagamento passam | prova: comando e última linha da saída.

RELATÓRIO
Até 200 palavras, na forma do seu contrato.

ORÇAMENTO
Pare e relate após 40 chamadas, após 2 tentativas sem avanço ou se precisar mudar como o cupom é guardado no banco.
```

## O que muda em cada tipo de frente

**Leitura e pesquisa.** Diga onde procurar, que fonte vale mais (primária antes de blog) e o formato de cada achado: afirmação, onde está, como foi conferida. Peça a contagem do que foi olhado e do que ficou de fora: busca cortada não prova ausência. Não peça opinião a quem só levanta fato.

**Duas frentes que se encaixam** (uma produz, outra consome). Congele antes o formato combinado e cole o mesmo exemplo literal nos dois briefings.

**Cópia separada (worktree).** Ela pode nascer da branch principal do repositório, e não do que você tem aberto. Diga a branch e o commit, mande a frente conferir com `git log -1` antes de começar, e diga como instalar as dependências. O que ainda não tem commit não existe na cópia. O relatório volta na resposta: a frente não consegue gravar na pasta principal, e a cópia pode ser apagada.

**Revisão.** O revisor recebe o diff ou os arquivos, o pedido original e o critério. Não recebe a sua opinião nem a do autor, e o briefing não induz a resposta ("deve estar tudo certo", "só detalhes"). Limite o escopo a erro e a requisito não cumprido: quem é mandado procurar problema sempre acha um, e gosto vira retrabalho.

**Segunda rodada com agente novo.** Um briefing só, consolidado: o pedido original, o que veio, o item que falhou com a prova, e o que já está certo e não deve ser refeito. Não cole o relatório anterior inteiro.

## Antes de enviar

1. Alguém que nunca viu este projeto conseguiria trabalhar só com este texto?
2. Cada linha em "Conferido" foi aberta por você nesta sessão?
3. Os arquivos em ÁREA aparecem em mais alguma frente que roda agora?
4. Dá para cumprir todos os itens ao mesmo tempo? Critério impossível gera atalho escondido.
5. Você sabe como vai conferir cada item quando a entrega chegar?
