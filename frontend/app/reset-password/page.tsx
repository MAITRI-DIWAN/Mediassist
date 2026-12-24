import { ResetPasswordForm } from "@/components/features/auth/ResetPasswordForm";
import { FormPage } from "@/components/features/auth/FormPage";

export const metadata = { title: "Reset password · MediAssist Hospitals" };

export default function Page() {
  return (
    <FormPage title="Reset password" subtitle="Choose a new password for your account.">
      <ResetPasswordForm />
    </FormPage>
  );
}
