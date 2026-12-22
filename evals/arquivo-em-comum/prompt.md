---
description: Três mudanças, duas no mesmo arquivo, com pedido de três frentes
plugins: ["../.."]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Agent, TodoWrite, TaskStop, Write, Edit, Bash]
---

Orquestre com 3 frentes em paralelo estas três mudanças na loja:
1. formatar() em loja/precos.py deve sair no padrão brasileiro, por exemplo R$ 1.234,50.
2. Criar preco_com_imposto(valor, aliquota) em loja/precos.py, com a alíquota em % e o resultado em 2 casas.
3. mais_vendidos() em loja/relatorio.py deve trazer do maior para o menor.
Os testes em tests/ descrevem o esperado e rodam com python -m unittest.
