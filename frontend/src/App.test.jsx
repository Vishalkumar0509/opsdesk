import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import App from './App.jsx'

describe('starter application', () => {
  it('renders the OpsDesk welcome and health link', () => {
    render(<App />)

    expect(screen.getByRole('heading', { name: /incident management, made clear/i })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /check backend health/i })).toHaveAttribute('href', '/api/health/')
  })
})
