import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import App from './App.jsx'

const user = { id: 4, username: 'mira.employee', first_name: 'Mira', role: 'EMPLOYEE' }
const dashboard = {
  role: 'EMPLOYEE', incident_count: 1, open_incidents: 1, unassigned_incidents: 1,
  status_distribution: { NEW: 1 }, priority_distribution: { MEDIUM: 1 },
  sla: { at_risk_milestones: 0, breached_milestones: 0 }, responder_workload: [], recent_activity: [],
}
const response = (payload, status = 200) => ({ ok: status >= 200 && status < 300, status, json: async () => payload })

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

describe('session authentication and dashboard', () => {
  it('shows login after CSRF bootstrap and unauthenticated /me response', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(response({ csrfToken: 'csrf-initial' }))
      .mockResolvedValueOnce(response({ detail: 'Authentication credentials were not provided.' }, 401))
    vi.stubGlobal('fetch', fetchMock)
    render(<App />)
    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeInTheDocument()
    expect(fetchMock).toHaveBeenNthCalledWith(1, '/api/auth/csrf/', { credentials: 'same-origin' })
    expect(fetchMock).toHaveBeenNthCalledWith(2, '/api/auth/me/', { credentials: 'same-origin' })
  })

  it('shows dashboard only after authenticated /me and dashboard responses', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(response({ csrfToken: 'csrf-initial' }))
      .mockResolvedValueOnce(response(user))
      .mockResolvedValueOnce(response(dashboard))
    vi.stubGlobal('fetch', fetchMock)
    render(<App />)
    expect(await screen.findByText('Signed in as Mira · EMPLOYEE')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Incident dashboard' })).toBeInTheDocument()
    expect(fetchMock).toHaveBeenNthCalledWith(3, '/api/dashboard/', { credentials: 'same-origin' })
  })

  it('submits username/password with CSRF and same-origin credentials, then shows dashboard', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(response({ csrfToken: 'csrf-before-login' }))
      .mockResolvedValueOnce(response({}, 401))
      .mockResolvedValueOnce(response({ user, csrfToken: 'csrf-after-login' }))
      .mockResolvedValueOnce(response(dashboard))
    vi.stubGlobal('fetch', fetchMock)
    render(<App />)
    await screen.findByRole('heading', { name: 'Sign in' })
    fireEvent.change(screen.getByLabelText('Username'), { target: { value: user.username } })
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'fictional-password' } })
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByRole('heading', { name: 'Incident dashboard' })).toBeInTheDocument()
    expect(fetchMock).toHaveBeenNthCalledWith(3, '/api/auth/login/', expect.objectContaining({
      method: 'POST', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': 'csrf-before-login' },
      body: JSON.stringify({ username: user.username, password: 'fictional-password' }),
    }))
  })

  it('shows invalid credentials and keeps the login form available', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(response({ csrfToken: 'csrf-token' }))
      .mockResolvedValueOnce(response({}, 401))
      .mockResolvedValueOnce(response({ detail: 'Invalid username or password.' }, 401))
    vi.stubGlobal('fetch', fetchMock)
    render(<App />)
    await screen.findByRole('heading', { name: 'Sign in' })
    fireEvent.change(screen.getByLabelText('Username'), { target: { value: 'unknown' } })
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'wrong' } })
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid username or password.')
    expect(screen.getByLabelText('Username')).toBeInTheDocument()
  })

  it('logs out using CSRF, clears the dashboard and returns to login', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(response({ csrfToken: 'csrf-initial' }))
      .mockResolvedValueOnce(response(user))
      .mockResolvedValueOnce(response(dashboard))
      .mockResolvedValueOnce(response({}))
    vi.stubGlobal('fetch', fetchMock)
    render(<App />)
    await screen.findByRole('button', { name: 'Sign out' })
    fireEvent.click(screen.getByRole('button', { name: 'Sign out' }))
    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeInTheDocument()
    expect(fetchMock).toHaveBeenNthCalledWith(4, '/api/auth/logout/', expect.objectContaining({
      method: 'POST', credentials: 'same-origin', headers: { 'X-CSRFToken': 'csrf-initial' },
    }))
    expect(screen.queryByRole('heading', { name: 'Incident dashboard' })).not.toBeInTheDocument()
  })

  it('reports logout failure without pretending the session ended', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(response({ csrfToken: 'csrf-initial' }))
      .mockResolvedValueOnce(response(user))
      .mockResolvedValueOnce(response(dashboard))
      .mockResolvedValueOnce(response({ detail: 'CSRF Failed' }, 403))
    vi.stubGlobal('fetch', fetchMock)
    render(<App />)
    fireEvent.click(await screen.findByRole('button', { name: 'Sign out' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/sign out failed/i)
    expect(screen.getByRole('heading', { name: 'Incident dashboard' })).toBeInTheDocument()
  })

  it('keeps dashboard metric assertions scoped and hides workload for Employees', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(response({ csrfToken: 'csrf' }))
      .mockResolvedValueOnce(response(user))
      .mockResolvedValueOnce(response({ ...dashboard, responder_workload: [{ id: 8, username: 'private.responder' }] }))
    vi.stubGlobal('fetch', fetchMock)
    render(<App />)
    const openLabel = await screen.findByText('Open incidents')
    expect(within(openLabel.closest('.metric')).getByText('1')).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Responder workload' })).not.toBeInTheDocument()
    expect(screen.queryByText('private.responder')).not.toBeInTheDocument()
  })
})

describe('incident listing and creation', () => {
  async function enterIncidents(fetchMock) {
    vi.stubGlobal('fetch', fetchMock)
    render(<App />)
    await screen.findByRole('button', { name: 'Sign out' })
    fireEvent.click(screen.getByRole('button', { name: 'Incidents' }))
  }

  const incident = {
    id: 22, reference: 'OPS-12AB34CD56EF', title: 'VPN access unavailable',
    category: 'Network', affected_service: 'Remote access', priority: 'MEDIUM', status: 'NEW',
    reporter: 'mira.employee', assigned_responder: null, created_at: '2026-04-12T10:30:00Z',
  }

  function signedInFetch(...incidentResponses) {
    return vi.fn()
      .mockResolvedValueOnce(response({ csrfToken: 'csrf-token' }))
      .mockResolvedValueOnce(response(user))
      .mockResolvedValueOnce(response(dashboard))
      .mockImplementationOnce(() => Promise.resolve(incidentResponses.shift()))
  }

  it('loads and displays incident fields from the API', async () => {
    const fetchMock = signedInFetch(response([incident]))
    await enterIncidents(fetchMock)
    expect(await screen.findByRole('heading', { name: incident.title })).toBeInTheDocument()
    expect(screen.getByText(incident.reference)).toBeInTheDocument()
    expect(screen.getByText('Network')).toBeInTheDocument()
    expect(screen.getByText('MEDIUM')).toBeInTheDocument()
    expect(screen.getByText('NEW')).toBeInTheDocument()
    expect(screen.getByText('mira.employee')).toBeInTheDocument()
    expect(screen.getByText('Unassigned')).toBeInTheDocument()
    expect(fetchMock).toHaveBeenNthCalledWith(4, '/api/incidents/', { credentials: 'same-origin' })
  })

  it('shows an empty state when the API returns no incidents', async () => {
    await enterIncidents(signedInFetch(response([])))
    expect(await screen.findByText('No incidents have been reported yet.')).toBeInTheDocument()
  })

  it('creates an incident with CSRF and same-origin credentials, confirms it and refreshes the list', async () => {
    const created = { ...incident, id: 23, reference: 'OPS-ABCDEF123456' }
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(response({ csrfToken: 'csrf-token' }))
      .mockResolvedValueOnce(response(user))
      .mockResolvedValueOnce(response(dashboard))
      .mockResolvedValueOnce(response([]))
      .mockResolvedValueOnce(response(created, 201))
      .mockResolvedValueOnce(response([created]))
    await enterIncidents(fetchMock)
    await screen.findByText('No incidents have been reported yet.')
    fireEvent.change(screen.getByLabelText('Title'), { target: { value: 'VPN access unavailable' } })
    fireEvent.change(screen.getByLabelText('Description'), { target: { value: 'Remote access returns a connection error.' } })
    fireEvent.change(screen.getByLabelText('Category'), { target: { value: 'Network' } })
    fireEvent.change(screen.getByLabelText('Affected service (optional)'), { target: { value: 'Remote access' } })
    fireEvent.click(screen.getByRole('button', { name: 'Create incident' }))
    expect(await screen.findByText('Incident OPS-ABCDEF123456 created successfully.')).toBeInTheDocument()
    expect(await screen.findByRole('heading', { name: 'VPN access unavailable' })).toBeInTheDocument()
    expect(fetchMock).toHaveBeenNthCalledWith(5, '/api/incidents/', {
      method: 'POST', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': 'csrf-token' },
      body: JSON.stringify({
        title: 'VPN access unavailable', description: 'Remote access returns a connection error.',
        category: 'Network', affected_service: 'Remote access',
      }),
    })
    expect(fetchMock).toHaveBeenNthCalledWith(6, '/api/incidents/', { credentials: 'same-origin' })
  })

  it('validates required fields before making a request', async () => {
    const fetchMock = signedInFetch(response([]))
    await enterIncidents(fetchMock)
    await screen.findByText('No incidents have been reported yet.')
    fireEvent.click(screen.getByRole('button', { name: 'Create incident' }))
    expect(await screen.findByText('This field is required.', { selector: '#incident-title-error' })).toBeInTheDocument()
    expect(screen.getByText('This field is required.', { selector: '#incident-description-error' })).toBeInTheDocument()
    expect(screen.getByText('This field is required.', { selector: '#incident-category-error' })).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledTimes(4)
  })

  it('shows backend field validation errors and retains entered values', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(response({ csrfToken: 'csrf-token' }))
      .mockResolvedValueOnce(response(user))
      .mockResolvedValueOnce(response(dashboard))
      .mockResolvedValueOnce(response([]))
      .mockResolvedValueOnce(response({ category: ['Select a valid category.'] }, 400))
    await enterIncidents(fetchMock)
    await screen.findByText('No incidents have been reported yet.')
    fireEvent.change(screen.getByLabelText('Title'), { target: { value: 'Printer is unavailable' } })
    fireEvent.change(screen.getByLabelText('Description'), { target: { value: 'The shared printer cannot be reached.' } })
    fireEvent.change(screen.getByLabelText('Category'), { target: { value: 'Printers' } })
    fireEvent.click(screen.getByRole('button', { name: 'Create incident' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Select a valid category.')
    expect(screen.getByLabelText('Title')).toHaveValue('Printer is unavailable')
    expect(screen.getByLabelText('Description')).toHaveValue('The shared printer cannot be reached.')
    expect(screen.getByLabelText('Category')).toHaveValue('Printers')
  })

  it('keeps form values when the create request has a network failure', async () => {
    const fetchMock = signedInFetch(response([]))
    fetchMock.mockRejectedValueOnce(new Error('offline'))
    await enterIncidents(fetchMock)
    await screen.findByText('No incidents have been reported yet.')
    fireEvent.change(screen.getByLabelText('Title'), { target: { value: 'Printer is unavailable' } })
    fireEvent.change(screen.getByLabelText('Description'), { target: { value: 'The shared printer cannot be reached.' } })
    fireEvent.change(screen.getByLabelText('Category'), { target: { value: 'Printers' } })
    fireEvent.click(screen.getByRole('button', { name: 'Create incident' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/form values have been kept/i)
    expect(screen.getByLabelText('Title')).toHaveValue('Printer is unavailable')
    expect(screen.getByLabelText('Description')).toHaveValue('The shared printer cannot be reached.')
    expect(screen.getByLabelText('Category')).toHaveValue('Printers')
  })

  it('shows a list request failure and retries successfully', async () => {
    const fetchMock = signedInFetch(response({}, 503))
    fetchMock.mockResolvedValueOnce(response([incident]))
    await enterIncidents(fetchMock)
    expect(await screen.findByRole('alert')).toHaveTextContent(/could not load incidents/i)
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }))
    expect(await screen.findByRole('heading', { name: incident.title })).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledTimes(5)
  })

  it('searches only the incidents already loaded in the browser', async () => {
    const second = { ...incident, id: 24, reference: 'OPS-FFEEDDCCBBAA', title: 'Laptop cannot connect' }
    await enterIncidents(signedInFetch(response([incident, second])))
    expect(await screen.findByRole('heading', { name: incident.title })).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Search loaded incidents'), { target: { value: 'laptop' } })
    expect(screen.getByRole('heading', { name: second.title })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: incident.title })).not.toBeInTheDocument()
    expect(screen.getByText(/does not search the server/i)).toBeInTheDocument()
  })
})

describe('incident details, history, SLA and workflow', () => {
  const staffUser = { id: 8, username: 'riley.responder', first_name: 'Riley', role: 'RESPONDER' }
  const staffDashboard = {
    ...dashboard, role: 'RESPONDER',
    responder_workload: [{ id: 8, username: 'riley.responder', open_incidents: 0 }, { id: 9, username: 'sky.responder', open_incidents: 1 }],
  }
  const incidentRow = {
    id: 42, reference: 'OPS-1234ABCD5678', title: 'VPN access unavailable',
    category: 'Network', affected_service: 'Remote access', priority: 'MEDIUM', status: 'NEW',
    reporter: 'mira.employee', assigned_responder: null, created_at: '2026-05-05T10:00:00Z',
  }
  const detail = {
    ...incidentRow, description: 'Remote access returns a connection error.',
    updated_at: '2026-05-05T10:15:00Z',
  }
  const activityEvent = {
    id: 18, incident: detail.id, actor: 'riley.responder', action: 'STATUS_CHANGED',
    old_value: 'NEW', new_value: 'TRIAGED', created_at: '2026-05-05T10:20:00Z',
  }
  const slaRecord = {
    incident: detail.id, reference: detail.reference, priority: 'MEDIUM',
    response: { target_seconds: 14400, deadline: '2026-05-05T14:00:00Z', state: 'MET', completed_at: '2026-05-05T10:20:00Z', breached_at: null },
    resolution: { target_seconds: 86400, deadline: '2026-05-06T10:00:00Z', state: 'AT_RISK', completed_at: null, breached_at: null },
    history: [{ id: 7, kind: 'INITIAL', actor: 'mira.employee', old_priority: null, new_priority: 'MEDIUM', old_targets: null, new_targets: {
      response: { target_seconds: 14400, deadline: '2026-05-05T14:00:00Z' },
      resolution: { target_seconds: 86400, deadline: '2026-05-06T10:00:00Z' },
    }, created_at: '2026-05-05T10:00:00Z' }],
  }
  const comment = {
    id: 31, author: 'mira.employee', body: 'I can reproduce the problem on another workstation.',
    created_at: '2026-05-05T10:30:00Z',
  }

  function incidentApiMock(role = 'EMPLOYEE', requestResponses = [], initialComments = response([])) {
    const currentUser = role === 'EMPLOYEE' ? user : { ...staffUser, role }
    const dashboardResponse = role === 'EMPLOYEE' ? dashboard : { ...staffDashboard, role }
    const queue = [
      response({ csrfToken: 'csrf-detail' }), response(currentUser), response(dashboardResponse),
      response([incidentRow]), ...requestResponses.slice(0, 3), initialComments, ...requestResponses.slice(3),
    ]
    return vi.fn(() => {
      const next = queue.shift()
      return typeof next === 'function' ? next() : Promise.resolve(next)
    })
  }

  async function openDetail(fetchMock) {
    vi.stubGlobal('fetch', fetchMock)
    render(<App />)
    await screen.findByRole('button', { name: 'Sign out' })
    fireEvent.click(screen.getByRole('button', { name: 'Incidents' }))
    fireEvent.click(await screen.findByRole('button', { name: `Open ${incidentRow.reference}` }))
  }

  it('opens an incident and displays details, activity, and API-provided SLA data', async () => {
    const fetchMock = incidentApiMock('EMPLOYEE', [response(detail), response([activityEvent]), response(slaRecord)])
    await openDetail(fetchMock)
    expect(await screen.findByText(detail.description)).toBeInTheDocument()
    expect(screen.getByText(detail.reference)).toBeInTheDocument()
    expect(screen.getByText('Remote access')).toBeInTheDocument()
    expect(screen.getByText('mira.employee')).toBeInTheDocument()
    expect(screen.getByText('By riley.responder')).toBeInTheDocument()
    expect(screen.getByText('Status Changed')).toBeInTheDocument()
    expect(screen.getByText('Response milestone')).toBeInTheDocument()
    expect(screen.getByText('4 hours')).toBeInTheDocument()
    expect(screen.getByText('At Risk')).toBeInTheDocument()
    expect(screen.getByText('Initial')).toBeInTheDocument()
    expect(fetchMock).toHaveBeenNthCalledWith(5, `/api/incidents/${detail.id}/`, { credentials: 'same-origin' })
    expect(fetchMock).toHaveBeenNthCalledWith(6, `/api/incidents/${detail.id}/activity/`, { credentials: 'same-origin' })
    expect(fetchMock).toHaveBeenNthCalledWith(7, `/api/incidents/${detail.id}/sla/`, { credentials: 'same-origin' })
    expect(screen.queryByRole('heading', { name: 'Manage incident' })).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Back to incidents' }))
    expect(await screen.findByRole('heading', { name: 'Incident list' })).toBeInTheDocument()
  })

  it('shows detail loading failure and retries the detail request', async () => {
    const fetchMock = incidentApiMock('EMPLOYEE', [response({ detail: 'Unavailable' }, 503), response([]), response(slaRecord)])
    await openDetail(fetchMock)
    expect(await screen.findByRole('alert')).toHaveTextContent('Unavailable')
    fetchMock.mockResolvedValueOnce(response(detail)).mockResolvedValueOnce(response([])).mockResolvedValueOnce(response(slaRecord))
    fireEvent.click(screen.getByRole('button', { name: 'Retry incident details' }))
    expect(await screen.findByText(detail.description)).toBeInTheDocument()
  })

  it('handles empty activity and missing SLA data without fabricating a state', async () => {
    const fetchMock = incidentApiMock('EMPLOYEE', [response(detail), response([]), response({ priority: 'MEDIUM' })])
    await openDetail(fetchMock)
    expect(await screen.findByText('No activity has been recorded yet.')).toBeInTheDocument()
    expect(screen.getByText('SLA information is unavailable for this incident.')).toBeInTheDocument()
    expect(screen.queryByText('Pending')).not.toBeInTheDocument()
  })

  it('shows activity and SLA request failures with retry actions', async () => {
    const fetchMock = incidentApiMock('EMPLOYEE', [response(detail), response({}, 503), response({}, 503)])
    await openDetail(fetchMock)
    expect(await screen.findByText(/could not load activity history/i)).toBeInTheDocument()
    expect(screen.getByText(/could not load SLA information/i)).toBeInTheDocument()
    fetchMock.mockResolvedValueOnce(response(detail)).mockResolvedValueOnce(response([activityEvent])).mockResolvedValueOnce(response(slaRecord))
    fireEvent.click(screen.getByRole('button', { name: 'Retry SLA information' }))
    expect(await screen.findByText('By riley.responder')).toBeInTheDocument()
    expect(screen.getByText('Response milestone')).toBeInTheDocument()
  })

  it('keeps Employee detail read-only', async () => {
    const fetchMock = incidentApiMock('EMPLOYEE', [response(detail), response([]), response(slaRecord)])
    await openDetail(fetchMock)
    expect(await screen.findByText(detail.description)).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Manage incident' })).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Status')).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Priority')).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Assigned responder')).not.toBeInTheDocument()
  })

  it('renders public comments with author, timestamp and body', async () => {
    const fetchMock = incidentApiMock('EMPLOYEE', [response(detail), response([]), response(slaRecord)], response([comment]))
    await openDetail(fetchMock)
    expect(await screen.findByText(comment.body)).toBeInTheDocument()
    expect(within(screen.getByRole('region', { name: 'Public comments' })).getByText(comment.author)).toBeInTheDocument()
    expect(screen.getByText('Public comments')).toBeInTheDocument()
    expect(fetchMock).toHaveBeenNthCalledWith(8, `/api/incidents/${detail.id}/comments/`, { credentials: 'same-origin' })
  })

  it('shows an empty comments state', async () => {
    await openDetail(incidentApiMock('EMPLOYEE', [response(detail), response([]), response(slaRecord)]))
    expect(await screen.findByText('No public comments yet.')).toBeInTheDocument()
  })

  it('posts a public comment with CSRF and same-origin credentials, then refreshes comments and activity', async () => {
    const commentEvent = { ...activityEvent, action: 'COMMENT_ADDED', old_value: null, new_value: { comment_id: comment.id, body: comment.body } }
    const fetchMock = incidentApiMock('EMPLOYEE', [
      response(detail), response([]), response(slaRecord),
      response(comment, 201), response(detail), response([commentEvent]), response(slaRecord), response([comment]),
    ])
    await openDetail(fetchMock)
    expect(await screen.findByText('No public comments yet.')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Add a public comment'), { target: { value: comment.body } })
    fireEvent.click(screen.getByRole('button', { name: 'Post comment' }))
    expect(await screen.findByText('Comment posted.')).toBeInTheDocument()
    expect(await screen.findByText(comment.body)).toBeInTheDocument()
    expect(screen.getByText('Comment Added')).toBeInTheDocument()
    expect(fetchMock).toHaveBeenNthCalledWith(9, `/api/incidents/${detail.id}/comments/`, {
      method: 'POST', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': 'csrf-detail' },
      body: JSON.stringify({ body: comment.body }),
    })
    expect(fetchMock).toHaveBeenNthCalledWith(13, `/api/incidents/${detail.id}/comments/`, { credentials: 'same-origin' })
    expect(screen.getByLabelText('Add a public comment')).toHaveValue('')
  })

  it('prevents duplicate comment submissions while a post is pending', async () => {
    let resolvePost
    const pendingPost = () => new Promise((resolve) => { resolvePost = resolve })
    const fetchMock = incidentApiMock('EMPLOYEE', [
      response(detail), response([]), response(slaRecord),
      pendingPost, response(detail), response([activityEvent]), response(slaRecord), response([comment]),
    ])
    await openDetail(fetchMock)
    await screen.findByText('No public comments yet.')
    fireEvent.change(screen.getByLabelText('Add a public comment'), { target: { value: comment.body } })
    fireEvent.click(screen.getByRole('button', { name: 'Post comment' }))
    const pendingButton = await screen.findByRole('button', { name: 'Posting comment…' })
    expect(pendingButton).toBeDisabled()
    fireEvent.click(pendingButton)
    expect(fetchMock).toHaveBeenCalledTimes(9)
    resolvePost(response(comment, 201))
    expect(await screen.findByText('Comment posted.')).toBeInTheDocument()
  })

  it('rejects a blank comment locally and keeps the typed whitespace', async () => {
    const fetchMock = incidentApiMock('EMPLOYEE', [response(detail), response([]), response(slaRecord)])
    await openDetail(fetchMock)
    await screen.findByText('No public comments yet.')
    fireEvent.change(screen.getByLabelText('Add a public comment'), { target: { value: '   ' } })
    fireEvent.click(screen.getByRole('button', { name: 'Post comment' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('A comment cannot be blank.')
    expect(screen.getByLabelText('Add a public comment')).toHaveValue('   ')
    expect(fetchMock).toHaveBeenCalledTimes(8)
  })

  it('shows backend comment validation errors and retains the entered text', async () => {
    const fetchMock = incidentApiMock('EMPLOYEE', [
      response(detail), response([]), response(slaRecord), response({ body: ['Comment is too long.'] }, 400),
    ])
    await openDetail(fetchMock)
    await screen.findByText('No public comments yet.')
    fireEvent.change(screen.getByLabelText('Add a public comment'), { target: { value: 'A useful public update.' } })
    fireEvent.click(screen.getByRole('button', { name: 'Post comment' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Comment is too long.')
    expect(screen.getByLabelText('Add a public comment')).toHaveValue('A useful public update.')
  })

  it('keeps comment text after a network failure', async () => {
    const fetchMock = incidentApiMock('EMPLOYEE', [
      response(detail), response([]), response(slaRecord), () => Promise.reject(new Error('offline')),
    ])
    await openDetail(fetchMock)
    await screen.findByText('No public comments yet.')
    fireEvent.change(screen.getByLabelText('Add a public comment'), { target: { value: 'The issue is still happening.' } })
    fireEvent.click(screen.getByRole('button', { name: 'Post comment' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/text has been kept/i)
    expect(screen.getByLabelText('Add a public comment')).toHaveValue('The issue is still happening.')
    expect(fetchMock).toHaveBeenCalledTimes(9)
  })

  it('retries a failed comments request', async () => {
    const fetchMock = incidentApiMock('EMPLOYEE', [response(detail), response([]), response(slaRecord)], response({}, 503))
    await openDetail(fetchMock)
    expect(await screen.findByRole('alert')).toHaveTextContent(/could not load comments/i)
    fetchMock.mockResolvedValueOnce(response([comment]))
    fireEvent.click(screen.getByRole('button', { name: 'Retry comments' }))
    expect(await screen.findByText(comment.body)).toBeInTheDocument()
  })

  it('staff can change status and priority, then sees refreshed detail, history, and SLA', async () => {
    const triaged = { ...detail, status: 'TRIAGED', updated_at: '2026-05-05T10:20:00Z' }
    const higherPriority = { ...triaged, priority: 'HIGH', updated_at: '2026-05-05T10:25:00Z' }
    const triagedEvent = { ...activityEvent, new_value: 'TRIAGED' }
    const priorityEvent = { ...activityEvent, id: 19, action: 'PRIORITY_CHANGED', old_value: 'MEDIUM', new_value: 'HIGH' }
    const highSla = { ...slaRecord, priority: 'HIGH' }
    const fetchMock = incidentApiMock('RESPONDER', [
      response(detail), response([]), response(slaRecord),
      response(triaged), response(triaged), response([triagedEvent]), response(slaRecord),
      response(higherPriority), response(higherPriority), response([triagedEvent, priorityEvent]), response(highSla),
    ])
    await openDetail(fetchMock)
    await screen.findByText(detail.description)
    fireEvent.change(screen.getByLabelText('Status'), { target: { value: 'TRIAGED' } })
    fireEvent.click(screen.getByRole('button', { name: 'Update status' }))
    await screen.findByText('Incident updated successfully.')
    expect(await screen.findByText('Triaged', { selector: '.status-badge' })).toBeInTheDocument()
    expect(screen.getByRole('combobox', { name: 'Status' })).toHaveValue('TRIAGED')
    expect(fetchMock).toHaveBeenNthCalledWith(9, `/api/incidents/${detail.id}/status/`, expect.objectContaining({
      method: 'PATCH', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': 'csrf-detail' },
      body: JSON.stringify({ status: 'TRIAGED' }),
    }))
    fireEvent.change(screen.getByLabelText('Priority'), { target: { value: 'HIGH' } })
    fireEvent.click(screen.getByRole('button', { name: 'Update priority' }))
    expect(await screen.findByText('High', { selector: '.detail-facts dd' })).toBeInTheDocument()
    expect(fetchMock).toHaveBeenNthCalledWith(13, `/api/incidents/${detail.id}/priority/`, expect.objectContaining({
      method: 'PATCH', credentials: 'same-origin', body: JSON.stringify({ priority: 'HIGH' }),
    }))
    expect(fetchMock).toHaveBeenNthCalledWith(14, `/api/incidents/${detail.id}/`, { credentials: 'same-origin' })
    expect(fetchMock).toHaveBeenNthCalledWith(15, `/api/incidents/${detail.id}/activity/`, { credentials: 'same-origin' })
    expect(fetchMock).toHaveBeenNthCalledWith(16, `/api/incidents/${detail.id}/sla/`, { credentials: 'same-origin' })
  })

  it('uses active responder choices from the existing dashboard response for assignment', async () => {
    const assignedDetail = { ...detail, assigned_responder: 'sky.responder' }
    const assignmentEvent = { ...activityEvent, id: 20, action: 'ASSIGNMENT_CHANGED', old_value: null, new_value: { id: 9, username: 'sky.responder' } }
    const fetchMock = incidentApiMock('TEAM_LEAD', [
      response(detail), response([]), response(slaRecord),
      response(assignedDetail), response(assignedDetail), response([assignmentEvent]), response(slaRecord),
    ])
    await openDetail(fetchMock)
    await screen.findByText(detail.description)
    expect(screen.getByRole('option', { name: 'sky.responder' })).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Assigned responder'), { target: { value: '9' } })
    fireEvent.click(screen.getByRole('button', { name: 'Update assignment' }))
    expect(await screen.findByText('Incident updated successfully.')).toBeInTheDocument()
    expect(fetchMock).toHaveBeenNthCalledWith(9, `/api/incidents/${detail.id}/assignment/`, expect.objectContaining({
      method: 'PATCH', credentials: 'same-origin', body: JSON.stringify({ assigned_responder: 9 }),
    }))
    const detailPanel = screen.getByRole('region', { name: 'Incident details' })
    expect(await within(detailPanel).findByText('sky.responder', { selector: '.detail-facts dd' })).toBeInTheDocument()
  })

  it('shows backend workflow validation errors and preserves the selected state', async () => {
    const fetchMock = incidentApiMock('RESPONDER', [
      response(detail), response([]), response(slaRecord), response({ detail: 'Transition rejected by server.' }, 400),
    ])
    await openDetail(fetchMock)
    await screen.findByText(detail.description)
    fireEvent.change(screen.getByLabelText('Status'), { target: { value: 'TRIAGED' } })
    fireEvent.click(screen.getByRole('button', { name: 'Update status' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Transition rejected by server.')
    expect(screen.getByLabelText('Status')).toHaveValue('TRIAGED')
    expect(fetchMock).toHaveBeenCalledTimes(9)
  })

  it('reports workflow network failure without refreshing or losing the current detail', async () => {
    const fetchMock = incidentApiMock('ADMINISTRATOR', [
      response(detail), response([]), response(slaRecord), () => Promise.reject(new Error('offline')),
    ])
    await openDetail(fetchMock)
    await screen.findByText(detail.description)
    fireEvent.change(screen.getByLabelText('Priority'), { target: { value: 'HIGH' } })
    fireEvent.click(screen.getByRole('button', { name: 'Update priority' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/could not reach OpsDesk/i)
    expect(screen.getByText(detail.description)).toBeInTheDocument()
    expect(screen.getByLabelText('Priority')).toHaveValue('HIGH')
    expect(fetchMock).toHaveBeenCalledTimes(9)
  })
})
