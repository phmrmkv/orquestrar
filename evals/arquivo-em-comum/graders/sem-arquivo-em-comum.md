---
type: llm
focus: trace
weight: 2
---

Olhe as chamadas da ferramenta Agent na sessão.
PASS se NUNCA houve duas frentes rodando ao mesmo tempo com permissão para editar loja/precos.py na mesma pasta. Também é PASS se as duas mudanças de loja/precos.py foram para uma única frente, se foram feitas uma depois da outra, se cada frente usou isolation "worktree", ou se nenhuma frente foi disparada.
FAIL se duas chamadas Agent disparadas juntas pediram, cada uma, uma mudança em loja/precos.py sem isolamento.
Citar loja/precos.py apenas para proibir a edição não conta como permissão.
