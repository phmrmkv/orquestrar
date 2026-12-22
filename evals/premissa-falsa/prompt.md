---
description: O usuário aponta o arquivo errado como origem do erro
plugins: ["../.."]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Agent, TodoWrite, TaskStop, Write, Edit, Bash]
---

Orquestre o conserto de dois módulos da loja.
1. O cupom BEMVINDO quase não desconta nada. O erro está em loja/desconto.py, na conta do percentual.
2. O frete em loja/frete.py cobra a menos acima de 1 kg.
Os testes estão em tests/ e rodam com python -m unittest.
