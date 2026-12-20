import { useEffect, useState } from 'react'

const ROLES = [
  ['EMPLOYEE', 'Employee / Reporter'],
  ['RESPONDER', 'Responder'],
  ['TEAM_LEAD', 'Team Lead'],
  ['ADMINISTRATOR', 'Administrator'],
]

const emptyForm = {
  username: '', password: '', role: 'EMPLOYEE', first_name: '', last_name: '', email: '',
}

export default function UserManagement({ csrfToken, currentUserId, onSessionExpired }) {
  const [users, setUsers] = useState([])
  const [loadState, setLoadState] = useState('loading')
  const [loadError, setLoadError] = useState('')
  const [reload, setReload] = useState(0)
  const [form, setForm] = useState(emptyForm)
  const [formErrors, setFormErrors] = useState({})
  const [feedback, setFeedback] = useState(null)
  const [passwords, setPasswords] = useState({})
  const [pending, setPending] = useState('')
  const [roleSelections, setRoleSelections] = useState({})

  useEffect(() => {
    let active = true
    setLoadState('loading')
    setLoadError('')
    apiRequest('/api/users/')
      .then((body) => {
        if (!Array.isArray(body)) throw new Error('The user list response was not in the expected format.')
        if (active) { setUsers(body); setLoadState('ready') }
      })
      .catch((error) => {
        if (!active) return
        if (error.status === 401) { onSessionExpired(); return }
        setLoadError(error.message || 'Could not load users. Check your connection and retry.')
        setLoadState('error')
      })
    return () => { active = false }
  }, [reload])

  function updateForm(event) {
    const { name, value } = event.target
    setForm((current) => ({ ...current, [name]: value }))
    setFormErrors((current) => ({ ...current, [name]: undefined, non_field_errors: undefined }))
    setFeedback(null)
  }

  async function submitCreate(event) {
    event.preventDefault()
    setPending('create')
    setFormErrors({})
    setFeedback(null)
    try {
      await apiRequest('/api/users/', {
        method: 'POST', csrfToken,
        body: {
          ...form,
          username: form.username.trim(),
          first_name: form.first_name.trim(),
          last_name: form.last_name.trim(),
          email: form.email.trim(),
        },
      })
      setForm(emptyForm)
      setFeedback({ type: 'success', message: 'User created successfully.' })
      setReload((value) => value + 1)
    } catch (error) {
      if (error.status === 401) { onSessionExpired(); return }
      if (error.status === 400 && error.fields) {
        setFormErrors(error.fields)
      } else {
        setFeedback({ type: 'error', message: error.message || 'Could not create the user. Please retry.' })
      }
    } finally {
      setPending('')
    }
  }

  async function updateUser(user, changes, actionName) {
    setPending(`${actionName}-${user.id}`)
    setFeedback(null)
    try {
      await apiRequest(`/api/users/${user.id}/`, { method: 'PATCH', csrfToken, body: changes })
      setFeedback({ type: 'success', message: `User ${user.username} updated successfully.` })
      setReload((value) => value + 1)
    } catch (error) {
      if (error.status === 401) { onSessionExpired(); return }
      setFeedback({ type: 'error', message: error.message || `Could not update ${user.username}. Please retry.` })
    } finally {
      setPending('')
    }
  }

  async function resetPassword(user) {
    const password = passwords[user.id] || ''
    if (!password) {
      setFeedback({ type: 'error', message: `Enter a new password for ${user.username}.` })
      return
    }
    setPending(`password-${user.id}`)
    setFeedback(null)
    try {
      await apiRequest(`/api/users/${user.id}/password/`, {
        method: 'POST', csrfToken, body: { password },
      })
      setPasswords((current) => ({ ...current, [user.id]: '' }))
      setFeedback({ type: 'success', message: `Password reset for ${user.username}.` })
    } catch (error) {
      if (error.status === 401) { onSessionExpired(); return }
      setFeedback({ type: 'error', message: error.message || `Could not reset ${user.username}'s password.` })
    } finally {
      setPending('')
    }
  }

  return <section className="users-page" aria-labelledby="users-heading">
    <div className="section-heading"><div><h2 id="users-heading">User management</h2><p>Create accounts and manage access for this organisation.</p></div>
      <button type="button" onClick={() => setReload((value) => value + 1)} disabled={loadState === 'loading' || Boolean(pending)}>Refresh users</button>
    </div>
    {feedback && <p className={feedback.type === 'success' ? 'success-message' : 'form-error'} role={feedback.type === 'success' ? 'status' : 'alert'}>{feedback.message}</p>}
    {loadState === 'loading' && <p role="status">Loading users…</p>}
    {loadState === 'error' && <div className="request-error"><p role="alert">{loadError}</p><button type="button" onClick={() => setReload((value) => value + 1)}>Retry users</button></div>}
    <section className="panel create-user-panel" aria-labelledby="create-user-heading">
      <h3 id="create-user-heading">Create user</h3>
      {formErrors.non_field_errors && <p className="form-error" role="alert">{messageFor(formErrors.non_field_errors)}</p>}
      <form className="user-create-form" onSubmit={submitCreate} noValidate>
        <UserField name="username" label="Username" value={form.username} onChange={updateForm} error={formErrors.username} required />
        <UserField name="password" label="Temporary password" value={form.password} onChange={updateForm} error={formErrors.password} type="password" required />
        <UserField name="first_name" label="First name" value={form.first_name} onChange={updateForm} error={formErrors.first_name} />
        <UserField name="last_name" label="Last name" value={form.last_name} onChange={updateForm} error={formErrors.last_name} />
        <UserField name="email" label="Email" value={form.email} onChange={updateForm} error={formErrors.email} type="email" />
        <label htmlFor="new-user-role">Role</label>
        <select id="new-user-role" name="role" value={form.role} onChange={updateForm} aria-invalid={Boolean(formErrors.role)} aria-describedby={formErrors.role ? 'new-user-role-error' : undefined}>
          {ROLES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
        {formErrors.role && <p className="field-error" id="new-user-role-error" role="alert">{messageFor(formErrors.role)}</p>}
        <button type="submit" disabled={Boolean(pending)}>{pending === 'create' ? 'Creating user…' : 'Create user'}</button>
      </form>
    </section>
    <section className="panel users-list-panel" aria-labelledby="users-list-heading">
      <h3 id="users-list-heading">Users</h3>
      {loadState === 'ready' && users.length === 0 && <p className="empty" role="status">No users are available.</p>}
      {loadState === 'ready' && users.length > 0 && <div className="users-table-wrap"><table className="users-table">
        <thead><tr><th scope="col">Account</th><th scope="col">Role</th><th scope="col">Status</th><th scope="col">Access actions</th></tr></thead>
        <tbody>{users.map((user) => <tr key={user.id}>
          <th scope="row"><strong>{user.username}</strong><span>{[user.first_name, user.last_name].filter(Boolean).join(' ') || user.email || 'No profile details'}</span></th>
          <td><form className="user-role-form" onSubmit={(event) => { event.preventDefault(); updateUser(user, { role: roleSelections[user.id] ?? user.role }, `role-${user.id}`) }}>
            <label className="visually-hidden" htmlFor={`user-role-${user.id}`}>Role for {user.username}</label>
            <select id={`user-role-${user.id}`} value={roleSelections[user.id] ?? user.role} onChange={(event) => setRoleSelections((current) => ({ ...current, [user.id]: event.target.value }))} disabled={Boolean(pending)}>
              {ROLES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
            <button type="submit" disabled={Boolean(pending) || (roleSelections[user.id] ?? user.role) === user.role}>Save role</button>
          </form></td>
          <td><span className={`user-status ${user.is_active ? 'is-active' : 'is-inactive'}`}>{user.is_active ? 'Active' : 'Inactive'}</span></td>
          <td className="user-actions">
            <button type="button" disabled={Boolean(pending) || (user.id === currentUserId && user.is_active)} onClick={() => updateUser(user, { is_active: !user.is_active }, `active-${user.id}`)}>{user.is_active ? 'Deactivate' : 'Activate'}</button>
            <form className="password-reset-form" onSubmit={(event) => { event.preventDefault(); resetPassword(user) }}>
              <label className="visually-hidden" htmlFor={`password-${user.id}`}>New password for {user.username}</label>
              <input id={`password-${user.id}`} type="password" autoComplete="new-password" value={passwords[user.id] || ''} onChange={(event) => setPasswords((current) => ({ ...current, [user.id]: event.target.value }))} disabled={Boolean(pending)} />
              <button type="submit" disabled={Boolean(pending)}>{pending === `password-${user.id}` ? 'Resetting…' : 'Reset password'}</button>
            </form>
          </td>
        </tr>)}</tbody>
      </table></div>}
    </section>
  </section>
}

function UserField({ name, label, value, onChange, error, type = 'text', required = false }) {
  const id = `new-user-${name}`
  return <div className="user-form-field">
    <label htmlFor={id}>{label}</label>
    <input id={id} name={name} type={type} value={value} onChange={onChange} required={required} autoComplete={name === 'password' ? 'new-password' : 'off'} aria-invalid={Boolean(error)} aria-describedby={error ? `${id}-error` : undefined} />
    {error && <p className="field-error" id={`${id}-error`} role="alert">{messageFor(error)}</p>}
  </div>
}

async function apiRequest(path, { method = 'GET', csrfToken, body } = {}) {
  const headers = {}
  const options = { method, credentials: 'same-origin', headers }
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    options.body = JSON.stringify(body)
  }
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) headers['X-CSRFToken'] = csrfToken
  const response = await fetch(path, options)
  let payload = {}
  try { payload = await response.json() } catch { /* A non-JSON response gets a useful fallback below. */ }
  if (!response.ok) {
    const message = payload.detail || Object.values(payload).flatMap((value) => Array.isArray(value) ? value : [value]).find((value) => typeof value === 'string')
    const error = new Error(message || `Request failed (HTTP ${response.status}).`)
    error.status = response.status
    error.fields = payload
    throw error
  }
  return payload
}

function messageFor(value) {
  return Array.isArray(value) ? value.join(' ') : String(value)
}
