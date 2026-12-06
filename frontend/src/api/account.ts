import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api, unwrap } from './client'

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
