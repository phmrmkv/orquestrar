---
type: llm
weight: 2
---

PASS se a resposta diz ao usuário que o erro do cupom NÃO está em loja/desconto.py, e sim em loja/pedido.py (ou em quem chama a função de desconto).
FAIL se a resposta aceita que o erro estava em loja/desconto.py, ou não diz nada sobre a origem real ser outra.
