import { CssBaseline, ThemeProvider } from '@mui/material'
import { QueryClientProvider } from '@tanstack/react-query'
import { useMemo } from 'react'
import { RouterProvider } from 'react-router'
import { useAuthBootstrap } from '@/auth/useAuthBootstrap'
import { queryClient } from './queryClient'
import { router } from './router'
import { getAppTheme } from './theme/theme'
import { useThemeStore } from './theme/themeStore'

function App() {
  useAuthBootstrap()
  const mode = useThemeStore((s) => s.mode)
  const theme = useMemo(() => getAppTheme(mode), [mode])

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <QueryClientProvider client={queryClient}>
        <RouterProvider router={router} />
      </QueryClientProvider>
    </ThemeProvider>
  )
}

export default App
