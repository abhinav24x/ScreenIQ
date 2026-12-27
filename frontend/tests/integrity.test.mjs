import test from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'vite'
import React from 'react'
import { renderToStaticMarkup } from 'react-dom/server'

test('integrity report renders activity and unavailable states', async () => {
  const server = await createServer({ server: { middlewareMode: true }, appType: 'custom' })
  try {
    const { IntegrityPanel } = await server.ssrLoadModule('/src/components/IntegrityPanel.tsx')
    const responses = [{ question_id: 'q1', question: 'Describe a project', answer: 'Example' }]
    const html = renderToStaticMarkup(React.createElement(IntegrityPanel, { responses, integrity: {
      label: 'Review recommended', total_paste_events: 2, session_flags: [],
      questions: [{ question_id: 'q1', paste_count: 2, paste_detected: true, response_seconds: 3,
        interaction_seconds: 2, flags: [{ code: 'fast', reason: 'Response duration was below the configured threshold.' }] }],
    } }))
    assert.match(html, /Response Integrity/)
    assert.match(html, /Describe a project/)
    assert.match(html, /3s response duration/)
    assert.match(html, /Review recommended/)
    const unavailable = renderToStaticMarkup(React.createElement(IntegrityPanel, { responses }))
    assert.match(unavailable, /unavailable/)
  } finally {
    await server.close()
  }
})
