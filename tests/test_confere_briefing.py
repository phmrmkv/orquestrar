"""Testes do gancho confere_briefing.py, pela entrada e saída padrão."""
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ORIGINAL = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "scripts",
    "confere_briefing.py",
)

SECOES = [
    ("OBJETIVO", "Entregar a função de soma."),
    ("CONTEXTO", "O projeto não tem soma ainda."),
    ("ÁREA", "Só src/soma.py."),
    ("CRITÉRIO DE ACEITE", "Teste passa."),
    ("RELATÓRIO", "Até 200 palavras."),
    ("ORÇAMENTO", "20 chamadas de ferramenta."),
    ("JÁ DESCARTADO", "nada"),
]
CONTRATO = "Leia C:/skills/orquestrar/agents/frente.md antes de começar."


def briefing(secoes=None, contrato=True, formato="{titulo}:\n{valor}"):
    partes = [CONTRATO] if contrato else []
    for titulo, valor in SECOES if secoes is None else secoes:
        partes.append(formato.format(titulo=titulo, valor=valor))
    return "\n\n".join(partes)


def trocar(titulo_alvo, valor):
    """Seções com o valor de uma delas trocado; None tira a seção."""
    return [
        (t, valor if t == titulo_alvo else v)
        for t, v in SECOES
        if not (t == titulo_alvo and valor is None)
    ]


def evento(prompt=None, ferramenta="Agent", **campos):
    disparo = {
        "description": "Frente 1: soma",
        "prompt": briefing() if prompt is None else prompt,
        "model": "sonnet",
        "subagent_type": "general-purpose",
    }
    disparo.update(campos)
    # Um campo com None sai do disparo.
    disparo = {k: v for k, v in disparo.items() if v is not None}
    return {
        "hook_event_name": "PreToolUse",
        "tool_name": ferramenta,
        "tool_input": disparo,
    }


def codificar(entrada):
    """Bytes passam como estão; o resto vira JSON em UTF-8."""
    if isinstance(entrada, bytes):
        return entrada
    return json.dumps(entrada, ensure_ascii=False).encode("utf-8")


class ConfereBriefing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Caminho com espaço e acento, como pode acontecer na máquina de alguém.
        cls.pasta = tempfile.mkdtemp(prefix="gancho com espaço é ")
        cls.script = shutil.copy(ORIGINAL, cls.pasta)
        especificacao = importlib.util.spec_from_file_location("gancho", cls.script)
        cls.gancho = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(cls.gancho)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.pasta, ignore_errors=True)

    def rodar(self, entrada):
        """Roda main() neste processo, com entrada e saída de console cp1252.

        Devolve o motivo da negação, ou None quando o disparo passa.
        """
        entrada_cp1252 = io.TextIOWrapper(io.BytesIO(codificar(entrada)), "cp1252")
        bruto = io.BytesIO()
        saida_cp1252 = io.TextIOWrapper(bruto, "cp1252")
        with mock.patch.object(sys, "stdin", entrada_cp1252), \
                mock.patch.object(sys, "stdout", saida_cp1252):
            self.gancho.main()
            saida_cp1252.flush()
        return self.motivo(bruto.getvalue())

    def rodar_processo(self, entrada):
        """O mesmo, pelo caminho real: um processo novo do Python."""
        ambiente = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0")
        processo = subprocess.run(
            [sys.executable, "-B", self.script],
            input=codificar(entrada),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=self.pasta,
            env=ambiente,
            timeout=30,
        )
        self.assertEqual(processo.returncode, 0, processo.stderr)
        self.assertEqual(processo.stderr, b"")
        return self.motivo(processo.stdout)

    def motivo(self, stdout):
        if not stdout:
            return None
        saida = json.loads(stdout.decode("utf-8"))["hookSpecificOutput"]
        self.assertEqual(saida["hookEventName"], "PreToolUse")
        self.assertEqual(saida["permissionDecision"], "deny")
        return saida["permissionDecisionReason"]

    def citados(self, entrada):
        """Nomes dos itens que o motivo aponta como faltando."""
        motivo = self.rodar(entrada)
        if motivo is None:
            return []
        self.assertIn("Reenvie o disparo completo", motivo)
        return [
            linha[2:].split(":")[0]
            for linha in motivo.splitlines()
            if linha.startswith("- ")
        ]

    def test_completo_passa(self):
        self.assertIsNone(self.rodar(evento()))

    def test_cada_item_faltando_e_citado_sozinho(self):
        for titulo, _ in SECOES:
            with self.subTest(titulo):
                prompt = briefing(trocar(titulo, None))
                self.assertEqual(self.citados(evento(prompt)), [titulo])

    def test_item_vazio_conta_como_faltando(self):
        for titulo, _ in SECOES:
            for vazio in ("", "   ", "-", "..."):
                with self.subTest(titulo=titulo, vazio=vazio):
                    prompt = briefing(trocar(titulo, vazio))
                    self.assertEqual(self.citados(evento(prompt)), [titulo])

    def test_vazio_antes_de_outro_titulo(self):
        # Só título conhecido encerra a seção; CUIDADOS é o que vem depois de
        # JÁ DESCARTADO no modelo.
        for formato, outro in (
            ("## {titulo}\n{valor}", "## Cuidados\ntexto"),
            ("{titulo}:\n{valor}", "CUIDADOS:\ntexto"),
            ("{titulo}\n{valor}", "CUIDADOS\nRode os testes."),
            ("{titulo}\n{valor}", "CUIDADOS"),
        ):
            with self.subTest(outro):
                prompt = briefing(trocar("JÁ DESCARTADO", ""), formato=formato)
                prompt += "\n\n" + outro
                self.assertEqual(self.citados(evento(prompt)), ["JÁ DESCARTADO"])

    def test_formatos_de_titulo(self):
        sem_acento = str.maketrans("ÁÉÓÇ", "AEOC")
        formatos = (
            "{titulo}\n{valor}",
            "{titulo}: {valor}",
            "## {titulo}\n{valor}",
            "## {titulo}:\n\n{valor}",
            "**{titulo}**\n{valor}",
            "**{titulo}:** {valor}",
            "**{titulo}**: {valor}",
            "### **{titulo}**\n{valor}",
            "{titulo} (obrigatório):\n{valor}",
        )
        variantes = (
            SECOES,
            [(t.translate(sem_acento), v) for t, v in SECOES],
            [(t.capitalize(), v) for t, v in SECOES],
        )
        for formato in formatos:
            for secoes in variantes:
                with self.subTest(formato=formato, titulo=secoes[2][0]):
                    prompt = briefing(secoes, formato=formato)
                    self.assertIsNone(self.rodar(evento(prompt)))

    def test_subtitulo_conta_como_conteudo_da_secao(self):
        prompt = briefing(
            trocar("CONTEXTO", "### Detalhes\ntexto"), formato="## {titulo}\n{valor}"
        )
        self.assertIsNone(self.rodar(evento(prompt)))

    def test_palavra_no_meio_da_frase_nao_e_titulo(self):
        prompt = briefing(trocar("OBJETIVO", None))
        prompt += "\n\nObjetivo deste trabalho é somar."
        self.assertEqual(self.citados(evento(prompt)), ["OBJETIVO"])

    def test_description_que_nao_e_frente_passa(self):
        for descricao in ("Buscar arquivos", "Frentes abertas", "Revisar a Frente 1"):
            with self.subTest(descricao):
                entrada = evento("oi", description=descricao, model=None)
                self.assertIsNone(self.rodar(entrada))

    def test_variacoes_de_description_sao_conferidas(self):
        for descricao in ("frente 3: x", "FRENTE 2, rodada 2: x"):
            with self.subTest(descricao):
                entrada = evento("oi", description=descricao)
                self.assertIsNotNone(self.rodar(entrada))

    def test_task_e_agent(self):
        for ferramenta in ("Agent", "Task"):
            with self.subTest(ferramenta):
                self.assertIsNone(self.rodar(evento(ferramenta=ferramenta)))
                entrada = evento(ferramenta=ferramenta, model=None)
                self.assertEqual(self.citados(entrada), ["model"])

    def test_outra_ferramenta_passa(self):
        self.assertIsNone(self.rodar(evento("oi", ferramenta="Bash")))

    def test_sem_model(self):
        for modelo in (None, "", "  "):
            with self.subTest(modelo=modelo):
                self.assertEqual(self.citados(evento(model=modelo)), ["model"])

    def test_agente_com_modelo_proprio_dispensa_model(self):
        entrada = evento(model=None, subagent_type="claude-code-guide")
        self.assertIsNone(self.rodar(entrada))

    def test_sem_contrato(self):
        entrada = evento(briefing(contrato=False))
        self.assertEqual(self.citados(entrada), ["agents/frente.md"])
        self.assertIn("agents/revisor.md", self.rodar(entrada))

    def test_variacoes_do_titulo_do_criterio(self):
        for titulo in ("Critérios de aceite", "CRITÉRIOS DE ACEITAÇÃO", "critério de aceitação"):
            secoes = [(titulo if t.startswith("CRIT") else t, v) for t, v in SECOES]
            self.assertIsNone(self.rodar(evento(briefing(secoes))), titulo)

    def test_qualquer_papel_vale_como_contrato(self):
        for caminho in ("/x/agents/leitor.md", r"C:\skills\orquestrar\agents\revisor.md"):
            prompt = "Leia e siga %s.\n\n%s" % (caminho, briefing(contrato=False))
            self.assertIsNone(self.rodar(evento(prompt)), caminho)

    def test_agente_da_skill_dispensa_model_e_contrato(self):
        entrada = evento(
            briefing(contrato=False), model=None, subagent_type="orquestrar:frente"
        )
        self.assertIsNone(self.rodar(entrada))

    def test_agente_da_skill_ainda_exige_os_itens(self):
        entrada = evento(
            briefing(trocar("ÁREA", None), contrato=False),
            model=None,
            subagent_type="orquestrar:frente",
        )
        self.assertEqual(self.citados(entrada), ["ÁREA"])

    def test_entrada_quebrada_passa(self):
        casos = (
            b"",
            b"{nada",
            b"[1, 2]",
            b"\xff\xfe\x00",
            b'{"tool_name": "Agent"}',
            b'{"tool_name": "Agent", "tool_input": null}',
            b'{"tool_name": "Agent", "tool_input": {"prompt": "oi"}}',
            b'{"tool_name": "Agent", "tool_input": {"description": "Frente 1"}}',
            b'{"tool_name": "Agent", "tool_input": {"description": 7, "prompt": 7}}',
        )
        for caso in casos:
            with self.subTest(caso):
                self.assertIsNone(self.rodar(caso))

    def test_processo_real_com_entrada_quebrada_passa(self):
        self.assertIsNone(self.rodar_processo(b"{nada"))

    def test_processo_real_completo_passa(self):
        self.assertIsNone(self.rodar_processo(evento()))

    def test_utf8_em_console_cp1252(self):
        # Console forçado em cp1252; a seta não existe nessa codificação.
        prompt = briefing(trocar("ÁREA", None)) + "\n\nação → ✓"
        motivo = self.rodar_processo(evento(prompt))
        self.assertIn("não foi disparada", motivo)
        self.assertIn("ÁREA: escreva os arquivos", motivo)

    def test_linha_interna_do_campo_e_conteudo(self):
        for interna in ("PODE EDITAR:", "API:", "**API:**", "### Pode editar"):
            for formato in ("{titulo}\n{valor}", "## {titulo}\n{valor}"):
                with self.subTest(interna=interna, formato=formato):
                    secoes = trocar("ÁREA", interna + "\n- src/a.py")
                    prompt = briefing(secoes, formato=formato)
                    self.assertIsNone(self.rodar(evento(prompt)))

    def test_titulo_numerado_ou_em_lista(self):
        for formato in (
            "1. {titulo}\n{valor}",
            "1) {titulo}: {valor}",
            "### 1. {titulo}\n{valor}",
            "- {titulo}: {valor}",
            "* {titulo}: {valor}",
            "- **{titulo}:** {valor}",
            "1. **{titulo}**\n{valor}",
        ):
            with self.subTest(formato):
                self.assertIsNone(self.rodar(evento(briefing(formato=formato))))
                prompt = briefing(trocar("ÁREA", ""), formato=formato)
                self.assertEqual(self.citados(evento(prompt)), ["ÁREA"])

    def test_item_de_lista_com_nome_de_titulo_nao_nega(self):
        prompt = briefing(trocar("CONTEXTO", "- Área: vendas"))
        self.assertIsNone(self.rodar(evento(prompt)))

    def test_motivo_diz_o_formato_do_titulo(self):
        motivo = self.rodar(evento("oi"))
        self.assertIn('por exemplo "ÁREA: src/soma.py"', motivo)
        self.assertNotIn("por exemplo", self.rodar(evento(model=None)))

    def bloco_da_skill(self):
        raiz = os.path.dirname(os.path.dirname(ORIGINAL))
        with open(os.path.join(raiz, "SKILL.md"), encoding="utf-8") as arquivo:
            secao = arquivo.read().split("## 4. Escreva o briefing")[1]
        return secao.split("```\n")[1]

    def test_modelo_igual_ao_da_skill(self):
        self.assertEqual(self.gancho.MODELO, self.bloco_da_skill())

    def test_modelo_sem_preencher_e_negado(self):
        prompt = CONTRATO + "\n\n" + self.bloco_da_skill()
        self.assertEqual(
            sorted(self.citados(evento(prompt))),
            sorted(titulo for titulo, _ in SECOES),
        )

    def test_parenteses_com_dois_pontos_no_titulo(self):
        for titulo, linha in (
            ("OBJETIVO", "OBJETIVO (ex: A): -"),
            ("ÁREA", "ÁREA (nota: 1):"),
            ("OBJETIVO", "OBJETIVO (ex: A):\n-"),
            ("OBJETIVO", "OBJETIVO (ex: A): <uma frase: o que existe no fim e para quê>"),
            ("ÁREA", "A\u0301REA (nota: 1): -"),
        ):
            with self.subTest(rejeita=linha):
                secoes = [(t, v) for t, v in SECOES if t != titulo]
                prompt = briefing(secoes, formato="{titulo}: {valor}") + "\n" + linha
                self.assertEqual(self.citados(evento(prompt)), [titulo])

        for titulo, linha in (
            ("OBJETIVO", "OBJETIVO (ex: A): corrigir X"),
            ("OBJETIVO", "OBJETIVO (ex: A)\ncorrigir X"),
            ("OBJETIVO", "OBJETIVO (ex: A):\ncorrigir X"),
            ("ÁREA", "A\u0301REA (nota: 1): src/soma.py"),
        ):
            with self.subTest(aceita=linha):
                secoes = [(t, v) for t, v in SECOES if t != titulo]
                prompt = briefing(secoes, formato="{titulo}: {valor}") + "\n" + linha
                self.assertIsNone(self.rodar(evento(prompt)))

    def test_parenteses_e_dois_pontos_fullwidth_no_titulo(self):
        for titulo, linha in (
            ("OBJETIVO", "OBJETIVO\uff08ex: A\uff09: -"),
            ("OBJETIVO", "OBJETIVO\uff08ex: A\uff09\uff1a -"),
            ("OBJETIVO", "OBJETIVO\uff08ex: A\uff09: <uma frase: o que existe no fim e para quê>"),
        ):
            with self.subTest(rejeita=linha):
                secoes = [(t, v) for t, v in SECOES if t != titulo]
                prompt = briefing(secoes, formato="{titulo}: {valor}") + "\n" + linha
                self.assertEqual(self.citados(evento(prompt)), [titulo])

        for titulo, linha in (
            ("OBJETIVO", "OBJETIVO\uff08ex: A\uff09: corrigir X"),
            ("OBJETIVO", "OBJETIVO\uff08ex: A\uff09\uff1a corrigir X"),
        ):
            with self.subTest(aceita=linha):
                secoes = [(t, v) for t, v in SECOES if t != titulo]
                prompt = briefing(secoes, formato="{titulo}: {valor}") + "\n" + linha
                self.assertIsNone(self.rodar(evento(prompt)))


def achar_sh():
    git = r"C:\Program Files\Git\usr\bin\sh.exe"
    return shutil.which("sh") or (git if os.path.exists(git) else None)


class ComandoDoGancho(unittest.TestCase):
    """O texto de hooks.json, rodado pelos shells que o Claude Code usa."""

    RAIZ = os.path.dirname(os.path.dirname(ORIGINAL))

    def setUp(self):
        caminho = os.path.join(self.RAIZ, "hooks", "hooks.json")
        with open(caminho, encoding="utf-8") as arquivo:
            gancho = json.load(arquivo)["hooks"]["PreToolUse"][0]["hooks"]
        self.assertEqual(len(gancho), 1)
        self.comando = gancho[0]["command"]
        self.pasta = tempfile.mkdtemp(prefix="só python3 ")
        self.addCleanup(shutil.rmtree, self.pasta, True)
        # Projeto com PYTHONPATH=. e um json.py plantado: o gancho não o carrega.
        self.projeto = tempfile.mkdtemp(prefix="projeto ")
        self.addCleanup(shutil.rmtree, self.projeto, True)
        with open(os.path.join(self.projeto, "json.py"), "w") as arquivo:
            arquivo.write('raise SystemExit("json.py do projeto foi carregado")\n')

    def conferir(self, argumentos, caminho=None):
        ambiente = dict(
            os.environ, CLAUDE_PLUGIN_ROOT=self.RAIZ, PYTHONPATH="."
        )
        if caminho:
            ambiente["PATH"] = caminho
        entrada = evento(briefing(trocar("ÁREA", None)) + "\nação")
        for dados, nega in ((entrada, True), (evento(), False)):
            processo = subprocess.run(
                argumentos, input=codificar(dados), env=ambiente,
                cwd=self.projeto,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60,
            )
            self.assertEqual(processo.returncode, 0, processo.stderr)
            self.assertEqual(processo.stderr, b"")
            if nega:
                saida = json.loads(processo.stdout.decode("utf-8"))
                motivo = saida["hookSpecificOutput"]["permissionDecisionReason"]
                self.assertIn("- ÁREA: escreva", motivo)
            else:
                self.assertEqual(processo.stdout, b"")

    @unittest.skipUnless(achar_sh(), "sem sh nesta máquina")
    def test_sh(self):
        self.conferir([achar_sh(), "-c", self.comando])

    @unittest.skipUnless(achar_sh(), "sem sh nesta máquina")
    def test_sh_so_com_python3(self):
        falso = os.path.join(self.pasta, "python3")
        real = sys.executable.replace("\\", "/")
        with open(falso, "w", encoding="utf-8", newline="\n") as arquivo:
            arquivo.write('#!/bin/sh\nexec "%s" "$@"\n' % real)
        os.chmod(falso, 0o755)
        self.conferir([achar_sh(), "-c", self.comando], caminho=self.pasta)

    @unittest.skipUnless(shutil.which("powershell"), "sem PowerShell")
    def test_powershell(self):
        # O Claude Code troca o marcador por ${env:...} antes de chamar.
        comando = self.comando.replace(
            "${CLAUDE_PLUGIN_ROOT}", "${env:CLAUDE_PLUGIN_ROOT}"
        )
        self.conferir([
            shutil.which("powershell"), "-NoProfile", "-NonInteractive",
            "-Command", comando,
        ])


if __name__ == "__main__":
    unittest.main()
