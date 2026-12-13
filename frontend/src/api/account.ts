import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ApiError, api, errorMessage, unwrap } from './client'
import { downloadFile } from '@/lib/ics'

/** Email links (SEC-013): confirm the email address, and reset a forgotten password. */

export function useVerifyEmail() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (token: string) => unwrap(await api.POST('/api/v1/auth/verify-email', { body: { token } })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['me'] }),
  })
}

export function useResendVerification() {
  return useMutation({
    mutationFn: async () => unwrap(await api.POST('/api/v1/me/verify-email')),
  })
}

export function useForgotPassword() {
  return useMutation({
    mutationFn: async (email: string) => unwrap(await api.POST('/api/v1/auth/password/forgot', { body: { email } })),
  })
}

export function useResetPassword() {
  return useMutation({
    mutationFn: async (input: { token: string; new_password: string }) => unwrap(await api.POST('/api/v1/auth/password/reset', { body: input })),
  })
}

/** PRIV-002: everything Egyptora keeps about the account, saved as one JSON file. */
export function useDownloadMyData() {
  return useMutation({
    mutationFn: async () => {
      const result = await api.GET('/api/v1/me/export', { parseAs: 'text' })
      if (!result.response.ok) throw new ApiError(errorMessage(result.error), result.response.status)
      downloadFile('egyptora-my-data.json', String(result.data), 'application/json')
    },
  })
}

/** PRIV-002: deletes the account at once (the password confirms it). */
export function useDeleteAccount() {
  return useMutation({
    mutationFn: async (password: string) => unwrap(await api.DELETE('/api/v1/me', { body: { password } })),
  })
}

/** PRIV-001: accept the current terms of service and privacy policy. */
export function useAcceptTerms() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async () => unwrap(await api.POST('/api/v1/me/consents', { body: { kind: 'terms' } })),
    onSuccess: (me) => queryClient.setQueryData(['me', 'in'], me),
  })
}

/** PRIV-003: turn the AI on or off for this account. */
export function useSetAi() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (on: boolean) => unwrap(await api.PATCH('/api/v1/me', { body: { ai_enabled: on } })),
    onSuccess: (me) => queryClient.setQueryData(['me', 'in'], me),
  })
}
