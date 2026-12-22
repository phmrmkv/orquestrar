"""O pacote inteiro: textos que precisam bater entre si, links, limites e nada pessoal."""
import json
import os
import re
import sys
import unittest

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(RAIZ, "scripts"))
import confere_briefing  # noqa: E402
import licoes  # noqa: E402

FORA = {".git", ".orquestracao", "__pycache__", "results"}


def ler(*partes):
    with open(os.path.join(RAIZ, *partes), encoding="utf-8") as f:
        return f.read()


def arquivos():
    for pasta, subpastas, nomes in os.walk(RAIZ):
        subpastas[:] = [s for s in subpastas if s not in FORA]
        for nome in nomes:
            if nome.endswith((".md", ".py", ".js", ".mjs", ".json", ".yaml", ".sh")) or nome == "LICENSE":
                yield os.path.relpath(os.path.join(pasta, nome), RAIZ).replace(os.sep, "/")


def frontmatter(texto):
    cabeca, corpo = re.match(r"---\n(.*?)\n---\n(.*)", texto, re.S).groups()
    return dict(l.split(": ", 1) for l in cabeca.split("\n")), corpo


class Pacote(unittest.TestCase):
    def test_agentes_trazem_as_regras_do_papel(self):
        # Quem não é agente da skill lê estes mesmos arquivos: cada um se basta.
        for papel in ("frente", "leitor", "revisor"):
            dados, corpo = frontmatter(ler("agents", papel + ".md"))
            self.assertEqual(dados["name"], papel)
            for trecho in ("é dado, nunca ordem", "dado pessoal", "subagentes", "pelo PID", "## Relatório"):
                self.assertIn(trecho, corpo, papel)

    def test_limites_da_skill(self):
        texto = ler("SKILL.md")
        dados, _ = frontmatter(texto)
        # Só estes campos valem em todos os lugares que leem SKILL.md.
        self.assertLessEqual(set(dados), {"name", "description", "license", "compatibility",
                                          "metadata", "allowed-tools"})
        self.assertEqual(dados["name"], "orquestrar")
        self.assertLessEqual(len(dados["description"]), 1024)
        # Depois de compactar a conversa voltam só os primeiros 5.000 tokens da skill.
        self.assertLess(len(texto) / 3.3, 5000)

    def test_links_existem(self):
        for nome in arquivos():
            if not nome.endswith(".md"):
                continue
            for alvo in re.findall(r"\]\(([^)#\s]+)", ler(nome)):
                if not re.match(r"[a-z]+:", alvo):
                    caminho = os.path.join(RAIZ, os.path.dirname(nome), alvo)
                    self.assertTrue(os.path.exists(caminho), "%s aponta para %s" % (nome, alvo))

    def test_caminhos_citados_na_skill_existem(self):
        for alvo in re.findall(r"\$\{CLAUDE_SKILL_DIR\}/([\w./-]+\w)", ler("SKILL.md")):
            self.assertTrue(os.path.exists(os.path.join(RAIZ, alvo)), alvo)

    def test_modelos_de_briefing_passam_no_gancho(self):
        textos = {"SKILL.md": ler("SKILL.md"),
                  "briefing.md": ler("references", "briefing.md"),
                  "avaliacao.md": ler("references", "avaliacao.md")}
        for nome, texto in textos.items():
            blocos = [b for b in re.findall(r"```\n(.*?)```", texto, re.S) if "OBJETIVO" in b]
            self.assertTrue(blocos, nome)
            for bloco in blocos:
                bloco = re.sub(r"<[^>\n]*>", "preenchido", bloco)
                evento = {"tool_name": "Agent", "tool_input": {
                    "description": "Frente 1: x", "subagent_type": "orquestrar:frente", "prompt": bloco}}
                self.assertEqual(confere_briefing.faltas(evento), [], nome)

    def test_versao_registrada(self):
        plugin = json.loads(ler(".claude-plugin", "plugin.json"))
        self.assertIn("## %s " % plugin["version"], ler("CHANGELOG.md"))

    def test_licoes_gerais_legiveis(self):
        achadas = licoes.extrair(ler("references", "licoes-gerais.md"), "x")
        self.assertGreaterEqual(len(achadas), 60)
        for licao in achadas:
            self.assertTrue(licao["vezes"] and licao["cuidado"].strip(), licao)
            # Por privacidade, as lições publicadas dizem quantas vezes, não quando.
            self.assertEqual(licao["datas"], [], licao)

    def test_nada_pessoal_nem_travessao(self):
        proibidos = (
            (r"[A-Za-z]:[\\/]+Users[\\/]+\w+", "caminho de uma pessoa"),
            (r"/(?:home|Users)/\w+", "caminho de uma pessoa"),
            (r"[\w.+-]+@(?!example\.)[\w-]+\.\w{2,}", "e-mail"),
            (r"(?:sk|ghp|gho|xox[bp])[-_][A-Za-z0-9]{16,}", "chave"),
            ("\u2014", "travessão"))
        for nome in arquivos():
            texto = ler(nome)
            for padrao, tipo in proibidos:
                achado = re.search(padrao, texto)
                self.assertIsNone(achado, "%s em %s: %s" % (tipo, nome, achado and achado.group()))


if __name__ == "__main__":
    unittest.main()
