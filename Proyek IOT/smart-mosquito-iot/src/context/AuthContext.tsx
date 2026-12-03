import { createContext, useCallback, useContext, useState, type ReactNode } from 'react'
import { iotApi } from '@/services/api'
import { getStoredAuthToken, setStoredAuthToken } from '@/services/api/httpClient'
import type { AuthUser, LoginCredentials } from '@/types/iot'

const AUTH_USER_KEY = 'smr_auth_user'

interface AuthContextValue {
  user: AuthUser | null
  isAuthenticated: boolean
  isLoginModalOpen: boolean
  openLoginModal: () => void
  closeLoginModal: () => void
  login: (credentials: LoginCredentials) => Promise<void>
  logout: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined)

function getInitialUser(): AuthUser | null {
  try {
    const token = getStoredAuthToken()
    const rawUser = sessionStorage.getItem(AUTH_USER_KEY)
    if (token && rawUser) {
      return JSON.parse(rawUser) as AuthUser
    }
  } catch {
    // Ignore storage issues
  }
  return null
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(getInitialUser)
  const [isLoginModalOpen, setIsLoginModalOpen] = useState(false)

  const openLoginModal = useCallback(() => setIsLoginModalOpen(true), [])
  const closeLoginModal = useCallback(() => setIsLoginModalOpen(false), [])

  const login = useCallback(async (credentials: LoginCredentials) => {
    const response = await iotApi.login(credentials)
    setUser(response.user)
    try {
      sessionStorage.setItem(AUTH_USER_KEY, JSON.stringify(response.user))
    } catch {
      // Ignore storage issues
    }
    setIsLoginModalOpen(false)
  }, [])

  const logout = useCallback(async () => {
    await iotApi.logout()
    setStoredAuthToken(null)
    try {
      sessionStorage.removeItem(AUTH_USER_KEY)
    } catch {
      // Ignore storage issues
    }
    setUser(null)
  }, [])

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: user !== null,
        isLoginModalOpen,
        openLoginModal,
        closeLoginModal,
        login,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}

