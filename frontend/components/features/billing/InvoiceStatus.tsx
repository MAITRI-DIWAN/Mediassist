import { Badge } from "@/components/ui";
import type { InvoiceStatus as Status } from "@/types/api";

const LABEL: Record<Status, string> = { paid: "Paid", unpaid: "Unpaid", partly_paid: "Partly paid", overdue: "Overdue" };

export const InvoiceStatus = ({ status }: { status: Status }) => <Badge tone={status === "paid" ? "ok" : "neutral"}>{LABEL[status]}</Badge>;
