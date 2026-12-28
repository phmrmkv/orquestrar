#!/usr/bin/env python3
"""Acha as lições certas para um trabalho sem ler o arquivo inteiro.

Uso:
  python licoes.py buscar "<palavras do trabalho>" [--n 8] [--completa] [--json]
  python licoes.py nova --projeto X --aconteceu Y --cuidado Z [--data dd/mm/aaaa]
                       [--mesmo-assim]
  python licoes.py repetir "<trecho>" [--data dd/mm/aaaa]
  python licoes.py promover [--minimo 3]

Arquivos: --arquivo (repetível); senão ORQUESTRAR_LICOES; senão
~/.claude/orquestrar/licoes.md. As lições gerais da skill entram sempre,
salvo --sem-gerais, e nunca são alteradas. São de lições as tabelas com Data ou
Vezes na primeira coluna e Cuidado em outra; sem nenhuma de Data e Cuidado, vale
a primeira de Data e Projeto. A lição nova entra na primeira de Data. Bloco de
código não conta. Quem grava segura <arquivo>.lock, um de cada vez, e apaga ao sair.
Saída: 0 certo, 1 falha, 2 uso errado.
"""
import argparse
import contextlib
import datetime
import difflib
import json
import math
import os
import re
import shutil
import stat
import sys
import tempfile
import time
import unicodedata
from collections import Counter

GERAIS = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "references", "licoes-gerais.md"))
VARIAVEL = "ORQUESTRAR_LICOES"
CABECALHO = ("| Data | Projeto | O que aconteceu | Cuidado no briefing |",
             "| --- | --- | --- | --- |")
CORTE = 400
SIMILARIDADE = 0.85
ESPERA = 10  # segundos esperando a trava de outra sessão
VELHA = 30  # segundos até a trava valer como resto de processo morto
MARCA = ("%d %s" % (os.getpid(), os.urandom(8).hex())).encode()  # de quem é a trava
CARACTERES_POR_TOKEN = 3.3
PESOS = (("cuidado", 3.0), ("projeto", 2.0), ("aconteceu", 1.0))
VAZIAS = frozenset(
    "a ao aos as com como da das de do dos e ela ele em entre essa esse esta este "
    "eu foi ja mais mas na nas no nos o os ou para pela pelo por pra que se sem ser "
    "seu sua um uma".split())
DATA = re.compile(r"(?<!\d)(\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d{2}-\d{2})(?!\d)")
VEZES = re.compile(r"(?<![\d/])(\d+)\s*vez(?:es)?\b", re.IGNORECASE)
CERCA = re.compile(r"\s*(`{3,}|~{3,})(.*)")
NEGACOES = frozenset("nao nunca sem jamais evite".split())


class Falha(Exception):
    """Erro esperado: mensagem para a pessoa e código de saída."""

    def __init__(self, mensagem, codigo=1):
        super().__init__(mensagem)
        self.codigo = codigo


# Texto

def normalizar(texto):
    """Minúsculas, sem acento e sem <br>."""
    decomposto = unicodedata.normalize("NFKD", texto.replace("<br>", " ").lower())
    return "".join(c for c in decomposto if not unicodedata.combining(c))


def singular(palavra):
    """Redução simples de plural (palavra já sem acento)."""
    if len(palavra) > 3:
        for fim, troca in (("oes", "ao"), ("aes", "ao"), ("ais", "al"), ("eis", "el"),
                           ("ois", "ol"), ("uis", "ul"), ("s", "")):
            if palavra.endswith(fim):
                palavra = palavra[:-len(fim)] + troca
                break
    # "item/itens" e "token/tokens": o "m" final vira "n" nos dois lados.
    if palavra.endswith("m"):
        palavra = palavra[:-1] + "n"
    # "árvore/árvores" e "mês/meses" precisam terminar iguais.
    if len(palavra) > 3 and palavra.endswith(("re", "ze", "se")):
        palavra = palavra[:-1]
    return palavra


def termos(texto):
    return [singular(p) for p in re.findall(r"[a-z0-9]+", normalizar(texto))
            if p not in VAZIAS]


def achatar(texto):
    """Como repetir compara: sem acento, caixa nem espaço repetido."""
    return " ".join(normalizar(texto).split())


# Texto de arquivo não pode mandar no terminal (cor, limpar a tela, título).
CONTROLE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")


def cortar(linha, limite=CORTE):
    return linha if len(linha) <= limite else linha[:limite - 3].rstrip() + "..."


def tokens(caracteres):
    return int(round(caracteres / CARACTERES_POR_TOKEN))


# Tabela Markdown

def celulas(linha):
    """Posições (início, fim) das células de uma linha que começa com "|"."""
    barras, escapes = [], 0
    for i, c in enumerate(linha):
        if c == "|" and escapes % 2 == 0:
            barras.append(i)
        escapes = escapes + 1 if c == "\\" else 0
    if not linha.startswith("|"):
        return []
    partes = [(a + 1, b) for a, b in zip(barras, barras[1:] + [len(linha)])]
    if partes and not linha[partes[-1][0]:partes[-1][1]].strip():
        if partes[-1][1] == len(linha):
            partes.pop()
    return partes


def desescapar(texto):
    return re.sub(r"(\\+)\|",
                  lambda m: "\\" * ((len(m.group(1)) - 1) // 2) + "|", texto)


def escapar(texto):
    """Prepara um valor para caber numa célula: sem quebra de linha nem barra solta."""
    texto = re.sub(r"\r\n|[\r\n\v\f\x1c-\x1e\x85\u2028\u2029]", "<br>", texto.strip())
    return re.sub(r"(\\*)\|", lambda m: m.group(1) * 2 + "\\|", texto)


def valores(linha):
    return [desescapar(linha[a:b].strip()) for a, b in celulas(linha)]


def e_separador(linha):
    partes = valores(linha.rstrip())
    return bool(partes) and all(re.match(r"^:?-+:?$", p) for p in partes)


def datas_de(celula):
    achadas = []
    for texto in DATA.findall(celula):
        formato = "%d/%m/%Y" if "/" in texto else "%Y-%m-%d"
        try:
            dia = datetime.datetime.strptime(texto, formato).date()
        except ValueError:
            dia = datetime.date.min
        achadas.append((texto, dia))
    return achadas


def _normalizar_coluna(texto):
    return " ".join(re.sub(r"[*_`]", "", normalizar(texto)).split())


def colunas(cabecalho):
    """Nomes das colunas sem negrito, crase, acento, espacos repetidos nem caixa."""
    return [_normalizar_coluna(v) for v in valores(cabecalho)]


_TERMO_EVENTO = (
    r"(?:erros?|causas?|problemas?|falhas?|motivos?|incidentes?|acontecimentos?|"
    r"ocorrencias?|sintomas?|efeitos?|defeitos?|bugs?|quebras?|regressao|regressoes|"
    r"(?:o )?que (?:aconteceu|ocorreu|houve|deu errado))"
)
_DESCRITOR_EVENTO = (
    r"(?:descricao|descricoes|resumos?|relatos?|detalhes?|detalhamentos?|"
    r"mensagem|mensagens|textos?|contextos?|explicacao|explicacoes|"
    r"observacao|observacoes|notas?|historicos?|cenarios?)"
)
_COLUNA_ACONTECEU = re.compile(
    r"^(?:o )?que (?:aconteceu|ocorreu|houve|deu errado)\b"
    r"|^(?:aconteceu|ocorreu|houve|deu errado)\??$"
)
_COLUNA_EVENTO = re.compile(
    rf"^(?:{_TERMO_EVENTO}\b(?!\s+(?:ids?|codigos?|numeros?|status|urls?|links?|datas?)\b)"
    rf"|{_DESCRITOR_EVENTO}\s+(?:d[eao]s?|sobre)\s+{_TERMO_EVENTO}\b)"
)
_PREFIXO_METADADO = re.compile(
    r"^(?:status|estados?|situacao|situacoes|ids?|codigos?|numeros?|datas?|dias?|horas?|horarios?|prazos?|"
    r"quando|onde|locais|local|arquivos?|modulos?|ambientes?|versao|versoes|origens|origem|fontes?|"
    r"etapas?|fases?|sprints?|donos?|autor(?:es)?|responsaveis|responsavel|quem|equipes?|times?|areas?|"
    r"links?|urls?|uris?|refs?|referencias?|tickets?|cards?|chamados?|issues?|prs?|commits?|branches?|ramos?|"
    r"severidades?|gravidades?|prioridades?|impactos?|riscos?|categorias?|tipos?|classes?|tags?|nivel|niveis)\b"
    r"|^(?:registrad[oa]s?|detectad[oa]s?|identificad[oa]s?|reportad[oa]s?|relatad[oa]s?|"
    r"vist[oa]s?|criad[oa]s?|abert[oa]s?|fechad[oa]s?|resolvid[oa]s?|corrigid[oa]s?|"
    r"revisad[oa]s?|validad[oa]s?|publicad[oa]s?)\s+(?:em|no|na|nos|nas|quando|onde|por|pelo|pela)\b"
    r"|^(?:aconteceu|ocorreu|houve|falhou|quebrou)\s+(?:(?:quando|onde|por|pelo|pela)\b|em(?:\s*\([^)]*\))?\??$)"
)


def indice_cuidado(nomes):
    """Índice da coluna Cuidado no cabeçalho, ou None quando é a última."""
    norm = [_normalizar_coluna(n) for n in nomes]
    candidatas = list(enumerate(norm[2:], 2))
    idx = (
        next((i for i, n in candidatas if n in ("cuidado", "cuidados")), None)
        or next((i for i, n in candidatas if re.match(r"^cuidados?\b", n)), None)
        or next((i for i, n in candidatas if "cuidado" in n), None)
    )
    if idx is None or idx == len(norm) - 1:
        return None
    return idx


def indice_aconteceu(nomes, pos):
    """Índice da coluna de acontecimento/erro fora de Cuidado, ou None se não houver."""
    norm = [_normalizar_coluna(n) for n in nomes]
    livres = [i for i in range(2, len(norm)) if i != pos and not _PREFIXO_METADADO.match(norm[i])]
    if not livres:
        return None
    por_nome = next((i for i in livres if _COLUNA_ACONTECEU.match(norm[i])), None)
    if por_nome is not None:
        return por_nome
    por_termo = next((i for i in livres if _COLUNA_EVENTO.match(norm[i])), None)
    if por_termo is not None:
        return por_termo
    return next((i for i in reversed(livres) if i < pos), None)


def _mapear(linhas):
    """Tabelas de lições num Markdown: (lidas, datadas, bloco_aberto)."""
    tabelas, cerca, nomes = [], "", None  # tabelas: (nomes, separador, linhas)
    for i, linha in enumerate(linhas):
        achada = CERCA.match(linha)
        marca, resto = achada.groups() if achada else ("", "")
        if cerca:
            if marca.startswith(cerca) and not resto.strip():
                cerca = ""
            continue
        # Cerca que abre e fecha na mesma linha não é bloco.
        if marca and ("`" if marca[0] == "`" else "~~~") not in resto:
            cerca, nomes = marca, None
            continue
        if not linha.strip():
            continue  # linha em branco no meio não solta as lições de baixo
        if not linha.startswith("|"):
            nomes = None
        elif i + 1 < len(linhas) and e_separador(linhas[i + 1]):  # cabeçalho
            menor = min(len(celulas(linha)), len(celulas(linhas[i + 1])))
            nomes = colunas(linha) if menor >= 4 else None
        elif e_separador(linha):
            if nomes:
                tabelas.append((nomes, i, []))
        elif nomes and len(celulas(linha)) >= 4:
            tabelas[-1][2].append(i)
    # Data na primeira coluna não basta: um histórico de versões também tem.
    com_cuidado = [t for t in tabelas if any("cuidado" in nome for nome in t[0][2:])]
    datadas = ([t for t in com_cuidado if t[0][0] == "data"]
               or [t for t in tabelas if t[0][:2] == ["data", "projeto"]][:1])
    lidas = datadas + [t for t in com_cuidado if t[0][0] == "vezes"]
    return lidas, datadas, bool(cerca)


def mapear(linhas):
    """Onde estão as lições num Markdown (linhas sem o fim de linha).

    Devolve (índices das linhas de lição, índice do separador da tabela que
    recebe as novas ou None, se o texto termina com um bloco de código aberto).
    """
    lidas, datadas, aberto = _mapear(linhas)
    return (sorted(i for t in lidas for i in t[2]),
            datadas[0][1] if datadas else None, aberto)


def extrair(texto, arquivo):
    """Todas as lições de um texto Markdown."""
    linhas = [linha.rstrip("\r") for linha in texto.split("\n")]
    lidas = _mapear(linhas)[0]
    entradas = sorted((i, t[0], indice_cuidado(t[0])) for t in lidas for i in t[2])
    licoes = []
    for i, nomes, col_cuidado in entradas:
        partes = valores(linhas[i])
        pos = len(partes) - 1 if col_cuidado is None else min(col_cuidado, len(partes) - 1)
        trechos = [
            partes[j]
            for j in range(2, pos)
            if partes[j] and (j >= len(nomes) or not _PREFIXO_METADADO.match(nomes[j]))
        ]
        pos_ac = indice_aconteceu(nomes, pos)
        if pos_ac is not None and pos < pos_ac < len(partes) and partes[pos_ac]:
            trechos.append(partes[pos_ac])
        datas = datas_de(partes[0])
        licoes.append({
            "data": partes[0], "projeto": partes[1],
            "aconteceu": " | ".join(trechos),
            "cuidado": partes[pos],
            "datas": datas, "vezes": len(datas) + sum(map(int, VEZES.findall(partes[0]))),
            "arquivo": arquivo, "linha": i,
        })
    return licoes


def inteira(licao):
    """O texto em que repetir procura o trecho."""
    return achatar(" | ".join(licao[c] for c in ("data", "projeto", "aconteceu", "cuidado")))


def rotulo(licao):
    datas = licao["datas"]
    if not datas:
        data = cortar(licao["data"], 30)
    else:
        data = max(datas, key=lambda d: d[1])[0]
        if licao["vezes"] > 1:
            data += " (%dx)" % licao["vezes"]
    return "[%s · %s]" % (data, licao["projeto"])


def resumo(licao):
    texto = "%s %s" % (rotulo(licao), licao["cuidado"].replace("<br>", " "))
    return cortar(CONTROLE.sub("", texto))


def recente(licao):
    return max((d for _, d in licao["datas"]), default=datetime.date.min).toordinal()


# Arquivos

def padrao():
    return os.path.join(os.path.expanduser("~"), ".claude", "orquestrar", "licoes.md")


def do_ambiente():
    return [os.path.expanduser(p)
            for p in os.environ.get(VARIAVEL, "").split(os.pathsep) if p.strip()]


def e_da_skill(caminho):
    if os.path.exists(caminho) and os.path.exists(GERAIS):
        if os.path.samefile(caminho, GERAIS):
            return True
    return (os.path.normcase(os.path.realpath(caminho))
            == os.path.normcase(os.path.realpath(GERAIS)))


def arquivos_do_usuario(passados):
    """Arquivos de lições da pessoa que existem, na ordem de preferência."""
    if passados:
        for caminho in passados:
            if not os.path.isfile(caminho):
                raise Falha("Arquivo não encontrado: %s" % caminho)
        return list(passados)
    ambiente = do_ambiente()
    if ambiente:
        for caminho in ambiente:
            if not os.path.isfile(caminho):
                print("Aviso: arquivo de %s não encontrado: %s" % (VARIAVEL, caminho),
                      file=sys.stderr)
        return [p for p in ambiente if os.path.isfile(p)]
    return [padrao()] if os.path.isfile(padrao()) else []


def decodificar(dados, caminho):
    """Texto para leitura: UTF-8, UTF-16 com BOM ou, no resto, cp1252 com aviso."""
    if dados.startswith((b"\xff\xfe", b"\xfe\xff")):
        return dados.decode("utf-16", errors="replace")
    try:
        return dados.decode("utf-8-sig")
    except UnicodeDecodeError:
        print("Aviso: arquivo fora de UTF-8, lido como cp1252: %s" % caminho,
              file=sys.stderr)
        return dados.decode("cp1252", errors="replace")


def ler(caminhos):
    """Lê os arquivos (sem repetir) e devolve (lições, total de caracteres)."""
    licoes, caracteres, vistos = [], 0, set()
    for caminho in caminhos:
        chave = os.path.normcase(os.path.realpath(caminho))
        if chave in vistos:
            continue
        vistos.add(chave)
        with insistir(open, caminho, "rb") as f:
            texto = decodificar(f.read(), caminho)
        caracteres += len(texto)
        licoes.extend(extrair(texto, caminho))
    return licoes, caracteres


def tudo(args):
    caminhos = arquivos_do_usuario(args.arquivo)
    if not args.sem_gerais and os.path.isfile(GERAIS):
        caminhos.append(GERAIS)
    return ler(caminhos)


def ler_bytes(caminho):
    """Conteúdo para regravar: recusa o que não for UTF-8, para não misturar."""
    with insistir(open, caminho, "rb") as f:
        dados = f.read()
    try:
        dados.decode("utf-8")
    except UnicodeDecodeError:
        raise Falha("O arquivo não está em UTF-8, nada foi gravado: %s\n"
                    "Salve-o como UTF-8 no seu editor (no Bloco de Notas: Salvar como, "
                    "Codificação UTF-8) e tente de novo." % caminho)
    return dados


def insistir(acao, *args):
    """No Windows, o arquivo que outro processo tem aberto recusa por instantes: tenta por 1 s."""
    for _ in range(20):
        try:
            return acao(*args)
        except PermissionError:
            time.sleep(0.05)
    return acao(*args)


def idade(trava):
    """Segundos de vida da trava; 0 se ela acabou de sair."""
    try:
        return time.time() - os.stat(trava).st_mtime
    except OSError:
        return 0


def minha(trava):
    """A trava no lugar é deste processo? Vazia também conta: faltou disco para a marca."""
    try:
        with insistir(open, trava, "rb") as f:
            return f.read() in (MARCA, b"")
    except FileNotFoundError:
        return False


@contextlib.contextmanager
def trancar(caminho, fim=None):
    """Um processo por vez: segura <caminho>.lock desde a leitura até a gravação."""
    trava = os.path.realpath(caminho) + ".lock"
    os.makedirs(os.path.dirname(trava), exist_ok=True)
    fim = time.monotonic() + ESPERA if fim is None else fim
    while True:
        try:
            descritor = insistir(os.open, trava, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o666)
            break
        except FileExistsError:
            if time.monotonic() > fim:
                raise Falha("Outra sessão está com o arquivo de lições e não soltou em %g s, "
                            "nada foi gravado.\nTente de novo em %g s. Se continuar, "
                            "apague a trava: %s" % (ESPERA, VELHA, trava))
        if idade(trava) <= VELHA:
            time.sleep(0.05)
            continue
        # Só descarta quem trancou a própria trava e olhou a idade de novo: a que está
        # no lugar agora já pode ser a nova, de um processo que descartou antes.
        with trancar(trava, fim):
            if idade(trava) > VELHA:
                with contextlib.suppress(FileNotFoundError):
                    insistir(os.remove, trava)
    try:
        with os.fdopen(descritor, "wb") as f:
            f.write(MARCA)
        yield
    finally:
        with contextlib.suppress(OSError):  # se não sair agora, vence sozinha
            if minha(trava):
                insistir(os.remove, trava)


def gravar(caminho, dados):
    """Grava de forma atômica, só com a trava: arquivo temporário na mesma pasta e troca."""
    if e_da_skill(caminho):
        raise Falha("Este arquivo vem com a skill e não pode ser alterado. "
                    "Use um arquivo seu em --arquivo.")
    destino = os.path.realpath(caminho)
    # Antes do temporário: copymode o deixaria somente leitura e sem apagar.
    if os.path.exists(destino) and not os.stat(destino).st_mode & stat.S_IWRITE:
        raise Falha("O arquivo está somente leitura, nada foi gravado: %s\n"
                    "Libere a escrita e tente de novo." % caminho)
    descritor, temporario = tempfile.mkstemp(
        dir=os.path.dirname(destino), prefix=".licoes-", suffix=".tmp")
    try:
        with os.fdopen(descritor, "wb") as f:
            f.write(dados)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(destino):
            shutil.copymode(destino, temporario)
        # Computador suspenso no meio: outro processo pode ter descartado a trava e gravado.
        if not minha(destino + ".lock"):
            raise Falha("Outra sessão tomou a vez, nada foi gravado. Tente de novo.")
        insistir(os.replace, temporario, destino)
    finally:
        if os.path.exists(temporario):
            insistir(os.remove, temporario)


def tabela_destino(dados):
    """Cabeçalho (nomes normalizados) da primeira tabela de Data, ou None."""
    linhas = [bruta.decode("utf-8").lstrip("\ufeff").rstrip("\r\n")
              for bruta in dados.splitlines(True)]
    _, datadas, _ = _mapear(linhas)
    return datadas[0][0] if datadas else None


def montar_linha(nomes, dia, projeto, aconteceu, cuidado):
    """Monta a linha Markdown alinhada ao cabeçalho da tabela destino."""
    if not nomes:
        partes = [dia, escapar(projeto), escapar(aconteceu), escapar(cuidado)]
    else:
        col = indice_cuidado(nomes)
        pos = len(nomes) - 1 if col is None else col
        partes = [""] * len(nomes)
        partes[0] = dia
        partes[1] = escapar(projeto)
        pos_aconteceu = indice_aconteceu(nomes, pos)
        if pos_aconteceu is not None:
            partes[pos_aconteceu] = escapar(aconteceu)
        partes[pos] = escapar(cuidado)
    return "|" + "|".join(" %s " % p if p else " " for p in partes) + "|"


def inserir(dados, nova):
    """Põe a linha no topo da primeira tabela de lições, sem mexer no resto."""
    fim_de_linha = b"\r\n" if b"\r\n" in dados else b"\n"
    linhas = dados.splitlines(True)
    _, separador, aberto = mapear(
        [bruta.decode("utf-8").lstrip("\ufeff").rstrip("\r\n") for bruta in linhas])
    if separador is not None:
        posicao = sum(map(len, linhas[:separador + 1]))
        if linhas[separador].endswith((b"\n", b"\r")):
            return dados[:posicao] + nova + fim_de_linha + dados[posicao:]
        return dados + fim_de_linha + nova
    if aberto:  # uma tabela no fim ficaria dentro do bloco e nunca seria lida
        raise Falha("O arquivo tem um bloco de código sem fechamento, nada foi gravado. "
                    "Feche o bloco e tente de novo.")
    # Sem tabela: abre uma no fim do arquivo.
    if dados and not dados.endswith((b"\n", b"\r")):
        dados += fim_de_linha
    if dados:
        dados += fim_de_linha
    bloco = [c.encode("utf-8") for c in CABECALHO] + [nova]
    return dados + fim_de_linha.join(bloco) + fim_de_linha


# Comandos

def ordenar(licoes, consulta):
    """BM25 com peso por campo; devolve [(pontos, lição)] só do que casou."""
    buscados = set(termos(consulta))
    documentos = []
    for licao in licoes:
        frequencia = Counter()
        for campo, peso in PESOS:
            for termo in termos(licao[campo]):
                frequencia[termo] += peso
        documentos.append((licao, frequencia, sum(frequencia.values())))
    total = len(documentos)
    media = sum(d[2] for d in documentos) / total if total else 0
    em_quantos = {t: sum(1 for d in documentos if t in d[1]) for t in buscados}
    achados = []
    for licao, frequencia, tamanho in documentos:
        pontos = 0.0
        for termo in buscados:
            f = frequencia.get(termo, 0)
            if f:
                raridade = math.log(
                    1 + (total - em_quantos[termo] + 0.5) / (em_quantos[termo] + 0.5))
                pontos += raridade * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * tamanho / media))
        if pontos:
            achados.append((round(pontos, 9), licao))
    achados.sort(key=lambda a: (-a[0], -recente(a[1])))
    return achados


def buscar(args):
    if args.n < 1:
        raise Falha("--n precisa ser 1 ou mais.", 2)
    consulta = " ".join(args.palavras)
    licoes, caracteres = tudo(args)
    achados = ordenar(licoes, consulta)[:args.n]
    if args.json:
        itens = [dict({c: l[c] for c in ("data", "projeto", "aconteceu", "cuidado")},
                      vezes=l["vezes"], arquivo=os.path.basename(l["arquivo"]),
                      pontos=round(p, 3))
                 for p, l in achados]
        saida = json.dumps(itens, ensure_ascii=False)
        print(json.dumps({"mostradas": len(itens), "total": len(licoes),
                          "tokens_saida": tokens(len(saida)),
                          "tokens_arquivo": tokens(caracteres),
                          "licoes": itens}, ensure_ascii=False, indent=2))
        return 0
    if not achados:
        print("Nenhuma lição encontrada para: %s (%d lições consultadas)."
              % (consulta, len(licoes)))
        return 0
    linhas = []
    for _, licao in achados:
        if args.completa:
            data = licao["data"]
            if licao["datas"] and licao["vezes"] > len(licao["datas"]):
                data += " (%dx)" % licao["vezes"]
            linhas.append("[%s · %s] %s\n    O que aconteceu: %s" % (
                data, licao["projeto"], licao["cuidado"].replace("<br>", " "),
                licao["aconteceu"].replace("<br>", " ")))
        else:
            linhas.append(resumo(licao))
    saida = CONTROLE.sub("", "\n".join(linhas))
    print(saida)
    print("%d de %d lições · saída ~%d tokens, arquivo inteiro ~%d tokens"
          % (len(achados), len(licoes), tokens(len(saida)), tokens(caracteres)))
    return 0


def data_valida(texto):
    if texto is None:
        return datetime.date.today().strftime("%d/%m/%Y")
    try:
        return datetime.datetime.strptime(texto, "%d/%m/%Y").strftime("%d/%m/%Y")
    except ValueError:
        raise Falha("Data inválida: %s (use dd/mm/aaaa)." % texto, 2)


def negacoes(texto):
    return sum(p in NEGACOES for p in re.findall(r"[a-z0-9]+", normalizar(texto)))


def parecida(cuidado, licoes):
    """A lição com cuidado mais parecido, se passar do limite."""
    def limpar(texto):
        return " ".join(re.findall(r"[a-z0-9]+", normalizar(texto)))

    comparador = difflib.SequenceMatcher(autojunk=False)
    comparador.set_seq2(limpar(cuidado))
    melhor, maior = None, 0.0
    for licao in licoes:
        if negacoes(licao["cuidado"]) != negacoes(cuidado):
            continue  # "rode sem" e "não rode sem" são lições opostas, não repetidas
        comparador.set_seq1(limpar(licao["cuidado"]))
        # As duas primeiras são tetos baratos da terceira.
        if (comparador.real_quick_ratio() >= SIMILARIDADE
                and comparador.quick_ratio() >= SIMILARIDADE):
            nota = comparador.ratio()
            if nota >= SIMILARIDADE and nota > maior:
                melhor, maior = licao, nota
    return melhor


# O que bash, PowerShell ou cmd ainda interpretam dentro de aspas duplas.
# O PowerShell aceita as aspas curvas como se fossem retas.
INTERPRETADO = '"`$%!\u201c\u201d\u201e\x00-\x1f\x7f-\x9f'


def trecho_de(licao, outras):
    """Pedaço que nenhuma das outras tem e dá para colar entre aspas em qualquer terminal."""
    textos = [inteira(l) for l in outras]
    for campo in ("cuidado", "aconteceu", "projeto", "data"):
        texto = licao.get(campo, "").replace("<br>", "|")
        for pedaco in sorted(re.split(r"[%s\\|<>]+" % INTERPRETADO, texto), key=len, reverse=True):
            janelas = [pedaco[p.start():p.start() + 60] for p in re.finditer(r"\S+", pedaco)]
            for trecho in janelas + [pedaco]:
                trecho = trecho.strip(" -")  # hífen no começo viraria opção
                alvo = achatar(trecho)
                if alvo and not any(alvo in t for t in textos):
                    return trecho
    return ""


def comando_repetir(licao, licoes=()):
    """Comando para colar de qualquer pasta. Caminho que o terminal interpretaria não vira comando."""
    script, arquivo = os.path.abspath(__file__), os.path.abspath(licao["arquivo"])
    trecho = trecho_de(licao, [l for l in licoes
                               if l is not licao and l["arquivo"] == licao["arquivo"]])
    if not trecho or re.search("[%s]" % INTERPRETADO, script + arquivo):
        return ("use repetir com um trecho que só ela tem e o mesmo --arquivo "
                "(se houver outra igual, apague uma antes).")
    return '%s "%s" repetir "%s" --arquivo "%s"' % (
        "python" if os.name == "nt" else "python3", script, trecho, arquivo)


def nova(args):
    campos = [args.projeto, args.aconteceu, args.cuidado]
    if not all(c.strip() for c in campos):
        raise Falha("--projeto, --aconteceu e --cuidado não podem ficar vazios.", 2)
    if args.arquivo and len(args.arquivo) > 1:
        raise Falha("Em nova, passe só um --arquivo.", 2)
    dia = data_valida(args.data)
    ambiente = do_ambiente()
    destino = (args.arquivo or ambiente or [padrao()])[0]
    if e_da_skill(destino):
        raise Falha("Este arquivo vem com a skill e não pode ser alterado. "
                    "Use um arquivo seu em --arquivo.")
    with trancar(destino):  # só agora lê: outra sessão pode ter acabado de gravar
        existe = os.path.exists(destino)
        consultar = [] if args.mesmo_assim else [destino] + ([] if args.arquivo else ambiente)
        existentes = ler([p for p in consultar
                          if os.path.isfile(p) and not e_da_skill(p)])[0]
        igual = parecida(args.cuidado, existentes)
        if not igual:
            if existe:
                dados = ler_bytes(destino)
            else:
                dados = "\n".join(("# Lições de orquestração", "") + CABECALHO + ("",))
                dados = dados.encode("utf-8")
            linha = montar_linha(
                tabela_destino(dados), dia, args.projeto, args.aconteceu, args.cuidado
            )
            gravar(destino, inserir(dados, linha.encode("utf-8")))
    if igual:
        print("Já existe uma lição muito parecida, nada foi gravado:")
        print(resumo(igual))
        print("Para contar a repetição: %s" % comando_repetir(igual, existentes))
        print("Se for outra lição, rode o mesmo nova com --mesmo-assim.")
        return 1
    print("Lição gravada em %s" % destino)
    return 0


def repetir(args):
    alvo = achatar(args.trecho)
    if not alvo:
        raise Falha("Passe um trecho da lição.", 2)
    dia = data_valida(args.data)

    def achar(licoes):
        achadas = [l for l in licoes if alvo in inteira(l)]
        if not achadas:
            gerais = []
            if not args.sem_gerais and os.path.isfile(GERAIS):
                gerais = [l for l in ler([GERAIS])[0] if alvo in inteira(l)]
            if gerais:
                raise Falha("O trecho só está nas lições que vêm com a skill, que não são "
                            "alteradas. Registre no seu arquivo com o comando nova:\n"
                            + "\n".join(resumo(l) for l in gerais))
            raise Falha("Nenhuma lição contém o trecho, nada foi gravado.")
        if len(achadas) > 1:
            raise Falha("%d lições contêm o trecho, nada foi gravado. Use um trecho maior:\n%s"
                        % (len(achadas), "\n".join(resumo(l) for l in achadas)))
        return achadas[0]

    proprios = [p for p in arquivos_do_usuario(args.arquivo) if not e_da_skill(p)]
    arquivo = achar(ler(proprios)[0])["arquivo"]
    with trancar(arquivo):  # acha de novo: outra sessão pode ter mudado as linhas
        dados = ler_bytes(arquivo)
        licao = achar(extrair(dados.decode("utf-8-sig"), arquivo))
        linhas = dados.split(b"\n")
        bruta = linhas[licao["linha"]].decode("utf-8")
        bom = "\ufeff" if bruta.startswith("\ufeff") else ""
        bruta = bruta[len(bom):]
        inicio, fim = celulas(bruta.rstrip("\r"))[0]
        celula = bruta[inicio:fim]
        if celula.strip():
            corte = inicio + len(celula.rstrip())
            bruta = bruta[:corte] + ", " + dia + bruta[corte:]
        else:
            bruta = bruta[:inicio] + " " + dia + " " + bruta[fim:]
        linhas[licao["linha"]] = (bom + bruta).encode("utf-8")
        gravar(arquivo, b"\n".join(linhas))
    licao["datas"] = licao["datas"] + datas_de(dia)
    licao["vezes"] += 1
    print("Data %s acrescentada (agora %d):" % (dia, licao["vezes"]))
    print(resumo(licao))
    return 0


def promover(args):
    if args.minimo < 1:
        raise Falha("--minimo precisa ser 1 ou mais.", 2)
    # Só as da pessoa: as que vêm com a skill já são regra dela.
    proprios = [p for p in arquivos_do_usuario(args.arquivo) if not e_da_skill(p)]
    licoes = [l for l in ler(proprios)[0] if l["vezes"] >= args.minimo]
    licoes.sort(key=lambda l: (-l["vezes"], -recente(l)))
    if not licoes:
        print("Nenhuma lição com %d vezes ou mais." % args.minimo)
        return 0
    for licao in licoes:
        print(resumo(licao))
    print("%d candidatas a virar regra fixa (%d vezes ou mais)."
          % (len(licoes), args.minimo))
    return 0


# Linha de comando

class Analisador(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs):
        kwargs["add_help"] = False
        super().__init__(*args, **kwargs)
        self._positionals.title = "argumentos"
        self._optionals.title = "opções"
        self.add_argument("-h", "--help", action="help", help="mostra esta ajuda")

    def error(self, message):
        for ingles, portugues in (
                ("the following arguments are required", "faltam os argumentos"),
                ("unrecognized arguments", "argumentos desconhecidos"),
                ("expected one argument", "espera um valor"),
                ("invalid int value", "número inválido"),
                ("invalid choice", "opção inválida"),
                ("choose from", "escolha entre"),
                ("argument ", "argumento ")):
            message = message.replace(ingles, portugues)
        self.print_usage(sys.stderr)
        self.exit(2, "Uso errado: %s\nOpções de um comando: licoes.py <comando> --help\n" % message)


def montar():
    comum = argparse.ArgumentParser(add_help=False)
    comum.add_argument("--arquivo", action="append", metavar="C",
                       help="arquivo de lições (repetível)")
    comum.add_argument("--sem-gerais", action="store_true",
                       help="ignora as lições que vêm com a skill")
    principal = Analisador(prog="licoes.py", description="Lições de orquestração.")
    comandos = principal.add_subparsers(dest="comando", metavar="comando",
                                        parser_class=Analisador)

    def comando(nome, funcao, ajuda):
        sub = comandos.add_parser(nome, help=ajuda, description=ajuda, parents=[comum])
        sub.set_defaults(funcao=funcao)
        return sub

    p = comando("buscar", buscar, "acha as lições de um trabalho")
    p.add_argument("palavras", nargs="+", help="palavras do trabalho")
    p.add_argument("-n", "--n", type=int, default=8, help="quantas mostrar (padrão 8)")
    p.add_argument("--completa", action="store_true", help="sem corte e com o acontecido")
    p.add_argument("--json", action="store_true", help="saída em JSON")

    p = comando("nova", nova, "registra uma lição")
    p.add_argument("--projeto", required=True)
    p.add_argument("--aconteceu", required=True)
    p.add_argument("--cuidado", required=True)
    p.add_argument("--data", help="dd/mm/aaaa (padrão: hoje)")
    p.add_argument("--mesmo-assim", action="store_true",
                   help="grava mesmo havendo uma lição parecida")

    p = comando("repetir", repetir, "conta mais uma ocorrência de uma lição")
    p.add_argument("trecho", help="trecho que só essa lição tem")
    p.add_argument("--data", help="dd/mm/aaaa (padrão: hoje)")

    p = comando("promover", promover, "lista candidatas a regra fixa")
    p.add_argument("--minimo", type=int, default=3, help="vezes (padrão 3)")
    return principal


def main(argv=None):
    for fluxo in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8", errors="replace")
    principal = montar()
    args = principal.parse_args(argv)
    if not args.comando:
        principal.print_help(sys.stderr)
        return 2
    if args.arquivo:
        args.arquivo = [os.path.expanduser(p) for p in args.arquivo]
    try:
        return args.funcao(args)
    except Falha as erro:
        print(erro, file=sys.stderr)
        return erro.codigo
    except OSError as erro:
        print("Falha ao acessar o arquivo: %s" % erro, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
