// Roda um roteiro de workflows/ com agentes de mentira, para testar a lógica sem gastar.
// Uso: node roda_roteiro.mjs <roteiro.js> < {"args": {...}, "respostas": {"<rótulo>": <retorno>}}
// Como na ferramenta Workflow: agent() que falha ("ERRO") lança erro, que só vira null dentro de
// parallel() e pipeline(); agente sem resposta devolve null. "demoras": {"<rótulo>": ms} atrasa um agente.
import { readFileSync } from 'node:fs'

const { args, respostas, demoras = {} } = JSON.parse(readFileSync(0, 'utf8'))
const fonte = readFileSync(process.argv[2], 'utf8').replace(/^export const meta/m, 'const meta')
const chamadas = []
const avisos = []
const eventos = []

const agent = async (pedido, opcoes = {}) => {
  chamadas.push({ pedido, ...opcoes })
  eventos.push(`início ${opcoes.label}`)
  await new Promise(pronto => setTimeout(pronto, demoras[opcoes.label] || 0))
  eventos.push(`fim ${opcoes.label}`)
  const r = respostas[opcoes.label]
  if (r === 'ERRO') throw new Error('agente caiu')
  return r === undefined ? null : r
}
const parallel = tarefas => Promise.all(tarefas.map(t => t().catch(() => null)))
const pipeline = (itens, ...etapas) => Promise.all(itens.map(async (item, i) => {
  let valor = item
  for (const etapa of etapas) {
    try { valor = await etapa(valor, item, i) } catch { return null }
  }
  return valor
}))

const Assincrona = Object.getPrototypeOf(async () => {}).constructor
const saida = { chamadas, avisos, eventos }
try {
  const roteiro = new Assincrona('args', 'agent', 'parallel', 'pipeline', 'phase', 'log', fonte)
  saida.retorno = await roteiro(args, agent, parallel, pipeline, () => {}, t => avisos.push(t))
} catch (erro) {
  saida.erro = erro.message
}
console.log(JSON.stringify(saida))
