import { Alert, Box, Button, Paper, TextField, Typography } from '@mui/material'
import { useState } from 'react'
import { LoginError } from '@/auth/api'
import { useLogin } from '@/auth/useAuth'
import { mfaRequired } from '@/auth/types'

export function LoginPage() {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [otpToken, setOtpToken] = useState('')
  const [needsMfa, setNeedsMfa] = useState(false)
  const login = useLogin()

  const errorMessage = (() => {
    if (!(login.error instanceof LoginError)) return login.error ? 'Login failed.' : null
    const errors = login.error.fieldErrors
    if (mfaRequired(errors)) return null // handled by the MFA field appearing instead
    return errors.non_field_errors?.[0] ?? errors.otp_token?.[0] ?? 'Invalid username or password.'
  })()

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    login.mutate(
      { username, password, ...(otpToken ? { otp_token: otpToken } : {}) },
      {
        onError: (error) => {
          if (error instanceof LoginError && mfaRequired(error.fieldErrors)) {
            setNeedsMfa(true)
          }
        },
      },
    )
  }

  return (
    <Box
      sx={{
        display: 'flex',
        justifyContent: 'center',
        alignItems: 'center',
        height: '100vh',
        bgcolor: 'background.default',
      }}
    >
      <Paper elevation={3} sx={{ p: 4, width: 360 }}>
        <Typography variant="h5" sx={{ mb: 3, fontWeight: 600 }}>
          AWNOS
        </Typography>
        <Box component="form" onSubmit={handleSubmit} sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
          <TextField
            label="Username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            autoFocus
            required
            fullWidth
          />
          <TextField
            label="Password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            fullWidth
          />
          {needsMfa && (
            <TextField
              label="MFA code"
              value={otpToken}
              onChange={(e) => setOtpToken(e.target.value)}
              required
              fullWidth
              helperText="Enter the 6-digit code from your authenticator app."
            />
          )}
          {errorMessage && <Alert severity="error">{errorMessage}</Alert>}
          <Button type="submit" variant="contained" size="large" disabled={login.isPending} fullWidth>
            {login.isPending ? 'Signing in…' : 'Sign in'}
          </Button>
        </Box>
      </Paper>
    </Box>
  )
}
