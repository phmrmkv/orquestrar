# Perfil de quem usa

A skill é igual para todo mundo. O que é só seu fica em `~/.claude/orquestrar/perfil.md`, na sua máquina e fora do Git. Onde o perfil e a skill divergirem, vale o perfil.

Copie o modelo abaixo, apague o que não usa e escreva como quem dá uma ordem. Curto é melhor: ele é lido em toda orquestração. Não ponha senha, token nem dado de cliente.

```
# Perfil de orquestração

## Modelos
- Coordenador: opus. Se a sessão estiver em outro, avise e siga.
- Frentes: sonnet. Leitura simples: haiku.
- Frentes em opus: a quantidade que eu pedir.

## Quantidade
- Frentes ao mesmo tempo: a quantidade que eu pedir.
- Trabalho pesado (instalação, build, testes de tela): um por vez.

## O que pode sem perguntar
- Commit local depois de verificado.
- O resto que sai do computador, só com o meu ok na conversa.

## Lições
- Arquivo: ~/.claude/orquestrar/licoes.md
  (outro lugar: defina a variável ORQUESTRAR_LICOES ou passe --arquivo)

## Relatório final
- Em português, direto, com o que não foi conferido em destaque.
```

## Lições suas

`licoes.py nova` grava em `~/.claude/orquestrar/licoes.md`, ou no arquivo de `ORQUESTRAR_LICOES`. A busca junta as suas com as gerais que vêm com a skill. Quando uma lição se repete três vezes (`licoes.py promover`), ela merece virar regra fixa no perfil.
