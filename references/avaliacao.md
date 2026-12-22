# Como conferir uma entrega

Entrega ruim quase nunca chega com cara de ruim. Chega com "tudo passou", um relatório bem escrito e um item trocado por outro parecido. Confira o resultado, não o relato.

## Ordem que economiza tempo

1. **O estado declarado.** `PRONTO`: confira. `COM RESSALVA`: leia a ressalva primeiro, porque pode ser um item não cumprido. `PARADO`: resolva a causa antes de reenviar (falta contexto, tarefa grande demais, premissa falsa). Reenviar igual repete o resultado.
2. **"Divergências" e "Além do pedido".** É ali que aparece o erro do briefing e o que entrou sem ninguém pedir.
3. **O que mudou de fato.** `git status` e `git diff` contra a ÁREA liberada. O `diff` não mostra arquivo novo: abra os que o `status` marca com `??`. Arquivo fora da área volta, mesmo que esteja certo.
4. **O critério de aceite, item a item**, com a prova rodada por você.

Faça tudo isso numa passada: leituras e provas na mesma mensagem, veredito na seguinte. Cada mensagem a mais relê a conversa inteira.

## Grau de verificação

Anote no diário e no relatório final o grau de cada item. Nunca suba o grau por conta própria.

| Grau | Quer dizer |
| --- | --- |
| Visto rodando | Você executou o fluxo de verdade e viu o resultado |
| Coberto por teste | Um teste falha sem a mudança e passa com ela |
| Só compila | Build, tipos ou lint passam. Não prova comportamento |
| Não conferido | Ninguém provou. Vai para o relatório como pendência |

## Por tipo de entrega

| Tipo | O que costuma enganar | Como conferir |
| --- | --- | --- |
| Correção de erro | O sintoma sumiu, a causa ficou | Reproduza o erro na versão antiga e veja sumir na nova. Procure os outros lugares com o mesmo defeito |
| Teste novo | O teste passa com ou sem a mudança | Desfaça a mudança à mão, rode e veja falhar. Restaure |
| Teste alterado | Asserção afrouxada, caso pulado, limite de tempo maior | Leia o diff dos testes antes do diff do código. Para cada teste apagado, que regra ele cobria? |
| "Todos os testes passam" | Rodou só um arquivo, ou leu o número antigo | Rode você. Compare quantos testes existiam antes e depois |
| "A falha já existia" | Pode ser verdade ou desculpa | Rode a mesma conferência na versão sem a mudança |
| Tela | Captura do estado vazio, de erro ou de uma largura só | Abra a imagem. Veja celular e computador, tema claro e escuro se houver, com dados de verdade |
| Integração com serviço | Só funciona com o serviço simulado | Um caso com o serviço real, ou "não conferido" |
| Pesquisa | Fonte que não diz aquilo, número sem data | Abra as fontes que sustentam a decisão. Uma afirmação, uma fonte aberta |
| Contagem, lista ou "não existe" | Busca cortada pelo limite, filtro errado | Repita a busca sem limite e por outro termo |
| Planilha e dados | Total certo com linha errada | Some por outro caminho e confira 3 linhas na origem |
| Texto para o usuário | Fato inventado, tom errado | Compare cada número e nome com a fonte |
| Mudança em muitos lugares | Sobrou um caso diferente dos outros | Busque o padrão antigo no projeto inteiro: tem de dar zero ou a lista das exceções |

## Quando chamar um revisor

Chame quando a entrega vai ao ar agora, cobra ou paga alguém, controla acesso, grava dado pessoal, migra dados ou tem valor legal. Vale também para o que você mesmo escreveu: ninguém vê bem o próprio erro. Código que só calcula, valida, formata ou lê arquivo não entra, mesmo que o assunto seja dinheiro: a sua conferência basta. Num teste nosso, revisar cinco módulos assim dobrou o tempo e quase não mudou o resultado.

- **Limpo:** o revisor recebe o diff, a lista dos arquivos novos, o pedido original e o critério. Não recebe a sua conclusão nem o relatório da frente.
- **Congelado:** não edite a área enquanto ele lê.
- **Achado é alegação também.** Abra cada um antes de mandar corrigir. Descarte o que é gosto e o que foge do pedido.
- **Uma frente corrige todos os achados aceitos.** Várias correções em paralelo sobre o mesmo código se atropelam.
- **Segunda revisão olha só o conserto**, achado por achado, e não recomeça do zero.

Briefing pronto para o revisor:

```
OBJETIVO
Dizer se esta mudança pode entrar, contra o pedido e o critério abaixo.

CONTEXTO
Pedido original, nas palavras de quem pediu: <...>
O que mudou: <comando do diff ou lista de arquivos>

ÁREA
Só leitura. Pode rodar testes e buscas.

JÁ DESCARTADO
nada

CUIDADOS
Procure o que quebra: caso que o autor não testou, outro lugar que usa o que mudou, requisito que ficou de fora.
Não aponte gosto nem estilo.

CRITÉRIO DE ACEITE
1. Cada item do critério do pedido: cumpre, não cumpre ou não deu para conferir | prova: comando ou arquivo e linha.
2. Cada problema com um caso concreto: entrada, o que acontece, o que deveria acontecer | prova: reprodução, ou a palavra "suspeita" quando não reproduziu.

RELATÓRIO
Até 300 palavras, do mais grave ao menos grave. Sem problema, diga "nenhum" e o que olhou.

ORÇAMENTO
Pare após 30 chamadas.
```

## Desculpas que aprovam trabalho ruim

| Pensamento | O que fazer |
| --- | --- |
| "O relatório está detalhado, deve estar certo" | Detalhe não é prova. Rode o comando |
| "É só um item pequeno que faltou" | Item do critério não cumprido é `refazer` ou ressalva escrita |
| "O teste falhou por causa da máquina" | Ache a causa e rode de novo. Falha sem explicação continua sendo falha |
| "Já conferi a primeira, as outras são iguais" | Confira as que diferem: a maior, a mais estranha, a última |
| "Não deu para testar, mas o código parece certo" | O grau é "não conferido". Diga isso ao usuário |
| "Vou corrigir eu mesmo, é rápido" | Pode, se for uma linha. Registre a lição mesmo assim |
