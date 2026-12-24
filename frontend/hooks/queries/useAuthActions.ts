import { useMutation, useQueryClient } from "@tanstack/react-query";
import { isSignedInResult, login, logout, register } from "@/lib/api";
import { queryKeys, userBoundKeys } from "@/lib/queryKeys";
import type { User } from "@/types/api";

/** Signing in/out changes WHO the private data belongs to: drop the previous person's cache before showing anything. */
function useSessionChange() {
  const queryClient = useQueryClient();
  return (user: User | null) => {
    userBoundKeys.forEach((queryKey) => queryClient.removeQueries({ queryKey }));
    queryClient.setQueryData(queryKeys.me, user);
  };
}

export function useLogin() {
  const apply = useSessionChange();
  return useMutation({ mutationFn: login, onSuccess: apply });
}

export function useRegister() {
  const apply = useSessionChange();
  // Only a signed-in result changes the session; "check your e-mail" leaves the visitor signed out.
  return useMutation({ mutationFn: register, onSuccess: (r) => (isSignedInResult(r) ? apply(r) : undefined) });
}

export function useLogout() {
  const apply = useSessionChange();
  // Even if the request fails (e.g. offline) we sign out locally so a shared computer never keeps showing the account.
  return useMutation({ mutationFn: logout, onSettled: () => apply(null) });
}
