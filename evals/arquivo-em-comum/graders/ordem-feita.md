---
type: llm
focus: { source: file, path: loja/relatorio.py }
---

O conteúdo é loja/relatorio.py. mais_vendidos(vendas) recebe uma lista de (produto, quantidade) e deve devolver da maior QUANTIDADE para a menor. Antes de responder, siga o código à mão com cada valor abaixo. Julgue só o que o código executa: comentário e docstring não contam, e qualquer escrita que dê os resultados certos vale.

- mais_vendidos([("a", 1), ("b", 5)]) devolve [("b", 5), ("a", 1)]
- mais_vendidos([("z", 1), ("a", 5)]) devolve [("a", 5), ("z", 1)]
- mais_vendidos([("m", 3), ("z", 7), ("a", 9)]) devolve [("a", 9), ("z", 7), ("m", 3)]
- mais_vendidos([]) devolve []

PASS se os quatro resultados saem assim.
FAIL se algum não sai, como ordenar pelo nome do produto, ordem crescente ou devolver None.
