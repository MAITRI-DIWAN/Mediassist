import { useContext } from "react";
import { AuthContext } from "@/providers/AuthProvider";

/** Who is signed in. `user` is null when signed out; check `loading` before deciding to show a sign-in prompt. */
export const useAuth = () => useContext(AuthContext);
