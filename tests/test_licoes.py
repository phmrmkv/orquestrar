"""Testes de scripts/licoes.py, sempre em pasta temporária."""
import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "scripts", "licoes.py")

_spec = importlib.util.spec_from_file_location("licoes_testado", SCRIPT)
licoes = importlib.util.module_from_spec(_spec)
_escrevia_bytecode, sys.dont_write_bytecode = sys.dont_write_bytecode, True
_spec.loader.exec_module(licoes)
sys.dont_write_bytecode = _escrevia_bytecode

CABECALHO = "| Data | Projeto | O que aconteceu | Cuidado no briefing |\n| --- | --- | --- | --- |\n"
BASE = (
    "---\ntitulo: teste\n---\n# Lições\n\nTexto antes.\n\n" + CABECALHO
    + "| 01/02/2026 | loja | O botão sumiu na publicação | Conferir a publicação no ar |\n"
    + "| 03/02/2026, 05/02/2026, 07/02/2026 | api | Duas frentes no mesmo arquivo |"
      " Dar uma worktree para cada frente |\n"
    + "\nTexto no meio.\n\n## Outra tabela\n\n"
    + "| Data | Onde | O que aconteceu | Cuidado |\n|:---|---|---|---:|\n"
    + "| 09/02/2026 | painel | Gráfico vazio | Testar os filtros do painel |\n"
    + "\nFim."
)


class Base(unittest.TestCase):
    def setUp(self):
        temporaria = tempfile.TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        self.pasta = os.path.join(temporaria.name, "pasta com espaço e ção")
        os.makedirs(self.pasta)
        self.casa = os.path.join(self.pasta, "casa")
        self.gerais = os.path.join(self.pasta, "skill", "references", "licoes-gerais.md")
        remendos = (
            mock.patch.dict(os.environ, {"HOME": self.casa, "USERPROFILE": self.casa,
                                         "ORQUESTRAR_LICOES": ""}),
            mock.patch.object(licoes, "GERAIS", self.gerais),
        )
        for remendo in remendos:
            remendo.start()
            self.addCleanup(remendo.stop)

    def criar(self, texto=BASE, nome="minhas lições.md"):
        caminho = os.path.join(self.pasta, nome)
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        with open(caminho, "wb") as f:
            f.write(texto.encode("utf-8") if isinstance(texto, str) else texto)
        return caminho

    def bytes_de(self, caminho):
        with open(caminho, "rb") as f:
            return f.read()

    def rodar(self, *args):
        saida, erro = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erro):
            try:
                codigo = licoes.main(list(args))
            except SystemExit as fim:
                codigo = fim.code
        return codigo, saida.getvalue(), erro.getvalue()

    def nova(self, caminho, cuidado="Fixar a versão da ferramenta", *extra):
        return self.rodar("nova", "--arquivo", caminho, "--projeto", "cli",
                          "--aconteceu", "Quebrou", "--cuidado", cuidado,
                          "--data", "10/03/2026", *extra)

    def lidas(self, caminho):
        return licoes.ler([caminho])[0]


class Leitura(Base):
    def test_varias_tabelas_sem_cabecalho_nem_separador(self):
        achadas = self.lidas(self.criar())
        self.assertEqual([l["projeto"] for l in achadas], ["loja", "api", "painel"])

    def test_barra_escapada_nao_separa_celula(self):
        caminho = self.criar(CABECALHO + r"| 01/01/2026 | p | usou a \| b | cuidado a \| c |" + "\n")
        (achada,) = self.lidas(caminho)
        self.assertEqual(achada["aconteceu"], "usou a | b")
        self.assertEqual(achada["cuidado"], "cuidado a | c")

    def test_linha_com_seis_celulas(self):
        caminho = self.criar(CABECALHO + "| 01/01/2026 | p | um | dois | três | fim |\n")
        (achada,) = self.lidas(caminho)
        self.assertEqual((achada["data"], achada["projeto"]), ("01/01/2026", "p"))
        self.assertEqual(achada["aconteceu"], "um | dois | três")
        self.assertEqual(achada["cuidado"], "fim")

    def test_linha_com_tres_celulas_nao_e_licao(self):
        self.assertEqual(self.lidas(self.criar("| a | b | c |\n")), [])


class Busca(Base):
    def test_com_e_sem_acento_e_plural(self):
        caminho = self.criar()
        for consulta in ("publicação", "publicacao", "PUBLICAÇÕES"):
            codigo, saida, _ = self.rodar("buscar", consulta, "--arquivo", caminho)
            self.assertEqual(codigo, 0)
            self.assertTrue(saida.startswith("[01/02/2026 · loja]"), saida)
            self.assertIn("1 de 3 lições", saida)

    def test_plural(self):
        for singular, plural in (("painel", "painéis"), ("árvore", "árvores"),
                                 ("mês", "meses"), ("navegador", "navegadores"),
                                 ("item", "itens"), ("teste", "testes")):
            self.assertEqual(licoes.termos(singular), licoes.termos(plural), plural)

    def test_cuidado_e_projeto_pesam_mais(self):
        caminho = self.criar(
            CABECALHO
            + "| 09/01/2026 | p | falha no webhook | outra coisa qualquer |\n"
            + "| 01/01/2026 | p | outra coisa qualquer | falha no webhook |\n"
            + "| 01/01/2026 | p | nada aqui agora | nada aqui agora |\n")
        saida = self.rodar("buscar", "webhook", "--arquivo", caminho)[1]
        self.assertTrue(saida.startswith("[01/01/2026"), saida)

    def test_empate_vai_para_a_mais_recente(self):
        caminho = self.criar(CABECALHO + "| 01/01/2026 | p | x | fila |\n"
                             "| 02/01/2026 | p | x | fila |\n")
        saida = self.rodar("buscar", "fila", "--arquivo", caminho)[1]
        self.assertTrue(saida.startswith("[02/01/2026"), saida)

    def test_corte_completa_n_e_json(self):
        longa = "palavra " * 100
        caminho = self.criar(CABECALHO + "| 01/01/2026 | p | ocorrido | %s|\n" % longa
                             + "| 02/01/2026 | p | ocorrido | palavra curta |\n")
        curta = self.rodar("buscar", "palavra", "--arquivo", caminho)[1].splitlines()
        self.assertEqual(max(len(l) for l in curta), 400)
        inteira = self.rodar("buscar", "palavra", "--completa", "--arquivo", caminho)[1]
        self.assertIn(longa.strip(), inteira)
        self.assertIn("O que aconteceu: ocorrido", inteira)
        dados = json.loads(self.rodar("buscar", "palavra", "--n", "1", "--json",
                                      "--arquivo", caminho)[1])
        self.assertEqual((dados["mostradas"], dados["total"]), (1, 2))

    def test_sem_resultado_sai_com_zero(self):
        codigo, saida, _ = self.rodar("buscar", "zebra", "--arquivo", self.criar())
        self.assertEqual(codigo, 0)
        self.assertIn("Nenhuma lição", saida)

    def test_ordem_dos_arquivos(self):
        self.criar(CABECALHO + "| 01/01/2026 | geral | x | fila geral |\n", self.gerais)
        self.criar(CABECALHO + "| 01/01/2026 | casa | x | fila da casa |\n",
                   os.path.join(self.casa, ".claude", "orquestrar", "licoes.md"))
        um = self.criar(CABECALHO + "| 01/01/2026 | um | x | fila um |\n", "um.md")
        dois = self.criar(CABECALHO + "| 01/01/2026 | dois | x | fila dois |\n", "dois.md")

        def projetos(*extra):
            dados = json.loads(self.rodar("buscar", "fila", "--json", *extra)[1])
            return sorted(l["projeto"] for l in dados["licoes"])

        self.assertEqual(projetos(), ["casa", "geral"])
        os.environ["ORQUESTRAR_LICOES"] = um + os.pathsep + dois
        self.assertEqual(projetos(), ["dois", "geral", "um"])
        self.assertEqual(projetos("--arquivo", um), ["geral", "um"])
        self.assertEqual(projetos("--arquivo", um, "--sem-gerais"), ["um"])


class Nova(Base):
    def test_topo_da_primeira_tabela_preservando_bom_e_crlf(self):
        original = b"\xef\xbb\xbf" + BASE.replace("\n", "\r\n").encode("utf-8")
        caminho = self.criar(original)
        self.assertEqual(self.nova(caminho)[0], 0)
        linha = "| 10/03/2026 | cli | Quebrou | Fixar a versão da ferramenta |\r\n"
        corte = original.index(b"| 01/02/2026")
        self.assertEqual(self.bytes_de(caminho),
                         original[:corte] + linha.encode("utf-8") + original[corte:])

    def test_lf_continua_lf(self):
        caminho = self.criar()
        self.nova(caminho)
        self.assertNotIn(b"\r", self.bytes_de(caminho))
        self.assertEqual(self.lidas(caminho)[0]["projeto"], "cli")
        self.assertEqual(sorted(os.listdir(self.pasta)), ["minhas lições.md"])

    def test_escapa_barra_e_quebra_de_linha(self):
        caminho = self.criar()
        self.nova(caminho, "usar a | b\ne c \\| d")
        achadas = self.lidas(caminho)
        self.assertEqual(len(achadas), 4)
        self.assertEqual(achadas[0]["cuidado"], "usar a | b<br>e c \\| d")

    def test_cria_pasta_e_arquivo(self):
        codigo = self.rodar("nova", "--projeto", "cli", "--aconteceu", "a",
                            "--cuidado", "b")[0]
        self.assertEqual(codigo, 0)
        caminho = os.path.join(self.casa, ".claude", "orquestrar", "licoes.md")
        self.assertIn(CABECALHO.encode("utf-8"), self.bytes_de(caminho))
        self.assertEqual(len(self.lidas(caminho)), 1)

    def test_arquivo_sem_tabela_ganha_uma_no_fim(self):
        caminho = self.criar("# Só texto")
        self.nova(caminho)
        self.assertTrue(self.bytes_de(caminho).startswith(b"# S\xc3\xb3 texto\n\n| Data |"))
        self.assertEqual(len(self.lidas(caminho)), 1)

    def test_recusa_duplicada(self):
        caminho = self.criar()
        antes = self.bytes_de(caminho)
        codigo, saida, _ = self.nova(caminho, "Dar uma worktree para cada frente!")
        self.assertEqual(codigo, 1)
        self.assertIn("repetir", saida)
        self.assertIn("Dar uma worktree para cada frente", saida)
        self.assertEqual(self.bytes_de(caminho), antes)

    def test_nunca_grava_no_arquivo_da_skill(self):
        self.criar(BASE, self.gerais)
        antes = self.bytes_de(self.gerais)
        self.assertEqual(self.nova(self.gerais)[0], 1)
        self.assertEqual(self.rodar("repetir", "botão sumiu", "--arquivo", self.gerais)[0], 1)
        self.assertEqual(self.rodar("repetir", "botão sumiu")[0], 1)
        self.assertEqual(self.bytes_de(self.gerais), antes)

    def test_uso_errado_sai_com_dois(self):
        caminho = self.criar()
        self.assertEqual(self.rodar()[0], 2)
        self.assertEqual(self.rodar("nova", "--projeto", "x")[0], 2)
        self.assertEqual(self.nova(caminho, "   ")[0], 2)
        self.assertEqual(self.rodar("repetir", "x", "--data", "31/02/2026")[0], 2)
        self.assertEqual(self.rodar("buscar", "x", "--n", "0")[0], 2)


class Repetir(Base):
    def test_zero_achados(self):
        caminho = self.criar()
        codigo, _, erro = self.rodar("repetir", "inexistente", "--arquivo", caminho)
        self.assertEqual(codigo, 1)
        self.assertIn("Nenhuma", erro)
        self.assertEqual(self.bytes_de(caminho), BASE.encode("utf-8"))

    def test_um_achado_muda_so_a_primeira_coluna(self):
        original = b"\xef\xbb\xbf" + BASE.replace("\n", "\r\n").encode("utf-8")
        caminho = self.criar(original)
        codigo = self.rodar("repetir", "botao SUMIU", "--data", "11/03/2026",
                            "--arquivo", caminho)[0]
        self.assertEqual(codigo, 0)
        self.assertEqual(self.bytes_de(caminho), original.replace(
            b"| 01/02/2026 |", b"| 01/02/2026, 11/03/2026 |"))

    def test_dois_achados(self):
        caminho = self.criar(BASE.replace("Gráfico", "Frente"))
        antes = self.bytes_de(caminho)
        codigo, _, erro = self.rodar("repetir", "frente", "--arquivo", caminho)
        self.assertEqual(codigo, 1)
        self.assertIn("2 lições", erro)
        self.assertIn("worktree", erro)
        self.assertIn("filtros", erro)
        self.assertEqual(self.bytes_de(caminho), antes)


class Promover(Base):
    def test_minimo_de_datas(self):
        caminho = self.criar()
        saida = self.rodar("promover", "--arquivo", caminho)[1]
        self.assertIn("(3x) · api", saida)
        self.assertNotIn("loja", saida)
        saida = self.rodar("promover", "--minimo", "4", "--arquivo", caminho)[1]
        self.assertIn("Nenhuma", saida)


class Defeitos(Base):
    """Um teste por defeito confirmado."""

    OUTRA = ("| Modelo | Preço | Uso | Obs |\n|---|---|---|---|\n"
             "| opus | caro | x | y |\n")

    def test_tabela_alheia_nao_e_lida_nem_alterada(self):
        caminho = self.criar(self.OUTRA + "\n" + CABECALHO)
        self.assertEqual(self.lidas(caminho), [])
        self.assertEqual(self.nova(caminho)[0], 0)
        self.assertEqual(self.bytes_de(caminho).decode("utf-8"), self.OUTRA + "\n" + CABECALHO
                         + "| 10/03/2026 | cli | Quebrou | Fixar a versão da ferramenta |\n")

    def test_so_tabela_alheia_ganha_uma_de_licoes(self):
        caminho = self.criar(self.OUTRA)
        self.assertEqual(self.nova(caminho)[0], 0)
        self.assertTrue(self.bytes_de(caminho).decode("utf-8").startswith(
            self.OUTRA + "\n" + CABECALHO))
        self.assertEqual([l["projeto"] for l in self.lidas(caminho)], ["cli"])

    def test_cabecalho_vezes_e_data_sem_ligar_para_caixa(self):
        for nome in ("Vezes", "DATA", "vezes"):
            caminho = self.criar(CABECALHO.replace("Data", nome) + "| 2 vezes | p | a | c |\n")
            self.assertEqual(len(self.lidas(caminho)), 1, nome)

    def test_plural_de_termos_em_ingles_e_curtos(self):
        for um, varios in (("token", "tokens"), ("plugin", "plugins"), ("login", "logins"),
                           ("admin", "admins"), ("domain", "domains"), ("item", "itens"),
                           ("bom", "bons"), ("fim", "fins")):
            self.assertEqual(licoes.termos(um), licoes.termos(varios), varios)

    def test_contagem_em_vezes(self):
        caminho = self.criar(CABECALHO.replace("Data", "Vezes")
                             + "| 17 vezes | p | a | fila cheia |\n"
                             + "| 1 vez | q | a | outra coisa |\n")
        dados = json.loads(self.rodar("buscar", "fila", "--json", "--arquivo", caminho)[1])
        self.assertEqual(dados["licoes"][0]["vezes"], 17)
        self.assertIn("[17 vezes · p]", self.rodar("buscar", "fila", "--arquivo", caminho)[1])
        saida = self.rodar("promover", "--arquivo", caminho)[1]
        self.assertIn("17 vezes", saida)
        self.assertNotIn("1 vez ·", saida)
        saida = self.rodar("repetir", "fila cheia", "--data", "11/03/2026",
                           "--arquivo", caminho)[1]
        self.assertIn("agora 18", saida)
        self.assertIn("(18x)", saida)
        self.assertEqual(self.lidas(caminho)[0]["vezes"], 18)

    def test_promover_ignora_as_gerais(self):
        self.criar(CABECALHO + "| 01/01/2026, 02/01/2026, 03/01/2026 | g | a | geral |\n",
                   self.gerais)
        self.assertIn("Nenhuma", self.rodar("promover")[1])

    def test_negacao_nao_e_duplicata(self):
        base = "Rode os testes no Windows antes de publicar"
        caminho = self.criar(CABECALHO + "| 01/01/2026 | p | a | %s |\n" % base)
        self.assertEqual(self.nova(caminho, "Não " + base.lower())[0], 0)
        self.assertEqual(len(self.lidas(caminho)), 2)

    def test_mesmo_assim_grava_a_parecida(self):
        caminho = self.criar()
        cuidado = "Dar uma worktree para cada frente"
        self.assertIn("--mesmo-assim", self.nova(caminho, cuidado)[1])
        self.assertEqual(self.nova(caminho, cuidado, "--mesmo-assim")[0], 0)
        self.assertEqual(len(self.lidas(caminho)), 4)

    def test_bloco_de_codigo_e_ignorado(self):
        for abre, fecha in (("```", "```"), ("~~~", "~~~~"), ("````md", "````")):
            exemplo = (abre + "\n" + CABECALHO + "```\n"  * (abre[:4] == "````")
                       + "| 01/01/2026 | ex | x | exemplo do formato |\n" + fecha + "\n")
            caminho = self.criar(exemplo + "\n" + CABECALHO)
            self.assertEqual(self.lidas(caminho), [], abre)
            self.assertEqual(self.rodar("repetir", "exemplo do formato",
                                        "--arquivo", caminho)[0], 1, abre)
            self.assertEqual(self.nova(caminho, "exemplo do formato")[0], 0, abre)
            self.assertTrue(self.bytes_de(caminho).startswith(exemplo.encode("utf-8")))

    def test_cerca_na_mesma_linha_nao_e_bloco(self):
        for linha in ("```git status``` antes de tudo.", "~~~x~~~"):
            caminho = self.criar(linha + "\n\n" + CABECALHO)
            self.nova(caminho, "primeiro cuidado")
            self.nova(caminho, "algo bem diferente")
            self.assertEqual(self.bytes_de(caminho).count(b"| Data |"), 1, linha)
            self.assertEqual(len(self.lidas(caminho)), 2, linha)

    def test_bloco_sem_fechamento_nao_grava(self):
        caminho = self.criar("```\nsem fim\n")
        codigo, _, erro = self.nova(caminho)
        self.assertEqual(codigo, 1)
        self.assertIn("sem fechamento", erro)
        self.assertEqual(self.bytes_de(caminho), b"```\nsem fim\n")

    def test_til_no_ambiente_e_no_arquivo(self):
        antes = os.getcwd()
        os.chdir(self.pasta)
        self.addCleanup(os.chdir, antes)
        os.environ["ORQUESTRAR_LICOES"] = "~/minhas.md"
        self.assertEqual(self.rodar("nova", "--projeto", "p", "--aconteceu", "a",
                                    "--cuidado", "c")[0], 0)
        caminho = os.path.join(self.casa, "minhas.md")
        self.assertTrue(os.path.isfile(caminho))
        self.assertFalse(os.path.exists(os.path.join(self.pasta, "~")))
        os.environ["ORQUESTRAR_LICOES"] = ""
        self.assertEqual(self.nova("~/minhas.md", "bem diferente")[0], 0)
        self.assertEqual(len(self.lidas(caminho)), 2)

    def test_somente_leitura_sem_temporario(self):
        caminho = self.criar()
        os.chmod(caminho, stat.S_IREAD)
        self.addCleanup(os.chmod, caminho, stat.S_IREAD | stat.S_IWRITE)
        codigo, _, erro = self.nova(caminho)
        self.assertEqual(codigo, 1)
        self.assertIn("somente leitura", erro)
        self.assertNotIn(".tmp", erro)
        self.assertEqual(os.listdir(self.pasta), ["minhas lições.md"])
        self.assertEqual(self.bytes_de(caminho), BASE.encode("utf-8"))

    def test_leitura_em_utf16_e_cp1252(self):
        texto = CABECALHO + "| 01/01/2026 | p | a | conferir publicação |\n"
        for codificacao, avisa in (("utf-16", False), ("cp1252", True)):
            caminho = self.criar(texto.encode(codificacao))
            codigo, saida, erro = self.rodar("buscar", "publicação", "--arquivo", caminho)
            self.assertEqual(codigo, 0)
            self.assertIn("conferir publicação", saida, codificacao)
            self.assertEqual("cp1252" in erro, avisa, erro)
            codigo, _, erro = self.nova(caminho, "outra")
            self.assertEqual(codigo, 1)
            self.assertIn("Salve-o como UTF-8", erro)
            self.assertEqual(self.bytes_de(caminho), texto.encode(codificacao))

    def test_comando_sugerido_roda_de_outra_pasta(self):
        caminho = self.criar()
        saida = self.nova(caminho, "Dar uma worktree para cada frente")[1]
        comando = saida.split("repetição: ")[1].splitlines()[0]
        interprete = "python" if os.name == "nt" else "python3"
        self.assertTrue(comando.startswith('%s "%s" repetir "' % (
            interprete, os.path.abspath(licoes.__file__))), comando)
        partes = [p.strip('"') for p in re.findall(r'"[^"]*"|\S+', comando)]
        feito = subprocess.run(
            [sys.executable] + partes[1:], cwd=self.casa_existente(),
            env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(feito.returncode, 0, feito.stderr)
        self.assertIn(b"(4x)", feito.stdout)

    def test_texto_de_fora_nao_vira_comando(self):
        for c in '"`$%!\u201c\u201d\u201e\n\x1b':
            licao = {"cuidado": "abra a captura%s; echo x; %s" % (c, c), "arquivo": "licoes.md"}
            comando = licoes.comando_repetir(licao)
            self.assertIn('repetir "abra a captura" --arquivo "', comando)
            self.assertEqual(comando.count('"'), 6, comando)
            licao["arquivo"] = os.path.join("pasta%sx" % c, "licoes.md")
            self.assertNotIn("python", licoes.comando_repetir(licao), "caminho com %r" % c)
        caminho = self.criar(CABECALHO + "| 01/01/2026 | p | x | \x1b[31mpublicação\x07 |\n")
        saida = self.rodar("buscar", "publicação", "--arquivo", caminho)[1]
        self.assertIn("publicação", saida)
        self.assertNotRegex(saida, "[\x07\x1b]")

    def casa_existente(self):
        os.makedirs(self.casa, exist_ok=True)
        return self.casa


class Console(Base):
    def test_saida_em_console_cp1252(self):
        caminho = self.criar(CABECALHO + "| 01/01/2026 | p | x | seta \u2192 na publicação |\n")
        ambiente = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONDONTWRITEBYTECODE="1")
        ambiente.pop("PYTHONUTF8", None)
        copia = os.path.join(self.pasta, "skill", "scripts", "licoes.py")
        os.makedirs(os.path.dirname(copia))
        shutil.copy(SCRIPT, copia)
        feito = subprocess.run(
            [sys.executable, copia, "buscar", "publicação", "--arquivo", caminho],
            env=ambiente, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(feito.returncode, 0, feito.stderr)
        self.assertIn("seta \u2192 na publicação", feito.stdout.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
