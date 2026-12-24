import { ForgotPasswordForm } from "@/components/features/auth/ForgotPasswordForm";
import { FormPage } from "@/components/features/auth/FormPage";

export const metadata = { title: "Forgot password · MediAssist Hospitals" };

export default function Page() {
  return (
    <FormPage title="Forgot password" subtitle="We will e-mail you a link to choose a new password.">
      <ForgotPasswordForm />
    </FormPage>
  );
}
