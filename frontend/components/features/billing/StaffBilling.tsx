"use client";

import Alert from "@mui/material/Alert";
import MenuItem from "@mui/material/MenuItem";
import Stack from "@mui/material/Stack";
import Table from "@mui/material/Table";
import TableBody from "@mui/material/TableBody";
import TableCell from "@mui/material/TableCell";
import TableContainer from "@mui/material/TableContainer";
import TableHead from "@mui/material/TableHead";
import TableRow from "@mui/material/TableRow";
import TextField from "@mui/material/TextField";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { InvoiceStatus } from "@/components/features/billing/InvoiceStatus";
import { AsyncContent, Button, Card, Dialog } from "@/components/ui";
import { createInvoice, getStaffInvoices, recordPayment } from "@/lib/api";
import { formatMoney, parseMoneyToCents } from "@/lib/money";
import { queryKeys } from "@/lib/queryKeys";
import type { Invoice, PaymentMethod } from "@/types/api";

type Action = { kind: "create" } | { kind: "pay"; invoice: Invoice };

/** Front desk: every invoice, create a new one, record a payment taken at the desk. The server refuses to overpay. */
export function StaffBilling() {
  const queryClient = useQueryClient();
  const invoices = useQuery({
    queryKey: queryKeys.staffInvoices,
    queryFn: ({ signal }) => getStaffInvoices(signal),
    staleTime: 0,
  });
  const refresh = () =>
    queryClient.invalidateQueries({ queryKey: queryKeys.staffInvoices });
  const [action, setAction] = useState<Action | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({
    patient_id: "",
    description: "",
    amount: "",
    method: "cash" as PaymentMethod,
  });

  const close = () => {
    setAction(null);
    setError(null);
    setForm({ patient_id: "", description: "", amount: "", method: "cash" });
  };

  const save = useMutation({
    mutationFn: async () => {
      const cents = parseMoneyToCents(form.amount);
      if (cents === null)
        throw new Error("Enter an amount such as 1250 or 1250.50.");
      if (action?.kind === "create") {
        if (!form.patient_id.trim() || !form.description.trim())
          throw new Error(
            "Fill in the patient id and what the invoice is for.",
          );
        return createInvoice({
          patient_id: form.patient_id.trim(),
          description: form.description.trim(),
          amount_cents: cents,
        });
      }
      if (action?.kind === "pay")
        return recordPayment(action.invoice.id, {
          amount_cents: cents,
          method: form.method,
        });
    },
    onSuccess: async () => {
      await refresh();
      close();
    },
    onError: (e: Error) => setError(e.message),
  });

  return (
    <Stack spacing={2.5}>
      <Stack direction="row">
        <Button onClick={() => setAction({ kind: "create" })}>
          New invoice
        </Button>
      </Stack>
      <AsyncContent
        state={invoices}
        empty="No invoices yet."
        isEmpty={(rows) => rows.length === 0}
      >
        {(rows) => (
          <Card sx={{ p: 0 }}>
            <TableContainer>
              <Table size="small" aria-label="Invoices">
                <TableHead>
                  <TableRow>
                    <TableCell>Invoice</TableCell>
                    <TableCell>Patient</TableCell>
                    <TableCell>For</TableCell>
                    <TableCell align="right">Amount</TableCell>
                    <TableCell align="right">Balance</TableCell>
                    <TableCell>Status</TableCell>
                    <TableCell />
                  </TableRow>
                </TableHead>
                <TableBody>
                  {rows.map((i) => (
                    <TableRow key={i.id} hover>
                      <TableCell>{i.id}</TableCell>
                      <TableCell>{i.patient_name ?? i.patient_id}</TableCell>
                      <TableCell>{i.description}</TableCell>
                      <TableCell align="right">
                        {formatMoney(i.amount_cents)}
                      </TableCell>
                      <TableCell align="right">
                        {formatMoney(i.balance_cents)}
                      </TableCell>
                      <TableCell>
                        <InvoiceStatus status={i.status} />
                      </TableCell>
                      <TableCell align="right">
                        {i.balance_cents > 0 && (
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() =>
                              setAction({ kind: "pay", invoice: i })
                            }
                          >
                            Record payment
                          </Button>
                        )}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          </Card>
        )}
      </AsyncContent>

      {action && (
        <Dialog
          onClose={close}
          title={
            action.kind === "pay"
              ? `Record payment for ${action.invoice.id}`
              : "New invoice"
          }
          actions={
            <>
              <Button variant="text" onClick={close}>
                Cancel
              </Button>
              <Button onClick={() => save.mutate()} disabled={save.isPending}>
                {save.isPending ? "Saving…" : "Save"}
              </Button>
            </>
          }
        >
          <Stack spacing={2} sx={{ pt: 1 }}>
            {error && <Alert severity="error">{error}</Alert>}
            {action.kind === "create" && (
              <>
                <TextField
                  label="Patient id"
                  value={form.patient_id}
                  onChange={(e) =>
                    setForm({ ...form, patient_id: e.target.value })
                  }
                  helperText="For example patient-001"
                  fullWidth
                />
                <TextField
                  label="What is it for"
                  value={form.description}
                  onChange={(e) =>
                    setForm({ ...form, description: e.target.value })
                  }
                  fullWidth
                />
              </>
            )}
            {action.kind === "pay" && (
              <Alert severity="info">
                Balance still owed: {formatMoney(action.invoice.balance_cents)}.
                Never type card or bank numbers here: record only the amount.
              </Alert>
            )}
            <TextField
              label="Amount"
              value={form.amount}
              onChange={(e) => setForm({ ...form, amount: e.target.value })}
              inputMode="decimal"
              fullWidth
            />
            {action.kind === "pay" && (
              <TextField
                select
                label="Paid by"
                value={form.method}
                onChange={(e) =>
                  setForm({ ...form, method: e.target.value as PaymentMethod })
                }
                fullWidth
              >
                {(["cash", "card", "bank", "insurance"] as const).map((m) => (
                  <MenuItem key={m} value={m}>
                    {m}
                  </MenuItem>
                ))}
              </TextField>
            )}
          </Stack>
        </Dialog>
      )}
    </Stack>
  );
}
