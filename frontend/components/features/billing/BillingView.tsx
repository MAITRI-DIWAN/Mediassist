"use client";

import Stack from "@mui/material/Stack";
import Table from "@mui/material/Table";
import TableBody from "@mui/material/TableBody";
import TableCell from "@mui/material/TableCell";
import TableContainer from "@mui/material/TableContainer";
import TableHead from "@mui/material/TableHead";
import TableRow from "@mui/material/TableRow";
import Typography from "@mui/material/Typography";
import { useQuery } from "@tanstack/react-query";
import { InvoiceStatus } from "@/components/features/billing/InvoiceStatus";
import { AsyncContent, Card } from "@/components/ui";
import { useAuth } from "@/hooks/useAuth";
import { getMyBilling } from "@/lib/api";
import { formatMoney } from "@/lib/money";
import { queryKeys } from "@/lib/queryKeys";

/** The signed-in patient's own invoices and insurance. Read-only: payments are taken at the billing desk. */
export function BillingView() {
  const { user } = useAuth();
  const query = useQuery({ queryKey: queryKeys.billing(user?.id), queryFn: ({ signal }) => getMyBilling(signal), enabled: !!user, staleTime: 0 });

  return (
    <AsyncContent state={query}>
      {({ invoices, insurance, balance_cents }) => (
        <Stack spacing={2.5}>
          <Card>
            <Typography color="text.secondary">Total you owe</Typography>
            <Typography variant="h4" component="p">
              {formatMoney(balance_cents)}
            </Typography>
            <Typography color="text.secondary" variant="body2">
              To pay a bill or ask for a change, please visit the billing desk.
            </Typography>
          </Card>

          <Card sx={{ p: 0 }}>
            <Typography variant="h6" component="h2" sx={{ px: 2, pt: 2 }}>
              Invoices
            </Typography>
            {invoices.length === 0 ? (
              <Typography color="text.secondary" sx={{ p: 2 }}>
                You have no invoices.
              </Typography>
            ) : (
              <TableContainer>
                <Table size="small" aria-label="Invoices">
                  <TableHead>
                    <TableRow>
                      <TableCell>Invoice</TableCell>
                      <TableCell>For</TableCell>
                      <TableCell align="right">Amount</TableCell>
                      <TableCell align="right">Balance</TableCell>
                      <TableCell>Due</TableCell>
                      <TableCell>Status</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {invoices.map((i) => (
                      <TableRow key={i.id} hover>
                        <TableCell>{i.id}</TableCell>
                        <TableCell>{i.description}</TableCell>
                        <TableCell align="right">{formatMoney(i.amount_cents)}</TableCell>
                        <TableCell align="right">{formatMoney(i.balance_cents)}</TableCell>
                        <TableCell>{i.due_on}</TableCell>
                        <TableCell>
                          <InvoiceStatus status={i.status} />
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>
            )}
          </Card>

          <Card>
            <Typography variant="h6" component="h2" gutterBottom>
              Insurance
            </Typography>
            {insurance ? (
              <Stack spacing={0.5}>
                <Typography>
                  <b>{insurance.provider}</b>, {insurance.plan} (member ending {insurance.member_id_last4})
                </Typography>
                <Typography>
                  Cover: {insurance.coverage_percent}% of eligible costs. {insurance.active ? `Valid until ${insurance.valid_until}.` : `Expired on ${insurance.valid_until}.`}
                </Typography>
                <Typography color="text.secondary">Covers: {insurance.covers}</Typography>
                <Typography color="text.secondary">Not covered: {insurance.excludes}</Typography>
                <Typography variant="caption" color="text.secondary">
                  These are your plan&apos;s general terms. Whether a specific claim is paid is decided by your insurer.
                </Typography>
              </Stack>
            ) : (
              <Typography color="text.secondary">There is no insurance on file for you. The billing desk can add it.</Typography>
            )}
          </Card>
        </Stack>
      )}
    </AsyncContent>
  );
}
