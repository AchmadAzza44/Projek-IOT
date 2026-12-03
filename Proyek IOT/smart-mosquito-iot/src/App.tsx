import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { Toaster } from 'sonner'
import { AppShell } from '@/components/layout/AppShell'
import { AuthProvider } from '@/context/AuthContext'
import { RealtimeProvider } from '@/context/RealtimeContext'
import { ThemeProvider, useTheme } from '@/context/ThemeContext'
import { ActivityHistoryPage } from '@/pages/ActivityHistoryPage'
import { DeviceMonitoringPage } from '@/pages/DeviceMonitoringPage'
import { EnvironmentalPage } from '@/pages/EnvironmentalPage'
import { OverviewPage } from '@/pages/OverviewPage'
import { SchedulesPage } from '@/pages/SchedulesPage'
import { SettingsPage } from '@/pages/SettingsPage'

function AppRoutes() {
  const { theme } = useTheme()

  return (
    <>
      <AppShell>
        <Routes>
          <Route path="/" element={<OverviewPage />} />
          <Route path="/device" element={<DeviceMonitoringPage />} />
          <Route path="/environment" element={<EnvironmentalPage />} />
          <Route path="/schedules" element={<SchedulesPage />} />
          <Route path="/activity" element={<ActivityHistoryPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AppShell>
      <Toaster richColors position="top-right" theme={theme} />
    </>
  )
}

export function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <RealtimeProvider>
          <BrowserRouter>
            <AppRoutes />
          </BrowserRouter>
        </RealtimeProvider>
      </AuthProvider>
    </ThemeProvider>
  )
}

export default App
