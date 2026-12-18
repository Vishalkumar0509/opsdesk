import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen, within } from '@testing-library/react'
import App from './App.jsx'

const body = {
  role: 'TEAM_LEAD', incident_count: 2, open_incidents: 1, unassigned_incidents: 1,
  status_distribution: { NEW: 1, RESOLVED: 1 }, priority_distribution: { HIGH: 2 },
  sla: { at_risk_milestones: 1, breached_milestones: 2 },
  responder_workload: [{ id: 9, username: 'fictional.responder', open_incidents: 1 }],
  recent_activity: [{ id: 1, incident_reference: 'OPS-FICTIONAL', action: 'STATUS_CHANGED', actor: 'fictional.lead', created_at: '2026-01-01T00:00:00Z' }],
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})
function fetchResponse(payload, status = 200) {
  return vi.fn().mockResolvedValue({ ok: status === 200, status, json: async () => payload })
}

describe('dashboard', () => {
  it('renders metrics, distributions, workload and recent activity', async () => {
    vi.stubGlobal('fetch', fetchResponse(body))
    render(<App />)
    const openMetricLabel = await screen.findByText('Open incidents')
    const openMetric = openMetricLabel.closest('.metric')
    expect(await within(openMetric).findByText('1')).toBeInTheDocument()
    const unassignedMetricLabel = await screen.findByText('Unassigned')
    expect(within(unassignedMetricLabel.closest('.metric')).getByText('1')).toBeInTheDocument()
    expect(screen.getByText('SLA at-risk milestones')).toBeInTheDocument()
    expect(screen.getByText('RESOLVED')).toBeInTheDocument()
    expect(screen.getByText('HIGH')).toBeInTheDocument()
    expect(screen.getByText('fictional.responder')).toBeInTheDocument()
    expect(screen.getByText(/OPS-FICTIONAL/)).toBeInTheDocument()
  })

  it('never displays responder workload for employees, even if returned', async () => {
    vi.stubGlobal('fetch', fetchResponse({ ...body, role: 'EMPLOYEE' }))
    render(<App />)
    await screen.findByText(/OPS-FICTIONAL/)
    expect(screen.queryByRole('heading', { name: 'Responder workload' })).not.toBeInTheDocument()
    expect(screen.queryByText('fictional.responder')).not.toBeInTheDocument()
  })

  it('shows loading and unauthorized/session expired states', async () => {
    let resolveFetch
    vi.stubGlobal('fetch', vi.fn(() => new Promise((resolve) => { resolveFetch = resolve })))
    render(<App />)
    expect(screen.getByRole('status')).toHaveTextContent(/loading/i)
    resolveFetch({ status: 401, ok: false })
    expect(await screen.findByRole('alert')).toHaveTextContent(/session has expired or authentication is required/i)
    expect(screen.getByText(/does not currently provide a sign-in page/i)).toBeInTheDocument()
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
  })

  it('shows request error and empty dataset states', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('offline')))
    render(<App />)
    expect(await screen.findByRole('alert')).toHaveTextContent(/could not load/i)

    cleanup()
    vi.stubGlobal('fetch', fetchResponse({ ...body, incident_count: 0, open_incidents: 0, recent_activity: [], responder_workload: [] }))
    render(<App />)
    expect(await screen.findByText(/no incidents to display/i)).toBeInTheDocument()
  })

  it('treats forbidden responses as unauthorized', async () => {
    vi.stubGlobal('fetch', fetchResponse({}, 403))
    render(<App />)
    expect(await screen.findByRole('alert')).toHaveTextContent(/session has expired or authentication is required/i)
  })
})
