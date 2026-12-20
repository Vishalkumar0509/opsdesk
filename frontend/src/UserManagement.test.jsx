import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import App from './App.jsx'

const admin = { id: 1, username: 'casey.admin', first_name: 'Casey', role: 'ADMINISTRATOR' }
const employee = { id: 2, username: 'morgan.employee', role: 'EMPLOYEE' }
const dashboard = {
  role: 'ADMINISTRATOR', incident_count: 0, open_incidents: 0, unassigned_incidents: 0,
  status_distribution: {}, priority_distribution: {},
  sla: { at_risk_milestones: 0, breached_milestones: 0 },
  responder_workload: [], recent_activity: [],
}
const response = (payload, status = 200) => ({
  ok: status >= 200 && status < 300, status, json: async () => payload,
})
const profile = (id, username, role = 'EMPLOYEE', is_active = true) => ({
  id, username, first_name: '', last_name: '', email: '', role, is_active, date_joined: '2026-06-01T10:00:00Z',
})

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

async function openUsers(fetchMock) {
  vi.stubGlobal('fetch', fetchMock)
  render(<App />)
  await screen.findByRole('button', { name: 'Sign out' })
  fireEvent.click(screen.getByRole('button', { name: 'Users' }))
}

function authenticatedFetch(user, dashboardData, usersResponse) {
  return vi.fn()
    .mockResolvedValueOnce(response({ csrfToken: 'csrf-for-session' }))
    .mockResolvedValueOnce(response(user))
    .mockResolvedValueOnce(response(dashboardData))
    .mockResolvedValueOnce(usersResponse)
}

describe('Administrator user management', () => {
  it('shows Users navigation only for Administrators', async () => {
    const adminFetch = authenticatedFetch(admin, dashboard, response([]))
    await openUsers(adminFetch)
    expect(await screen.findByRole('heading', { level: 1, name: 'User management' })).toBeInTheDocument()

    const employeeFetch = vi.fn()
      .mockResolvedValueOnce(response({ csrfToken: 'csrf' }))
      .mockResolvedValueOnce(response(employee))
      .mockResolvedValueOnce(response({ ...dashboard, role: 'EMPLOYEE' }))
    vi.stubGlobal('fetch', employeeFetch)
    cleanup()
    render(<App />)
    await screen.findByRole('heading', { name: 'Incident dashboard' })
    expect(screen.queryByRole('button', { name: 'Users' })).not.toBeInTheDocument()
  })

  it('shows loading, loads the user table and supports an empty list', async () => {
    let finishList
    const listPromise = new Promise((resolve) => { finishList = resolve })
    const fetchMock = vi.fn((path) => {
      if (path === '/api/auth/csrf/') return Promise.resolve(response({ csrfToken: 'csrf-for-session' }))
      if (path === '/api/auth/me/') return Promise.resolve(response(admin))
      if (path === '/api/dashboard/') return Promise.resolve(response(dashboard))
      if (path === '/api/users/') return listPromise
      throw new Error(`Unexpected request: ${path}`)
    })
    await openUsers(fetchMock)
    expect(screen.getByRole('status')).toHaveTextContent('Loading users…')
    finishList(response([]))
    expect(await screen.findByText('No users are available.')).toBeInTheDocument()
  })

  it('creates users with session cookies and CSRF, then refreshes the list', async () => {
    let list = [profile(1, admin.username, 'ADMINISTRATOR')]
    const fetchMock = vi.fn(async (path, options = {}) => {
      if (path === '/api/auth/csrf/') return response({ csrfToken: 'csrf-for-session' })
      if (path === '/api/auth/me/') return response(admin)
      if (path === '/api/dashboard/') return response(dashboard)
      if (path === '/api/users/' && (!options.method || options.method === 'GET')) return response(list)
      if (path === '/api/users/' && options.method === 'POST') {
        list = [...list, profile(3, 'riley.responder', 'RESPONDER')]
        return response(list[1], 201)
      }
      throw new Error(`Unexpected request: ${path}`)
    })
    await openUsers(fetchMock)
    await screen.findByText(admin.username)
    fireEvent.change(screen.getByLabelText('Username'), { target: { value: 'riley.responder' } })
    fireEvent.change(screen.getByLabelText('Temporary password'), { target: { value: 'fictional-password' } })
    fireEvent.change(screen.getByLabelText('Role'), { target: { value: 'RESPONDER' } })
    fireEvent.click(screen.getByRole('button', { name: 'Create user' }))

    expect(await screen.findByText('User created successfully.')).toBeInTheDocument()
    expect(await screen.findByText('riley.responder')).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledWith('/api/users/', expect.objectContaining({
      method: 'POST', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': 'csrf-for-session' },
      body: JSON.stringify({ username: 'riley.responder', password: 'fictional-password', role: 'RESPONDER', first_name: '', last_name: '', email: '' }),
    }))
  })

  it('shows backend field validation errors without discarding entered values', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(response({ csrfToken: 'csrf-for-session' }))
      .mockResolvedValueOnce(response(admin))
      .mockResolvedValueOnce(response(dashboard))
      .mockResolvedValueOnce(response([profile(1, admin.username, 'ADMINISTRATOR')]))
      .mockResolvedValueOnce(response({ username: ['A user with that username already exists.'] }, 400))
    await openUsers(fetchMock)
    fireEvent.change(screen.getByLabelText('Username'), { target: { value: 'casey.admin' } })
    fireEvent.change(screen.getByLabelText('Temporary password'), { target: { value: 'fictional-password' } })
    fireEvent.click(screen.getByRole('button', { name: 'Create user' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('A user with that username already exists.')
    expect(screen.getByLabelText('Username')).toHaveValue('casey.admin')
    expect(screen.getByLabelText('Temporary password')).toHaveValue('fictional-password')
  })

  it('updates role and active status and resets a password through their API actions', async () => {
    let managedUser = profile(7, 'riley.responder', 'RESPONDER')
    let resetPasswordCount = 0
    const fetchMock = vi.fn(async (path, options = {}) => {
      if (path === '/api/auth/csrf/') return response({ csrfToken: 'csrf-for-session' })
      if (path === '/api/auth/me/') return response(admin)
      if (path === '/api/dashboard/') return response(dashboard)
      if (path === '/api/users/' && (!options.method || options.method === 'GET')) return response([profile(1, admin.username, 'ADMINISTRATOR'), managedUser])
      if (path === '/api/users/7/' && options.method === 'PATCH') {
        const changes = JSON.parse(options.body)
        managedUser = { ...managedUser, ...changes }
        return response(managedUser)
      }
      if (path === '/api/users/7/password/' && options.method === 'POST') { resetPasswordCount += 1; return response({ detail: 'Password reset successfully.' }) }
      throw new Error(`Unexpected request: ${path} ${options.method || 'GET'}`)
    })
    await openUsers(fetchMock)
    const row = (await screen.findByRole('row', { name: /riley\.responder/ }))
    fireEvent.change(within(row).getByLabelText('Role for riley.responder'), { target: { value: 'TEAM_LEAD' } })
    fireEvent.click(within(row).getByRole('button', { name: 'Save role' }))
    expect(await screen.findByText('User riley.responder updated successfully.')).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledWith('/api/users/7/', expect.objectContaining({
      method: 'PATCH', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': 'csrf-for-session' },
      body: JSON.stringify({ role: 'TEAM_LEAD' }),
    }))

    const refreshedRow = await screen.findByRole('row', { name: /riley\.responder/ })
    fireEvent.click(within(refreshedRow).getByRole('button', { name: 'Deactivate' }))
    expect(await screen.findByText('Inactive')).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledWith('/api/users/7/', expect.objectContaining({
      method: 'PATCH', body: JSON.stringify({ is_active: false }),
    }))

    const inactiveRow = await screen.findByRole('row', { name: /riley\.responder/ })
    fireEvent.change(within(inactiveRow).getByLabelText('New password for riley.responder'), { target: { value: 'fictional-reset-password' } })
    fireEvent.click(within(inactiveRow).getByRole('button', { name: 'Reset password' }))
    expect(await screen.findByText('Password reset for riley.responder.')).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledWith('/api/users/7/password/', expect.objectContaining({
      method: 'POST', body: JSON.stringify({ password: 'fictional-reset-password' }),
    }))
    expect(resetPasswordCount).toBe(1)

    const currentRow = await screen.findByRole('row', { name: /riley\.responder/ })
    fireEvent.click(within(currentRow).getByRole('button', { name: 'Activate' }))
    expect(await screen.findByText('Active')).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledWith('/api/users/7/', expect.objectContaining({
      method: 'PATCH', body: JSON.stringify({ is_active: true }),
    }))
  })

  it('shows and retries user-list request errors', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(response({ csrfToken: 'csrf-for-session' }))
      .mockResolvedValueOnce(response(admin))
      .mockResolvedValueOnce(response(dashboard))
      .mockRejectedValueOnce(new Error('network unavailable'))
      .mockResolvedValueOnce(response([]))
    await openUsers(fetchMock)
    expect(await screen.findByRole('alert')).toHaveTextContent(/network unavailable/i)
    fireEvent.click(screen.getByRole('button', { name: 'Retry users' }))
    expect(await screen.findByText('No users are available.')).toBeInTheDocument()
  })

  it('returns to sign in when the user list reports an expired session', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(response({ csrfToken: 'csrf-for-session' }))
      .mockResolvedValueOnce(response(admin))
      .mockResolvedValueOnce(response(dashboard))
      .mockResolvedValueOnce(response({ detail: 'Authentication credentials were not provided.' }, 401))
    await openUsers(fetchMock)
    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent(/session has expired/i)
  })
})
