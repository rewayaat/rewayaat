export const meta = {
  name: 'quranic-span-pass',
  description: "Span pass: one Sonnet agent per batch marks every phrase that quotes, cites, names or echoes a Qur'an verse",
  whenToUse: 'Run with args = the JSON list printed by validate_spans.py --pending (see docs/pipelines/quranic-insights.md, "v3 — span pass")',
  phases: [{ title: 'Mark', detail: 'one agent per batch; each must get the validator to print OK', model: 'sonnet' }],
}

// args: a JSON array of batch names (["batch_0001", ...]), or
// {batches: [...], inputs: "<dir>", outputs: "<dir>", concurrency: N} for an incremental run's
// folders or a gentler run (concurrency defaults to 3; the harness caps it at 6 anyway).
// The script cannot read the filesystem, so the pending list is computed outside it:
//   python3 scripts/quranic-insights/validate_spans.py --pending <inputs> <outputs>
// Rerunning with a fresh pending list picks up exactly the batches with no valid output.
const REPO = '~/git/rewayaat-tafsir-links'
const opts = Array.isArray(args) ? { batches: args } : (args || {})
const IN = opts.inputs || 'tmp/qlight-v2/spans/inputs'
const OUT = opts.outputs || 'tmp/qlight-v2/spans/outputs'
const batches = opts.batches || []
const WORKERS = Math.max(1, Math.min(6, opts.concurrency || 3))

if (!batches.length) {
  log('No batches given. Pass the list from validate_spans.py --pending as args.')
  return { batches: 0 }
}

const SCHEMA = {
  type: 'object',
  properties: {
    batch: { type: 'string' },
    narrations: { type: 'integer' },
    spans: { type: 'integer' },
    new_links: { type: 'integer' },
    validator_ok: { type: 'boolean' },
    notes: { type: 'string', description: 'judgement calls worth a human look, in one or two lines; empty if none' },
  },
  required: ['batch', 'narrations', 'spans', 'new_links', 'validator_ok'],
}

const prompt = (b) => `Work from the directory ${REPO} (cd there first; the lookup and validator commands assume it).

Read scripts/quranic-insights/SPAN_INSTRUCTIONS.md and follow it exactly.

Input: ${IN}/${b}.jsonl
Output: ${OUT}/${b}.jsonl (create the folder if needed)

Read every narration in full — use the Read tool in parts if the file is long; do not skim or skip any.
Write the output with a small Python script if that is easier than writing JSON by hand, but copy every
span's text exactly from the input (copying it programmatically from the input string is best). If you
write a script, name it tmp/qlight-v2/spans/work/${b}.py — never reuse or run any other file there, other
agents are working beside you. Run the validator and fix everything it reports until it prints OK:

  python3 scripts/quranic-insights/validate_spans.py ${IN}/${b}.jsonl ${OUT}/${b}.jsonl

Do not modify any other file. Report the batch name, how many narrations you did, spans and new links
written, and whether the validator printed OK.`

phase('Mark')
log(`${batches.length} batches: ${IN} -> ${OUT}, ${WORKERS} at a time`)
// A small worker pool: each worker takes the next batch when its last one finishes, so at most
// WORKERS agents run at once (memory on this machine is shared with other sessions).
const results = new Array(batches.length).fill(null)
let next = 0
let finished = 0
await parallel(Array.from({ length: Math.min(WORKERS, batches.length) }, () => async () => {
  while (next < batches.length) {
    const i = next++
    try {
      results[i] = await agent(prompt(batches[i]), { label: batches[i], phase: 'Mark', model: 'sonnet', schema: SCHEMA })
    } catch (e) {
      results[i] = null
    }
    finished++
    if (finished % 10 === 0) log(`${finished}/${batches.length} batches finished`)
  }
}))

const done = results.filter(Boolean)
const failed = batches.filter((b, i) => !results[i] || !results[i].validator_ok)
const total = (k) => done.reduce((n, r) => n + (r[k] || 0), 0)
log(`${done.length}/${batches.length} batches returned; ${failed.length} without a validator OK`)
return {
  batches: batches.length,
  returned: done.length,
  narrations: total('narrations'),
  spans: total('spans'),
  new_links: total('new_links'),
  failed,
  notes: done.filter((r) => r.notes).map((r) => `${r.batch}: ${r.notes}`),
}
