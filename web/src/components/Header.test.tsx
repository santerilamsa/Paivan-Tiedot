import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, test } from 'vitest'
import { Header } from './Header'

afterEach(() => {
  cleanup()
  localStorage.clear()
})

test('switches between light and dark and remembers the pick', async () => {
  const user = userEvent.setup()
  const now = new Date('2026-12-16T10:00:00Z')
  const first = render(<Header now={now} />)
  expect(document.documentElement.dataset.theme).toBe('light')

  await user.click(screen.getByRole('button', { name: 'Tumma teema' }))
  expect(document.documentElement.dataset.theme).toBe('dark')

  first.unmount()
  render(<Header now={now} />)
  expect(screen.getByRole('button', { name: 'Vaalea teema' })).toBeInTheDocument()
})
