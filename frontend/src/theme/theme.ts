import { createTheme, type PaletteMode, type Theme } from '@mui/material/styles'

export function getAppTheme(mode: PaletteMode): Theme {
  return createTheme({
    palette: {
      mode,
      primary: { main: '#1565c0' },
      secondary: { main: '#00897b' },
      background: { default: mode === 'dark' ? '#121212' : '#f4f6f8' },
    },
    shape: { borderRadius: 8 },
    typography: {
      fontFamily: [
        'Inter',
        '-apple-system',
        'BlinkMacSystemFont',
        'Segoe UI',
        'Roboto',
        'Helvetica Neue',
        'Arial',
        'sans-serif',
      ].join(','),
    },
  })
}
