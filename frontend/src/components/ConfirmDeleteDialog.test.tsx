import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { ConfirmDeleteDialog } from './ConfirmDeleteDialog'

describe('ConfirmDeleteDialog', () => {
  it('does not call onConfirm until the Delete button is clicked', async () => {
    const onConfirm = vi.fn()
    const user = userEvent.setup()

    render(
      <ConfirmDeleteDialog
        open
        title="Delete device"
        description='Delete "Rocket-A"? This cannot be undone.'
        onConfirm={onConfirm}
        onClose={vi.fn()}
      />,
    )

    expect(onConfirm).not.toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: /^delete$/i }))

    expect(onConfirm).toHaveBeenCalledTimes(1)
  })

  it('calls onClose when Cancel is clicked', async () => {
    const onClose = vi.fn()
    const user = userEvent.setup()

    render(
      <ConfirmDeleteDialog open title="Delete device" description="Are you sure?" onConfirm={vi.fn()} onClose={onClose} />,
    )

    await user.click(screen.getByRole('button', { name: /cancel/i }))

    expect(onClose).toHaveBeenCalledTimes(1)
  })

  it('disables the Delete button while pending', () => {
    render(
      <ConfirmDeleteDialog open title="Delete device" description="Are you sure?" isPending onConfirm={vi.fn()} onClose={vi.fn()} />,
    )

    expect(screen.getByRole('button', { name: /deleting/i })).toBeDisabled()
  })
})
