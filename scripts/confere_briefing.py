#!/usr/bin/env python3
"""Gancho PreToolUse: segura o disparo de uma frente com briefing incompleto.

Uso, no evento PreToolUse com matcher "Agent|Task":
    python confere_briefing.py < evento.json

Só confere disparos cuja description começa com "Frente N". Se faltar algo,
responde com permissionDecision "deny" e diz o que escrever. Se estiver tudo
certo, ou se qualquer coisa der errado aqui dentro, sai calado com exit 0.

Formato: https://code.claude.com/docs/en/hooks
"""
import json
import re
import sys
import unicodedata

# Ferramenta que dispara subagentes. "Task" é o nome antigo de "Agent".
FERRAMENTAS = ("Agent", "Task")

# Agentes que já definem o próprio modelo: dispensam o campo model.
# Vale o nome inteiro ou o que vem depois do último ":" (agente de plugin).
AGENTES_COM_MODELO_PROPRIO = ("claude-code-guide", "statusline-setup")

PREFIXO_DA_SKILL = "orquestrar:"
# Quem não é agente da skill precisa ler as regras do papel: basta citar o arquivo.
CONTRATO = re.compile(r"agents[\\/]+(?:frente|leitor|revisor)\.md")

# (título sem acento, em expressão regular; título exibido; o que escrever)
ITENS = (
    ("objetivo", "OBJETIVO",
     "o resultado que a frente deve entregar."),
    ("contexto", "CONTEXTO",
     "o que a frente não sabe: decisões tomadas, fatos conferidos e o porquê."),
    ("area", "ÁREA",
     "os arquivos ou pastas em que a frente pode mexer."),
    ("criterios? de aceit(?:e|acao)", "CRITÉRIO DE ACEITE",
     "as provas verificáveis de que ficou pronto."),
    ("relatorio", "RELATÓRIO",
     "o formato e o tamanho máximo da resposta."),
    ("orcamento", "ORÇAMENTO",
     "o limite de chamadas ou de tempo antes de parar e avisar."),
    ("ja descartado", "JÁ DESCARTADO",
     'os caminhos que não valem a pena repetir, ou "nada".'),
)

# Títulos conhecidos: só eles abrem e fecham seção. CUIDADOS não é exigido.
# Qualquer outra linha, em maiúsculas ou com "#", é conteúdo do campo.
TITULOS = tuple(item[0] for item in ITENS) + ("cuidados",)

# Título sozinho na linha, com parênteses e valor depois de ":" opcionais.
TITULO = re.compile(
    r"^(?:%s)\s*(?:\([^)]*\))?\s*(?::(?P<valor>.*))?$"
    % "|".join("(?P<i%d>%s)" % (n, titulo) for n, titulo in enumerate(TITULOS))
)
# Valor após o ":" do título no texto original, ignorando ":" dentro de "(...)".
VALOR_TITULO = re.compile(r"^[^(:]*(?:\([^)]*\))?\s*:(.*)$")

# O que pode vir antes do título: "#", "1.", "1)", "-" e "*".
PREFIXO = re.compile(r"^(?:(?:#+|\d{1,2}[.)]|[-*])\s*)*")

# O modelo de briefing da SKILL.md (um teste garante que é igual ao de lá).
# Linha idêntica a uma destas ficou por preencher.
MODELO = """\
OBJETIVO
<uma frase: o que existe no fim e para quê>

CONTEXTO
Conferido: <fato> (<arquivo:linha ou comando>)
Suposição, confira antes de usar: <fato>
Decidido, não reabra: <decisão>, porque <motivo>

ÁREA
Pode editar: <arquivos>. Não toque: <arquivos>. Parte de: <branch e commit>.

JÁ DESCARTADO
<caminho tentado e por que não serve, ou "nada">

CUIDADOS
<uma lição por linha, ou "nada">

CRITÉRIO DE ACEITE
1. <item verificável> | prova: <comando, arquivo, medida ou captura>

RELATÓRIO
Até <200> palavras, na forma do seu contrato. <Não cabe? Detalhe em CAMINHO COMPLETO/frente-N.md>

ORÇAMENTO
Pare e relate após <N> chamadas, após 2 tentativas sem avanço ou se o trabalho for maior que o descrito.
"""
LINHAS_DO_MODELO = frozenset(linha.strip() for linha in MODELO.splitlines())


def sem_acento(texto):
    """Minúsculas e sem acentos, para comparar títulos."""
    decomposto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in decomposto if not unicodedata.combining(c)).lower()


def tem_conteudo(texto):
    """Pontuação, marcadores e linhas do modelo não contam como preenchimento."""
    texto = texto.strip()
    return texto not in LINHAS_DO_MODELO and any(c.isalnum() for c in texto)


def itens_preenchidos(briefing):
    """Índices de TITULOS que têm título e algum conteúdo."""
    preenchidos = set()
    atual = None  # índice da seção aberta
    em_lista = False  # o título dela tinha "-", "*" ou número?

    for linha in briefing.splitlines():
        texto = linha.strip()
        sem_negrito = texto.replace("**", "").strip()
        prefixo = PREFIXO.match(sem_negrito).group()
        limpo = sem_negrito[len(prefixo):]
        achado = TITULO.match(sem_acento(limpo))

        if achado:
            marcador = prefixo.strip().strip("#").strip() != ""
            valor_achado = (
                VALOR_TITULO.match(unicodedata.normalize("NFKC", limpo))
                if achado.group("valor") else None
            )
            valor = valor_achado.group(1) if valor_achado else ""
            # Item de lista como "- Área: vendas" dentro de um campo pode ser
            # conteúdo dele: na dúvida, conta para os dois.
            if (atual is not None and marcador and not em_lista
                    and not limpo.isupper() and tem_conteudo(valor)):
                preenchidos.add(atual)
            atual = next(
                n for n in range(len(TITULOS)) if achado.group("i%d" % n)
            )
            em_lista = marcador
            if tem_conteudo(valor):
                preenchidos.add(atual)
        elif (atual is not None and texto not in LINHAS_DO_MODELO
                and tem_conteudo(limpo)):
            preenchidos.add(atual)

    return preenchidos


def faltas(entrada):
    """Lista o que falta no disparo. Vazia quando deve passar."""
    if entrada.get("hook_event_name", "PreToolUse") != "PreToolUse":
        return []
    if entrada.get("tool_name") not in FERRAMENTAS:
        return []

    disparo = entrada["tool_input"]
    if not re.match(r"\s*frente\s*\d", disparo["description"], re.IGNORECASE):
        return []

    briefing = disparo["prompt"]
    agente = disparo.get("subagent_type") or ""
    da_skill = agente.startswith(PREFIXO_DA_SKILL)

    preenchidos = itens_preenchidos(briefing)
    lista = [
        "%s: escreva %s" % (titulo, dica)
        for n, (_, titulo, dica) in enumerate(ITENS)
        if n not in preenchidos
    ]

    modelo_proprio = da_skill or agente.split(":")[-1] in AGENTES_COM_MODELO_PROPRIO
    if not modelo_proprio and not str(disparo.get("model") or "").strip():
        lista.append(
            'model: preencha o parâmetro do disparo (ex.: "sonnet"); '
            "sem ele a frente herda o modelo da sessão."
        )

    if not da_skill and not CONTRATO.search(briefing):
        lista.append(
            "agents/frente.md: mande a frente ler as regras do papel, citando o "
            "caminho completo no briefing (leitura: agents/leitor.md; "
            "revisão: agents/revisor.md)."
        )

    return lista


def main():
    """Lê o evento na entrada padrão e nega o disparo se faltar algo."""
    try:
        for fluxo in (sys.stdout, sys.stderr):
            if hasattr(fluxo, "reconfigure"):
                fluxo.reconfigure(encoding="utf-8")
        # Bytes crus: o console do Windows não pode decidir a codificação.
        entrada = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))

        lista = faltas(entrada)
        if not lista:
            return
        titulos = tuple(item[1] + ":" for item in ITENS)
        formato = (
            "Cada título começa a própria linha, seguido do conteúdo, "
            'por exemplo "ÁREA: src/soma.py".\n'
            if any(falta.startswith(titulos) for falta in lista) else ""
        )
        motivo = "Briefing incompleto, a frente não foi disparada. Falta:\n%s\n%s%s" % (
            "\n".join("- " + falta for falta in lista),
            formato,
            "Reenvie o disparo completo, com o briefing inteiro "
            "e não só o trecho que faltava.",
        )
        sys.stdout.write(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": motivo,
            }
        }))  # só ASCII: o PowerShell não tem como trocar os acentos
    except Exception:
        # Falha aberta: um defeito no gancho nunca pode travar o trabalho.
        pass


if __name__ == "__main__":
    main()
    sys.exit(0)
